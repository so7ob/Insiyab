import json
import re
from copy import deepcopy

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from ballots.domain import initial, selected, tags
from ballots.legacy import MAX_BYTES, import_legacy
from ballots.models import ImportedVote, Round


def upload(data):
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8-sig")
    return SimpleUploadedFile("legacy.json", raw, content_type="application/json")


def card(app, style="odoo"):
    i, v, _ = app["native"][style]
    choice = dict(
        appId=app["id"],
        style=style,
        idea=i,
        variant=v,
        palette="default",
        colors=app["tones"][style],
        ref=style,
    )
    return dict(
        schema="insiyab.vote/3.0",
        id="voter_2026_" + style,
        appId=app["id"],
        voter="زائر",
        note="مراجعة",
        updatedAt="2026-06-02T12:00:00.123Z",
        choice=choice,
        ratings={field: {tag: 5} for field, tag in tags(choice).items()},
    )


def old_card():
    return dict(
        schema="insiyab.vote/2.1",
        id="old_voter",
        appId=14,
        updatedAt="2025-10-10T12:00:00.999Z",
        choice=dict(
            idea=1,
            variant=0,
            style="odoo",
            ref="odoo",
            palette="reference",
            colors=["#985184", "#F9BA48", "#F58713", "#702457"],
        ),
        ratings=dict(
            idea={"idea-1": 2}, icon={"ref-odoo": 3}, style={"odoo": 4}, palette={"ref-odoo": 5}
        ),
    )


class LegacyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create(username="admin", is_superuser=True, is_staff=True)
        cls.rr = Round.objects.create(title="اختبار", status="open", catalog=initial())

    def check_counts(self, files, counts):
        report = import_legacy(self.rr, self.user, files)
        self.assertEqual([int(n) for n in re.findall(r"\d+", report)], counts)

    def test_all_original_apps_and_styles(self):
        ballots = [
            card(app, style) for app in self.rr.catalog["apps"] for style in self.rr.catalog["styles"]
        ]
        bundle = dict(schema="insiyab.bundle/3.0", ballots=ballots)
        self.check_counts([upload(bundle), upload(bundle)], [592, 0, 592, 0])
        self.assertEqual(self.rr.imports.count(), 592)
        self.assertEqual(self.rr.votes.count(), 0)
        self.assertEqual(self.rr.imports.filter(imported_by=self.user).count(), 592)

    def test_latest_timestamp_per_identity_app_and_round(self):
        row = card(self.rr.catalog["apps"][13])
        newer = dict(row, note="ثانٍ", updatedAt="2026-06-02T12:00:00.124Z")
        self.check_counts([upload(row), upload(newer), upload(row)], [1, 1, 1, 0])
        first = self.rr.imports.get()
        self.assertEqual(first.submitted["note"], "ثانٍ")
        latest = dict(row, voter="اسم جديد", updatedAt="2026-06-02T12:00:00.125Z")
        self.check_counts([upload(newer), upload(latest)], [0, 1, 1, 0])
        first.refresh_from_db()
        self.assertEqual(first.name, "اسم جديد")
        self.assertEqual(first.submitted_at.microsecond, 125000)
        self.rr.status = "closed"
        self.rr.save()
        second = Round.objects.create(title="أخرى", status="open", catalog=self.rr.catalog)
        import_legacy(second, self.user, [upload(row)])
        self.assertEqual(ImportedVote.objects.count(), 2)

    def test_pos_reference_and_archived_style(self):
        old = old_card()
        archived = dict(
            old,
            id="other_user",
            choice=dict(
                idea=4, variant=2, style="v4", palette="custom", colors=["#112233", "#445566"], ref=""
            ),
            ratings=dict(
                idea={"idea-4": 2},
                icon={"mark-4-2": 3},
                style={"v4": 4},
                palette={"hex-#112233,#445566": 5},
            ),
        )
        self.check_counts(
            [upload(dict(schema="insiyab.bundle/2.1", ballots=[old, archived]))], [2, 0, 0, 0]
        )
        for uid, style in [("old_voter", "odoo"), ("other_user", "v3")]:
            vote = self.rr.imports.get(external_id=uid).submitted
            self.assertEqual(vote["choice"]["ref"], style)
            self.assertEqual(selected(vote), dict(idea=2, icon=3, style=4, palette=5))
        ref = self.rr.imports.get(external_id="old_voter").submitted["choice"]
        self.assertEqual(ref["colors"], self.rr.catalog["apps"][13]["tones"]["odoo"])
        self.assertEqual(ref["palette"], "default")

    def test_mixed_invalid_and_compatible_files(self):
        old = old_card()
        row = card(self.rr.catalog["apps"][0])
        bad = [
            {},
            dict(old, appId=15),
            dict(old, id="constructor"),
            dict(old, voter="x\x00y"),
            dict(old, updatedAt="2025-02-30T01:00:00.999Z"),
            dict(old, choice=dict(old["choice"], colors=[])),
            dict(row, appId=True),
            dict(row, choice=dict(row["choice"], appId=3)),
            dict(row, choice=dict(row["choice"], ref="")),
            dict(row, ratings=dict(row["ratings"], icon={"ref-odoo": True})),
            dict(row, ratings=dict(row["ratings"], idea={"idea-2": 6})),
        ]
        bundle = dict(schema="insiyab.bundle/3.0", ballots=[row, *bad, old])
        self.check_counts(
            [upload(bundle), SimpleUploadedFile("broken.json", b"{")], [2, 0, 0, len(bad) + 1]
        )
        self.assertEqual(self.rr.imports.count(), 2)

    def test_incompatible_catalog_and_round(self):
        row = card(self.rr.catalog["apps"][13])
        self.rr.catalog = deepcopy(self.rr.catalog)
        self.rr.catalog["styles"]["odoo"]["enabled"] = False
        self.check_counts([upload(row)], [0, 0, 0, 1])
        huge = upload(row)
        huge.size = MAX_BYTES + 1
        with self.assertRaises(ValueError):
            import_legacy(self.rr, self.user, [huge])
        for status, shortlist in [("closed", {}), ("draft", {}), ("open", {"14": [row["choice"]]})]:
            self.rr.status, self.rr.shortlist = status, shortlist
            with self.assertRaises(ValueError):
                import_legacy(self.rr, self.user, [upload(row)])
        self.assertFalse(ImportedVote.objects.exists())
