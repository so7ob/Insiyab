from datetime import timedelta
from io import BytesIO
from secrets import token_urlsafe
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import AttemptWindow, Invitation, Portrait


@override_settings(
    SECURE_SSL_REDIRECT=False,
    CSRF_COOKIE_SECURE=False,
    SESSION_COOKIE_SECURE=False,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    INS_REGISTRATION=False,
    INS_HTTPS=False,
)
class AccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.secret = token_urlsafe(22)
        cls.owner = User.objects.create_superuser("owner", "owner@example.org", cls.secret)
        cls.staff = User.objects.create_user("staff", "staff@example.org", cls.secret, is_staff=True)
        cls.member = User.objects.create_user("voter", "voter@example.org", cls.secret)

    def signup(self, **fields):
        temporary = token_urlsafe(19)
        return {
            "first_name": "مساهم",
            "username": "guest",
            "email": "guest@example.org",
            "password1": temporary,
            "password2": temporary,
            **fields,
        }

    def issue_link(self, **fields):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("invitations"),
            {
                "role": "supervisor",
                "email": "invited@example.org",
                "lifetime": "3",
                **fields,
            },
        )
        url = response.context["invite_url"]
        self.assertTrue(url)
        self.assertContains(response, url)
        self.assertNotContains(self.client.get(reverse("invitations")), url)
        return urlsplit(url).path

    def test_sign_in_requires_csrf_and_uses_local_redirects(self):
        client = Client(enforce_csrf_checks=True)
        data = {
            "username": self.member.username,
            "password": self.secret,
            "next": "https://example.org/",
        }
        page = client.get(reverse("login"))
        self.assertContains(page, "تسجيل الدخول")
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertEqual(client.post(reverse("login"), data).status_code, 403)
        data["csrfmiddlewaretoken"] = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = client.post(reverse("login"), data)
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertTrue(client.session.get_expire_at_browser_close())
        self.assertEqual(client.get(reverse("logout")).status_code, 405)
        self.assertEqual(client.post(reverse("logout")).status_code, 403)
        csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertRedirects(
            client.post(reverse("logout"), {"csrfmiddlewaretoken": csrf}), reverse("login")
        )
        self.assertNotIn("_auth_user_id", client.session)

    def test_remember_and_protected_profile(self):
        self.assertRedirects(
            self.client.get(reverse("profile")), reverse("login") + "?next=" + reverse("profile")
        )
        response = self.client.post(
            reverse("login"),
            {
                "username": self.member.username,
                "password": self.secret,
                "remember": "on",
                "next": reverse("profile"),
            },
        )
        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        self.assertEqual(self.client.session.get_expiry_age(), 30 * 86400)
        self.assertEqual(AttemptWindow.objects.get().count, 0)

    def test_login_limit_shared_by_workers_expires(self):
        data = {"username": self.member.username, "password": token_urlsafe(16)}
        for index in range(8):
            response = Client().post(reverse("login"), data, HTTP_X_REAL_IP=f"10.1.1.{index}")
            self.assertContains(response, "تعذّر تسجيل الدخول")
        data["password"] = self.secret
        blocked = self.client.post(reverse("login"), data)
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked["Retry-After"], "900")
        AttemptWindow.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(reverse("login"), data).status_code, 302)

    def test_signup_requires_enablement_and_forces_voter(self):
        self.assertEqual(self.client.get(reverse("register")).status_code, 404)
        with override_settings(INS_REGISTRATION=True):
            self.assertContains(self.client.get(reverse("login")), reverse("register"))
            self.assertContains(self.client.get(reverse("register")), "إنشاء حساب")
            data = self.signup(role="admin", is_staff="1", is_superuser="1")
            self.assertRedirects(self.client.post(reverse("register"), data), reverse("login"))
            user = User.objects.get(username="guest")
            self.assertTrue(user.check_password(data["password1"]))
            self.assertFalse(user.is_superuser or user.is_staff)
            duplicate = self.client.post(
                reverse("register"), self.signup(username="another", email="GUEST@example.org")
            )
            self.assertContains(duplicate, "البريد الإلكتروني مرتبط بحساب آخر")

    def test_only_manager_can_manage_accounts(self):
        paths = [
            reverse("users"),
            reverse("user_create"),
            reverse("user_edit", args=(self.member.pk,)),
            reverse("user_password", args=(self.member.pk,)),
            reverse("invitations"),
            reverse("invite_revoke", args=(1,)),
        ]
        for role in [self.member, self.staff]:
            self.client.force_login(role)
            for path in paths:
                with self.subTest(path=path, username=role.username):
                    self.assertEqual(self.client.get(path).status_code, 403)
                    self.assertEqual(self.client.post(path, {"role": "admin"}).status_code, 403)
        self.assertFalse(User.objects.get(pk=self.member.pk).is_superuser)

    def test_manager_create_find_edit_disable_and_set_password(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("user_create")), "إضافة مستخدم")
        data = self.signup(role="supervisor")
        self.assertRedirects(self.client.post(reverse("user_create"), data), reverse("users"))
        user = User.objects.get(username="guest")
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        filtered = self.client.get(reverse("users"), {"role": "supervisor", "q": "guest"})
        self.assertContains(filtered, "guest@example.org")
        self.assertNotContains(filtered, self.member.email)
        edit = reverse("user_edit", args=(user.pk,))
        self.assertContains(self.client.get(edit), "تعديل مستخدم")
        self.assertRedirects(
            self.client.post(edit, {"role": "voter", "email": user.email}), reverse("users")
        )
        user.refresh_from_db()
        self.assertFalse(user.is_staff or user.is_active or user.is_superuser)
        self.assertFalse(Client().login(username=user.username, password=data["password1"]))
        self.assertRedirects(
            self.client.post(edit, {"role": "voter", "is_active": "on"}), reverse("users")
        )
        url = reverse("user_password", args=(user.pk,))
        self.assertContains(self.client.get(url), "تعيين كلمة مرور")
        new = token_urlsafe(19)
        self.assertRedirects(
            self.client.post(url, {"new_password1": new, "new_password2": new}), reverse("users")
        )
        self.assertTrue(Client().login(username=user.username, password=new))
        self.assertFalse(Client().login(username=user.username, password=data["password1"]))

    def test_manager_cannot_downgrade_or_disable_own_account(self):
        self.client.force_login(self.owner)
        url = reverse("user_edit", args=(self.owner.pk,))
        self.assertRedirects(
            self.client.post(url, {"role": "voter", "email": self.owner.email}), reverse("users")
        )
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.is_active and self.owner.is_staff and self.owner.is_superuser)
        self.assertRedirects(
            self.client.get(reverse("user_password", args=(self.owner.pk,))), reverse("password_change")
        )

    def test_profile_email_needs_password_and_cannot_elevate_role(self):
        self.client.force_login(self.member)
        data = {"first_name": "نور", "email": "new@example.org", "role": "admin", "is_superuser": "on"}
        response = self.client.post(reverse("profile"), data)
        self.assertContains(response, "لتأكيد تغيير البريد")
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "voter@example.org")
        self.assertRedirects(
            self.client.post(reverse("profile"), {**data, "current_password": self.secret}),
            reverse("profile"),
        )
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, data["email"])
        self.assertEqual(self.member.first_name, "نور")
        self.assertFalse(self.member.is_superuser or self.member.is_staff)

    def test_private_avatar_reencodes_and_can_be_removed(self):
        self.client.force_login(self.member)
        link = reverse("avatar")
        original = self.client.get(link).content
        data = {"email": self.member.email}
        invalid = SimpleUploadedFile("image.png", b"<svg>x</svg>", "image/png")
        self.assertContains(
            self.client.post(reverse("profile"), {**data, "picture": invalid}), "تعذّرت قراءة الصورة"
        )
        tmp = BytesIO()
        Image.new("RGB", (40, 55), "blue").save(tmp, "JPEG")
        upload = SimpleUploadedFile("image.jpg", tmp.getvalue(), "image/jpeg")
        self.assertRedirects(
            self.client.post(reverse("profile"), {**data, "picture": upload}), reverse("profile")
        )
        response = self.client.get(link)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertNotEqual(original, response.content)
        self.assertEqual(Image.open(BytesIO(response.content)).size, (144, 144))
        other = Client()
        other.force_login(self.staff)
        self.assertEqual(other.get(link).content, original)
        self.assertRedirects(
            self.client.post(reverse("profile"), {**data, "remove_picture": "on"}), reverse("profile")
        )
        self.assertFalse(Portrait.objects.exists())

    def test_change_password_validation_and_current_session(self):
        self.client.force_login(self.member)
        url = reverse("password_change")
        data = {"old_password": self.secret, "new_password1": "abc", "new_password2": "abc"}
        self.assertIn("new_password2", self.client.post(url, data).context["form"].errors)
        new = token_urlsafe(19)
        data.update(new_password1=new, new_password2=new)
        self.assertRedirects(self.client.post(url, data), reverse("profile"))
        self.assertEqual(self.client.session["_auth_user_id"], str(self.member.pk))
        self.assertTrue(Client().login(username=self.member.username, password=new))

    def test_invitation_bound_to_email_and_role_single_use(self):
        path = self.issue_link()
        invite = Invitation.objects.get()
        self.assertNotIn(path.split("/")[-2], invite.digest)
        guest = Client()
        self.assertRedirects(guest.get(path), reverse("invite_accept"))
        self.assertContains(guest.get(reverse("invite_accept")), invite.email)
        data = self.signup(role="admin", email="different@example.org")
        self.assertRedirects(guest.post(reverse("invite_accept"), data), reverse("login"))
        member = User.objects.get(username="guest")
        self.assertEqual(member.email, invite.email)
        self.assertTrue(member.is_staff)
        self.assertFalse(member.is_superuser)
        invite.refresh_from_db()
        self.assertEqual(invite.status, "used")
        self.assertEqual(invite.accepted_by, member)
        self.assertEqual(Client().get(path, follow=True).status_code, 410)

    def test_invite_revocation_expiry_and_supersession(self):
        old = self.issue_link()
        active = self.issue_link()
        invitation = Invitation.objects.first()
        self.assertEqual(Client().get(old, follow=True).status_code, 410)
        revoke = reverse("invite_revoke", args=(invitation.pk,))
        self.assertEqual(self.client.get(revoke).status_code, 405)
        self.assertRedirects(self.client.post(revoke), reverse("invitations"))
        self.assertEqual(Client().get(active, follow=True).status_code, 410)
        expired = self.issue_link()
        Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(Client().get(expired, follow=True).status_code, 410)
        self.assertEqual(
            Client().get(reverse("invite_open", args=("bad",)), follow=True).status_code, 410
        )

    def test_cannot_invite_admin(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("invitations"), {"email": "test@example.org", "role": "admin", "lifetime": "1"}
        )
        self.assertIn("role", response.context["form"].errors)
        self.assertFalse(Invitation.objects.exists())

    @override_settings(EMAIL_HOST="")
    def test_reset_disabled_without_smtp(self):
        link = reverse("password_reset")
        self.assertContains(self.client.get(link), "خدمة البريد غير مفعّلة")
        self.assertContains(
            self.client.post(link, {"email": self.member.email}), "خدمة البريد غير مفعّلة"
        )
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(
        EMAIL_HOST="example.org", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_password_reset_no_enumeration_one_use(self):
        url = reverse("password_reset")
        destination = reverse("password_reset_done")
        self.assertRedirects(self.client.post(url, {"email": "missing@example.org"}), destination)
        self.assertEqual(len(mail.outbox), 0)
        self.assertRedirects(self.client.post(url, {"email": self.member.email}), destination)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.member.email])
        path = next(
            urlsplit(line).path for line in mail.outbox[0].body.splitlines() if line.startswith("http")
        )
        confirm = self.client.get(path)
        self.assertContains(self.client.get(confirm.url), "اختر كلمة مرور جديدة")
        new = token_urlsafe(22)
        response = self.client.post(confirm.url, {"new_password1": new, "new_password2": new})
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.assertContains(Client().get(path), "انتهت صلاحية الرابط")
        self.assertTrue(Client().login(username=self.member.username, password=new))

    def test_suspension_ends_existing_sessions_even_after_reactivation(self):
        self.client.force_login(self.owner)
        protected = reverse("profile")
        visitor = Client()
        visitor.force_login(self.staff)
        browsers = [Client(), Client()]
        for browser in browsers:
            response = browser.post(
                reverse("login"),
                {
                    "username": self.member.username,
                    "password": self.secret,
                    "remember": "on",
                },
            )
            self.assertEqual(response.status_code, 302)
            self.assertEqual(browser.get(protected).status_code, 200)
        edit = reverse("user_edit", args=[self.member.pk])
        self.assertRedirects(self.client.post(edit, {"role": "voter"}), reverse("users"))
        self.assertRedirects(
            self.client.post(edit, {"role": "voter", "is_active": "on"}), reverse("users")
        )
        for browser in browsers:
            self.assertEqual(browser.get(protected).status_code, 302)
        self.assertEqual(visitor.get(protected).status_code, 200)
        self.assertTrue(browsers[0].login(username=self.member.username, password=self.secret))

    def test_privilege_change_requires_fresh_login_and_voids_pending_invites(self):
        invite = self.issue_link()
        guest = Client()
        self.assertRedirects(guest.get(invite), reverse("invite_accept"))
        second = User.objects.create_superuser("additional", "second@example.org", self.secret)
        manager = Client()
        manager.force_login(second)
        edit = reverse("user_edit", args=[self.owner.pk])
        self.assertRedirects(
            manager.post(edit, {"role": "supervisor", "is_active": "on"}), reverse("users")
        )
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.assertEqual(Invitation.objects.get().status, "revoked")
        self.assertRedirects(manager.post(edit, {"role": "admin", "is_active": "on"}), reverse("users"))
        self.assertEqual(guest.post(reverse("invite_accept"), self.signup()).status_code, 410)
        self.assertEqual(Client().get(invite, follow=True).status_code, 410)
        self.assertFalse(User.objects.filter(username="guest").exists())

    def test_invitation_rechecks_issuer_and_invalid_token_does_not_create_session(self):
        path = self.issue_link()
        guest = Client()
        self.assertRedirects(guest.get(path), reverse("invite_accept"))
        User.objects.filter(pk=self.owner.pk).update(is_active=False)
        self.assertEqual(guest.post(reverse("invite_accept"), self.signup()).status_code, 410)
        count = Session.objects.count()
        for link in [path, reverse("invite_open", args=["not-an-invitation"])]:
            client = Client()
            self.assertEqual(client.get(link, follow=True).status_code, 410)
            self.assertNotIn(settings.SESSION_COOKIE_NAME, client.cookies)
        self.assertEqual(Session.objects.count(), count)

    @override_settings(INS_REGISTRATION=True)
    def test_invite_reserves_email_until_revocation(self):
        self.issue_link()
        email = "invited@example.org"
        guest = Client()
        data = self.signup(email=email.upper())
        self.assertIn("email", guest.post(reverse("register"), data).context["form"].errors)
        voter = Client()
        voter.force_login(self.member)
        change = voter.post(reverse("profile"), {"email": email, "current_password": self.secret})
        self.assertIn("email", change.context["form"].errors)
        self.assertRedirects(
            self.client.post(reverse("invite_revoke", args=[Invitation.objects.get().pk])),
            reverse("invitations"),
        )
        self.assertRedirects(guest.post(reverse("register"), data), reverse("login"))
