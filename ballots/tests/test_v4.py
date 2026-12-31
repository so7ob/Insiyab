from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.domain import clean_choice, initial
from ballots.models import Round
from ballots.tests.test_api import native


@override_settings(SECURE_SSL_REDIRECT=False)
class StyleEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create(username="admin-designer", is_superuser=True, is_staff=True)
        cls.voter = User.objects.create(username="reader")
        cls.rr = Round.objects.create(title="الهوية", status="open", catalog=initial())

    def test_shortcut_creates_isolated_draft(self):
        url = reverse("design_from", args=[self.rr.pk])
        self.client.force_login(self.voter)
        self.assertEqual(self.client.post(url, {"title": "جولة"}).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url, {"title": "ألوان الفجر"})
        draft = Round.objects.get(status="draft")
        self.assertRedirects(response, reverse("studio_style_new", args=[draft.pk]))
        from copy import deepcopy
        from ballots.artwork.library import retire_raff
        self.assertIn("raff", self.rr.catalog["styles"])
        self.assertEqual(draft.catalog, retire_raff(deepcopy(self.rr.catalog)))
        self.assertEqual(self.rr.pk, draft.parent_id)
        self.assertEqual(draft.votes.count(), 0)
        self.assertEqual(self.client.post(reverse("design_from", args=[draft.pk])).status_code, 302)
        self.assertEqual(Round.objects.count(), 2)

    def test_hidden_design_does_not_appear(self):
        self.rr.catalog["styles"]["naht"]["enabled"] = False
        self.rr.save()
        self.client.force_login(self.voter)
        data = self.client.get("/").context["boot"]["catalog"]
        self.assertNotIn("naht", data["styles"])
        self.assertNotIn("naht", data["apps"][1]["native"])
        self.assertNotIn("orbit", data["apps"][1])

    def test_mismatched_preset_is_not_a_custom_vote(self):
        c = native(self.rr.catalog, 14, "naht")
        c.update(palette="mint", colors=["#111111", "#111112"])
        with self.assertRaises(ValueError):
            clean_choice(self.rr, 14, c)
        c["palette"] = "custom"
        self.assertEqual(c, clean_choice(self.rr, 14, c))
        c.update(palette="mint", colors=["#056563", "#56D6A5"])
        self.assertEqual(c, clean_choice(self.rr, 14, c))

    def test_dark_default_and_derived_tones(self):
        c = native(self.rr.catalog, 1, "nuqta")
        c["colors"] = self.rr.catalog["apps"][0]["tones"]["nuqtaDark"]
        self.assertEqual(c, clean_choice(self.rr, 1, c))
        c = native(self.rr.catalog, 14, "odoo")
        c.update(palette="mint", colors=["#05645F", "#44D6A6", "#F0AF32", "#03423F"])
        self.assertEqual(c, clean_choice(self.rr, 14, c))
