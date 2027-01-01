"""Contracts shared by the work catalog and the legacy round editor."""
from django.test import TestCase, override_settings

from ballots import editions
from ballots.design import published, workspace
from ballots.models import Ballot, DesignEvent, Round
from ballots.tally import ratings, runoff
from . import test_studio_delete as studio, test_review as review
from .test_api import ballot, native
from .test_studio import picture


@override_settings(SECURE_SSL_REDIRECT=False)
class Removals(TestCase):
    # Use the same fixture builders as the legacy round tests.
    setUpTestData = classmethod(studio.StudioDeletionTests.setUpTestData.__func__)
    setUp = studio.StudioDeletionTests.setUp
    pos = studio.StudioDeletionTests.pos
    url = studio.StudioDeletionTests.url
    post = studio.StudioDeletionTests.post
    save = studio.StudioDeletionTests.save
    add_palette = studio.StudioDeletionTests.add_palette
    add_icon = studio.StudioDeletionTests.add_icon
    add_style = studio.StudioDeletionTests.add_style
    set_native = studio.StudioDeletionTests.set_native

    def check_confirm(self, name, *args):
        url = self.url(name, *args)
        before = self.round.updated_at
        events = DesignEvent.objects.count()
        self.client.force_login(self.observer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.post(url, confirm=1).status_code, 403)
        self.client.force_login(self.manager)
        response = self.client.get(url)
        self.assertContains(response, 'name="confirm"')
        self.assertTrue(response.context["target"] and response.context["detail"])
        self.client.get(response.context["cancel"])
        self.assertEqual(self.post(url, revision="old", confirm=1).status_code, 409)
        self.assertEqual(self.post(url).status_code, 400)
        self.assertEqual(self.round.updated_at, before)
        self.assertEqual(DesignEvent.objects.count(), events)
        self.save(url, confirm=1)
        self.assertNotEqual(self.round.updated_at, before)

    def test_ux13_confirm_and_cancel(self):
        release = published()
        for rr in (self.round, workspace()):
            self.round = rr
            if not isinstance(rr, Round):
                editions.start(rr, "v1", self.manager, 2)
            code = self.add_palette()
            key = self.add_style()
            token = self.add_icon("بطاقة")
            self.set_native("v1", "2:1")
            self.save(self.url("icon_version", "v1", 14, 1, 4), image=picture(), colors="#ABCDEF")
            self.check_confirm("palette_delete", code)
            self.assertNotIn(code, rr.catalog["palettes"])
            self.check_confirm("style_delete", key)
            self.assertNotIn(key, rr.catalog["styles"])
            self.check_confirm("native_reset", "v1", 14)
            self.assertNotIn("v1", self.pos.get("customImages", []))
            self.check_confirm("variant_reset", "v1", 14, token)
            self.assertNotIn("byStyle", self.pos["extras"][token])
            self.check_confirm("icon_delete", "v1", 14, token)
            self.assertNotIn(token, self.pos["extras"])
            self.assertEqual(self.post(self.url("style_delete", "naht"), confirm=1).status_code, 403)
        self.assertEqual(published().catalog, release.catalog)

    def test_ux16_eligible_combinations(self):
        rr = self.round
        rr.minimum = 1
        vote = ballot(native(rr.catalog))
        full = vote["ratings"]
        vote["ratings"] = {k: {} for k in full}
        row = Ballot.objects.create(election=rr, app=1, submitted=vote, user=self.manager)
        for key in full:
            stats = ratings(rr)
            self.assertEqual((stats["users"], stats["count"], stats["eligibleApps"]), (1, 1, 0))
            self.assertEqual(runoff(rr, 2, "avg"), {})
            vote["ratings"][key] = full[key]
            row.save()
        self.assertEqual(ratings(rr)["eligibleApps"], 1)
        rr.minimum = 2
        self.assertEqual(ratings(rr)["eligibleApps"], 0)


@override_settings(INS_ICON_EDITOR=True, SECURE_SSL_REDIRECT=False)
class ReviewStatus(TestCase):
    setUp = review.ReviewTests.setUp
    post = review.ReviewTests.post
    submit = review.ReviewTests.submit
    decide = review.ReviewTests.decide

    def test_ux21_repeat_and_conflict(self):
        item = self.submit().json()
        self.assertTrue(item["created"])
        self.client.force_login(self.admin)
        self.assertEqual(self.decide("change", "عدّل الشكل").status_code, 302)
        self.assertContains(self.decide("accept"), "تحديث", status_code=409)
        self.client.force_login(self.user)
        repeat = self.submit().json()
        self.assertEqual(repeat, dict(item, created=False, status="change"))
        self.assertEqual(repeat["version"], self.item["version"])
        page = self.client.get("/editor/review/")
        self.assertContains(page, f'/editor/?project={self.item["id"]}')
        self.assertContains(page, 'aria-current="page"')
