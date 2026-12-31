from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from ballots.domain import initial
from ballots.models import Round


@override_settings(SECURE_SSL_REDIRECT=False)
class NavigationTests(TestCase):
    def test_admin_links_and_active_sections_without_a_round(self):
        self.assertNotContains(self.client.get("/accounts/login/"), 'id="sidebar"')
        admin = get_user_model().objects.create(username="manager", is_superuser=True, is_staff=True)
        self.client.force_login(admin)
        for url, key in [
            ("/", "home"), ("/collections/", "collections"), ("/accounts/users/", "users"),
            ("/accounts/invitations/", "invitations"), ("/manage/", "manage"),
            ("/design-system/ideas/", "design"), ("/design-system/styles/", "design"),
        ]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'id="sidebar"', count=1)
                self.assertContains(response, 'id="sectionLinks"', count=1)
                self.assertNotContains(response, 'data-view="mine"')
                self.assertRegex(response.content.decode(), f'data-view="{key}"[^>]*aria-current="page"')

    def test_current_round_and_visibility_across_sections(self):
        person = get_user_model().objects.create(username="voter")
        self.client.force_login(person)
        active = Round.objects.create(title="الحالية", status="open", visibility="after", catalog=initial())
        old = Round.objects.create(title="سابقة", status="closed", catalog=initial())
        self.assertNotContains(self.client.get("/"), 'data-view="winners"')
        for url in (f"/?round={old.pk}", "/accounts/profile/", "/collections/"):
            response = self.client.get(url)
            self.assertContains(response, f'href="/?round={old.pk}&amp;page=winners"')
            self.assertNotContains(response, 'data-view="manage"')
        old.show_when_closed = False
        old.save()
        response = self.client.get("/collections/")
        self.assertNotContains(response, 'data-view="winners"')
        self.assertContains(response, f'href="/?round={active.pk}&amp;page=mine"')
        person.is_staff = True
        person.save()
        response = self.client.get("/")
        self.assertContains(response, 'data-view="winners"')
        self.assertNotContains(response, 'data-view="design"')
