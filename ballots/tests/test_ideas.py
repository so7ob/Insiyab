from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.design import workspace
from ballots.domain import initial
from ballots.ideas import validate_links
from ballots.tests.test_studio import picture
import tempfile


@override_settings(SECURE_SSL_REDIRECT=False)
class IdeaTests(TestCase):
    def test_idea_integrity(self):
        catalog = initial()
        validate_links(catalog)
        for damage in ("empty", "outside", "missing", "duplicate"):
            with self.subTest(damage):
                cat = initial()
                a = cat["apps"][0]
                if damage == "empty":
                    a["ideas"][0][2:] = []
                elif damage == "outside":
                    a["native"]["odoo"][0] = 0
                elif damage == "missing":
                    a["extras"]["user_orphan"] = {}
                else:
                    a["ideas"][0].append(a["ideas"][1][2])
                with self.assertRaises(ValueError):
                    validate_links(cat)

    def test_directory_and_first_icon(self):
        self.enterContext(override_settings(MEDIA_ROOT=self.enterContext(tempfile.TemporaryDirectory())))
        self.client.force_login(User.objects.create(username="reader"))
        self.assertEqual(self.client.get("/design-system/ideas/").status_code, 403)
        self.client.force_login(User.objects.create(username="manager", is_superuser=True))
        page = self.client.get("/design-system/ideas/?app=14&style=nuqta")
        self.assertContains(page, "إضافة فكرة")
        self.assertEqual(len(page.context["rows"]), 5)
        url = reverse("studio_idea_new", args=["work", "nuqta", 14])
        data = dict(heading="قصة", description="معنى الفكرة", name="البوابة", colors="#229999",
                    revision=workspace().updated_at.isoformat())
        self.assertEqual(self.client.post(url, data).status_code, 200)
        self.assertEqual(len(workspace().catalog["apps"][13]["ideas"]), 5)
        self.assertEqual(self.client.post(url, dict(data, image=picture())).status_code, 302)
        validate_links(workspace().catalog)
        self.assertContains(self.client.get("/design-system/ideas/?app=14"), "البوابة")
