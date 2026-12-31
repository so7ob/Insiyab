from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from ballots.design import published
from ballots.models import IconProject, IconRevision
from ballots.editor.svg import sanitize

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><g data-l="i1" data-name="جزء"><path d="M0 0L20 20L0 20Z" fill="#F39D46"/></g></svg>'


@override_settings(INS_ICON_EDITOR=True, SECURE_SSL_REDIRECT=False)
class EditorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username="author")
        self.client.force_login(self.user)
        self.version = published().pk
        self.source = {"scope":"library", "version":self.version, "app":"sales", "style":"v1", "slot":"n"}
        self.document = dict(schema="insiyab.icon/1", svg=SVG, selected="i1")

    def post(self, op, **data):
        return self.client.post("/editor/api/", dict(op=op, **data), content_type="application/json")

    def test_svg(self):
        self.assertIn("F39D46",sanitize(SVG))
        for part in ('<script/>','<g onclick="x"/>','<use href="https://example.org"/>',
                     '<path style="background:url(x)"/>','<g id="s"><use href="#s"/></g>',
                     '<g id="s"/><g id="s"/>','<foreignObject/>','<rect fill="url(https://example.org)"/>'):
            with self.subTest(part=part), self.assertRaises(ValueError):
                sanitize(SVG.replace("</svg>",part+"</svg>"))

    def test_owner_draft_revision_retry(self):
        data = dict(source=self.source, document=self.document, revision=0, token="a"*32)
        draft = self.post("draft", **data).json()
        self.assertEqual(self.post("draft", **data).json(), draft)
        data.update(project=draft["id"],token="b"*32)
        self.assertEqual(self.post("draft", **data).status_code, 409)
        data.update(revision=1)
        first = self.post("save", name="أ", **data).json()
        self.assertEqual(self.post("save", name="أ", **data).json(), first)
        self.assertEqual(IconRevision.objects.count(),1)
        data.update(revision=2,token="c"*32)
        second = self.post("fork", name="ب", **data).json()
        self.assertNotEqual(first["id"],second["id"])
        self.assertEqual(IconProject.objects.count(),2)
        self.assertEqual(self.client.get(first["preview"]).status_code,200)
        self.client.force_login(User.objects.create(username="visitor"))
        self.assertEqual(self.client.get(first["preview"]).status_code,404)
        self.assertEqual(self.post("open", project=draft["id"]).status_code,404)
        self.assertEqual(self.post("save", name="ب", **data).status_code,404)
        with self.settings(INS_ICON_EDITOR=False):
            self.assertEqual(self.client.get("/editor/").status_code,404)

    def test_file_no_forced_app(self):
        data=dict(source={"scope":"import","svg":SVG},document=self.document,revision=0,token="d"*32)
        self.assertEqual(self.post("save",name="ملف",**data).status_code,200)
        self.assertNotIn("app",IconProject.objects.get().source)
        data["source"]["svg"] = SVG.replace("</svg>","<script/></svg>")
        data["token"]="e"*32
        self.assertEqual(self.post("save",name="آخر",**data).status_code,400)

    def test_private_input_revision_and_restore(self):
        self.assertEqual(self.post("load",source=dict(self.source,scope="work")).status_code,400)
        self.assertEqual(self.post("load",source=dict(self.source,version=999)).status_code,404)
        item = self.post("load",source=self.source).json()
        self.assertIn("<svg",item["content"])
        data = dict(source=item["source"],document=self.document,revision=0,token="a"*32)
        saved = self.post("save",name="نسخة",**data).json()
        self.assertEqual(self.post("save",name="مختلف",**data).status_code,409)
        data.update(project=saved["id"],revision=1,token="b"*32,
                    document=dict(self.document,svg=SVG.replace("F39D46","008888")))
        self.assertEqual(self.post("draft",**data).json()["revision"],2)
        self.assertIn("F39D46",self.post("open",project=saved["id"],number=1).json()["document"]["svg"])
        self.assertIn("008888",self.post("open",project=saved["id"]).json()["document"]["svg"])
        data["token"]="f"*32
        self.assertEqual(self.post("fork",name="آخر",**data).status_code,200)

    def test_model_validation_derivation_and_access(self):
        from ballots.editor.scenes import initial, exported
        from ballots.editor.sources import resolve, material
        from ballots.artwork.archive import glb
        from django.test import RequestFactory
        from unittest.mock import patch
        request = RequestFactory().post("/editor/api/")
        request.user = self.user
        source = resolve(request,dict(self.source,app="pos",style="naht"))
        raw = material(source)
        doc = dict(schema="insiyab.icon/1",model=initial(source),selected="0")
        self.assertGreater(len(doc["model"]["parts"]),1)
        doc["model"]["camera"].update(az=-32,el=37,zoom=1.15)
        data = dict(source=source, document=doc, revision=0, token="a"*32)
        result = self.post("save",name="منظر",**data).json()
        first = IconRevision.objects.get()
        self.assertFalse(first.model)
        self.assertEqual(first.document["model"]["camera"]["az"],328)
        self.assertEqual(exported(first),raw)
        self.assertTrue(bytes(first.preview).startswith(b"\x89PNG"))
        data.update(token="b"*32,project=result["id"],revision=1)
        part = doc["model"]["parts"][0]
        part.update(x=20,rz=60,color="#563322",rough=.2,metallic=.7)
        with patch("ballots.editor.scenes.render",side_effect=RuntimeError):
            self.assertEqual(self.post("save",name="منظر",**data).status_code,503)
        self.assertEqual(IconRevision.objects.count(),1)
        edited = self.post("save",name="منظر",**data).json()
        second = IconRevision.objects.get(pk=edited["version"])
        glb(bytes(second.model))
        self.assertNotEqual(bytes(first.preview),bytes(second.preview))
        self.assertNotEqual(raw,exported(second))
        self.assertEqual(self.client.get(edited["model"]).status_code,200)
        data.update(revision=2,token="c"*32)
        part.update(id="foreign")
        self.assertEqual(self.post("draft",**data).status_code,400)
        self.client.force_login(User.objects.create(username="guest"))
        self.assertEqual(self.client.get(edited["model"]).status_code,404)

    @override_settings(INS_SAVED_VIEWS=True)
    def test_editor_view_is_pinned(self):
        source = self.post("load",source=dict(self.source,app="pos",style="naht")).json()["source"]
        direction=dict(schema="insiyab.view/1",azimuthDeg=-32,elevationDeg=37,zoom=1.15)
        payload=dict(op="save",source=dict(editor=source),view=direction,name="المفضلة",favorite=True)
        result=self.client.post("/views/",payload,content_type="application/json").json()
        self.assertEqual(result["views"][0]["view"],dict(direction,azimuthDeg=328))
        self.assertEqual(result["source"]["modelSha"],source["hashes"]["model"])
        self.client.force_login(User.objects.create(username="second"))
        self.assertEqual(self.client.post("/views/",dict(payload,op="list"),content_type="application/json").json()["views"],[])
