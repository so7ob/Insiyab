"""Checks that exercise the combined branch using repository assets."""
from pathlib import Path

from django.test import SimpleTestCase
from ballots.artwork.archive import STYLES
from ballots.artwork.importer import identities, scan
from ballots.domain import initial
from . import preview_browser as qa


class Archive(SimpleTestCase):
    def test_all_identifiers(self):
        packs, report = scan(sorted(Path("artwork/packs").glob("*.zip")))
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["missing"], [])
        self.assertEqual(set(packs), {a["slug"] for a in initial()["apps"]})
        seen = set()
        for slug, pack in packs.items():
            records = pack["index"]
            self.assertEqual(set(records), set(STYLES), slug)
            mapping = identities(records)
            self.assertEqual(len(mapping), sum(map(len, records.values())), slug)
            self.assertFalse(seen.intersection(mapping))
            seen.update(mapping)
            for style, slots in records.items():
                self.assertIn("native", slots)
                for row in slots.values():
                    self.assertTrue(row["id"].startswith(slug + "/"))
                    self.assertIn("/" + style + "/", row["id"])
                    self.assertTrue(any(mapping[row["id"]]))
        self.assertEqual(len(seen), 74 * 7 * 21)


class Keyboard(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def test_reflow_and_touch(self):
        p = self.page = self.new_page(self.user, touch=True)
        self.assertEqual(p.locator("html").get_attribute("dir"), "rtl")
        p.set_viewport_size(dict(width=1366, height=768))
        for state in ("false", "true"):
            p.locator("#sideToggle").press("Enter")
            self.assertEqual(p.locator("#sideToggle").get_attribute("aria-expanded"), state)
            self.assertEqual(self.tile(14).count(), 1)
        for w,h in [(320,720), (390,844), (768,540), (1366,768)]:
            p.set_viewport_size(dict(width=w,height=h))
            p.evaluate("document.documentElement.style.fontSize='200%'")
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), w)
            self.tile(14).tap()
            if p.locator("#mobile .primary").is_visible():
                p.locator("#mobile .primary").tap()
            save = p.locator("[data-do=save]")
            save.focus()
            self.assertTrue(save.evaluate("""b=>{
                const r=b.getBoundingClientRect();
                return r.y>=0 && r.bottom<=innerHeight && r.width>=44 && r.height>=44 &&
                    b.contains(document.elementFromPoint(r.x+r.width/2,r.y+2))
            }"""), (w,save.bounding_box()))
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), w)
            if p.locator(".sheet").is_visible():
                p.keyboard.press("Escape")
            self.back()
        self.assertFalse(self.writes)

    def test_arabic_field_recovery(self):
        p = self.new_page(self.admin)
        p.goto(self.live_server_url + "/manage/?source=work")
        form = p.locator(".settings").first
        form.locator("[name=title]").fill("جولة تجريبية")
        number = form.locator("[name=minimum]")
        number.fill("0")
        form.locator("[value=new]").click()
        self.assertIn("الأدنى", number.evaluate("e=>e.validationMessage"))
        self.assertTrue(number.evaluate("e=>e===document.activeElement"))
        number.fill("3")
        self.assertTrue(number.evaluate("e=>e.validity.valid"))
        p.goto(self.live_server_url + "/accounts/invitations/")
        email = p.locator("input[type=email]").first
        email.fill("invalid")
        email.press("Enter")
        self.assertIn("البريد", email.evaluate("e=>e.validationMessage"))
        email.fill("isolated@example.test")
        self.assertTrue(email.evaluate("e=>e.validity.valid"))

    def test_direct_link_and_conflicting_discard(self):
        from ballots.models import Ballot
        p = self.page
        p.goto(self.live_server_url + f"/?round={self.rr.pk}&app=14")
        with p.expect_response("**/vote/14/"):
            self.act("palette", "mint")
        p.locator("#draftState", has_text="حُفظت المسودة").wait_for()
        second = self.new_page(self.user)
        second.locator(f'{qa.GRID}[data-index="14"]').click()
        second.locator('[data-do=palette][data-val=ember]').click()
        second.locator("#draftState", has_text="حُفظت المسودة").wait_for()
        p.once("dialog", lambda d: d.accept())
        with p.expect_response("**/vote/14/") as conflict:
            self.act("discard")
        self.assertEqual(conflict.value.status,409)
        p.locator("#draftState", has_text="تعذّر التجاهل").wait_for()
        self.assertEqual(Ballot.objects.get().draft["choice"]["palette"], "ember")
        p.reload()
        self.discard()
        self.assertIsNone(Ballot.objects.get().draft)
        self.assertNotIn("app=", p.url)

    def test_save_contrast_and_targets(self):
        p = self.page
        for dark in (False, True):
            if p.evaluate("prefs.dark") != dark:
                self.act("mode")
            self.tile(14).click()
            save = p.locator("[data-do=save]")
            for hover in (False, True):
                if hover:
                    save.hover()
                else:
                    p.mouse.move(0,0)
                save.evaluate("b=>Promise.all(b.getAnimations().map(a=>a.finished))")
                colors = save.evaluate("""b=>[getComputedStyle(b).backgroundColor,
                    getComputedStyle(b).color].map(s=>s.match(/[0-9]+/g).map(Number))""")
                def luminance(rgb):
                    values = [x / 255 for x in rgb]
                    linear = [v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in values]
                    return sum(x*y for x,y in zip(linear, (0.2126,0.7152,0.0722)))
                low, high = sorted(map(luminance,colors))
                self.assertGreaterEqual((high+.05)/(low+.05), 4.5, (dark,hover,colors))
            areas = p.locator("#panel button:visible").evaluate_all("""bs=>bs.filter(b=>
                b.offsetWidth<24 || b.offsetHeight<24).map(b=>b.dataset.do)""")
            self.assertEqual(areas, [])
            self.back()
