"""Compare relative tile geometry using only synthetic fixtures."""
import json
import os
from pathlib import Path
from . import preview_browser as qa
from django.test import override_settings
from ballots.angles import policy
from ballots.artwork.importer import process, scan
from ballots.design import workspace

class Visual(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    @override_settings(INS_SAVED_VIEWS=True, INS_ANGLE_VOTING=True)
    def test_grid(self):
        output = Path(os.environ['UX_SHOTS'])
        output.mkdir(parents=True, exist_ok=True)
        p = self.page
        data = {}
        for w,h in [(320,720),(390,844),(768,1024),(1366,768),(1920,855)]:
            p.set_viewport_size(dict(width=w,height=h))
            for mode in ['light','dark']:
                for tiles in [True,False]:
                    if p.evaluate('prefs.dark') != (mode=='dark'):
                        self.act('mode')
                    if p.evaluate('prefs.tiles') != tiles:
                        self.act('tiles')
                    self.stable()
                    tag = f'{w}-{mode}-{int(tiles)}'
                    data[tag] = self.positions()
                    self.assertEqual(len(data[tag]),74)
                    p.screenshot(path=output/f'grid-{tag}.png',animations='disabled')
        (output/'grid.json').write_text(json.dumps(data))
        workspace()
        process(*scan([Path("artwork/packs/pos-R01.zip")]), apply=True)
        self.rr.catalog = workspace().catalog
        self.rr.angle_policy = policy()
        self.rr.save()
        p.goto(self.live_server_url)
        self.tile(14).wait_for()
        for w,h in [(320,720),(390,844),(1366,768),(1920,855)]:
            p.set_viewport_size(dict(width=w,height=h))
            self.tile(14).click()
            self.act('artTab','design')
            if p.locator('#mobile .primary').is_visible():
                self.act('sheet')
            p.locator("#preview img").first.evaluate("i=>i.decode()")
            p.screenshot(path=output/f'card-{w}.png',animations='disabled')
            self.act('view')
            p.locator('.vthumb img').first.wait_for()
            p.screenshot(path=output/f'angle-{w}.png',animations='disabled')
            p.locator('[data-angle=cancel]').click()
            p.goto(self.live_server_url)
            self.tile(14).wait_for()

    @override_settings(INS_ICON_EDITOR=True)
    def test_other_screens(self):
        output = Path(os.environ['UX_SHOTS'])
        output.mkdir(parents=True, exist_ok=True)
        p = self.page

        def snap(name):
            p.evaluate("document.fonts.ready")
            p.mouse.move(0, 0)
            p.screenshot(path=output/f'{name}.png', animations='disabled')

        p.set_viewport_size(dict(width=1366, height=768))
        p.locator("[data-view=winners]").first.click()
        p.locator(".winHead").wait_for()
        snap("winners")
        p.goto(self.live_server_url + "/editor/?app=sales&style=v1&slot=n")
        p.locator("#layers .lmain").first.wait_for(state="attached")
        p.locator("#busy").wait_for(state="hidden")
        p.set_viewport_size(dict(width=390, height=844))
        p.route("**/editor/api/",lambda r:r.fulfill(status=503,json={"error":"انقطاع تجريبي"}),times=1)
        p.locator('#layers [data-go^="vis:"]').first.evaluate("b=>b.click()")
        p.locator("#autosave",has_text="تعذّر الحفظ").wait_for(state="attached")
        snap("editor-503-390")
        p = self.new_page(self.admin)
        p.set_viewport_size(dict(width=1366, height=768))
        p.goto(self.live_server_url + "/manage/")
        p.locator("article.open").wait_for()
        snap("manage")
        p.goto(self.live_server_url + "/design-system/packs/")
        p.locator("#packSearch").wait_for()
        snap("matrix")
