import gzip
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from ballots import editions
from ballots.artwork.importer import process, scan
from ballots.artwork.library import path_for, url
from ballots.collections import freeze
from ballots.design import published, workspace
from ballots.domain import clean_choice, clean_vote, initial, tags
from ballots.models import (ArtworkImport, ArtworkPack, Ballot, Collection, CollectionIcon,
                            Round, StyleEdition)
from ballots.tally import ratings, runoff
from ballots.tests.test_api import ballot, native
from ballots.tests.test_artwork_archive import delivery
from ballots.views import visible_catalog


def choice(style, slot="1-0", revision="R01"):
    is_base = slot == "native"
    i, v = (None, None) if is_base else map(int, slot.split("-"))
    token = "native" if is_base else f"i{i}/s{v}"
    rev = "V4.1" if is_base else revision
    return dict(appId=1, style=style, idea=i, variant=v, ref=style if is_base else "",
                kind="native" if is_base else "design", artworkId=f"discuss/{token}/{style}/{rev}",
                palette="default", colors=["#118899", "#FFFFFF"])


@override_settings(SECURE_SSL_REDIRECT=False)
class ArtworkTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(override_settings(MEDIA_ROOT=self.root))
        self.admin = User.objects.create(username="design", is_staff=True, is_superuser=True)
        self.voter = User.objects.create(username="participant")
        self.client.force_login(self.voter)

    def load(self, revision="R01", apply=True, **options):
        return process(*scan([delivery(revision)]), apply=apply, **options)

    def test_preview_retry_and_explicit_draft(self):
        stamp = workspace().updated_at
        self.assertEqual(len(self.load(apply=False)["changes"]), 7)
        self.assertEqual(stamp, workspace().updated_at)
        self.assertFalse(ArtworkImport.objects.exists())
        self.assertFalse(list(self.root.iterdir()))
        self.load(style="odoo")
        self.assertFalse(self.load(style="odoo")["changes"])
        with self.assertRaises(ValueError):
            self.load("R02", style="odoo")
        self.load("R02", style="odoo", draft=2)
        self.assertEqual(ArtworkPack.objects.count(), 2)
        StyleEdition.objects.filter(key="odoo", number=2).update(state="approved")
        with self.assertRaises(ValueError):
            self.load("R03", style="odoo", draft=2)
        self.assertEqual(StyleEdition.objects.filter(key="odoo").count(), 2)

    def test_partial_revision_preserves_unchanged_drafts_and_frozen_version(self):
        self.load()
        before = workspace().catalog
        frozen = Round.objects.create(title="ثابت", catalog=before)
        group = Collection.objects.create(user=self.voter, name="سابقة")
        item = CollectionIcon.objects.create(group=group, slug="discuss",
                                            art=freeze(before, choice("odoo"), {"odoo": 2}))
        old = editions.heads()
        old["odoo"].state = "approved"
        old["odoo"].save()
        editions.publish_style(old["odoo"], self.admin)

        def mixed(m, files):
            for r in m["designs"]:
                if r["styleId"] != "odoo":
                    r["revision"] = "R01"
                    r["id"] = r["id"].replace("R03", "R01")

        report = process(*scan([delivery("R03", mixed)]), apply=True)
        self.assertEqual(report["editions"], {"odoo": 3})
        current = workspace().catalog
        frozen.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(item.art["pack"], frozen.catalog["apps"][0]["artwork"]["odoo"])
        self.assertNotEqual(item.art["pack"], current["apps"][0]["artwork"]["odoo"])
        self.assertEqual(old["naht"].pk, editions.heads()["naht"].pk)
        self.assertEqual(clean_choice(frozen, 1, choice("odoo")), choice("odoo"))
        with self.assertRaises(ValueError):
            clean_choice(Round(catalog=current), 1, choice("odoo"))

    def test_rollback_removes_only_new_files(self):
        before = workspace().catalog
        with patch("ballots.editions.start", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.load()
        self.assertFalse(ArtworkPack.objects.exists())
        self.assertEqual(workspace().catalog, before)
        self.assertFalse([p for p in self.root.rglob("*") if p.is_file()])

    def test_publish_and_preserve_private_rounds_and_collections(self):
        old = Round.objects.create(title="قديم", catalog=initial(), status="closed")
        original = native(old.catalog, 1, "raff")
        saved = freeze(old.catalog, original, {})
        Ballot.objects.create(user=self.voter, app=1, election=old, submitted=ballot(original))
        self.load()
        w = workspace()
        sha = ArtworkPack.objects.get().pk
        self.assertNotIn("raff", w.catalog["styles"])
        isolated = editions.heads()["odoo"]
        self.assertEqual(isolated.catalog["apps"][0]["artwork"], {"odoo": sha})
        self.assertNotIn("orbit", isolated.catalog["apps"][0])
        self.assertNotIn("artwork", published().catalog["apps"][0])
        self.assertFalse(editions.shared_release(w, published())["apps"][0].get("artwork"))
        self.assertEqual(self.client.get(url(sha, "naht")).status_code, 404)
        self.client.force_login(self.admin)
        for op in ("approve", "publish"):
            response = self.client.post(reverse("edition_history", args=["odoo"]),
                                        dict(operation=op, revision=workspace().updated_at.isoformat()))
            self.assertEqual(response.status_code, 302)
        self.assertEqual(published().catalog["apps"][0]["artwork"], {"odoo": sha})
        self.client.force_login(self.voter)
        self.assertEqual(self.client.get(url(sha, "odoo")).status_code, 200)
        self.assertEqual(self.client.get(url(sha, "naht")).status_code, 404)
        old.refresh_from_db()
        self.assertEqual(freeze(old.catalog, original, {}), saved)
        self.assertEqual(old.votes.get().submitted, ballot(original))
        rr = Round.objects.create(title="مكتبة", catalog=w.catalog, status="open")
        c = clean_choice(rr, 1, choice("naht"))
        art = freeze(rr.catalog, c, {"naht": 2})
        group = Collection.objects.create(user=self.voter, name="تصاميم")
        CollectionIcon.objects.create(group=group, slug="discuss", art=art)
        rr.status, rr.show_when_closed = "closed", False
        rr.save()
        response = self.client.get(url(sha, "naht", "1-0", "model"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "model/gltf-binary")
        self.assertEqual(self.client.get(url(sha, "naht", "1-1")).status_code, 404)
        self.client.force_login(User.objects.create(username="second"))
        self.assertEqual(self.client.get(url(sha, "naht", "1-0", "model"),
                                         HTTP_IF_NONE_MATCH=response["ETag"]).status_code, 404)

    def test_kind_scores_shortlist_and_exports(self):
        self.load()
        rr = Round.objects.create(title="مراجعة", catalog=workspace().catalog, status="open", minimum=1)
        door, model, base = choice("odoo"), choice("naht"), choice("naht", "native")
        vote = ballot(model, grade=2)
        vote["ratings"]["icon"][tags(door)["icon"]] = 5
        vote["samples"][tags(door)["icon"]] = door
        Ballot.objects.create(election=rr, user=self.voter, app=1, submitted=clean_vote(rr, 1, vote))
        raw = ballot(base, grade=4)
        raw["ratings"].pop("idea")
        Ballot.objects.create(election=rr, user=self.admin, app=1, submitted=clean_vote(rr, 1, raw))
        result = ratings(rr)["apps"][1]
        self.assertEqual(len(result["icon"]), 3)
        self.assertEqual(sum(x["votes"] for x in result["idea"]), 1)
        self.assertEqual({x["avg"] for x in result["combos"]}, {2, 4})
        rr.shortlist = runoff(rr, 2, "avg")
        clean_vote(rr, 1, raw)
        for bad in [door, dict(base, idea=1), dict(model, artworkId=door["artworkId"])]:
            with self.assertRaises(ValueError):
                clean_choice(rr, 1, bad)
        self.client.force_login(self.admin)
        from django.utils.timezone import now
        rr.votes.update(submitted_at=now())
        for fmt in ("csv", "xlsx", "json"):
            response = self.client.get(reverse("export", args=[rr.pk, "all", fmt]))
            self.assertEqual(response.status_code, 200)
            if fmt != "xlsx":
                self.assertContains(response, model["artworkId"])

    def test_compact_pack_preview_rechecks_access_and_file(self):
        workspace()
        self.load()
        pack = ArtworkPack.objects.get()
        rr = Round.objects.create(title="معاينة", catalog=workspace().catalog, status="open")
        address = url(pack.pk, "naht")
        full = self.client.get(address)
        small = self.client.get(address + "?size=144")
        self.assertEqual(small["Content-Type"], "image/webp")
        with Image.open(BytesIO(small.content)) as icon:
            self.assertLessEqual(max(icon.size), 144)
        self.assertNotEqual(small["ETag"], full["ETag"])
        self.assertIn("private", small["Cache-Control"])
        self.assertIn("Cookie", small["Vary"])

        def revalidate():
            return self.client.get(address + "?size=144", HTTP_IF_NONE_MATCH=small["ETag"])

        self.assertEqual(revalidate().status_code, 304)
        rr.status = "draft"
        rr.save()
        self.assertEqual(revalidate().status_code, 404)
        rr.status = "open"
        rr.save()
        path_for(pack.records["naht"]["native"]["preview"]).write_bytes(b"bad")
        self.assertEqual(revalidate().status_code, 404)
        self.assertEqual(self.client.get(address).status_code, 404)

    def test_private_navigation_and_fresh_sheet_selection(self):
        workspace()
        self.load()
        rr = Round.objects.create(title="جولة", catalog=workspace().catalog, status="open")
        res = self.client.get("/", HTTP_ACCEPT_ENCODING="gzip")
        self.assertEqual(res["Content-Encoding"], "gzip")
        self.assertIn("no-store", res["Cache-Control"])
        self.assertIn("Accept-Encoding", res["Vary"])
        self.assertLess(len(res.content), len(gzip.decompress(res.content)))
        original = res.context["boot"]["catalog"]["apps"][0]["sheets"]
        self.assertIn("naht", original)
        del original["naht"]
        fresh = self.client.get("/").context["boot"]["catalog"]["apps"][0]["sheets"]
        self.assertIn("naht", fresh)
        rr.catalog["styles"]["naht"]["enabled"] = False
        rr.save()
        self.assertNotIn("naht", self.client.get("/").context["boot"]["catalog"]["apps"][0]["sheets"])

    def test_media_and_visibility(self):
        self.load()
        pack = ArtworkPack.objects.get()
        cat = deepcopy(workspace().catalog)
        cat["styles"]["naht"]["enabled"] = False
        rr = Round.objects.create(title="جزئية", catalog=cat, status="open")
        visible = visible_catalog(deepcopy(cat))["apps"][0]
        self.assertNotIn("naht", visible["sheets"])
        self.assertNotIn("naht", visible["artwork"])
        self.assertNotIn("orbit", visible)
        with self.assertRaises(ValueError):
            clean_choice(rr, 1, choice("naht"))
        self.assertEqual(self.client.get(url(pack.pk, "naht")).status_code, 404)
        address = url(pack.pk, "nuqta", "1-0", "dark")
        self.assertEqual(self.client.get(address).status_code, 200)
        path_for(pack.records["nuqta"]["1-0"]["dark"]).unlink()
        self.assertEqual(self.client.get(address).status_code, 404)
        with self.assertRaises(ValueError):
            clean_choice(rr, 1, choice("nuqta"))
        with self.assertRaises(ValueError):
            editions.publish_style(editions.heads()["nuqta"], self.admin)


@override_settings(SECURE_SSL_REDIRECT=False)
class ManagementTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(override_settings(MEDIA_ROOT=self.root))
        self.url = reverse("design_packs")
        self.data = {"revision": workspace().updated_at.isoformat(), "operation": "preview"}

    def upload(self, revision="R01", **extra):
        from django.core.files.uploadedfile import SimpleUploadedFile
        file = SimpleUploadedFile("sample.zip", delivery(revision).getvalue())
        return self.client.post(self.url, {**self.data, "archive": file, **extra})

    def test_preview_bound_to_admin_archive_and_workspace(self):
        self.client.force_login(User.objects.create(username="member"))
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.upload().status_code, 403)
        self.client.force_login(User.objects.create(username="studio", is_superuser=True))
        self.assertEqual(self.client.get(self.url).status_code, 200)
        preview = self.upload().json()
        self.assertEqual(len(preview["samples"]), 7)
        self.assertFalse(ArtworkPack.objects.exists())
        self.assertFalse(ArtworkImport.objects.exists())
        fields = dict(operation="apply", preview=preview["preview"])
        self.assertEqual(self.upload("R02", **fields).status_code, 400)
        self.assertEqual(self.upload(style="naht", **fields).status_code, 400)
        self.assertFalse(ArtworkPack.objects.exists())
        self.assertEqual(self.upload(**fields).status_code, 200)
        self.assertEqual(self.upload(**fields).status_code, 409)
        pack = ArtworkPack.objects.get()
        self.assertEqual(self.client.get(self.url, {"verify": 1}).context["complete"], 7)
        page = self.client.get(self.url, {"pack": pack.pk, "style": "odoo"})
        self.assertEqual(len(page.context["rows"]), 21)
        self.assertContains(page, "أيقونة النمط")
        path_for(pack.records["odoo"]["1-0"]["preview"]).unlink()
        self.assertTrue(self.client.get(self.url).context["issues"])
