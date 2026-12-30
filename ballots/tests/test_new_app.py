import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.domain import clean_choice, initial
from ballots.models import Round

from .test_studio import picture, vector


@override_settings(SECURE_SSL_REDIRECT=False)
class NewApplicationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = get_user_model().objects.create(
            username="applications", is_staff=True, is_superuser=True
        )
        cls.staff = get_user_model().objects.create(username="staff", is_staff=True)
        cls.rr = Round.objects.create(title="المسودة", catalog=initial())

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=self.folder.name))
        self.client.force_login(self.manager)
        self.url = reverse("studio_application_new", args=[self.rr.pk])

    def submit(self, **changes):
        payload = {
            "revision": self.rr.updated_at.isoformat(),
            "ar": "إدارة العقود",
            "image": picture(),
            "colors": "#005566 #aa66ff",
        }
        payload.update(changes)
        response = self.client.post(self.url, payload)
        self.rr.refresh_from_db()
        return response

    def test_new_application_and_defaults(self):
        self.assertContains(self.client.get(self.url), "إضافة تطبيق")
        response = self.submit()
        self.assertRedirects(
            response, reverse("studio_app", args=[self.rr.pk, "naht", 75])
        )
        app = self.rr.catalog["apps"][-1]
        self.assertEqual(app["id"], 75)
        self.assertEqual(app["ar"], app["full"])
        self.assertTrue(app["customApp"])
        self.assertTrue(app["slug"].isascii())
        self.assertNotIn("orbit", app)
        self.assertNotIn("dark", app["baseArtwork"])
        self.assertEqual(app["repaint"], {})
        self.assertEqual(app["extras"], {})
        self.assertEqual(app["ideas"][0][2], ["رمز إدارة العقود", "@app"])
        self.assertEqual(set(app["native"]), set(self.rr.catalog["styles"]))
        for key in self.rr.catalog["styles"]:
            self.assertEqual(app["native"][key], [1, 0, "رمز إدارة العقود"])
            self.assertEqual(app["images"][key], app["baseArtwork"]["url"])
            self.assertEqual(app["tones"][key], ["#005566", "#AA66FF"])
            choice = {
                "appId": 75,
                "style": key,
                "idea": 1,
                "variant": 0,
                "ref": key,
                "colors": app["tones"][key],
                "palette": "default",
            }
            self.assertEqual(clean_choice(self.rr, 75, choice), choice)
        self.assertEqual(self.rr.events.get().actor, self.manager)
        self.assertEqual(self.submit(ar="إدارة الشراكات").status_code, 302)
        apps = self.rr.catalog["apps"]
        self.assertEqual(len({app["slug"] for app in apps}), 76)
        self.assertEqual(apps[-1]["id"], 76)

    def test_custom_and_hidden_styles_receive_both_variants(self):
        self.rr.catalog["styles"]["s_sample"] = {
            "name": "بحر",
            "engine": "naht",
            "enabled": False,
            "description": "داكن",
            "colors": ["#112233"],
        }
        self.rr.save()
        result = self.submit(
            en="Contracts",
            group="الشؤون القانونية",
            heading="التزام",
            description="ختم على وثيقة",
            name="العقد",
            dark=picture(),
        )
        self.assertEqual(result.status_code, 302)
        app = self.rr.catalog["apps"][-1]
        self.assertEqual(app["en"], "Contracts")
        self.assertEqual(app["group"], "الشؤون القانونية")
        self.assertEqual(app["ideas"], [["التزام", "ختم على وثيقة", ["العقد", "@app"]]])
        self.assertEqual(app["native"]["s_sample"], [1, 0, "العقد"])
        for suffix, source in (("", "url"), ("Dark", "dark")):
            key = "s_sample" + suffix
            self.assertEqual(app["tones"][key], ["#112233"])
            self.assertEqual(app["repaint"][key], ["#005566", "#AA66FF"])
            self.assertEqual(app["images"][key], app["baseArtwork"][source])
        self.assertNotEqual(app["baseArtwork"]["dark"], app["baseArtwork"]["url"])

    def test_missing_duplicate_and_unsafe_fields_leave_catalog_and_files_unchanged(
        self,
    ):
        for key, value in (
            ("ar", "  المناقشة  "),
            ("en", "discuss"),
            ("ar", "<img>"),
            ("group", "<script>"),
            ("name", "<i>"),
            ("heading", "<b>"),
            ("description", "<a>"),
            ("colors", "#123"),
            ("image", ""),
            ("dark", vector(b'<svg viewBox="0 0 12 12"><script/></svg>')),
        ):
            with self.subTest(key=key):
                response = self.submit(**{key: value})
                self.assertEqual(response.status_code, 200)
                self.assertIn(key, response.context["form"].errors)
        self.assertEqual(len(self.rr.catalog["apps"]), 74)
        self.assertFalse(self.rr.events.exists())
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])

    def test_permissions_revision_and_round_lock(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.submit().status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.submit(revision="stale").status_code, 409)
        for status, shortlist in [("open", {}), ("closed", {}), ("draft", {"1": []})]:
            self.rr.status = status
            self.rr.shortlist = shortlist
            self.rr.save()
            self.assertEqual(self.submit().status_code, 409)
            self.assertNotContains(self.client.get(self.url), 'name="image"')
        self.assertEqual(len(self.rr.catalog["apps"]), 74)
        self.assertEqual(list(Path(self.folder.name).iterdir()), [])
