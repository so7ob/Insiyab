from ballots.models import Ballot
from . import preview_browser as qa


class Navigation(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def test_ux06_display(self):
        p = self.page
        self.submitted(1, "odoo")
        p.reload()
        self.assertEqual(p.locator(qa.TAB).inner_text(), "اختياراتي فقط")
        self.assertEqual(p.locator(".launchActions .switch button").all_inner_texts(),
                         ["مع اختياراتي", "أصول النمط"])
        self.act("personalPreview")
        self.assertIn("الرمادي", p.locator("main").inner_text())
        self.assertEqual(p.locator(".neutralIcon").count(), 73)
        self.assertFalse(self.writes)

    def test_ux07_saved_and_draft(self):
        row = self.submitted(1, "odoo")
        row.draft = row.submitted
        row.draft["ratings"]["style"] = {}
        row.save()
        p = self.page
        p.reload()
        self.assertIn("تعديل", p.locator(".progressBox").inner_text())
        self.assertIn("مسودة", self.tile(1).get_attribute("aria-label"))
        p.locator("[data-view=mine]").click()
        self.assertIn("لم يُقيّم", p.locator(".miniStars").inner_text())

    def test_ux10_history_and_filter(self):
        p = self.page
        self.submitted(1, "v1")
        p.goto(self.live_server_url + "/collections/")
        p.locator("#sectionLinks [data-view=home]").click()
        self.act("original")
        p.locator("#search").fill("POS")
        p.locator("#status").select_option("pending")
        self.tile(14).click()
        self.act("palette","ember")
        p.go_back()
        self.tile(14).wait_for()
        self.assertEqual(p.locator("#search").input_value(), "POS")
        self.assertTrue(self.tile(14).evaluate("e=>document.activeElement===e"))
        self.assertEqual(Ballot.objects.get(app=14).draft["choice"]["palette"], "ember")
        p.go_forward()
        p.locator("#stars").wait_for()
        self.assertEqual(p.evaluate("selection.palette"), "ember")
        self.save()
        self.assertEqual(p.locator("#status").input_value(), "pending")
        self.assertEqual(p.locator("[data-do=original]").get_attribute("aria-pressed"), "true")
        self.assertIn("أكملت", p.locator(".none").inner_text())
        p.reload()
        self.assertEqual(p.locator("#search").input_value(), "POS")
        self.act("resetFilters")
        self.assertEqual(p.locator(qa.GRID).count(), 74)

    def test_ux11_comparison(self):
        p = self.page
        self.submitted(9,"odoo")
        p.reload()
        self.tile(9).click(modifiers=["Meta"])
        for size in (32,72):
            self.act("cmpSize",str(size))
            left,right = p.locator(".cmpStage img").evaluate_all(
                "a=>a.map(i=>[i.width,i.height,i.getBoundingClientRect().x])")
            self.assertEqual(left[:2], [size,size])
            self.assertEqual(right[:2], [size,size])
            self.assertLessEqual(abs(left[2]-right[2]), 200)
        p.keyboard.press("Escape")
        self.assertFalse(self.writes)
