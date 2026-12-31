"""Server and voter-facing visibility rules for each round."""

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.artwork.library import retire_raff
from ballots.domain import initial
from ballots.models import Ballot, Round
from ballots.tests.test_api import ballot, native


@override_settings(SECURE_SSL_REDIRECT=False)
class ParticipationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create(
            username="round-admin", is_superuser=True, is_staff=True
        )
        cls.staff = get_user_model().objects.create(username="review", is_staff=True)
        cls.user = get_user_model().objects.create(username="round-user")
        cls.rr = Round.objects.create(title="هوية جديدة", catalog=initial(), visibility="live")

    def setUp(self):
        self.client.force_login(self.admin)
        self.setup_url = reverse("studio_participation", args=[self.rr.pk])

    def edit(self, *keys, revision=None):
        response = self.client.post(
            self.setup_url, {"revision": revision or self.rr.updated_at.isoformat(), "styles": keys}
        )
        self.rr.refresh_from_db()
        return response

    def manage(self, op, **fields):
        return self.client.post(
            reverse("manage"),
            {
                "rid": self.rr.pk,
                "operation": op,
                "revision": self.rr.updated_at.isoformat(),
                **fields,
            },
        )

    def test_reject_empty_unknown_stale_and_unauthorized_selection(self):
        stamp = self.rr.updated_at
        self.assertContains(self.client.get(self.setup_url), 'name="styles"', count=7)
        self.assertEqual(self.edit().status_code, 400)
        self.assertEqual(self.edit("raff").status_code, 400)
        self.assertEqual(self.edit("hello", "odoo").status_code, 400)
        self.assertEqual(self.edit("raff", revision="stale").status_code, 409)
        self.client.force_login(self.staff)
        self.assertEqual(self.edit("odoo").status_code, 403)
        self.assertEqual(self.rr.updated_at, stamp)
        self.assertEqual(self.rr.catalog, initial())

    def test_one_style_without_official(self):
        self.assertEqual(self.edit("nuqta").status_code, 302)
        self.assertEqual(len(self.rr.catalog["styles"]), 8)
        self.manage("open")
        self.rr.refresh_from_db()
        self.assertEqual(self.edit("v1").status_code, 409)
        self.client.force_login(self.user)
        payload = self.client.get("/").context["boot"]["catalog"]
        self.assertEqual(list(payload["styles"]), ["nuqta"])
        self.assertNotIn("odoo", payload["apps"][13]["native"])
        self.assertNotIn("orbit", payload["apps"][13])
        for style, expected in [("odoo", 400), ("nuqta", 200)]:
            vote = ballot(native(self.rr.catalog, 14, style))
            resp = self.client.post(
                reverse("vote", args=[self.rr.pk, 14]),
                {"revision": 0, "operation": "submit", "vote": vote},
                content_type="application/json",
            )
            self.assertEqual(resp.status_code, expected)

    def test_create_copy_edit_and_freeze(self):
        common = dict(
            title="جولة الرموز",
            visibility="live",
            minimum=1,
            choose_styles="1",
            styles=["classic", "v1"],
            show_when_closed="0",
        )
        manage = reverse("manage")
        self.assertContains(self.client.get(manage), 'name="choose_styles"')
        self.client.post(manage, {"operation": "new", **common})
        rr = Round.objects.first()
        self.assertNotEqual(rr.pk, self.rr.pk)
        self.assertFalse(rr.show_when_closed)
        self.assertEqual(
            {k for k, s in rr.catalog["styles"].items() if s["enabled"]}, {"classic", "v1"}
        )
        self.manage("settings", **common)
        self.rr.refresh_from_db()
        self.assertFalse(self.rr.show_when_closed)
        self.assertNotIn("raff", rr.catalog["styles"])
        self.assertEqual(rr.catalog, retire_raff(self.rr.catalog))
        self.manage("copy", **{**common, "styles": ["naht"]})
        cloned = Round.objects.first()
        self.assertEqual(cloned.parent_id, self.rr.pk)
        self.assertEqual([k for k, s in cloned.catalog["styles"].items() if s["enabled"]], ["naht"])
        self.manage("open")
        self.rr.refresh_from_db()
        self.manage("settings", **{**common, "styles": ["naht"]})
        self.rr.refresh_from_db()
        self.assertNotIn("raff", rr.catalog["styles"])
        self.assertEqual(rr.catalog, retire_raff(self.rr.catalog))

    def test_closed_visibility_hides_links_exports_and_results_but_keeps_votes(self):
        self.manage("open")
        self.rr.refresh_from_db()
        vote = ballot(native(self.rr.catalog))
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.post(
                reverse("vote", args=[self.rr.pk, 1]),
                {"revision": 0, "operation": "submit", "vote": vote},
                content_type="application/json",
            ).status_code,
            200,
        )
        self.client.force_login(self.admin)
        self.manage("close", show_when_closed="0")
        self.rr.refresh_from_db()
        urls = [
            f"/?round={self.rr.pk}",
            reverse("results", args=[self.rr.pk]),
            reverse("export", args=[self.rr.pk, "mine", "json"]),
        ]
        self.assertFalse(self.rr.show_when_closed)
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/"), "لا توجد جولات")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(urls[1]).status_code, 200)
        self.client.force_login(self.admin)
        self.manage("archive_visibility", show_when_closed="1")
        self.client.force_login(self.user)
        for url in urls[:2]:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(urls[2]).status_code, 403)
        self.assertEqual(Ballot.objects.get().submitted, vote)

    def test_no_last_style_removal_or_disable(self):
        self.edit("v1")
        response = self.client.post(
            reverse("studio_style_edit", args=[self.rr.pk, "v1"]),
            {"revision": self.rr.updated_at.isoformat(), "description": "اختبار", "name": "فريد"},
        )
        self.assertIn("enabled", response.context["form"].errors)
        self.rr.refresh_from_db()
        self.assertTrue(self.rr.catalog["styles"]["v1"]["enabled"])

    def test_hidden_round_is_distinct_from_private_results(self):
        self.rr.status = "closed"
        self.rr.visibility = "staff"
        self.rr.save()
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/").context["boot"]["id"], self.rr.pk)
        self.assertEqual(self.client.get(reverse("results", args=[self.rr.pk])).status_code, 403)
