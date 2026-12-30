"""Deletion is local to an editable round and never targets a built-in entry."""

import tempfile

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from ballots.domain import clean_vote, initial
from ballots.models import Ballot, Event, Round
from ballots.tests.test_api import ballot
from ballots.tests.test_studio import picture


@override_settings(SECURE_SSL_REDIRECT=False)
class StudioDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.round = Round.objects.create(title="مسودة التصميم", catalog=initial())
        cls.manager = get_user_model().objects.create(
            username="designer", is_staff=True, is_superuser=True
        )
        cls.observer = get_user_model().objects.create(username="staff", is_staff=True)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media = override_settings(MEDIA_ROOT=folder.name)
        media.enable()
        self.addCleanup(media.disable)
        self.client.force_login(self.manager)

    @property
    def pos(self):
        return self.round.catalog["apps"][13]

    def url(self, route, *args):
        return reverse("studio_" + route, args=[self.round.pk, *args])

    def post(self, url, **values):
        response = self.client.post(url, {"revision": self.round.updated_at.isoformat(), **values})
        self.round.refresh_from_db()
        return response

    def save(self, url, **values):
        self.assertEqual(self.post(url, **values).status_code, 302, url)

    def delete(self, url, **options):
        count = self.round.events.count()
        before = self.round.updated_at
        check = self.client.get(url)
        self.assertContains(check, 'name="revision"')
        self.assertContains(check, 'name="confirm"')
        self.round.refresh_from_db()
        self.assertEqual(before, self.round.updated_at)
        self.assertEqual(count, self.round.events.count())
        self.save(url, confirm="1", **options)
        self.assertNotEqual(before, self.round.updated_at)
        self.assertEqual(count + 1, self.round.events.count())
        self.assertEqual(self.round.events.first().actor_id, self.manager.pk)

    def add_style(self):
        keys = self.round.catalog["styles"].keys()
        self.save(
            self.url("style_new"),
            engine="nuqta",
            name="بريق",
            description="طبقتان من الضوء",
            colors="#884422 #FFEE11",
            enabled="on",
        )
        (key,) = self.round.catalog["styles"].keys() - keys
        return key

    def add_palette(self):
        keys = self.round.catalog["palettes"].keys()
        self.save(self.url("palettes"), name="رمال", colors="#884422 #FFEE11 #228833")
        (key,) = self.round.catalog["palettes"].keys() - keys
        return key

    def add_icon(self, name, new_idea=False):
        if new_idea:
            url = self.url("idea_new", "v1", 14)
            fields = {"heading": "فكرة " + name, "description": "خيار إضافي"}
        else:
            url = self.url("icon_new", "v1", 14, 1)
            fields = {}
        self.save(url, name=name, image=picture(), dark=picture(), colors="#448811", **fields)
        return self.pos["ideas"][-1 if new_idea else 0][-1][1]

    def set_native(self, style, slot):
        self.save(
            self.url("app", style, 14),
            name="نسخة محلية",
            slot=slot,
            image=picture(),
            dark=picture(),
            colors="#ADCDEF",
        )

    def test_protected_resources_cannot_be_deleted_by_direct_post(self):
        before = self.round.updated_at
        paths = [self.url("style_delete", k) for k in self.round.catalog["styles"]]
        paths.extend(self.url("palette_delete", k) for k in self.round.catalog["palettes"])
        paths.extend(self.url("native_reset", k, 14) for k in ("odoo", "naht"))
        standard = self.url("icon_delete", "v1", 14, "pos2")
        paths.extend((standard, standard.replace("pos2", "@official")))
        for url in paths:
            with self.subTest(url=url):
                response = self.client.post(
                    url, {"revision": before.isoformat(), "confirm": "1", "remove_idea": "1"}
                )
                self.assertIn(response.status_code, (403, 404))
        self.round.refresh_from_db()
        self.assertEqual(self.round.updated_at, before)
        self.assertEqual(self.round.catalog, initial())
        self.assertFalse(Event.objects.exists())

    def test_confirmation_permissions_and_stale_revision(self):
        key = self.add_palette()
        url = self.url("palette_delete", key)
        before = self.round.updated_at
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.manager)
        data = {"revision": before.isoformat(), "confirm": "1"}
        self.assertEqual(strict.post(url, data).status_code, 403)
        self.assertNotEqual(self.post(url).status_code, 302)
        self.assertEqual(self.post(url, confirm="1", revision="old").status_code, 409)
        self.client.force_login(self.observer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.post(url, confirm="1").status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.round.refresh_from_db()
        self.assertEqual(before, self.round.updated_at)
        self.assertIn(key, self.round.catalog["palettes"])
        self.assertEqual(self.round.events.count(), 1)

    def test_locked_rounds_block_deletion(self):
        key = self.add_style()
        url = self.url("style_delete", key)
        before = self.round.updated_at
        for status, shortlist in [("open", {}), ("closed", {}), ("draft", {"14": [1]})]:
            self.round.status, self.round.shortlist = status, shortlist
            self.round.save(update_fields=["status", "shortlist"])
            self.assertNotContains(self.client.get(self.url("style", key)), url)
            self.assertEqual(self.post(url, confirm="1").status_code, 409)
            self.assertEqual(self.round.updated_at, before)
            self.assertIn(key, self.round.catalog["styles"])

    def test_deleting_custom_style_cleans_all_maps_and_preserves_shared_options(self):
        token = self.add_icon("بطاقة فضية")
        key = self.add_style()
        self.set_native(key, "2:1")
        other = self.round.catalog["apps"][0]
        self.assertIn(key + "Dark", other["repaint"])
        self.assertIn(key, self.pos["customImages"])
        self.delete(self.url("style_delete", key))
        self.assertEqual(self.round.catalog["styles"], initial()["styles"])
        self.assertEqual(len(self.round.catalog["apps"]), 74)
        for app in self.round.catalog["apps"]:
            for field in ("images", "tones", "size", "repaint", "native", "customImages"):
                for candidate in (key, key + "Dark"):
                    self.assertNotIn(candidate, app.get(field, {}))
        self.assertIn(token, self.pos["extras"])
        self.assertEqual(self.pos["ideas"][0][-1][1], token)

    def test_palette_deletion_does_not_repaint_designs(self):
        key = self.add_palette()
        self.add_style()
        before = self.round.catalog
        self.delete(self.url("palette_delete", key))
        self.assertEqual(self.round.catalog["palettes"], initial()["palettes"])
        self.assertEqual(self.round.catalog["styles"], before["styles"])
        self.assertEqual(self.round.catalog["apps"], before["apps"])

    def test_delete_icon_preserves_source_vote_and_reindexes_remaining_slots(self):
        first = self.add_icon("جرس ذهبي")
        second = self.add_icon("جرس فضي")
        self.set_native("nuqta", "1:4")
        self.set_native("raff", "1:5")
        old = self.pos
        source = self.round
        source.status = "closed"
        source.save(update_fields=["status"])
        choice = {
            "appId": 14,
            "idea": 1,
            "variant": 4,
            "style": "v1",
            "ref": "",
            "palette": "default",
            "colors": ["#448811"],
        }
        vote = clean_vote(source, 14, ballot(choice))
        record = Ballot.objects.create(election=source, user=self.manager, app=14, submitted=vote)
        self.round = Round.objects.create(title="نسخة", parent=source, catalog=source.catalog)
        self.delete(self.url("icon_delete", "v1", 14, first))
        self.assertNotIn(first, self.pos["extras"])
        self.assertEqual(self.pos["ideas"][0][-1][1], second)
        self.assertEqual(len(self.pos["ideas"][0]), 7)
        self.assertEqual(
            self.pos["native"]["nuqta"][:2], initial()["apps"][13]["native"]["nuqta"][:2]
        )
        self.assertEqual(self.pos["native"]["raff"][:2], [1, 4])
        self.assertEqual(self.pos["images"], old["images"])
        self.assertEqual(self.pos["tones"], old["tones"])
        source.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(source.catalog["apps"][13], old)
        self.assertEqual(record.submitted, vote)
        self.assertEqual(clean_vote(source, 14, record.submitted), vote)
        for mode in ("url", "dark"):
            self.assertEqual(self.client.head(old["extras"][first][mode]).status_code, 200)
        self.assertEqual(
            self.post(self.url("icon_delete", "v1", 14, first), confirm="1").status_code, 404
        )
        self.assertIn(second, self.pos["extras"])

    def test_last_custom_icon_requires_explicit_removal_of_its_idea(self):
        token = self.add_icon("المحفظة", new_idea=True)
        other = self.add_icon("الجرس", new_idea=True)
        self.set_native("raff", "7:0")
        before = self.round.updated_at
        url = self.url("icon_delete", "v3", 14, token)
        self.assertContains(self.client.get(url), 'name="remove_idea"')
        self.assertNotEqual(self.post(url, confirm="1").status_code, 302)
        self.assertEqual(before, self.round.updated_at)
        self.assertEqual(len(self.pos["ideas"]), 7)
        self.delete(url, remove_idea="1")
        self.assertNotIn(token, self.pos["extras"])
        self.assertEqual(len(self.pos["ideas"]), 6)
        self.assertEqual(self.pos["ideas"][5][2][1], other)
        self.assertEqual(self.pos["native"]["raff"][:2], [6, 0])
        self.assertEqual(self.pos["ideas"][:5], initial()["apps"][13]["ideas"])

    def test_reset_override_restores_both_light_and_dark_without_deleting_style(self):
        original = self.pos
        self.set_native("nuqta", "2:1")
        self.delete(self.url("native_reset", "nuqta", 14))
        self.assertIn("nuqta", self.round.catalog["styles"])
        self.assertNotIn("nuqta", self.pos.get("customImages", []))
        for field in ("native", "images", "tones", "repaint", "size"):
            self.assertEqual(self.pos[field], original[field])

    def test_reset_derived_icon_reuses_style_palette_and_engine(self):
        key = self.add_style()
        original = self.pos
        self.set_native(key, "3:1")
        self.delete(self.url("native_reset", key, 14))
        self.assertNotIn(key, self.pos.get("customImages", []))
        for field in ("native", "images", "tones", "size", "repaint"):
            self.assertEqual(self.pos[field], original[field])
