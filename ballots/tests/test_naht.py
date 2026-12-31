from copy import deepcopy
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings

from ballots.artwork.importer import process, scan
from ballots.design import workspace
from ballots.models import Round
from ballots.tests.test_artwork import choice
from ballots.tests.test_artwork_archive import delivery
from ballots.naht import normalize


def camera(az=-32, el=37, zoom=1.15):
    return dict(schema="insiyab.view/1", azimuthDeg=az, elevationDeg=el, zoom=zoom)


class CameraTests(SimpleTestCase):
    def test_absolute(self):
        for az, value in ((-32, 328), (359.999, 0), (360, 0), (-360, 0)):
            self.assertEqual(normalize(camera(az)), camera(value))
        for bad in (camera(True), camera("0"), camera(float("nan")), camera(0, 90),
                    camera(0, 0, .47), camera(0, 0, 2.71), dict(camera(), file="other")):
            with self.assertRaises(ValueError):
                normalize(bad)


@override_settings(SECURE_SSL_REDIRECT=False, INS_SAVED_VIEWS=True)
class SceneCase(TestCase):
    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=self.enterContext(TemporaryDirectory())))
        self.user = User.objects.create(username="one")
        self.other = User.objects.create(username="two")
        self.client.force_login(self.user)
        workspace()
        process(*scan([delivery()]), apply=True)
        self.rr = Round.objects.create(catalog=deepcopy(workspace().catalog), style_versions={"naht": 2},
                                       title="جولة", status="open", minimum=2)
        self.source = dict(round=self.rr.pk, choice=choice("naht"))

    def call(self, op="list", **kw):
        return self.client.post("/views/", dict(source=self.source, op=op, **kw),
                                content_type="application/json")


class SavedViewTests(SceneCase):
    def test_owner_edition_and_slot(self):
        a = self.call("save", name="أ", favorite=True, view=camera()).json()["views"][0]
        self.assertEqual(a["view"], camera(328))
        self.assertEqual(self.call("save", name="أ", view=camera()).status_code, 409)
        b = self.call("save", name="ب", favorite=True, view=camera(42)).json()["views"]
        self.assertEqual(sum(row["favorite"] for row in b), 1)
        self.source.update(choice=choice("naht", "native"))
        self.assertEqual(self.call().json()["views"], [])
        self.source.update(choice=choice("naht"))
        self.client.force_login(self.other)
        self.assertEqual(self.call().json()["views"], [])
        self.assertEqual(self.call("delete", id=a["id"]).status_code, 404)
        self.rr.status, self.rr.show_when_closed = "closed", False
        self.rr.save()
        self.assertEqual(self.call().status_code, 404)

    def test_image_from_verified_model(self):
        response = self.call("preview", view=camera())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"\x89PNG"))
        self.source["choice"]["artworkId"] = "other"
        self.assertEqual(self.call("preview", view=camera()).status_code, 400)
