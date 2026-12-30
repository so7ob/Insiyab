import io
import json
import tempfile
from pathlib import Path

from PIL import Image

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots.models import Event, Round
from ballots.studio import clean_art


def picture(fmt="PNG"):
    stream = io.BytesIO()
    Image.new("RGB", (64, 48), "orange").save(stream, fmt)
    return SimpleUploadedFile("test." + fmt, stream.getvalue(), content_type="image/" + fmt.lower())


def vector(body):
    return SimpleUploadedFile("test.svg", body, content_type="image/svg+xml")


@override_settings(SECURE_SSL_REDIRECT=False)
class StudioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        initial = json.loads(
            (settings.BASE_DIR / "catalog" / "initial.json").read_text(encoding="utf8")
        )
        cls.round = Round.objects.create(title="مختبر", catalog=initial)
        cls.manager = get_user_model().objects.create(
            username="designer", is_staff=True, is_superuser=True
        )
        cls.observer = get_user_model().objects.create(username="observer", is_staff=True)

    def setUp(self):
        self.out = tempfile.TemporaryDirectory()
        self.addCleanup(self.out.cleanup)
        override = override_settings(MEDIA_ROOT=self.out.name)
        override.enable()
        self.addCleanup(override.disable)
        self.client.force_login(self.manager)

    def path(self, route, *args):
        return reverse("studio" + route, args=[self.round.pk, *args])

    def post(self, route, *args, **values):
        data = {"revision": self.round.updated_at.isoformat(), **values}
        response = self.client.post(self.path(route, *args), data)
        self.round.refresh_from_db()
        return response

    def test_pages_and_authorization(self):
        self.assertContains(self.client.get(self.path("")), 'class="st-tile"', count=74)
        for path in [
            self.path("_style_new"),
            self.path("_style_edit", "odoo"),
            self.path("_app", "naht", 14),
            self.path("_app", "v3", 14),
            self.path("_icon_new", "v1", 14, 1),
            self.path("_idea_new", "v1", 14),
            self.path("_idea_edit", "v1", 14, 1),
            self.path("_icon_edit", "v1", 14, 1, 2),
            self.path("_palette", "ember"),
            self.path("_palettes"),
        ]:
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.client.force_login(self.observer)
        self.assertEqual(self.client.get(self.path("")).status_code, 403)
        self.assertEqual(self.post("_style_new").status_code, 403)
        self.client.logout()
        self.assertRedirects(
            self.client.get(self.path("")),
            settings.LOGIN_URL + "?next=" + self.path(""),
            fetch_redirect_response=False,
        )

    def test_stale_and_readonly(self):
        start = self.round.updated_at
        self.assertEqual(self.post("_style_new", revision="old").status_code, 409)
        for status, shortlist in [("open", {}), ("closed", {}), ("draft", {"1": [1]})]:
            self.round.status, self.round.shortlist = status, shortlist
            self.round.save(update_fields=["status", "shortlist"])
            self.assertNotContains(self.client.get(self.path("")), self.path("_style_new"))
            self.assertEqual(
                self.post("_palettes", name="تجربة", colors="#001100 #002200 #003300").status_code, 409
            )
            self.assertEqual(self.round.updated_at, start)

    def test_style_cloning_and_editing(self):
        old = self.round.catalog
        response = self.post(
            "_style_new",
            engine="nuqta",
            name="لؤلؤ",
            description="ألوان هادئة",
            colors="#dcdade #110011",
            enabled="on",
        )
        self.assertEqual(response.status_code, 302)
        catalog = self.round.catalog
        (key,) = set(catalog["styles"]) - set(old["styles"])
        self.assertRedirects(response, self.path("_style", key))
        for app in catalog["apps"]:
            self.assertEqual(app["native"][key], app["native"]["nuqta"])
            for suffix in ("", "Dark"):
                self.assertEqual(app["images"][key + suffix], app["images"]["nuqta" + suffix])
                self.assertEqual(app["repaint"][key + suffix], app["tones"]["nuqta" + suffix])
                self.assertEqual(app["tones"][key + suffix], ["#DCDADE", "#110011"])
        self.assertEqual(
            self.post(
                "_app",
                key,
                14,
                name="مظلّة",
                slot="2:0",
                image=picture("JPEG"),
                dark=picture(),
                colors="#33aa22",
            ).status_code,
            302,
        )
        app = self.round.catalog["apps"][13]
        self.assertEqual(app["native"][key], [2, 0, "مظلّة"])
        sample = self.client.get(self.path("_style_edit", key))
        self.assertContains(sample, "data-fixed")
        self.assertContains(sample, app["images"][key + "Dark"])
        for code in (key, key + "Dark"):
            self.assertNotIn(code, app["repaint"])
            url = app["images"][code]
            self.assertTrue(url.startswith(settings.MEDIA_URL + "studio/"))
            self.assertEqual(
                Path(self.out.name, url[len(settings.MEDIA_URL) :]).read_bytes()[:4], b"\x89PNG"
            )
        self.assertEqual(
            self.post(
                "_style_edit", key, colors="#433432", name="مصقول", description="نموذج"
            ).status_code,
            302,
        )
        catalog = self.round.catalog
        self.assertFalse(catalog["styles"][key]["enabled"])
        self.assertEqual(catalog["apps"][13]["tones"][key], ["#33AA22"])
        self.assertEqual(catalog["apps"][0]["tones"][key], ["#433432"])
        self.assertEqual(Event.objects.filter(election=self.round).count(), 3)

    def test_protected_slots(self):
        for key in ("odoo", "naht"):
            self.assertEqual(self.post("_app", key, 14).status_code, 403)
        self.assertEqual(
            self.post("_style_edit", "odoo", name="أودو", description="رموز رسمية").status_code, 302
        )
        self.assertTrue(self.round.catalog["styles"]["odoo"]["enabled"])
        self.assertEqual(self.post("_icon_edit", "v3", 14, 1, 0, name="أ").status_code, 403)
        response = self.post("_app", "v3", 14, name="أ", slot="1:0", colors="#040404")
        self.assertIn("slot", response.context["form"].errors)
        self.assertEqual(
            self.post(
                "_style_new", engine="odoo", name="لون", description="نموذج", colors="#054131"
            ).status_code,
            302,
        )
        for app in self.round.catalog["apps"]:
            self.assertEqual(app["native"]["odoo"][:2], [1, 0])
            (key,) = [k for k in app["native"] if k.startswith("s_")]
            self.assertNotEqual(app["native"][key][:2], [1, 0])

    def test_options_and_palettes(self):
        original = self.round.catalog["apps"][13]
        response = self.post(
            "_idea_new",
            "v1",
            14,
            heading="جرس",
            description="نداء الزبون",
            name="جرس معدني",
            colors="#99cc00",
            image=picture(),
        )
        self.assertEqual(response.status_code, 302)
        app = self.round.catalog["apps"][13]
        self.assertEqual(len(app["ideas"]), len(original["ideas"]) + 1)
        idx = len(app["ideas"])
        self.assertEqual(app["ideas"][:-1], original["ideas"])
        self.assertEqual(
            self.post(
                "_idea_edit", "v1", 14, idx, name="جرس المتجر", description="نداء العميل"
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post(
                "_icon_new", "v1", 14, idx, name="دائري", image=picture(), colors="#FF0055"
            ).status_code,
            302,
        )
        app = self.round.catalog["apps"][13]
        token = app["ideas"][-1][3][1]
        self.assertTrue(token.startswith("user_"))
        page = self.client.get(self.path("_app", "v1", 14))
        self.assertNotContains(page, 'data-dark="None"')
        self.assertEqual(app["extras"][token]["colors"], ["#FF0055"])
        self.assertEqual(
            self.post(
                "_icon_edit", "v1", 14, idx, 1, name="معدني", dark=picture(), colors="#FF8855"
            ).status_code,
            302,
        )
        self.assertIn("dark", self.round.catalog["apps"][13]["extras"][token])
        response = self.post("_palettes", name="ملوّن", colors="#432121 #ab0044 #440011")
        self.assertRedirects(response, self.path("_palettes"))
        self.assertIn(
            ["ملوّن", "#432121", "#AB0044", "#440011"], self.round.catalog["palettes"].values()
        )
        response = self.post("_palettes", name="<bad>", colors="#432121")
        self.assertEqual(set(response.context["form"].errors), {"name", "colors"})

    def test_file_validation(self):
        svg = b'<svg viewBox="0 0 24 24">%s</svg>'
        body = (
            b'<defs><linearGradient id="x"><stop offset="0" stop-color="#AAA"/></linearGradient></defs>'
        )
        body += b'<path d="M 3 2 L 4 5" fill="url(#x)"/>'
        data, ext = clean_art(vector(svg % body))
        self.assertEqual(ext, "svg")
        self.assertIn(b"linearGradient", data)
        for bad in (
            b"<script/>",
            b'<image href="script"/>',
            b'<path onclick="x"/>',
            b'<rect fill="url(https://example.org)"/>',
            b'<path style="filter:url(x)"/>',
        ):
            with self.assertRaises(ValidationError):
                clean_art(vector(svg % bad))
        with self.assertRaises(ValidationError):
            clean_art(SimpleUploadedFile("bad.png", b"broken"))

    def test_rename_preserves_dark_palette_and_round_copies(self):
        before = self.round.catalog["apps"][13]
        copy = Round.objects.create(title="أخرى", catalog=self.round.catalog)
        payload = {"name": "متجر", "slot": "1:2", "colors": " ".join(before["tones"]["nuqta"])}
        response = self.post("_app", "nuqta", 14, **payload)
        self.assertEqual(response.status_code, 302)
        after = self.round.catalog["apps"][13]
        self.assertEqual(after["tones"], before["tones"])
        self.assertEqual(after["images"], before["images"])
        self.assertEqual(after["repaint"], before["repaint"])
        response = self.post("_app", "nuqta", 14, **payload, clear_dark="on")
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("nuqtaDark", self.round.catalog["apps"][13]["images"])
        copy.refresh_from_db()
        self.assertEqual(copy.catalog["apps"][13], before)

    def test_invalid_pair_writes_neither_image(self):
        valid = picture()
        invalid = vector(b'<svg viewBox="0 0 20 20"><text>invalid</text></svg>')
        old = self.round.updated_at
        result = self.post(
            "_icon_new", "v3", 14, 1, name="تجربة", image=valid, dark=invalid, colors="#C34F85"
        )
        self.assertIn("dark", result.context["form"].errors)
        self.assertFalse(list(Path(self.out.name).rglob("*")))
        self.assertEqual(self.round.updated_at, old)
