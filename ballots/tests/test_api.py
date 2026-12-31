"""HTTP contract and tally tests using actual catalog entries and the configured DB."""

import csv
from io import BytesIO, StringIO

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from ballots.domain import FIELDS, clean_choice, initial, tags
from ballots.models import Approval, Ballot, Event, ImportedVote, Round
from ballots.tally import ratings, runoff


def native(catalog, app=1, style="odoo"):
    source = catalog["apps"][app - 1]
    idea, variant = source["native"][style][:2]
    return {
        "appId": app,
        "idea": idea,
        "variant": variant,
        "style": style,
        "ref": style,
        "palette": "default",
        "colors": [s.upper() for s in source["tones"][style]],
    }


def ballot(choice, grade=4, note=""):
    values = tags(choice)
    return {
        "choice": choice,
        "ratings": {k: {tag: grade} for k, tag in values.items()},
        "note": note,
        "samples": {values["icon"]: choice},
    }


@override_settings(SECURE_SSL_REDIRECT=False)
class VotingAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        catalog = initial()
        # Keep the DB fixtures light. Coverage of the complete release is tested separately.
        catalog["apps"] = catalog["apps"][:3]
        cls.election = Round.objects.create(
            title="اختيار الرموز",
            catalog=catalog,
            minimum=2,
            visibility="live",
            status="open",
            opened_at=timezone.now(),
        )
        cls.manager = User.objects.create(username="manager", is_staff=True, is_superuser=True)
        cls.staff = User.objects.create(username="reviewer", is_staff=True)
        cls.alice = User.objects.create(username="alice", first_name="نور")
        cls.bob = User.objects.create(username="bob", first_name="سعيد")
        cls.c = native(catalog)
        cls.alt = native(catalog, style="naht")

    def setUp(self):
        self.client.force_login(self.alice)

    def url(self, name, *args, election=None):
        return reverse(name, args=[(election or self.election).pk, *args])

    def send(self, choice=None, *, operation="submit", revision=0, grade=4, note="", election=None):
        choice = choice or self.c
        payload = {"operation": operation, "revision": revision}
        if operation != "discard":
            payload["vote"] = ballot(choice, grade, note)
        return self.client.post(
            self.url("vote", choice["appId"], election=election),
            payload,
            content_type="application/json",
        )

    def change(self, operation, **fields):
        response = self.client.post(
            reverse("manage"), {"rid": self.election.pk, "operation": operation, **fields}
        )
        self.assertRedirects(response, reverse("manage"), fetch_redirect_response=False)
        self.election.refresh_from_db()
        return response

    def seed(self, user, choice, grade=4):
        return Ballot.objects.create(
            election=self.election,
            user=user,
            app=choice["appId"],
            revision=1,
            submitted=ballot(choice, grade),
            submitted_at=timezone.now(),
        )

    def test_release_catalog_all_74_apps_and_eight_styles(self):
        complete = initial(verify=True)
        election = Round(catalog=complete)
        for app in range(1, 75):
            for style in complete["styles"]:
                with self.subTest(app=app, style=style):
                    choice = native(complete, app, style)
                    self.assertEqual(clean_choice(election, app, choice), choice)

    def test_login_permissions_http_methods_and_csrf(self):
        vote_url = self.url("vote", 1)
        for path in (
            reverse("home"),
            reverse("manage"),
            self.url("results"),
            self.url("export", "mine", "json"),
        ):
            self.assertEqual(Client().get(path).status_code, 302)
        self.assertEqual(Client().post(vote_url).status_code, 302)
        self.assertEqual(self.client.get(vote_url).status_code, 405)
        self.assertEqual(self.client.post(self.url("results")).status_code, 405)
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(self.alice)
        self.assertEqual(protected.post(vote_url, {}, content_type="application/json").status_code, 403)
        for user in [self.alice, self.staff]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("manage")).status_code, 403)
            self.assertEqual(
                self.client.post(
                    reverse("manage"), {"operation": "close", "rid": self.election.pk}
                ).status_code,
                403,
            )
            self.assertEqual(self.client.post(self.url("approve", 1)).status_code, 403)
            self.assertEqual(self.client.post(self.url("import")).status_code, 403)
        self.assertFalse(Ballot.objects.exists())
        self.assertFalse(Event.objects.exists())

    def test_private_round_hidden_and_vote_isolation(self):
        hidden = Round.objects.create(title="مسودة", catalog=self.election.catalog)
        self.assertEqual(self.client.get(reverse("home"), {"round": hidden.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.url("results", election=hidden)).status_code, 404)
        self.assertEqual(self.send(election=hidden).status_code, 404)
        payload = {
            "operation": "submit",
            "revision": 0,
            "user": self.bob.pk,
            "userId": self.bob.pk,
            "vote": {**ballot(self.c, note="خاصة"), "voter": self.bob.username},
        }
        self.assertEqual(
            self.client.post(self.url("vote", 1), payload, content_type="application/json").status_code,
            200,
        )
        self.assertEqual(Ballot.objects.get().user, self.alice)
        mine = self.client.get(reverse("home")).context["boot"]["mine"]
        self.assertEqual(mine[0]["submitted"]["note"], "خاصة")
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(reverse("home")).context["boot"]["mine"], [])
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("home"), {"round": hidden.pk}).status_code, 200)
        self.assertEqual(self.send(election=hidden).status_code, 409)

    def test_drafts_discard_and_revisions_are_per_user_per_application(self):
        self.assertEqual(self.send(operation="discard").status_code, 400)
        first = self.send(operation="draft", note="نسخة خاصة").json()
        self.assertEqual(first["revision"], 1)
        self.assertIsNone(first["submitted"])
        self.assertIsNone(first["submittedAt"])
        self.assertEqual(self.client.get(self.url("results")).json()["count"], 0)
        self.assertEqual(self.client.get(self.url("export", "mine", "json")).status_code, 403)
        self.assertEqual(self.send(revision=0).status_code, 409)
        self.assertEqual(Ballot.objects.get().draft["note"], "نسخة خاصة")
        final = self.send(revision=1, note="النسخة النهائية").json()
        self.assertEqual(final["revision"], 2)
        self.assertIsNone(final["draft"])
        self.assertTrue(final["submittedAt"])
        amended = self.send(self.alt, revision=2, operation="draft").json()
        self.assertEqual(amended["submitted"], final["submitted"])
        self.assertEqual(amended["submittedAt"], final["submittedAt"])
        self.assertEqual(amended["draft"]["choice"], self.alt)
        self.assertEqual(self.send(operation="discard", revision=2).status_code, 409)
        kept = self.send(operation="discard", revision=3).json()
        self.assertIsNone(kept["draft"])
        self.assertEqual(kept["submitted"], final["submitted"])
        self.assertEqual(kept["revision"], 4)
        self.assertEqual(self.send(self.alt, revision=4, grade=5).status_code, 200)
        self.assertEqual(Ballot.objects.count(), 1)
        self.assertEqual(
            self.client.get(self.url("results")).json()["apps"]["1"]["combos"][0]["choice"], self.alt
        )
        self.assertEqual(self.send(native(self.election.catalog, 2)).json()["revision"], 1)
        self.client.force_login(self.bob)
        self.assertEqual(self.send().json()["revision"], 1)
        self.assertEqual(Ballot.objects.count(), 3)

    def test_reject_malformed_payloads_without_mutation(self):
        path = self.url("vote", 1)
        base = {"operation": "submit", "revision": 0, "vote": ballot(self.c)}
        for payload in (b"{}", b"broken", b"[]", b"\x80", b"x" * (1024 * 1024 + 1)):
            response = self.client.post(path, payload, content_type="application/json")
            self.assertEqual(response.status_code, 400)
        for field, value in [
            ("appId", 2),
            ("appId", True),
            ("variant", 9),
            ("idea", 0),
            ("style", "unknown"),
            ("ref", ""),
            ("palette", "unknown"),
            ("colors", []),
            ("colors", ["bad"] * len(self.c["colors"])),
        ]:
            with self.subTest(field=field):
                vote = {**base["vote"], "choice": {**self.c, field: value}}
                self.assertEqual(
                    self.client.post(
                        path, {**base, "vote": vote}, content_type="application/json"
                    ).status_code,
                    400,
                )
        for rating in [0, 6, 2.5, True, "4", None]:
            with self.subTest(rating=rating):
                payload = {**base, "vote": ballot(self.c, grade=rating)}
                self.assertEqual(
                    self.client.post(path, payload, content_type="application/json").status_code, 400
                )
        for fragment in [
            {"operation": "delete"},
            {"revision": False},
            {"revision": "0"},
            {"vote": []},
            {"vote": ballot(self.c, note="x" * 1001)},
            {"vote": ballot(self.c, note="a\u0000b")},
            {"vote": {**base["vote"], "samples": {"unknown": self.c}}},
        ]:
            response = self.client.post(path, {**base, **fragment}, content_type="application/json")
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.json())
        for index in [0, 5]:
            self.assertEqual(
                self.client.post(
                    self.url("vote", index), base, content_type="application/json"
                ).status_code,
                400,
            )
        self.assertFalse(Ballot.objects.exists())

    def test_invalid_round_and_missing_copy_parent_are_rejected(self):
        self.assertEqual(self.client.get(reverse("results", args=[2**65])).status_code, 404)
        self.client.force_login(self.manager)
        for operation in ("copy", "runoff", "settings"):
            response = self.client.post(
                reverse("manage"),
                {
                    "operation": operation,
                    "title": "جولة",
                    "minimum": 2,
                    "visibility": "live",
                    "order": "votes",
                    "limit": 2,
                },
            )
            self.assertRedirects(response, reverse("manage"))
        self.assertEqual(Round.objects.count(), 1)
        self.assertFalse(Event.objects.exists())

    def test_choice_validation_and_custom_color_normalization(self):
        custom = {
            **self.alt,
            "ref": "",
            "idea": 4,
            "variant": 1,
            "palette": "custom",
            "colors": ["#24efbc", "#89bcde"],
        }
        response = self.send(custom)
        self.assertEqual(response.status_code, 200)
        submitted = response.json()["submitted"]
        self.assertEqual(submitted["choice"]["colors"], ["#24EFBC", "#89BCDE"])
        self.assertEqual(submitted["ratings"]["palette"], {"hex-#24EFBC,#89BCDE": 4})
        self.election.catalog["styles"]["classic"]["enabled"] = False
        self.election.save(update_fields=["catalog"])
        disabled = native(self.election.catalog, 1, "classic")
        self.assertEqual(self.send(disabled, revision=1).status_code, 400)
        self.assertEqual(Ballot.objects.get().revision, 1)

    def test_visibility_thresholds_and_private_notes(self):
        self.assertEqual(self.send(grade=5, note="رسالة للمشرف").status_code, 200)
        self.assertEqual(self.send(native(self.election.catalog, 2), grade=1).status_code, 200)
        first = self.client.get(self.url("results")).json()
        self.assertEqual(first["apps"]["1"]["notes"], [])
        self.assertNotIn("رسالة للمشرف", str(first))
        self.assertNotIn(self.alice.first_name, str(first))
        self.assertEqual(first["notes"], 1)
        self.assertEqual(first["styles"][0]["n"], 1)
        self.assertEqual(first["styles"][0]["avg"], 3)
        self.assertFalse(first["styles"][0]["eligible"])
        self.client.force_login(self.bob)
        self.assertEqual(self.send(grade=5).status_code, 200)
        final = self.client.get(self.url("results")).json()
        self.assertEqual((final["count"], final["users"]), (3, 2))
        # Style score averages within each voter before averaging across voters.
        self.assertEqual((final["styles"][0]["avg"], final["styles"][0]["n"]), (4, 2))
        self.assertTrue(final["styles"][0]["eligible"])
        self.assertTrue(final["apps"]["1"]["combos"][0]["eligible"])
        self.assertFalse(final["apps"]["2"]["combos"][0]["eligible"])
        self.assertEqual(final["hist"]["idea"], [1, 0, 0, 0, 2])
        self.election.visibility = "after"
        self.election.save(update_fields=["visibility"])
        self.assertEqual(self.client.get(self.url("results")).status_code, 403)
        self.client.force_login(self.staff)
        staff = self.client.get(self.url("results")).json()
        self.assertEqual(staff["apps"]["1"]["notes"][0]["note"], "رسالة للمشرف")
        self.client.force_login(self.manager)
        self.change("close")
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get(self.url("results")).status_code, 200)
        self.election.visibility = "staff"
        self.election.save(update_fields=["visibility"])
        self.assertEqual(self.client.get(self.url("results")).status_code, 403)

    def test_independent_scores_and_incomplete_combination(self):
        record = ballot(self.c, grade=3)
        record["ratings"]["style"][self.alt["style"]] = 5
        record["ratings"]["icon"][tags(self.alt)["icon"]] = 2
        record["samples"][tags(self.alt)["icon"]] = self.alt
        record["ratings"]["palette"] = {}
        response = self.client.post(
            self.url("vote", 1),
            {
                "operation": "submit",
                "revision": 0,
                "vote": record,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        part = ratings(self.election)["apps"][1]
        self.assertEqual(part["combos"][0]["votes"], 1)
        self.assertEqual(part["combos"][0]["n"], 0)
        self.assertIsNone(part["combos"][0]["avg"])
        self.assertEqual(part["style"][1]["avg"], 5)
        self.assertEqual(part["style"][1]["votes"], 0)
        self.assertEqual(part["icon"][1]["choice"], self.alt)
        self.assertEqual(part["icon"][1]["avg"], 2)

    def test_exports_personal_staff_and_spreadsheet_safety(self):
        note = "=1+2"
        self.assertEqual(self.send(grade=3, note=note).status_code, 200)
        self.assertEqual(self.send(native(self.election.catalog, 2)).status_code, 200)
        self.assertEqual(
            self.send(native(self.election.catalog, 3), operation="draft").status_code, 200
        )
        self.seed(self.bob, self.alt)
        ImportedVote.objects.create(
            election=self.election,
            external_id="offline-7",
            app=1,
            name="مستورد",
            submitted=ballot(self.c),
            imported_by=self.manager,
            submitted_at=timezone.now(),
        )
        json_path = self.url("export", "mine", "json")
        for user in (self.alice, self.staff):
            self.client.force_login(user)
            for scope in ("mine", "all"):
                for fmt in ("json", "csv", "xlsx"):
                    self.assertEqual(self.client.get(self.url("export", scope, fmt)).status_code, 403)
            self.assertEqual(self.client.get("/offline/").status_code, 403)
        self.alice.is_staff = self.alice.is_superuser = True
        self.alice.save()
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/offline/").status_code, 200)
        personal = self.client.get(json_path).json()
        self.assertEqual(personal["schema"], "insiyab.bundle/4.0")
        self.assertEqual([row["appId"] for row in personal["ballots"]], [1, 2])
        self.assertTrue(all(row["id"] == "u" + str(self.alice.pk) for row in personal["ballots"]))
        single = self.client.get(json_path, {"app": 1}).json()
        self.assertEqual(single["schema"], "insiyab.vote/4.0")
        self.assertEqual(single["note"], note)
        self.assertEqual(single["selected"]["scores"], {k: 3 for k in FIELDS})
        for app in ("0", "99999", "oops"):
            self.assertEqual(self.client.get(json_path, {"app": app}).status_code, 404)
        self.assertEqual(self.client.get(self.url("export", "other", "json")).status_code, 404)
        csv_response = self.client.get(self.url("export", "mine", "csv"))
        rows = list(csv.reader(StringIO(csv_response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][-1], "'" + note)
        xl_response = self.client.get(self.url("export", "mine", "xlsx"), {"app": 1})
        self.assertIn("attachment", xl_response["Content-Disposition"])
        workbook = load_workbook(BytesIO(xl_response.content))
        self.assertEqual(workbook.sheetnames, ["الاختيارات", "كل التقييمات"])
        self.assertTrue(workbook.active.sheet_view.rightToLeft)
        self.assertEqual(workbook.active.max_row, 2)
        self.assertEqual(workbook.active["O2"].value, "'" + note)
        self.assertNotEqual(workbook.active["O2"].data_type, "f")
        self.assertEqual(workbook.worksheets[1].max_row, 5)
        workbook.close()
        self.client.force_login(self.manager)
        all_votes = self.client.get(self.url("export", "all", "json")).json()["ballots"]
        self.assertEqual(len(all_votes), 4)
        self.assertIn("external:offline-7", [row["id"] for row in all_votes])

    def test_lock_on_close_approval_and_no_reopening(self):
        self.send()
        self.send(self.alt, operation="draft", revision=1)
        self.client.force_login(self.manager)
        url = self.url("approve", 1)

        def approve(choice):
            return self.client.post(url, {"choice": choice}, content_type="application/json")

        self.assertEqual(approve(self.c).status_code, 409)
        before = timezone.now()
        self.change("close")
        self.assertEqual(self.election.status, "closed")
        self.assertTrue(before <= self.election.closed_at <= timezone.now())
        self.assertEqual(approve(self.alt).status_code, 400)
        self.assertEqual(approve(self.c).json(), {"approved": self.c})
        self.assertEqual(approve(self.c).status_code, 200)
        self.assertEqual(Approval.objects.count(), 1)
        self.assertEqual(Approval.objects.get().approved_by, self.manager)
        self.assertEqual(self.client.get(self.url("results")).json()["apps"]["1"]["approved"], self.c)
        self.change("open")
        self.assertEqual(self.election.status, "closed")
        self.client.force_login(self.alice)
        for op in ("draft", "submit", "discard"):
            self.assertEqual(self.send(self.alt, operation=op, revision=2).status_code, 409)
        self.assertEqual(Ballot.objects.get().revision, 2)
        self.assertEqual(Ballot.objects.get().submitted["choice"], self.c)
        self.assertEqual(Ballot.objects.get().draft["choice"], self.alt)

    def test_admin_copy_open_freeze_and_round_bound_votes(self):
        self.seed(self.alice, self.c)
        self.client.force_login(self.manager)
        self.change("copy", title="نسخة مستقلة", minimum=3, visibility="after")
        copied = Round.objects.get(parent=self.election)
        self.assertEqual(copied.status, "draft")
        from copy import deepcopy
        from ballots.artwork.library import retire_raff
        self.assertIn("raff", self.election.catalog["styles"])
        self.assertNotIn("raff", copied.catalog["styles"])
        self.assertEqual(copied.catalog, retire_raff(deepcopy(self.election.catalog)))
        self.assertEqual(copied.votes.count(), 0)
        self.change("open", rid=copied.pk)
        copied.refresh_from_db()
        self.assertEqual(copied.status, "draft")
        self.change("close")
        self.change("open", rid=copied.pk)
        copied.refresh_from_db()
        self.assertIsNotNone(copied.opened_at)
        self.assertEqual(copied.status, "open")
        self.assertEqual(Round.objects.filter(status="open").count(), 1)
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(reverse("home")).context["boot"]["id"], copied.pk)
        self.assertEqual(self.send(self.alt, election=copied).json()["revision"], 1)
        self.assertEqual(self.election.votes.get().submitted["choice"], self.c)
        self.assertEqual(copied.votes.get().submitted["choice"], self.alt)

    def test_count_based_runoff_accepts_choices_without_four_grades(self):
        vote = ballot(self.alt)
        vote["ratings"]["icon"] = {}
        response = self.client.post(
            self.url("vote", 1),
            {
                "operation": "submit",
                "revision": 0,
                "vote": vote,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(runoff(self.election, 2, "avg"), {})
        self.assertEqual(runoff(self.election, 2, "votes"), {"1": [self.alt]})

    def test_runoff_includes_boundary_ties_and_locks_shortlist(self):
        styles = ["odoo", "naht", "v1", "classic"]
        choices = [native(self.election.catalog, style=s) for s in styles]
        for index, (choice, count, grade) in enumerate(zip(choices, [3, 2, 2, 1], [5, 3, 3, 5])):
            for n in range(count):
                self.seed(User.objects.create(username=f"t{index}_{n}"), choice, grade)
        # An unrated app must be absent. A lone five-star vote is below the average threshold.
        for order in ("votes", "avg"):
            short = runoff(self.election, 2, order)
            self.assertEqual(list(short), ["1"])
            self.assertCountEqual(short["1"], choices[:3])
        self.client.force_login(self.manager)
        self.change("close")
        self.change("runoff", title="تصفية", limit="2", order="avg", minimum=1, visibility="live")
        review = Round.objects.get(parent=self.election)
        self.assertCountEqual(review.shortlist["1"], choices[:3])
        self.change("open", rid=review.pk)
        self.client.force_login(self.alice)
        self.assertEqual(self.send(choices[3], election=review).status_code, 400)
        self.assertEqual(self.send(native(self.election.catalog, 2), election=review).status_code, 400)
        self.assertEqual(self.send({**self.c, "palette": "custom"}, election=review).status_code, 400)
        self.assertEqual(self.send(self.c, election=review).status_code, 200)
        self.assertEqual(review.votes.count(), 1)
        self.assertEqual(self.election.votes.count(), 8)
