import tempfile

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.design import workspace, published
from ballots.models import Round, DesignVersion
from ballots.tests.test_api import native, ballot
from ballots.tests.test_studio import picture


@override_settings(SECURE_SSL_REDIRECT=False)
class LibraryTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(username="library", is_superuser=True, is_staff=True)
        self.reader = User.objects.create(username="reader")
        self.client.force_login(self.admin)
        self.enterContext(override_settings(MEDIA_ROOT=self.enterContext(tempfile.TemporaryDirectory())))

    def submit(self, path, **data):
        url = reverse(path) if isinstance(path, str) else reverse(path[0], args=path[1:])
        return self.client.post(url, {"revision": workspace().updated_at.isoformat(), **data})

    def create(self, **kwargs):
        return self.client.post("/manage/", dict(
            title="تجربة", visibility="live", minimum=1, operation="new", choose_styles="1",
            styles=["classic", "odoo"], choose_apps="1", apps=["8", "14"],
            **kwargs,
        ))

    def test_isolation_and_sparse_ballot(self):
        before = published()
        w = workspace()
        self.assertEqual(self.submit(
            ("design_application", "work", 8), ar="مدير", full="مدير المبيعات",
            group="التطبيقات", en="Director",
        ).status_code, 302)
        self.create(source="work", source_revision=w.updated_at.isoformat())
        self.assertFalse(Round.objects.exists())
        self.create(source="work", source_revision=workspace().updated_at.isoformat())
        r = Round.objects.get()
        self.assertEqual([a["id"] for a in r.catalog["apps"]], [8, 14])
        self.assertEqual(r.catalog["apps"][0]["ar"], "مدير")
        self.assertNotEqual(before.catalog["apps"][7]["ar"], "مدير")
        self.assertEqual(self.submit(("studio_palettes", r.pk),
                                    revision=r.updated_at.isoformat()).status_code, 409)
        self.submit("design_versions", operation="restore", item=before.pk)
        self.submit("design_versions", operation="publish")
        self.assertEqual(published().catalog, before.catalog)
        self.assertEqual(DesignVersion.objects.count(), 3)
        self.client.post("/manage/", {"operation": "open", "rid": r.pk})
        r.refresh_from_db()
        self.assertEqual(r.catalog["apps"][0]["ar"], "مدير")
        self.client.force_login(self.reader)
        for app in (14, 1):
            url = reverse("vote", args=[r.pk, app])
            vote = ballot(native(before.catalog, app))
            response = self.client.post(url, dict(operation="submit", vote=vote, revision=0),
                                        content_type="application/json")
            self.assertEqual(response.status_code, 200 if app == 14 else 400)
        self.assertEqual(self.client.get(reverse("results", args=[r.pk])).json()["count"], 1)
        self.client.force_login(self.admin)
        for fmt in ("csv", "xlsx", "json"):
            self.assertEqual(self.client.get(reverse("export", args=[r.pk, "all", fmt])
                                             + "?app=14").status_code, 200)

    def test_design_management(self):
        self.assertEqual(self.submit(("studio_application_new", "work"), ar="العقود",
                                    colors="#1256BC", image=picture()).status_code, 302)
        self.assertEqual(self.submit(("design_application", "work", 75), ar="عقود",
                                    full="العقود", colors="#558822", name="عقد", dark=picture()
                                    ).status_code, 302)
        self.assertEqual(self.submit(("studio_style_new", "work"), name="حبر", engine="nuqta",
                                    description="مجموعة", enabled="on", colors="#001122"
                                    ).status_code, 302)
        key = next(k for k in workspace().catalog["styles"] if k.startswith("s_"))
        self.assertEqual(self.submit(("design_copy", "work", key), name="نسخة").status_code, 302)
        self.assertFalse(Round.objects.exists())
        self.assertEqual(len(published().catalog["apps"]), 74)
        url = workspace().catalog["apps"][-1]["baseArtwork"]["url"]
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.submit("design_versions", operation="publish")
        self.assertEqual(published().catalog["apps"][-1]["ar"], "عقود")
        self.assertEqual(len(published().catalog["styles"]), 8)
        for path in ("", "versions/", "styles/", "work/", "work/applications/75/",
                     "work/palettes/", "work/style/naht/app/75/"):
            self.assertEqual(self.client.get("/design-system/" + path).status_code, 200)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 200)
        for path in ("", "versions/", "styles/", "work/", "work/applications/75/"):
            self.assertEqual(self.client.get("/design-system/" + path).status_code, 403)

    def test_editions_are_explicit_and_independent(self):
        from ballots.models import StyleEdition

        def step(key, op, code=302, **extra):
            response = self.submit(("edition_history", key), operation=op, **extra)
            self.assertEqual(response.status_code, code)
            return StyleEdition.objects.filter(key=key).first()

        def edit(key, name, code=302):
            res = self.submit(("studio_style_edit", "work", key), name=name, enabled="on",
                              description="معاينة النمط")
            self.assertEqual(res.status_code, code)

        edit("nuqta", "حبر", 409)
        self.assertEqual(step("nuqta", "start").number, 2)
        step("nuqta", "start", 409)
        step("classic", "start")
        edit("classic", "رموز مؤقتة")
        edit("nuqta", "حبر")
        edit("nuqta", "نقوش")
        step("nuqta", "publish", 409)
        v = step("nuqta", "approve")
        self.assertEqual(v.number, 2)
        self.assertEqual(v.catalog["styles"]["nuqta"]["name"], "نقوش")
        edit("nuqta", "ورد", 409)
        self.submit("design_versions", operation="publish")
        self.assertNotEqual(published().catalog["styles"]["nuqta"]["name"], "نقوش")
        step("nuqta", "publish")
        release = published()
        self.assertEqual(release.catalog["styles"]["nuqta"]["name"], "نقوش")
        self.assertNotEqual(release.catalog["styles"]["classic"]["name"], "رموز مؤقتة")
        self.assertEqual(release.style_versions["nuqta"], 2)
        self.assertEqual(release.style_versions["classic"], 1)
        self.assertEqual(self.client.get(reverse("edition_history", args=["nuqta"])).status_code, 200)
        self.assertEqual(step("nuqta", "start", base="1").number, 3)
        self.assertNotEqual(workspace().catalog["styles"]["nuqta"]["name"], "نقوش")
        self.assertEqual(workspace().catalog["styles"]["classic"]["name"], "رموز مؤقتة")
        self.assertEqual(published().catalog["styles"]["nuqta"]["name"], "نقوش")
