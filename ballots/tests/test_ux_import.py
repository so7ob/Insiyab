from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from ballots.models import IconProject
from .test_editor import SVG


@override_settings(INS_ICON_EDITOR=True, SECURE_SSL_REDIRECT=False)
class ImportIdentity(TestCase):
    def post(self, op, **data):
        return self.client.post("/editor/api/", dict(op=op, **data), content_type="application/json")

    def test_ux17_import_labels_and_private_thumbnails(self):
        self.client.force_login(User.objects.create(username="author"))
        for n, color in enumerate(("00AAAA", "AA3300", "FFFF00")):
            svg = SVG.replace("F39D46", color)
            src = dict(scope="import", filename=r"C:\private\sun.svg" if n else "/private/moon.svg", svg=svg)
            doc = dict(schema="insiyab.icon/1", svg=svg)
            row = self.post("draft", revision=0, source=src, document=doc, token=str(n)*32).json()
            self.assertEqual(row["label"], "sun.svg" if n else "moon.svg")
            thumb = self.client.get(row["preview"])
            self.assertContains(thumb, color)
            self.assertIn("sandbox", thumb["Content-Security-Policy"])
        self.assertEqual(IconProject.objects.count(), 3)
        self.assertNotIn("private", str(IconProject.objects.last().source))
        rows = self.post("list").json()["items"]
        self.assertEqual(len({r["preview"] for r in rows}), 3)
        self.assertTrue(all(r["modified"] for r in rows))
        self.client.force_login(User.objects.create(username="other"))
        self.assertEqual(self.post("list").json()["items"], [])
        self.assertEqual(self.client.get(row["preview"]).status_code, 404)
