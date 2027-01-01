from django.test import override_settings
from ballots.models import IconProject
from . import preview_browser as qa


class Editor(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    sizes = (320, 390, 620, 621, 768, 1366)

    def open_editor(self):
        p = self.page
        p.goto(self.live_server_url + "/editor/?app=sales&style=v1&slot=n")
        p.locator("#layers .lmain").first.wait_for(state="attached")
        p.locator("#busy").wait_for(state="hidden")
        return p

    @override_settings(INS_ICON_EDITOR=True)
    def test_ux04_accessible_save(self):
        p = self.open_editor()
        for width in self.sizes:
            p.set_viewport_size(dict(width=width, height=720))
            save = p.get_by_role("button", name="حفظ باسم", exact=True)
            self.assertEqual(save.count(), 1, width)
            save.press("Enter")
            p.locator("#userName").wait_for()
            p.keyboard.press("Escape")

    @override_settings(INS_ICON_EDITOR=True)
    def test_ux05_retry(self):
        p = self.open_editor()
        for width in self.sizes:
            p.set_viewport_size(dict(width=width, height=720))
            p.route("**/editor/api/", lambda r: r.fulfill(status=503, json={"error":"تعذّر الحفظ"}), times=1)
            with p.expect_response("**/editor/api/") as failed:
                p.locator('#layers [data-go^="vis:"]').first.evaluate("b=>b.click()")
            self.assertEqual(failed.value.status, 503)
            status = p.locator("#autosave", has_text="تعذّر الحفظ")
            status.wait_for(state="attached")
            self.assertTrue(status.is_visible(), width)
            self.assertIn("إعادة المحاولة", status.inner_text())
            state = p.evaluate("[committed,historyBack.length]")
            with p.expect_response("**/editor/api/") as saved:
                status.click()
            self.assertEqual(saved.value.status, 200)
            p.locator("#autosave:not(.pending)").wait_for()
            self.assertEqual(p.evaluate("[committed,historyBack.length]"), state)
            self.assertEqual(IconProject.objects.count(), 1)
            self.assertFalse(p.evaluate("dirty"))
