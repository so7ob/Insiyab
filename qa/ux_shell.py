"""Exercise the application shell across real routes, including the editor."""
import os
from urllib.parse import urlsplit
from pathlib import Path

from django.test import override_settings
from ballots.artwork.importer import process, scan
from ballots.design import workspace
from ballots.models import Ballot, IconProject, Round
from . import preview_browser as qa


class Shell(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def setUp(self):
        super().setUp()
        self.enterContext(override_settings(INS_ICON_EDITOR=True))

    def editor(self, page, query="app=sales&style=v1&slot=n"):
        page.goto(self.live_server_url + "/editor/?" + query)
        page.locator("#busy").wait_for(state="hidden")
        page.locator("#layers .lmain").first.wait_for(state="attached")

    def shot(self, page, name):
        if os.getenv("UX_SHELL_SHOTS"):
            page.evaluate("document.fonts.ready")
            page.evaluate("""async () => {
                const visible = Array.from(document.images).filter(i => {
                    const r = i.getBoundingClientRect();
                    return r.width && r.bottom > 0 && r.top < innerHeight
                });
                await Promise.all(visible.map(i => i.decode()))
            }""")
            page.mouse.move(0,0)
            page.screenshot(path=Path(os.environ["UX_SHELL_SHOTS"], name+".png"),animations="disabled")

    def test_navigation_by_role(self):
        for user in (self.user,self.admin):
            page = self.new_page(user)
            page.set_viewport_size({"width":1366,"height":768})
            links = page.locator("#sectionLinks a")
            expected = [text.strip() for text in links.all_text_contents()]
            self.assertEqual("المستخدمون" in expected,user.is_superuser)
            self.assertIn("محرّر الرموز",expected)
            paths = [("home","/"),("collections","/collections/"),("editor_review","/editor/review/"),
                     ("profile","/accounts/profile/"),("editor","/editor/")]
            if user.is_superuser:
                paths.extend([("design","/design-system/"),("manage","/manage/"),
                              ("users","/accounts/users/"),("invitations","/accounts/invitations/")])
            geometry = None
            for key,path in paths:
                with self.subTest(role=user.username, section=key):
                    page.goto(self.live_server_url+path)
                    page.evaluate("document.fonts.ready")
                    self.assertEqual([text.strip() for text in links.all_text_contents()],expected)
                    self.assertEqual(page.locator("#sidebar").count(),1)
                    current=page.locator("#sidebar [aria-current=page]")
                    self.assertEqual(current.count(),1)
                    if key!="profile":
                        self.assertEqual(current.get_attribute("data-view"),key)
                    icon=page.locator('link[rel=icon]').get_attribute("href")
                    self.assertTrue(urlsplit(icon).path.endswith("insiyab.svg"))
                    self.assertEqual(page.locator(".side-brand img").get_attribute("src"),icon)
                    if key == "editor":
                        self.assertEqual(page.locator("#sideToggle").get_attribute("aria-expanded"),"false")
                        page.locator("#sideToggle").click()
                    bounds=page.locator("#sidebar,.side-head,.side-account,#sectionLinks a").evaluate_all(
                        "a=>a.map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})")
                    if geometry is None:
                        geometry=bounds
                    self.assertEqual(bounds,geometry)
                    if user==self.user and key in ("home","collections","profile","editor_review"):
                        self.shot(page,key)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    page.evaluate("scrollTo(0,document.body.scrollHeight)")
                    self.assertEqual(page.locator(".page-toolbar").bounding_box()["y"],0)

    def test_responsive_editor(self):
        p=self.page
        self.editor(p)
        for w,h in [(1366,768),(1200,720),(1024,768),(961,768),(768,1024),(621,720),(390,844),(320,720),(640,380),(570,360)]:
            p.set_viewport_size(dict(width=w,height=h))
            self.shot(p,"editor-"+str(w))
            with self.subTest(width=w):
                self.assertEqual(p.locator("#sidebar").count(),1)
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                for name in ("#flat","#three","#save","#importSVG","#account","#modeBtn","#sectionTitle"):
                    self.assertTrue(p.locator(name).evaluate("""b=>{
                        const r=b.getBoundingClientRect();
                        return r.width>0 && r.left>=0 && r.right<=innerWidth &&
                         b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
                    }"""),(name,w))
                self.assertGreater(p.locator("#desk").bounding_box()["height"],90)
                if h<=580:
                    self.assertTrue(p.evaluate("""() => {
                        const box = id => document.getElementById(id).getBoundingClientRect();
                        return box('boardwrap').bottom <= box('contextbar').top &&
                            box('boardwrap').top >= box('desk').top;
                    }"""))
                if w<1200:
                    opener=p.locator("#mobileMenuButton")
                    opener.press("Enter")
                    p.locator("#sectionMenu #sidebar").wait_for()
                    self.assertTrue(p.locator("#sectionMenu [data-view=editor][aria-current=page]").is_visible())
                    p.keyboard.press("Escape")
                    p.locator("#mobileMenuButton:focus").wait_for()
                else:
                    self.assertTrue(p.locator("body>#sidebar").is_visible())

    def test_editor_defaults_to_compact_without_overriding_global_preference(self):
        p = self.page
        p.set_viewport_size(dict(width=1366, height=768))
        toggle = p.locator("#sideToggle")
        for preference in ("expanded", "compact"):
            p.evaluate("v=>localStorage.setItem('insiyab-sidebar',v)", preference)
            self.editor(p)
            self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
            self.assertLess(p.locator("#sidebar").bounding_box()["width"], 100)
            toggle.press("Enter")
            self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
            self.assertEqual(p.evaluate("localStorage.getItem('insiyab-sidebar')"), preference)
            p.locator("#sectionLinks [data-view=collections]").click()
            p.wait_for_url("**/collections/")
            self.assertEqual(toggle.get_attribute("aria-expanded"), str(preference=="expanded").lower())
            self.editor(p)
            self.assertEqual(toggle.get_attribute("aria-expanded"), "false")

    def test_pending_editor_navigation(self):
        p=self.page
        p.locator("#sideToggle").click()
        self.editor(p)
        self.assertEqual(p.locator("#sidebar").count(),1)
        self.assertEqual(p.locator("#sideToggle").get_attribute("aria-expanded"),"false")
        p.locator("#modeBtn").click()
        self.assertTrue(p.evaluate("document.documentElement.classList.contains('dark')"))
        self.shot(p,"compact-dark")
        p.route("**/editor/api/",lambda r:r.fulfill(status=503,json={"error":"تعذر الحفظ"}),times=1)
        p.evaluate("""()=>{
            document.querySelector('#layers [data-go^="vis:"]').click();
            document.querySelector('#sectionLinks [data-view=collections]').click()
        }""")
        p.locator("#autosave[data-failed=true]").wait_for()
        self.assertIn("/editor/",p.url)
        self.assertFalse(IconProject.objects.exists())
        self.assertTrue(p.evaluate("dirty && historyBack.length>0"))
        p.locator("#sectionLinks [data-view=collections]").click()
        p.wait_for_url("**/collections/")
        self.assertEqual(IconProject.objects.get().owner,self.user)
        self.assertEqual(p.locator("#sideToggle").get_attribute("aria-expanded"),"false")
        self.assertEqual(p.locator("html").get_attribute("data-mode"),"dark")
        self.assertFalse(Ballot.objects.exists())

    def test_app_identity(self):
        workspace()
        process(*scan([Path("artwork/packs/pos-R01.zip")]),apply=True)
        self.rr.catalog=workspace().catalog
        self.rr.save()
        p=self.page
        p.reload()
        self.assertIn("/naht/native/preview?size=144",self.tile(14).locator("img").get_attribute("src"))
        self.act("theme","odoo")
        self.tile(14).click()
        self.act("artTab","design")
        p.locator("#cards .graphic").nth(6).click()
        chosen=p.locator("#preview img").get_attribute("src")
        self.assertIn("/odoo/2-2/",chosen)
        p.evaluate("scrollTo({top:0,behavior:'instant'})")
        self.shot(p,"ballot")
        with self.subTest(place="card"):
            self.assertEqual(p.locator("#brandMark img").get_attribute("src"),chosen)
        self.act("editIcon")
        p.wait_for_url("**/editor/?**")
        p.locator("#layers .lmain").first.wait_for(state="attached")
        self.assertEqual(p.evaluate("current.source.url"),chosen)
        self.shot(p,"pos-editor")
        quick=p.locator('#quick [data-go="app:pos"] img')
        with self.subTest(place="quick"):
            self.assertEqual(quick.get_attribute("src"),chosen)
        p.locator('[data-go=library]:visible').first.click()
        with self.subTest(place="library"):
            self.assertEqual(p.locator('#catalogTiles [data-go="catalog:pos"] img').get_attribute("src"),chosen)
        self.assertIsNone(Ballot.objects.get().submitted)

    def test_direct_round_and_mobile_menu(self):
        rr = Round.objects.create(title="جولة سابقة", catalog=self.rr.catalog, status="closed",visibility="staff")
        p = self.new_page(self.user,touch=True)
        p.set_viewport_size(dict(width=390,height=844))
        self.editor(p, f"round={rr.pk}&app=sales&style=v1&slot=n")
        p.locator("#mobileMenuButton").tap()
        links = p.locator("#sectionLinks")
        self.shot(p, "drawer")
        self.assertEqual(links.locator("[data-view=home]").get_attribute("href"), f"/?round={rr.pk}")
        self.assertEqual(links.locator("[data-view=winners]").count(),0)
        links.locator("[data-view=editor]").tap()
        p.locator("#docStyle:focus").wait_for()
        p.locator("#mobileMenuButton").tap()
        links.locator("[data-view=home]").tap()
        p.locator(qa.GRID).first.wait_for()
        self.assertEqual(p.locator("#roundSelect").input_value(),str(rr.pk))
        self.assertFalse(IconProject.objects.exists())

    def test_signout_during_save(self):
        p = self.page
        self.editor(p)
        p.evaluate("""() => {
            document.querySelector('#layers [data-go^="vis:"]').click();
            persist();
            document.querySelector('#signout button').click()
        }""")
        p.locator(".ac-brand").wait_for()
        self.assertEqual(p.locator("#sidebar").count(),0)
        self.assertEqual(p.locator(".ac-brand img").get_attribute("src"),
                         p.locator("link[rel=icon]").get_attribute("href"))
        self.assertEqual(IconProject.objects.get().owner,self.user)
        self.assertEqual(sum(url.endswith("/accounts/logout/") for url in self.writes),1)
        self.assertFalse(Ballot.objects.exists())
