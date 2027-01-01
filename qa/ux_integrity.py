from django.test import override_settings
from ballots.angles import policy
from ballots.models import Ballot
from . import preview_browser as qa


class Integrity(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def test_ux14_discard(self):
        p = self.page
        def immediate():
            p.once("dialog", lambda d: d.accept())
            # Same task, before the debounce timer can fire even on a busy runner.
            p.evaluate("""() => {
                document.querySelector('[data-do=palette][data-val=mint]').click();
                document.querySelector('[data-do=discard]').click()
            }""")
            self.tile(14).wait_for()

        self.tile(14).click()
        immediate()
        self.assertFalse(self.writes)
        self.tile(14).click()
        self.save()
        prior = Ballot.objects.get().submitted
        self.tile(14).click()
        immediate()
        self.assertEqual(Ballot.objects.get().revision, 1)
        self.tile(14).click()
        p.evaluate("""() => {
            const send = window.fetch;
            const pause = new Promise(resolve => window.resumeDraft = resolve);
            window.fetch = async (...args) => {
                const response = await send(...args);
                if (args[0].endsWith('/vote/14/') && JSON.parse(args[1].body).operation==='draft')
                    await pause;
                return response
            }
        }""")
        with p.expect_response("**/vote/14/"):
            self.act("palette", "mint")
        p.once("dialog", lambda d: d.accept())
        self.act("discard")
        p.evaluate("window.resumeDraft()")
        self.tile(14).wait_for()
        row = Ballot.objects.get()
        self.assertEqual((row.submitted, row.draft, row.revision), (prior, None, 3))
        self.tile(14).click()
        self.assertEqual(p.evaluate("selection"), prior["choice"])

    @override_settings(INS_ANGLE_VOTING=True, INS_SAVED_VIEWS=True)
    def test_ux15_matching_views(self):
        self.rr.angle_policy = policy()
        self.rr.save()
        p = self.page
        p.reload()
        self.tile(14).click()
        for command in ("side", "front", "diagonal"):
            self.act("view")
            p.locator(".vthumb img").first.wait_for()
            p.locator(f"[data-angle={command}]").click()
            p.locator("[data-angle=apply]").click()
            p.locator("#preview img[data-view][src]").evaluate("im=>im.decode()")
            count = self.writes.count(self.live_server_url + "/views/")
            self.act("zoom")
            images = p.locator("dialog img")
            p.locator("dialog img[data-render]").first.wait_for(state="detached")
            self.assertEqual(images.count(), 5)
            self.assertEqual(images.evaluate_all("""async a=>{
                await Promise.all(a.map(i=>i.decode()));
                return a.filter(i=>i.hasAttribute('data-view')).length
            }"""), 5)
            self.assertEqual(self.writes.count(self.live_server_url + "/views/"), count)
            p.keyboard.press("Escape")
