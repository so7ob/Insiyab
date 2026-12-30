from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.domain import initial
from ballots.models import Ballot, Round
from ballots.preview import preview_sources
from ballots.tests.test_api import ballot, native


@override_settings(SECURE_SSL_REDIRECT=False)
class PreviewSources(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create(username="observer")
        cat = initial()
        cat["apps"][0]["images"]["odoo"] = "/private/replacement.png"
        for key, meta in cat["styles"].items():
            meta["enabled"] = key == "nuqta"
        cls.rr = Round.objects.create(title="التجربة", status="open", catalog=cat)

    def setUp(self):
        self.client.force_login(self.user)

    def test_original_is_independent_of_customization_and_participation(self):
        boot = self.client.get("/").context["boot"]
        self.assertEqual(list(boot["catalog"]["styles"]), ["nuqta"])
        self.assertNotIn("odoo", boot["catalog"]["apps"][0]["images"])
        self.assertNotIn("replacement", str(boot))
        with self.assertNumQueries(0):
            sources = preview_sources(self.rr)
        for app in initial()["apps"]:
            self.assertEqual(sources[app["id"]]["url"], app["images"]["odoo"])
        for style in ("odoo", "personalPreview"):
            choice = native(self.rr.catalog)
            choice.update(style=style, ref=style)
            response = self.client.post(
                reverse("vote", args=[self.rr.pk, 1]),
                {"revision": 0, "operation": "submit", "vote": ballot(choice)},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Ballot.objects.exists())

    def test_limited_custom_sources_and_eligibility(self):
        url = "/media/studio/2/0123456789ab4def8123456789abcdef.png"
        app = self.rr.catalog["apps"][0]
        app.update(customApp=True, baseArtwork={"url": url, "dark": "https://invalid/",
                                                "name": "private", "colors": ["#abc"]})
        self.rr.shortlist = {"1": [native(self.rr.catalog, 1, "nuqta")]}
        self.rr.save()
        boot = self.client.get("/").context["boot"]
        self.assertEqual(boot["previewSources"], {1: {"url": url}})
        self.assertNotIn("baseArtwork", boot["catalog"]["apps"][0])
        for malformed in ({}, {"url": "data:image/png,1"}, {"url": url + "/../a"}):
            app["baseArtwork"] = malformed
            self.assertEqual(preview_sources(self.rr), {1: {}})

    def test_session_scope_rotates_and_hidden_round_stays_private(self):
        scope = self.client.get("/").context["boot"]["previewScope"]
        self.assertEqual(scope, self.client.get("/").context["boot"]["previewScope"])
        self.client.logout()
        self.client.force_login(self.user)
        self.assertNotEqual(scope, self.client.get("/").context["boot"]["previewScope"])
        self.rr.status = "closed"
        self.rr.show_when_closed = False
        self.rr.save()
        self.assertEqual(self.client.get("/", {"round": self.rr.pk}).status_code, 404)
