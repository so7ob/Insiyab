from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.design import published
from ballots.domain import initial
from ballots.models import Ballot, Collection, CollectionIcon, Round
from ballots.tests.test_api import ballot, native


@override_settings(SECURE_SSL_REDIRECT=False)
class CollectionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(username="participant")
        self.other = User.objects.create(username="other", is_staff=True, is_superuser=True)
        self.client.force_login(self.user)
        self.library = published()

    def change(self, code=200, **data):
        result = self.client.post(reverse("save_collection"), data, content_type="application/json")
        self.assertEqual(result.status_code, code, result.content[:200])
        return result.json() if code != 404 else {}

    def test_personal_library_without_rounds_and_concurrent_sessions(self):
        group = self.change(op="create", name="أولى")
        second = self.change(op="create", name="ثانية")
        self.change(409, op="create", name="ثانية")
        url = reverse("collection", args=[group["id"]])
        self.assertContains(self.client.get(url), "أولى")
        c = native(initial(), 14)
        self.change(409, op="library", **group, version=0, choice=c)
        latest = self.change(op="library", **group, version=self.library.pk, choice=c)
        slug = latest["item"]["app"]["slug"]
        self.assertEqual(CollectionIcon.objects.count(), 1)
        self.change(409, op="delete", **group)
        self.change(400, op="recolor", **latest, slug=slug, colors=["red"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.change(404, op="delete", **latest)
        self.assertEqual(self.client.get("/collections/?format=json").json(), {"groups": []})
        self.client.force_login(self.user)
        updated = self.change(op="remove", **latest, slug=slug)
        self.assertFalse(CollectionIcon.objects.exists())
        self.change(op="delete", **updated)
        self.assertEqual(Collection.objects.get().pk, second["id"])

    def test_frozen_choices_and_hidden_round(self):
        r = Round.objects.create(title="جولة", status="open", catalog=initial())
        row = Ballot.objects.create(
            election=r, user=self.user, app=9, revision=5,
            submitted=ballot(native(r.catalog, 9, "v1"), note="ملاحظة محمية"),
            draft=ballot(native(r.catalog, 9, "classic")),
        )
        data = dict(op="round", name="مكتبتي", round=r.pk,
                    items=[{"app": 9, "revision": 5, "field": "submitted"}])
        original = list(Ballot.objects.values())
        group = self.change(**data)
        data["items"][0]["field"] = "draft"
        changed = self.change(**{**data, **group})
        self.assertEqual(CollectionIcon.objects.get().art["choice"]["style"], "classic")
        self.change(409, **{**data, **group})
        self.assertEqual(CollectionIcon.objects.count(), 1)
        r.status = "closed"
        r.save()
        self.change(400, **{**data, **changed})
        r.show_when_closed = False
        r.save()
        self.change(404, **{**data, **changed})
        response = self.client.get(reverse("collection", args=[group["id"]]))
        self.assertNotContains(response, "ملاحظة محمية")
        saved = response.context["boot"]["items"][0]
        self.assertEqual(saved["choice"], row.draft["choice"])
        self.assertEqual(saved["app"]["images"]["classic"], r.catalog["apps"][8]["images"]["classic"])
        self.assertNotIn("odoo", saved["app"]["images"])
        self.assertNotIn("ratings", saved)
        self.change(op="delete", **changed)
        self.assertEqual(list(Ballot.objects.values()), original)
