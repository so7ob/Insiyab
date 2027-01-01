"""Use a bundled pack, including the real GLBs and all 140 alternatives."""
from pathlib import Path
from django.test import override_settings
from ballots.angles import policy
from ballots.artwork.importer import process, scan
from ballots.design import workspace
from ballots.models import Ballot, SavedView
from . import preview_browser as qa


class Voting(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def setUp(self):
        super().setUp()
        self.enterContext(override_settings(INS_SAVED_VIEWS=True, INS_ANGLE_VOTING=True))
        workspace()
        process(*scan([Path("artwork/packs/pos-R01.zip")]), apply=True)
        self.rr.catalog = workspace().catalog
        self.rr.angle_policy = policy()
        self.rr.save()
        self.page.reload()
        self.tile(14).click()

    def test_ux01_browsing(self):
        p = self.page
        self.act("artTab", "design")
        self.act("idea", 3)
        self.assertEqual(p.evaluate("selection.kind"), "native")
        self.assertIn("تتصفّح البدائل", p.locator("#preview").inner_text())
        self.assertFalse(p.evaluate("dirty"))
        self.assertFalse(self.writes)
        p.locator("#cards .graphic").last.click()
        self.act("artTab", "native")
        self.assertIn("تتصفّح الأصل", p.locator("#preview").inner_text())
        self.save()
        self.assertEqual(Ballot.objects.get().submitted["choice"]["kind"], "design")

    def test_ux08_locate(self):
        p = self.page
        self.act("artTab", "design")
        self.assertEqual(p.locator("#cards .graphic").count(), 20)
        p.locator("#cards .graphic").first.click()
        self.act("idea", 5)
        p.get_by_role("button", name="انتقل إلى اختياري").click()
        self.assertTrue(p.locator("#cards .graphic").first.evaluate("e=>e===document.activeElement"))

    def visible_action(self, selector):
        p = self.page
        self.assertTrue(p.locator(selector).evaluate("""e=>{
            const r=e.getBoundingClientRect();
            return r.top>=0 && r.bottom<=innerHeight && r.height>=44 &&
                e.contains(document.elementFromPoint(r.x+r.width/2,r.bottom-2))
        }"""), (p.viewport_size, p.locator(selector).bounding_box()))

    def test_ux02_save_position(self):
        p = self.page
        self.act("artTab", "design")
        p.locator("#cards .graphic").last.click()
        for w,h in [(1920,855),(1366,768),(390,844),(320,720),(768,540),(320,420)]:
            p.set_viewport_size(dict(width=w,height=h))
            mobile = p.locator("#mobile .primary").is_visible()
            if mobile:
                self.act("sheet")
            self.visible_action("[data-do=save]")
            p.locator("#extra summary").press("Enter")
            p.locator("#note").focus()
            self.assertLessEqual(p.locator("#note").bounding_box()["y"], h-44)
            p.locator("#extra summary").press("Enter")
            if mobile:
                p.keyboard.press("Escape")

    def angle(self, key):
        self.page.locator(f"[data-angle={key}]").click()

    def test_ux03_angle_position(self):
        p = self.page
        self.act("view")
        p.locator(".vthumb img").first.wait_for()
        for w,h in [(1920,855),(1366,768),(390,844),(320,720),(320,420)]:
            p.set_viewport_size(dict(width=w,height=h))
            self.visible_action("[data-angle=apply]")
        self.angle("side")
        self.angle("cancel")
        self.assertFalse(p.evaluate("draft.viewVote || dirty"))

    def test_ux20_select_saved(self):
        p = self.page
        self.act("view")
        p.locator(".vthumb img").first.wait_for()
        p.locator(".view-controls summary").click()
        self.assertTrue(p.locator("[data-angle=favorite]").is_disabled())
        for key in ("side","front"):
            self.angle(key)
            p.once("dialog", lambda dialog: dialog.accept(key))
            self.angle("save")
            p.locator(".view-controls option", has_text=key).wait_for(state="attached")
            self.assertEqual(int(p.locator(".view-controls select").input_value()), SavedView.objects.get(name=key).pk)
        self.angle("favorite")
        p.locator("option", has_text="★").wait_for(state="attached")
        self.assertEqual(SavedView.objects.get(favorite=True).name, "front")
        self.assertFalse(Ballot.objects.exists())

    def test_pack_choices(self):
        p = self.page
        self.act("artTab", "design")
        styles = p.evaluate("visibleStyles")
        self.assertEqual(len(styles), 7)
        self.assertNotIn("raff", styles)
        for style in styles:
            self.act("style", style)
            for index in range(20):
                item = p.locator("#cards .graphic").nth(index)
                item.click()
                self.assertEqual(item.get_attribute("aria-pressed"), "true")
                self.assertEqual(p.evaluate("selection.artworkId"), item.locator("img").get_attribute("data-artwork"))
                item.locator("img").evaluate("im=>im.decode()")
            self.save()
            self.assertEqual(Ballot.objects.get().submitted["choice"]["style"], style)
            self.tile(14).click()
