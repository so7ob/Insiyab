import io
import tempfile
import uuid
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from ballots.studio import _save, clean_art


@override_settings(SECURE_SSL_REDIRECT=False, INS_ACCEL_MEDIA=False)
class StudioMediaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.voter = get_user_model().objects.create(username="viewer")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        override = override_settings(MEDIA_ROOT=folder.name)
        override.enable()
        self.addCleanup(override.disable)
        self.bucket = Path(folder.name, "studio", "14")
        image = io.BytesIO()
        Image.new("RGB", (32, 32), "teal").save(image, "JPEG")
        art = clean_art(SimpleUploadedFile("input.jpg", image.getvalue()))
        self.png = _save(art, 14)
        self.image = art[0]
        self.svg = _save(
            clean_art(
                SimpleUploadedFile(
                    "input.svg",
                    (
                        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
                        b'<rect x="0" y="0" width="24" height="24" fill="#FFCCAA"/></svg>'
                    ),
                )
            ),
            14,
        )

    def assert_private(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("sandbox", response["Content-Security-Policy"])
        for directive in ("private", "no-cache", "no-store"):
            self.assertIn(directive, response["Cache-Control"])

    def test_session_required_even_in_debug(self):
        for debug in (True, False):
            with self.settings(DEBUG=debug):
                for url in (self.png, self.svg):
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn("X-Accel-Redirect", response)
                    self.assertIn("no-store", response["Cache-Control"])
        self.client.force_login(self.voter)
        self.assert_private(self.client.head(self.png))
        self.client.logout()
        self.assertEqual(self.client.get(self.png).status_code, 404)

    def test_streaming_fallback(self):
        self.client.force_login(self.voter)
        for url, mime in ((self.png, "image/png"), (self.svg, "image/svg+xml")):
            response = self.client.get(url)
            self.assert_private(response)
            self.assertNotIn("X-Accel-Redirect", response)
            self.assertEqual(response["Content-Type"], mime)
            data = b"".join(response.streaming_content)
            self.assertEqual(data, (self.bucket / Path(url).name).read_bytes())
        self.assertEqual(self.client.post(self.png).status_code, 405)

    @override_settings(INS_ACCEL_MEDIA=True)
    def test_internal_redirect_only_for_authorized_session(self):
        self.assertEqual(self.client.get(self.svg).status_code, 404)
        self.client.force_login(self.voter)
        for url in (self.png, self.svg):
            response = self.client.get(url)
            self.assert_private(response)
            self.assertEqual(response["X-Accel-Redirect"], f"/_studio/14/{Path(url).name}")
            self.assertEqual(response.content, b"")
            self.assertEqual(self.client.get(response["X-Accel-Redirect"]).status_code, 404)

    def test_only_real_normalized_artwork_paths(self):
        self.client.force_login(self.voter)
        for name in (
            "readme.png",
            uuid.uuid4().hex + ".html",
            uuid.uuid4().hex + ".jpg",
            uuid.uuid4().hex + ".png.svg",
            "0" * 32 + ".png",
        ):
            (self.bucket / name).write_bytes(self.image)
            self.assertEqual(self.client.get(f"/media/studio/14/{name}").status_code, 404)
        linked = uuid.uuid4().hex + ".png"
        (self.bucket / linked).symlink_to(self.bucket / Path(self.png).name)
        (self.bucket.parent / "15").symlink_to(self.bucket, target_is_directory=True)
        for accel in (True, False):
            with self.settings(INS_ACCEL_MEDIA=accel):
                for url in (
                    f"/media/studio/14/{linked}",
                    self.png.replace("/14/", "/15/"),
                    f"/media/studio/14/{uuid.uuid4().hex}.png",
                    "/media/private.txt",
                ):
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn("X-Accel-Redirect", response)
