"""Shared icons, style-specific files, and round-scoped deletion."""

import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.domain import clean_vote, initial
from ballots.models import Round

from .test_api import ballot, native
from .test_studio import picture


@override_settings(SECURE_SSL_REDIRECT=False)
class BatchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rr = Round.objects.create(title="المسودة", catalog=initial())
        cls.manager = get_user_model().objects.create(
            username="artist", is_superuser=True, is_staff=True
        )

    def setUp(self):
        self.media = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(override_settings(MEDIA_ROOT=self.media))
        self.client.force_login(self.manager)

    def url(self, route, *args):
        return reverse("studio_" + route, args=[self.rr.pk, *args])

    def post(self, url, **data):
        response = self.client.post(url, {"revision": self.rr.updated_at.isoformat(), **data})
        self.rr.refresh_from_db()
        return response

    def batch(self, aid=14, **changes):
        data = {
            "idea": 1,
            "colors": "#773311 #8844DD",
            "images": [picture(), picture()],
            "label_0": "رسم الغصن",
            "label_1": "رسم الغيمة",
        }
        return self.post(self.url("batch", "odoo", aid), **{**data, **changes})

    def check_vote(self, aid, style, variant, colors):
        choice = {
            "appId": aid,
            "idea": 1,
            "variant": variant,
            "style": style,
            "ref": "",
            "palette": "default",
            "colors": colors,
        }
        self.assertEqual(clean_vote(self.rr, aid, ballot(choice))["choice"], choice)

    def test_shared_and_independent_versions(self):
        url = self.url("batch", "odoo", 14)
        self.assertContains(self.client.get(url), 'name="images"')
        original = self.rr.catalog["apps"][13]
        response = self.batch(dark_0=picture(), override_0_naht=picture())
        self.assertRedirects(response, self.url("app", "odoo", 14))
        app = self.rr.catalog["apps"][13]
        self.assertEqual(app["images"], original["images"])
        self.assertEqual(app["native"], original["native"])
        a, b = app["ideas"][0][-2:]
        self.assertEqual([a[0], b[0]], ["رسم الغصن", "رسم الغيمة"])
        extra = app["extras"][a[1]]
        self.assertNotIn("byStyle", app["extras"][b[1]])
        self.assertEqual(len({extra["url"], extra["dark"], extra["byStyle"]["naht"]["url"]}), 3)
        for style in self.rr.catalog["styles"]:
            self.check_vote(14, style, 4, extra["colors"])
        self.assertEqual(
            self.post(
                self.url("icon_version", "v1", 14, 1, 4),
                image=picture(),
                dark=picture(),
                colors="#FF9911",
            ).status_code,
            302,
        )
        self.check_vote(14, "v1", 4, ["#FF9911"])
        with self.assertRaises(ValueError):
            self.check_vote(14, "v1", 4, extra["colors"])
        self.check_vote(14, "odoo", 4, extra["colors"])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post(self.url("variant_reset", "v1", 14, a[1]), confirm=1)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.rr.catalog["apps"][13]["extras"][a[1]], extra)
        self.check_vote(14, "v1", 4, extra["colors"])
        self.assertEqual(len(list(self.media.rglob("*.png"))), 4)

    def test_new_app_keeps_its_own_first_slot_in_all_styles(self):
        response = self.post(
            self.url("application_new"),
            ar="العقود والاتفاقيات",
            image=picture(),
            colors="#315579",
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.batch(75, override_0_odoo=picture()).status_code, 302)
        for style in self.rr.catalog["styles"]:
            c = native(self.rr.catalog, 75, style)
            self.assertEqual((c["idea"], c["variant"], c["ref"]), (1, 0, style))
            self.assertEqual(clean_vote(self.rr, 75, ballot(c))["choice"], c)
            for n in (1, 2):
                self.check_vote(75, style, n, ["#773311", "#8844DD"])

    def test_invalid_inputs_never_commit_a_partial_batch(self):
        before = self.rr.updated_at
        for changes in [
            {"label_1": "رسم الغصن"},
            {"override_1_naht": SimpleUploadedFile("bad.png", b"broken")},
            {"override_1_unknown": picture()},
            {"images": [picture() for _ in range(21)]},
        ]:
            response = self.batch(**changes)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.assertEqual(self.rr.updated_at, before)
            self.assertFalse(self.rr.catalog["apps"][13]["extras"])
            self.assertEqual(list(self.media.iterdir()), [])
            self.assertFalse(self.rr.events.exists())

    def test_stale_and_locked(self):
        self.assertEqual(self.batch(revision="old").status_code, 409)
        for status in ("open", "closed"):
            self.rr.status = status
            self.rr.save()
            self.assertEqual(self.batch().status_code, 409)
        self.assertEqual(list(self.media.iterdir()), [])

    def test_cleanup_after_last_reference_only(self):
        response = self.batch(images=[picture()], dark_0=picture(), override_0_odoo=picture())
        self.assertEqual(response.status_code, 302)
        token = self.rr.catalog["apps"][13]["ideas"][0][-1][1]
        source = self.rr
        self.rr = Round.objects.create(title="نسخة", catalog=source.catalog, parent=source)
        for rr, remaining in ((self.rr, 3), (source, 0)):
            self.rr = rr
            with self.captureOnCommitCallbacks(execute=True):
                response = self.post(self.url("icon_delete", "naht", 14, token), confirm=1)
            self.assertEqual(response.status_code, 302)
            self.assertEqual(len(list(self.media.rglob("*.png"))), remaining)

    def test_default_restoration_and_new_derived_style_on_added_app(self):
        self.post(
            self.url("application_new"),
            ar="مؤشرات المكتب",
            image=picture(),
            colors="#005566 #ABCDEF",
        )
        self.post(
            self.url("style_new"),
            engine="odoo",
            name="الندى",
            description="أصل ملوّن",
            colors="#1789AA",
            enabled="on",
        )
        key = next(k for k in self.rr.catalog["styles"] if k.startswith("s_"))
        app = self.rr.catalog["apps"][-1]
        self.assertEqual(app["native"][key][:2], [1, 0])
        for k in ("odoo", "naht", key):
            old = self.rr.catalog["apps"][-1]
            self.assertEqual(
                self.post(
                    self.url("app", k, 75),
                    slot="1:0",
                    image=picture(),
                    name="مخصّص",
                    colors="#005555",
                ).status_code,
                302,
            )
            self.assertEqual(self.post(self.url("native_reset", k, 75), confirm=1).status_code, 302)
            new = self.rr.catalog["apps"][-1]
            for field in ("images", "native", "tones"):
                self.assertEqual(old[field][k], new[field][k])
            choice = native(self.rr.catalog, 75, k)
            self.assertEqual(clean_vote(self.rr, 75, ballot(choice))["choice"], choice)
        self.assertEqual(
            self.post(self.url("icon_edit", "odoo", 75, 1, 0), name="محاولة").status_code, 403
        )

    def test_twenty_and_hidden_overrides(self):
        uploads = [picture() for _ in range(20)]
        values = {f"label_{i}": f"رسم {i}" for i in range(20)}
        self.assertEqual(
            self.batch(images=uploads, override_0_naht=picture(), **values).status_code, 302
        )
        self.assertEqual(len(self.rr.catalog["apps"][13]["extras"]), 20)
        self.post(self.url("participation"), styles=["nuqta"])
        payload = self.client.get("/", {"round": self.rr.pk}).context["boot"]["catalog"]
        self.assertEqual(list(payload["styles"]), ["nuqta"])
        extras = payload["apps"][13]["extras"]
        self.assertTrue(all("naht" not in e.get("byStyle", {}) for e in extras.values()))
