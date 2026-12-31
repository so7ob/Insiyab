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
