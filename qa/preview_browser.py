"""Run with manage.py test qa.preview_browser against an isolated PostgreSQL cluster."""
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import sync_playwright

from ballots.domain import initial
from ballots.models import Ballot, Event, Round
from ballots.tests.test_api import ballot, native
from ballots.tests.test_studio import picture

TAB = '[data-do="personalPreview"]'
GRID = "#launchGrid .app"
VIEWPORTS = (320, 390, 768, 1366, 1920)


@override_settings(SECURE_SSL_REDIRECT=False, CSRF_COOKIE_SECURE=False, SESSION_COOKIE_SECURE=False)
class PreviewBrowser(StaticLiveServerTestCase):
    host = "127.0.0.1"

    @classmethod
    def setUpClass(cls):
        # Route private media through the authenticated Django views.
        with override_settings(MEDIA_URL="/test-media/"):
            super().setUpClass()
        # Sync Playwright owns an event loop on this single, sequential test thread.
        cls.enterClassContext(patch.dict(os.environ, DJANGO_ALLOW_ASYNC_UNSAFE="true"))
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(
            executable_path=shutil.which("chromium") or shutil.which("google-chrome"),
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        media = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media))
        self.user = get_user_model().objects.create(username="participant")
        self.other = get_user_model().objects.create(username="second")
        self.admin = get_user_model().objects.create(username="designer", is_staff=True, is_superuser=True)
        self.rr = Round.objects.create(
            title="جولة هوية التطبيقات", catalog=initial(), status="open", visibility="live"
        )
        self.errors, self.writes = [], []
        self.page = self.new_page(self.user)

    def tearDown(self):
        self.assertEqual(self.errors, [])
        super().tearDown()

    def new_page(self, user, touch=False):
        context = self.browser.new_context(viewport={"width": 1366, "height": 900}, has_touch=touch)
        self.addCleanup(context.close)
        page = context.new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda err: self.errors.append(str(err)))
        page.on("request", lambda r: self.writes.append(r.url) if r.method != "GET" else None)
        return self.login(page, user)

    def login(self, page, user):
        self.client.force_login(user)
        context = page.context
        context.clear_cookies()
        context.add_cookies([dict(
            url=self.live_server_url, name=settings.SESSION_COOKIE_NAME,
            value=self.client.cookies[settings.SESSION_COOKIE_NAME].value,
        )])
        page.goto(self.live_server_url)
        page.locator(GRID).first.wait_for()
        return page

    def act(self, command, value=None):
        selector = f'[data-do="{command}"]'
        if value is not None:
            selector += f'[data-val="{value}"]'
        self.page.locator(selector).first.click()

    def tile(self, app):
        return self.page.locator(f'{GRID}[data-index="{app}"]')

    def image(self, app):
        return self.tile(app).locator("img").get_attribute("src")

    def back(self):
        self.page.locator(".intro [data-do=home]").click()
        self.page.locator(GRID).first.wait_for()

    def save(self):
        self.act("save")
        self.page.locator("#launchGrid").wait_for()

    def discard(self):
        self.page.once("dialog", lambda dlg: dlg.accept())
        self.act("discard")
        self.page.locator(GRID).first.wait_for()

    def choose_ref(self, app, style):
        self.tile(app).click()
        self.act("references")
        self.act("ref", style)

    def submitted(self, app, style, **kwargs):
        return Ballot.objects.create(
            election=self.rr, user=self.user, app=app, revision=1, submitted_at=timezone.now(),
            submitted=ballot(native(self.rr.catalog, app, style)), **kwargs
        )

    def stable(self):
        self.page.evaluate("document.fonts.ready")
        self.page.locator("#launchGrid img[data-render]").first.wait_for(state="detached")
        self.page.evaluate("Promise.all([...document.querySelectorAll('#launchGrid img')].map(i=>i.decode()))")

    def positions(self):
        return self.page.locator(GRID).evaluate_all("""els=>els.map(el=>{
            const r=el.getBoundingClientRect(), g=el.parentElement.getBoundingClientRect();
            return [el.dataset.index,r.x-g.x,r.y-g.y,r.width,r.height]
        })""")

    def test_independent_art_and_model_fallback(self):
        from ballots.artwork.importer import process, scan
        from ballots.design import workspace
        from ballots.tests.test_artwork_archive import delivery

        workspace()
        process(*scan([delivery()]), apply=True)
        cat = workspace().catalog
        cat["apps"] = cat["apps"][:1]
        cat["oldOrder"] = [1]
        self.rr.catalog = cat
        self.rr.save()
        p = self.page
        models = []
        p.on("request", lambda r: models.append(r.url) if r.url.endswith("/model") else None)
        p.reload()
        self.tile(1).click()
        self.assertEqual(p.locator("#stars .rate").count(), 3)
        self.act("artTab", "design")
        self.act("style", "odoo")
        self.assertEqual(p.locator("#cards .graphic").count(), 20)
        p.locator("#cards .graphic").first.click()
        p.locator('[data-key="icon"][data-val="5"]').click()
        self.act("style", "naht")
        p.locator('[data-key="icon"][data-val="2"]').click()
        self.assertEqual(p.locator("#stars .rate").count(), 4)
        self.assertEqual(models, [])
        p.evaluate("""() => {
          const old=HTMLCanvasElement.prototype.getContext;
          HTMLCanvasElement.prototype.getContext=function(kind,...args){
            return kind==='webgl'?null:old.call(this,kind,...args)
          }
        }""")
        self.act("orbit")
        p.locator("#flat").wait_for()
        self.assertTrue(models[0].endswith("/naht/1-0/model"))
        self.assertTrue(p.locator("#flat").get_attribute("src").endswith("/naht/1-0/preview"))
        self.act("close")
        self.act("save")
        self.tile(1).wait_for()
        p.reload()
        self.assertEqual(p.evaluate("saved(1).ratings.icon"),
                         {"discuss/i1/s0/odoo/R01": 5, "discuss/i1/s0/naht/R01": 2})

    def test_intent_and_discard_last_draft(self):
        p = self.page
        self.assertEqual(p.locator(TAB).count(), 0)
        self.tile(1).click()
        p.locator(".graphic[aria-pressed=true]").hover()
        self.act("zoom")
        self.act("close")
        self.back()
        self.act("theme", "odoo")
        self.assertEqual(p.locator(TAB).count(), 0)
        self.assertFalse(self.writes)
        self.tile(1).click()
        p.locator('[data-do=star][data-key=icon][data-val="4"]').click()
        p.locator("#extra summary").click()
        p.locator("#note").fill("ملاحظة")
        self.back()
        p.reload()
        self.assertEqual(p.locator(TAB).count(), 0)
        self.tile(2).click()
        p.locator('[data-do=icon][aria-pressed=true]').click()
        self.back()
        self.assertEqual(p.locator(TAB).get_attribute("aria-pressed"), "false")
        self.act("personalPreview")
        self.assertEqual(p.locator(".neutralIcon").count(), 73)
        self.assertEqual(self.tile(2).locator(".draftDot").count(), 1)
        p.reload()
        self.assertEqual(self.tile(2).locator(".family-odoo:not(.neutralIcon)").count(), 1)
        self.tile(2).click()
        self.discard()
        self.assertEqual(p.locator(TAB).count(), 0)
        self.assertEqual(p.evaluate("prefs.theme"), "odoo")
        self.tile(3).click()
        p.locator('[data-do=icon][aria-pressed=false]').first.click()
        self.back()
        self.act("personalPreview")
        self.assertEqual(self.tile(3).locator(".neutralIcon").count(), 0)

    def test_classic_controls(self):
        p = self.page
        self.assertEqual(p.locator('[data-do=send], #num, [data-do=oldOrder]').count(), 0)
        self.act("theme", "classic")
        order = p.locator('[data-do=compareMode] + [data-do=oldOrder]')
        self.assertEqual(order.inner_text().strip(), "")
        self.assertEqual(p.locator(".legacyLine").count(), 0)
        order.focus()
        p.keyboard.press("Enter")
        self.assertEqual(order.get_attribute("aria-pressed"), "true")
        p.reload()
        self.assertEqual(order.get_attribute("aria-pressed"), "true")
        for width in VIEWPORTS:
            p.set_viewport_size({"width": width, "height": 844})
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
            self.assertTrue(order.is_visible())
            folder = os.getenv("INS_RELEASE_OUTPUT")
            if folder and width in (390, 1366):
                p.screenshot(path=Path(folder, f"classic-{width}.png"), animations="disabled")
        order.click()
        self.assertEqual(order.get_attribute("aria-pressed"), "false")
        self.act("theme", "odoo")
        self.assertFalse(order.count())

    def snapshots(self, stage, total):
        p = self.page
        folder = os.getenv("INS_PREVIEW_OUTPUT")
        for width in VIEWPORTS:
            p.set_viewport_size({"width": width, "height": 844 if width <= 390 else 900})
            for dark in (False, True):
                if p.evaluate("prefs.dark") != dark:
                    self.act("mode")
                self.stable()
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width)
                if total:
                    self.assertTrue(p.locator(TAB).evaluate("""b=>{
                        const r=b.getBoundingClientRect(),s=b.querySelector('span');
                        return r.left>=0&&r.right<=innerWidth&&s.scrollWidth<=s.clientWidth
                    }"""), width)
                    self.assertEqual(p.locator(".neutralIcon").count(), 74-total)
                    self.assertTrue(p.evaluate("""opacity=>[...document.querySelectorAll('#launchGrid .app')].every(b=>{
                        const img=b.querySelector('img'),cs=getComputedStyle(img);
                        const plain=e=>getComputedStyle(e).opacity==='1'&&getComputedStyle(e).filter==='none';
                        return plain(b)&&plain(img.parentNode)&&plain(b.lastElementChild)&&
                            (img.matches('.neutralIcon') ? cs.filter==='grayscale(1)'&&+cs.opacity===opacity&&
                             img.getAttribute('src')===boot.previewSources[b.dataset.index].url : plain(img))
                    })""", .36 if dark else .28))
                if folder and width in (390, 1366):
                    p.mouse.move(0, 0)
                    p.evaluate("scrollTo(0,0); document.querySelector('#toast').hidden=true")
                    mode = 'dark' if dark else 'light'
                    p.screenshot(path=Path(folder, f"{stage}-{width}-{mode}.png"), animations="disabled")
        p.set_viewport_size({"width": 1366, "height": 900})
        self.act("mode")

    def test_acceptance_scene_and_geometry(self):
        p = self.page
        self.snapshots("before", 0)
        self.choose_ref(9, "v1")
        self.save()
        self.act("personalPreview")
        self.snapshots("first", 1)
        self.choose_ref(14, "naht")
        self.save()
        self.choose_ref(8, "nuqta")
        self.act("palette", "custom")
        p.locator('[data-hex="0"]').fill("#E34327")
        self.save()
        self.assertEqual(p.evaluate("saved(8).choice.colors[0]"), "#E34327")
        self.assertEqual(self.image(9), self.rr.catalog["apps"][8]["images"]["v1"])
        self.assertEqual(self.image(14), "/static/thumb/naht/" + self.rr.catalog["apps"][13]["slug"] + ".webp")
        self.snapshots("several", 3)
        self.stable()
        self.assertTrue(self.image(8).startswith("data:image/webp"))
        previous = [self.image(i) for i in (8, 9, 14)]
        positions = self.positions()
        self.choose_ref(3, "odoo")
        self.save()
        self.stable()
        self.assertEqual(p.locator(".neutralIcon").count(), 70)
        self.assertEqual(previous, [self.image(i) for i in (8, 9, 14)])
        self.assertEqual(positions, self.positions())
        self.assertEqual(self.tile(3).locator(".family-odoo").count(), 1)
        for width in VIEWPORTS:
            p.set_viewport_size({"width": width, "height": 900})
            for theme in ("odoo", "classic", "nuqta", "naht"):
                self.act("theme", theme)
                layout = self.positions()
                self.act("personalPreview")
                self.assertEqual(layout, self.positions(), (width, theme))
                self.assertEqual(p.locator(".neutralIcon").count(), 70)
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width)

    def test_switch_revision_failure_and_reload(self):
        p = self.page
        self.tile(9).click()
        self.save()
        self.act("original")
        self.act("theme", "nuqta")
        self.act("personalPreview")
        self.assertEqual(p.locator(".switch").count(), 0)
        p.locator("#search").fill("CRM")
        p.locator("#status").select_option("pending")
        self.tile(8).press("Enter")
        self.assertEqual(p.evaluate("selection.style"), "nuqta")
        self.save()
        self.assertEqual(p.locator("#status").input_value(), "pending")
        self.assertEqual(p.locator("#search").input_value(), "CRM")
        self.act("resetFilters")
        self.assertEqual(p.locator(TAB).get_attribute("aria-pressed"), "true")
        self.act("personalPreview")
        self.assertEqual(p.locator("[data-do=original]").get_attribute("aria-pressed"), "true")
        self.act("mine")
        self.act("personalPreview")
        original = self.image(9)
        self.tile(9).click()
        self.act("style", "v1")
        self.back()
        self.assertNotEqual(self.image(9), original)
        self.tile(9).click(modifiers=["Control"])
        self.assertIn("/naht/", p.locator(".cmpSelected img").get_attribute("src"))
        self.assertIn("/nuqta/", p.locator(".cmpOriginal img").get_attribute("src"))
        p.keyboard.press("Escape")
        self.tile(9).click()
        self.discard()
        self.assertEqual(self.image(9), original)
        second = self.new_page(self.user)
        second.locator(f'{GRID}[data-index="9"]').click()
        second.locator('[data-do=style][data-val=v3]').click()
        second.locator('[data-do=save]').click()
        second.locator(GRID).first.wait_for()
        self.tile(9).click()
        with p.expect_response("**/vote/9/") as response:
            self.act("save")
        self.assertEqual(response.value.status, 409)
        p.locator("#draftState", has_text="نافذة أخرى").wait_for()
        p.reload()
        self.assertEqual(p.evaluate("saved(9).choice.style"), "v3")
        p.route("**/vote/9/", lambda route: route.fulfill(status=400, json={"error": "رفض تجريبي"}))
        self.act("save")
        p.locator("#draftState", has_text="رفض تجريبي").wait_for()
        self.assertEqual(p.evaluate("route"), "vote")
        self.assertEqual(Ballot.objects.get(app=9).submitted["choice"]["style"], "v3")

    def test_comparison_filters_navigation_and_read_only_network(self):
        self.submitted(9, "v1", draft=ballot(native(self.rr.catalog, 9, "nuqta")))
        p = self.page = self.new_page(self.user, touch=True)

        def snapshot():
            manager = Client()
            manager.force_login(self.admin)
            paths = ["results/", "export/all/json/", "export/all/csv/"]
            responses = [manager.get(f"/rounds/{self.rr.pk}/{path}") for path in paths]
            self.assertEqual([r.status_code for r in responses], [200]*3)
            return list(Ballot.objects.values()), list(Event.objects.values()), [r.content for r in responses]

        before = snapshot()
        self.act("theme", "odoo")
        self.act("personalPreview")
        self.assertIn("/v1/", self.image(9))
        self.tile(8).hover()
        self.assertEqual(self.tile(8).locator("img").evaluate("i=>getComputedStyle(i).filter"), "grayscale(1)")
        p.locator("#status").select_option("saved")
        self.assertEqual(p.locator(GRID).count(), 1)
        p.locator("#search").fill("المبيعات")
        for keys in (["Control"], ["Meta"], []):
            if keys:
                self.tile(9).click(modifiers=keys)
            else:
                self.tile(9).press("Control+Enter")
            self.assertIn("/v1/", p.locator(".cmpSelected img").get_attribute("src"))
            self.assertIn("/odoo/", p.locator(".cmpOriginal img").get_attribute("src"))
            self.act("cmpSize", "32")
            p.keyboard.press("Escape")
            self.assertEqual(p.locator("#search").input_value(), "المبيعات")
        p.locator("#search").fill("")
        p.locator("#status").select_option("all")
        p.set_viewport_size({"width": 390, "height": 844})
        p.locator("[data-do=compareMode]").tap()
        self.tile(8).tap()
        self.assertEqual(p.locator(".cmpSelected img").count(), 0)
        p.keyboard.press("Escape")
        self.act("tiles")
        self.assertEqual(p.locator("#launchGrid.bare").count(), 1)
        self.act("tiles")
        self.tile(56).scroll_into_view_if_needed()
        scroll = p.evaluate("scrollY")
        self.tile(56).tap()
        self.back()
        self.assertAlmostEqual(p.evaluate("scrollY"), scroll, delta=2)
        self.act("personalPreview")
        self.assertEqual(before, snapshot())
        self.assertEqual(self.writes, [])
        self.tile(9).tap()
        p.locator("#mobile .primary").tap()
        p.locator('[data-key=style][data-val="3"]').tap()
        self.save()
        self.assertEqual(Ballot.objects.get(app=9).submitted["ratings"]["style"]["nuqta"], 3)

    def test_login_round_and_device_boundaries(self):
        self.submitted(9, "v1")
        p = self.page
        p.reload()
        self.act("personalPreview")
        self.choose_ref(8, "nuqta")
        self.back()
        self.assertEqual(p.locator(".neutralIcon").count(), 72)
        self.assertNotIn("choice", p.evaluate("JSON.stringify(sessionStorage)"))
        other_device = self.new_page(self.user)
        other_device.locator(TAB).click()
        self.assertEqual(other_device.locator(".neutralIcon").count(), 73)
        self.assertEqual(other_device.locator(".family-v1").count(), 1)
        second = Round.objects.create(title="الثانية", catalog=initial(), status="closed")
        p.reload()
        p.locator("#roundSelect").select_option(str(second.pk))
        p.wait_for_url(f"**/?round={second.pk}")
        self.assertFalse(p.locator(TAB).count())
        p.locator("#roundSelect").select_option(str(self.rr.pk))
        p.wait_for_url(f"**/?round={self.rr.pk}")
        self.assertEqual(p.locator(".neutralIcon").count(), 72)
        p.locator("#signout button").click()
        p.wait_for_url("**/accounts/login/")
        self.assertFalse(p.evaluate("Object.keys(sessionStorage).some(k=>k.startsWith('insiyab-preview:'))"))
        self.login(p, self.other)
        self.assertFalse(p.locator(TAB).count())
        self.assertEqual(p.evaluate("boot.mine.length"), 0)
        self.login(p, self.user)
        self.act("personalPreview")
        self.assertEqual(p.locator(".neutralIcon").count(), 73)

    def test_runoff_and_closed_round(self):
        r = self.rr
        r.shortlist = {str(i): [native(r.catalog, i, s) for s in ("v1", "nuqta")] for i in [8, 9]}
        r.save()
        p = self.page
        p.reload()
        self.assertEqual(p.locator(GRID).count(), 2)
        self.assertFalse(p.locator(TAB).count())
        self.tile(9).click()
        self.assertEqual(p.locator("[data-do=finalist]").count(), 2)
        self.assertFalse(p.locator(".strips").is_visible())
        self.act("finalist", 1)
        self.back()
        self.act("personalPreview")
        self.assertFalse(p.locator("[data-do=theme]").count())
        self.assertIn("/nuqta/", self.image(9))
        self.tile(9).click()
        self.save()
        self.tile(9).click()
        self.act("finalist", 0)
        self.back()
        self.assertIn("/v1/", self.image(9))
        self.tile(9).click(modifiers=["Control"])
        for side in ("Original", "Selected"):
            self.assertIn("/nuqta/", p.locator(f".cmp{side} img").get_attribute("src"))
        p.keyboard.press("Escape")
        for app, style in [(8, "naht"), (10, "nuqta")]:
            response = self.client.post(
                reverse("vote", args=[r.pk, app]),
                {"operation": "submit", "revision": 0, "vote": ballot(native(r.catalog, app, style))},
                content_type="application/json"
            )
            self.assertEqual(response.status_code, 400)
        r.status = "closed"
        r.save()
        self.writes.clear()
        p.reload()
        self.assertIn("/nuqta/", self.image(9))
        self.tile(9).click()
        self.assertFalse(p.locator("[data-do=save]").is_visible())
        self.act("finalist", 0)
        self.back()
        self.assertIn("/nuqta/", self.image(9))
        self.assertEqual(self.writes, [])
        r.show_when_closed = False
        r.save()
        self.assertEqual(p.goto(f"{self.live_server_url}/?round={r.pk}").status, 404)
        self.assertFalse(p.locator("#boot").count())

    def test_admin_catalog_upload_and_exclusions(self):
        r = self.rr
        r.status = "draft"
        r.save()
        manager = Client()
        manager.force_login(self.admin)

        def studio(route_name, *args, **values):
            response = manager.post(reverse("studio_"+route_name, args=[r.pk, *args]), {
                "revision": r.updated_at.isoformat(), **values
            })
            self.assertEqual(response.status_code, 302, route_name)
            r.refresh_from_db()

        studio("application_new", ar="العقود", colors="#120055 #667788", image=picture(), dark=picture())
        studio("application_new", ar="تطبيق بلا صورة", colors="#802090", image=picture())
        studio("palettes", name="ملوّن", colors="#432121 #ab0044 #440011")
        studio("style_new", engine="nuqta", name="لؤلؤ", description="مشتق",
               colors="#dcdade #110011", enabled="on")
        derived, = set(r.catalog["styles"]) - set(initial()["styles"])
        studio("app", derived, 14, name="مظلّة", slot="2:0", image=picture(), dark=picture(), colors="#33AA22")
        # V4.1 locks the Odoo original in Studio. Simulate an imported override.
        r.catalog["apps"][8]["images"]["odoo"] = r.catalog["apps"][13]["images"][derived]
        self.submitted(14, derived)
        self.submitted(8, derived)
        r.status = "open"
        r.save()
        p = self.page
        p.reload()
        self.act("personalPreview")
        self.stable()
        self.assertEqual(p.locator("[data-do=theme]").count(), 9)
        self.assertEqual(self.image(9), initial()["apps"][8]["images"]["odoo"])
        self.assertTrue(self.image(8).startswith("data:image/webp"))
        source = r.catalog["apps"][13]["images"]
        self.assertEqual(self.image(14), source[derived])
        self.act("mode")
        self.stable()
        self.assertEqual(self.image(14), source[derived+"Dark"])
        self.assertEqual(self.image(75), r.catalog["apps"][74]["baseArtwork"]["dark"])
        self.assertEqual(Client().get(self.image(75)).status_code, 404)
        p.set_viewport_size({"width": 320, "height": 720})
        self.assertGreaterEqual(p.locator(TAB).bounding_box()["x"], 0)
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        r.status = "closed"
        r.save()
        r.pk = None
        r.status = "open"
        for key, style in r.catalog["styles"].items():
            style["enabled"] = key == "nuqta"
        r.save()
        self.submitted(8, "nuqta")
        missing = r.catalog["apps"][75]["baseArtwork"]["url"]
        p.route("**"+missing, lambda route: route.fulfill(status=404))
        p.goto(f"{self.live_server_url}/?round={r.pk}")
        self.act("personalPreview")
        p.wait_for_selector('img.neutralIcon[src="/static/app/neutral.svg"]')
        self.assertEqual(p.locator("[data-do=theme]").count(), 1)
        self.assertEqual(self.image(76), "/static/app/neutral.svg")
        self.assertEqual(self.image(9), initial()["apps"][8]["images"]["odoo"])
        self.tile(9).click()
        self.assertFalse(p.locator('[data-do=style][data-val=odoo]').count())
        self.assertFalse(p.locator('[data-do=icon][data-val="1"][data-v="0"]').count())
        admin = self.new_page(self.admin)
        admin.set_viewport_size({"width": 390, "height": 844})
        admin.locator("#mobileMenuButton").click()
        self.assertTrue(admin.locator("#sectionMenu").is_visible())
        admin.keyboard.press("Escape")
        admin.set_viewport_size({"width": 1366, "height": 900})
        # matchMedia dispatches the change after resize. Wait for the actual
        # navigation link to move out of the closed dialog and become usable.
        admin.locator('body > #sidebar [data-view="manage"]').wait_for(state="visible")
        self.assertTrue(admin.locator("#mobileMenuButton").is_hidden())

    def capture_release(self, page, name):
        folder = os.getenv("INS_RELEASE_OUTPUT")
        for width in (320, 390, 768, 1366, 1920):
            page.set_viewport_size({"width": width, "height": 844})
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(130)
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),
                            f"{name}, {width}")
            if folder and width in (390, 1366):
                page.screenshot(path=Path(folder, f"{name}-{width}.png"), animations="disabled")

    def test_design_and_sparse_round(self):
        p = self.new_page(self.admin)
        p.goto(self.live_server_url + "/design-system/")
        p.locator(".st-tile").first.wait_for()
        self.capture_release(p, "applications")
        p.get_by_role("link", name="الأنماط", exact=True).first.click()
        p.locator(".design-cards").wait_for()
        self.capture_release(p, "styles")
        p.goto(self.live_server_url + "/manage/?source=work")
        form = p.locator("form.settings").first
        form.locator('[name=title]').fill("اختبار التطبيقات")
        form.locator('[data-apps] [data-all=no]').click()
        for value in ["8", "34"]:
            form.locator(f'[name=apps][value="{value}"]').check()
        form.locator('[value=new]').click()
        p.wait_for_url(self.live_server_url + "/manage/")
        rr = Round.objects.get(title="اختبار التطبيقات")
        p.goto(self.live_server_url + f"/?round={rr.pk}")
        p.locator(GRID).first.wait_for()
        self.assertEqual(p.locator(GRID).count(), 2)
        p.locator('[data-do=theme][data-val=classic]').click()
        p.locator('[data-do=oldOrder]').click()
        self.assertEqual(p.locator(GRID).count(), 2)
        p.locator(GRID).first.click()
        p.locator(".intro").wait_for()

    def test_version_publication(self):
        page = self.new_page(self.admin)
        page.goto(self.live_server_url + "/design-system/styles/")
        page.locator('form[action*="/styles/nuqta/versions/"] button').click()
        page.get_by_role("link", name="إعدادات النمط").first.click()
        page.locator('[name=name]').fill("نقوش")
        page.locator("#st-style button.primary").first.click()
        page.locator('a[href="/design-system/styles/nuqta/versions/"]').first.click()
        page.locator('[value=approve]').click()
        page.locator('[value=publish]').wait_for()
        self.capture_release(page, "edition")
        page.once("dialog", lambda d: d.accept())
        page.locator('[value=publish]').click()
        page.locator('[value=start]').first.wait_for()
        from ballots.design import published
        self.assertEqual(published().style_versions["nuqta"], 2)
        self.assertEqual(published().catalog["styles"]["nuqta"]["name"], "نقوش")

    def test_idea_tab(self):
        p = self.new_page(self.admin)
        p.goto(self.live_server_url + "/design-system/")
        p.locator('.design-tabs a[href*="ideas"]').click()
        p.locator('select[name=app]').select_option("14")
        p.locator(".idea-filters button").click()
        p.wait_for_url("**/ideas/?app=14*")
        self.assertEqual(p.locator(".idea-card").count(), 5)
        self.capture_release(p, "ideas")
        p.locator("#st-search").fill("xyzzy")
        p.locator("#st-none").wait_for()
        p.locator("#st-search").fill("")
        p.locator(".idea-card").first.locator('a[href*="/batch/"]').click()
        self.assertEqual(p.locator('[name=idea]').input_value(), "1")

    def test_persistent_groups(self):
        from ballots.models import Collection, CollectionIcon
        for n, style in [(9, "v1"), (14, "naht"), (8, "nuqta")]:
            self.submitted(n, style)
        p = self.page
        p.reload()
        self.act("personalPreview")
        self.act("saveSelection")
        p.locator('#saveSelection input[name=title]').fill("الهوية الأولى")
        p.locator('#saveSelection [type=submit]').click()
        p.locator('#modal a[href^="/collections/"]').click()
        p.locator("#setGrid button").first.wait_for()
        self.assertEqual(p.locator(".set-muted").count(), 71)
        self.assertEqual(CollectionIcon.objects.count(), 3)
        self.capture_release(p, "collection")
        p.locator("#setGrid button").nth(2).click()
        p.locator("#setStyles").select_option("classic")
        p.locator("#setColors [data-hex]").first.fill("#112233")
        p.locator("#setCommit").click()
        p.locator("#modal").wait_for(state="hidden")
        self.assertEqual(CollectionIcon.objects.count(), 4)
        p.reload()
        p.locator("#setGrid button").nth(2).click()
        self.assertEqual(p.locator("#setColors [data-hex]").first.input_value(), "#112233")
        p.once("dialog", lambda d: d.accept())
        p.locator("#setRemove").click()
        p.locator("#modal").wait_for(state="hidden")
        self.assertEqual(CollectionIcon.objects.count(), 3)
        self.assertEqual(Ballot.objects.count(), 3)
        p.goto(self.live_server_url + "/collections/")
        p.locator('[data-collection=rename]').click()
        p.locator('[name=name]').fill("المبيعات")
        p.locator('[type=submit]').last.click()
        p.get_by_role("heading", name="المبيعات").wait_for()
        p.locator('[data-collection=delete]').click()
        p.locator('[type=submit]').last.click()
        p.locator('.set-empty').wait_for()
        self.assertEqual(Collection.objects.count(), 0)
        self.assertEqual(Ballot.objects.count(), 3)

    def test_unified_sidebar(self):
        p = self.new_page(self.admin)
        items = p.locator("#sectionLinks a")
        names = items.all_text_contents()
        self.assertEqual(len(names), 9)
        p.locator("#sideToggle").click()
        self.assertEqual(p.locator("#sideToggle").get_attribute("aria-expanded"), "false")
        p.locator('#sectionLinks [data-view="design"]').click()
        p.wait_for_url("**/design-system/")
        p.locator("html.side-compact").wait_for()
        self.assertEqual(items.all_text_contents(), names)
        p.locator("#sideToggle").click()
        p.locator(".design-tabs a[href*='ideas']").click()
        p.locator('#sectionLinks [data-view="design"][aria-current=page]').wait_for()
        p.set_viewport_size({"width": 390, "height": 844})
        opener = p.locator("#mobileMenuButton")
        opener.click()
        self.assertEqual(items.all_text_contents(), names)
        self.assertTrue(p.locator("#sectionMenu [data-close-menu]").evaluate("b=>b===document.activeElement"))
        p.keyboard.press("Escape")
        p.wait_for_function("document.activeElement.id==='mobileMenuButton'")
        opener.click()
        p.locator('#sectionLinks [data-view="mine"]').click()
        p.wait_for_url("**/?round=*&page=mine")
        p.locator("#mobileMenuButton").click()
        p.locator('#sectionLinks [data-view="mine"][aria-current=page]').wait_for()
        p.locator('#sectionLinks [data-view="results"]').click()
        p.locator("#sectionMenu").wait_for(state="hidden")
        self.assertEqual(p.locator("#sectionTitle").inner_text(), "النتائج")
        p.locator("#mobileMenuButton").click()
        p.set_viewport_size({"width": 1200, "height": 720})
        p.locator('body > #sidebar [data-view="results"][aria-current=page]').wait_for()
        self.assertEqual(p.locator("#sidebar").count(), 1)
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.locator(".side-profile").click()
        p.locator('.side-profile[aria-current=page]').wait_for()
        self.assertEqual(items.all_text_contents(), names)

    def test_sidebar_preserves_unsaved_draft(self):
        p = self.page
        self.assertFalse(p.locator('#sidebar [data-view="manage"]').count())
        self.tile(9).click()
        p.route("**/vote/9/", lambda route: route.fulfill(status=409, json={"error": "اختبار التعارض"}))
        p.locator("details:has(#note) summary").click()
        p.locator("#note").fill("اختبار المسودة")
        link = p.locator('#sectionLinks [data-view="collections"]')
        link.click()
        p.locator("#toast").filter(has_text="اختبار التعارض").wait_for()
        self.assertEqual(p.locator("#note").input_value(), "اختبار المسودة")
        p.unroute("**/vote/9/")
        link.click()
        p.wait_for_url("**/collections/")
        self.assertEqual(Ballot.objects.get(user=self.user, app=9).draft["note"], "اختبار المسودة")
        p.locator('#sectionLinks [data-view="home"]').click()
        p.locator(GRID).first.wait_for()
        self.assertEqual(p.evaluate("boot.mine[0].draft.note"), "اختبار المسودة")

    @override_settings(INS_SAVED_VIEWS=True, INS_ANGLE_VOTING=True)
    def test_direction_is_not_design_score(self):
        from ballots.angles import policy
        from ballots.artwork.importer import process, scan
        from ballots.design import workspace
        from ballots.tests.test_artwork_archive import delivery

        workspace()
        process(*scan([delivery()]), apply=True)
        self.rr.catalog = workspace().catalog
        self.rr.catalog["apps"] = self.rr.catalog["apps"][:1]
        self.rr.catalog["oldOrder"] = [1]
        self.rr.angle_policy = policy()
        self.rr.save()
        p = self.page
        p.reload()
        self.tile(1).click()
        self.assertEqual(p.locator("#stars .rate").count(), 4)
        self.act("view")
        p.locator(".vthumb img").first.wait_for()
        for axis, value in [("azimuthDeg", "-32"), ("elevationDeg", "37"), ("zoom", "1.15")]:
            field = p.locator(f'[type=number][data-axis="{axis}"]')
            field.fill(value)
            field.press("Tab")
        p.locator("[data-angle=apply]").click()
        p.locator("#preview img[data-view][src]").evaluate("im=>im.decode()")
        self.assertIsNone(p.evaluate("saved(1)"))
        p.locator('[data-key="angle"][data-val="5"]').click()
        self.save()
        self.assertEqual(p.evaluate("saved(1).viewVote.stars"), 5)
        self.assertEqual(p.evaluate("saved(1).viewVote.view.azimuthDeg"), 328)
        self.tile(1).click(modifiers=["Control"])
        p.locator(".cmpSelected img[data-view][src]").evaluate("im=>im.decode()")

    @override_settings(INS_ICON_EDITOR=True)
    def test_editor_import_and_resumption(self):
        p = self.page
        p.goto(self.live_server_url+"/editor/")
        p.locator("#busy").wait_for(state="hidden")
        self.assertTrue(p.evaluate("!!committed && !busy"))
        fixture = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 30 200 150" aria-labelledby="name">
            <title id="name">Two shapes</title><style>.rose{fill:#ab2255}</style>
            <path class="rose" fill-rule="evenodd" d="M10 30C40 30 210 55 210 180L10 180Z M22 90L40 90L22 120Z"/>
            <circle fill="#443388" cx="150" cy="50" r="10"/></svg>"""
        with p.expect_file_chooser() as chooser:
            p.locator("#importSVG").click()
        chooser.value.set_files(dict(name="fixture.svg",mimeType="image/svg+xml",buffer=fixture))
        p.locator("#docName",has_text="fixture").wait_for()
        self.assertTrue(p.evaluate("!!customSVG && vLayers().length===2 && !!Q('[fill-rule=evenodd]',art)"))
        p.evaluate("choose(vLayers().find(x=>Q('path',x)).dataset.l)")
        p.locator('[data-go="mode:add"]:visible').first.click()
        count = p.evaluate("pathCtl.count")
        xy = p.evaluate("""()=>{const t=Q('[data-pathedit=edge][data-idx="1"]');
            const point=t.getPointAtLength(t.getTotalLength()*.5).matrixTransform(t.getScreenCTM());
            return [point.x,point.y]}""")
        p.mouse.click(*xy)
        self.assertEqual(p.evaluate("pathCtl.count"),count+1)
        p.locator("#undo").click()
        p.locator("#redo").click()
        self.assertTrue(p.evaluate("persist()"))
        p.locator("#save").click()
        p.locator("#userName").fill("النسخة الأولى")
        p.locator('[data-go="confirmSave"]').click()
        p.locator("#docName",has_text="النسخة الأولى").wait_for()
        pid = p.evaluate("docId")
        self.assertTrue(pid)
        for width, height in ((320,760),(390,844),(1366,768),(1920,1080)):
            p.set_viewport_size({"width":width,"height":height})
            self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        again = self.new_page(self.user,touch=True)
        again.goto(self.live_server_url+"/editor/?project="+str(pid))
        again.locator("#docName",has_text="النسخة الأولى").wait_for()
        self.assertTrue(again.evaluate("!!customSVG && vLayers().length===2 && !!Q('[fill-rule=evenodd]',art)"))
        self.assertFalse(Ballot.objects.exists())
