from django.test import override_settings
from django.contrib.auth.models import User
from ballots.tests.test_naht import SceneCase, camera
from ballots.tests.test_artwork import choice
from ballots.tests.test_api import ballot
from ballots.tally import ratings, runoff
from ballots.angles import cluster, policy


@override_settings(INS_ANGLE_VOTING=True)
class AngleTests(SceneCase):
    def setUp(self):
        super().setUp()
        self.rr.angle_policy = policy()
        self.rr.save()
        self.url = f"/rounds/{self.rr.pk}/vote/1/"

    def cast(self, az, stars, revision=0, op="submit", **extras):
        vote = ballot(choice("naht"))
        vote["viewVote"] = dict(schema="insiyab.view-vote/1", artworkId=vote["choice"]["artworkId"],
                                view=camera(az, 20), confirmed=True, stars=stars, **extras)
        return self.client.post(self.url, dict(operation=op, vote=vote, revision=revision),
                                content_type="application/json")

    def groups(self):
        return ratings(self.rr)["apps"][1]["directions"]

    def test_independent_tally_and_approval(self):
        for i, (az, stars) in enumerate(((359, 5), (1, 3), (90, 4), (360, None))):
            self.client.force_login(User.objects.create(username=f"p{i}"))
            if i == 3:
                first, second = self.groups()
                self.assertEqual([(r["votes"], r["avg"], r["eligible"]) for r in (first, second)],
                                 [(2, 4, True), (1, 4, False)])
            self.assertEqual(self.cast(az, stars).status_code, 200)
        self.assertEqual(self.cast(0, 4).status_code, 409)
        first, second = self.groups()
        self.assertEqual([first["votes"], first["n"], first["avg"], first["view"]["azimuthDeg"]],
                         [3, 2, 4, 0])
        self.assertEqual(runoff(self.rr, 2), {"1": [choice("naht")]})
        combo, = ratings(self.rr)["apps"][1]["combos"]
        self.assertEqual((combo["avg"], combo["votes"]), (4, 4))
        data = dict(operation="submit", revision=1, vote=ballot(choice("odoo")))
        self.assertEqual(self.client.post(self.url, data, content_type="application/json").status_code, 409)
        data["viewProtocol"] = 1
        self.assertEqual(self.client.post(self.url, data, content_type="application/json").status_code, 200)
        self.assertEqual(self.groups()[0]["votes"], 2)
        self.rr.status = "closed"
        self.rr.save()
        self.client.force_login(User.objects.create(username="manager", is_superuser=True))
        base = f"/rounds/{self.rr.pk}/"
        def approve(az):
            return self.client.post(base+"direction/1/", dict(view=camera(az, 20)),
                                    content_type="application/json").status_code
        self.assertEqual(approve(359), 400)
        self.client.post(base+"approve/1/", dict(choice=choice("naht")), content_type="application/json")
        self.assertEqual(approve(25), 400)
        self.assertEqual(approve(359), 200)
        self.assertEqual(ratings(self.rr)["apps"][1]["approvedView"]["azimuthDeg"], 359)
        self.client.post(base+"approve/1/", dict(choice=choice("odoo")), content_type="application/json")
        self.assertIsNone(ratings(self.rr)["apps"][1]["approvedView"])
        for ext in ("json","xlsx","csv"):
            result = self.client.get(base+"export/all/"+ext+"/")
            self.assertEqual(result.status_code, 200)
            if ext=="json":
                self.assertEqual(result.json()["schema"], "insiyab.bundle/4.1")
                self.assertIn("direction",result.json()["ballots"][0])

    def test_validation_draft_and_switch(self):
        for stars in (True, 0, 6, 4.1, "3"):
            self.assertEqual(self.cast(90, stars).status_code, 400)
        self.assertEqual(self.cast(90, 4, url="bad").status_code, 400)
        self.assertEqual(self.cast(90, 4, op="draft").status_code, 200)
        self.assertEqual(self.groups(), [])
        self.assertEqual(self.cast(90, 4, revision=1).status_code, 200)
        with self.settings(INS_ANGLE_VOTING=False):
            self.assertEqual(self.cast(30, 5, revision=2).status_code, 400)
            self.assertEqual(self.groups()[0]["avg"], 4)

    def test_wrap_poles_chain_and_weights(self):
        for points, sizes in [
            ([(0,0), (10,0), (20,0), (30,0)], [3,1]),
            ([(0,89), (180,89), (359,89)], [3]),
            ([(359,0), (1,0), (1,0)], [3]),
        ]:
            result = cluster(points, 10)
            self.assertEqual(result, cluster(points[::-1], 10))
            self.assertEqual([sum(p in included for p in points) for _,included in result], sizes)
