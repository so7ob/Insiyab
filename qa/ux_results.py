from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from ballots.design import workspace
from ballots.models import Round
from . import preview_browser as qa


class Results(qa.PreviewBrowser):
    for name in dir(qa.PreviewBrowser):
        if name.startswith("test_"):
            locals()[name] = None

    def test_ux09_winner_explanations(self):
        p = self.page
        p.locator("[data-view=winners]").click()
        p.locator(".winHead").wait_for()
        self.assertIn("لا توجد بطاقات", p.locator(".winHead").inner_text())
        self.submitted(14,"odoo")
        p.reload()
        p.locator(".winHead").wait_for()
        self.assertIn("نصاب", p.locator(".winHead").inner_text())
        self.act("winnerMode","votes")
        self.assertTrue(p.locator('[data-do=winnerInfo][data-val="14"] img').is_visible())
        self.act("winnerMode","approved")
        self.assertIn("لم تعتمد", p.locator(".winHead").inner_text())
        self.rr.visibility = "staff"
        self.rr.save()
        p.reload()
        self.assertFalse(p.locator(".winHead,.metrics").count())
        self.assertEqual(p.evaluate("tally"), None)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"/rounds/{self.rr.pk}/results/").status_code, 403)

    def test_ux12_identification_and_open_round(self):
        rr = Round.objects.create(title="جولة2", catalog=self.rr.catalog)
        self.client.force_login(self.admin)
        response = self.client.get("/manage/")
        self.assertContains(response, f"المعرّف {rr.pk}")
        self.assertContains(response, f'href="#round-{self.rr.pk}"')
        self.assertContains(response, "ظهور الجولة بعد الإغلاق")
        self.assertContains(response, "ظهور النتائج للمصوّتين")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/manage/").status_code, 403)

    def test_ux18_bad_input(self):
        work = workspace()
        self.client.force_login(self.admin)
        answer = self.client.post(reverse("design_packs"), dict(revision=work.updated_at.isoformat(),
            archive=SimpleUploadedFile("broken.zip", b"invalid")))
        self.assertEqual(answer.status_code, 400)
        self.assertIn("اختر ملف ZIP", answer.json()["error"])
        self.assertNotIn("BadZipFile", answer.json()["error"])
        p = self.new_page(self.admin)
        p.goto(self.live_server_url + "/design-system/work/palettes/")
        p.locator("#edit [name=name]").fill("تجربة")
        p.locator("#edit [name=colors]").fill("#112233")
        p.locator("#edit button.primary").click()
        p.locator("#edit .errorlist").wait_for()
        self.assertEqual(p.evaluate("document.activeElement.name"), "colors")
        self.assertEqual(workspace().updated_at, work.updated_at)

    def test_ux19_matrix(self):
        work = workspace()
        p = self.new_page(self.admin)
        p.goto(self.live_server_url + "/design-system/styles/")
        labels = p.locator('.design-cards a[href*="/work/style/"]').evaluate_all(
            "a=>a.filter(e=>e.innerText==='الأيقونات').map(e=>e.ariaLabel)")
        self.assertTrue(labels and all(labels))
        self.assertEqual(len(labels),len(set(labels)))
        p.goto(self.live_server_url + reverse("design_packs"))
        self.assertEqual(p.locator("[data-pack-app]").count(), 74)
        p.locator("#packMissing").check()
        p.locator("#packSearch").fill("pos")
        self.assertEqual(p.locator("[data-pack-app]:visible").count(),1)
        self.assertEqual(workspace().updated_at, work.updated_at)
