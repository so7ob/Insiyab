from datetime import timedelta
from hashlib import sha256
from io import BytesIO
from secrets import token_urlsafe

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST
from PIL import Image, ImageDraw

from .forms import (
    ROLES,
    CreateMemberForm,
    InviteForm,
    LoginForm,
    ProfileForm,
    SignupForm,
    UpdateMemberForm,
    role_code,
    set_role,
)
from .guards import managers_only, release_login, reserve, revoke_sessions
from .models import Invitation, Portrait


def _slow_down(request):
    response = render(
        request,
        "registration/info.html",
        {
            "heading": "محاولات متكررة",
            "description": "حاول مجددًا بعد ١٥ دقيقة. يمكنك التواصل مع مدير المنصة إذا استمرت المشكلة.",
        },
        status=429,
    )
    response["Retry-After"] = 900
    return response


class SignIn(auth_views.LoginView):
    authentication_form = LoginForm

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "open_enrollment": settings.INS_REGISTRATION,
        }

    def post(self, request, *args, **kwargs):
        self.keys = reserve(request, "login", request.POST.get("username", ""))
        if not self.keys:
            return _slow_down(request)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        # Serialize the creation of an authenticated session with a manager's
        # decision to deactivate the account or change its privileges.
        verified = form.get_user()
        with transaction.atomic():
            current = User.objects.select_for_update().filter(pk=verified.pk, is_active=True).first()
            if (
                not current
                or current.password != verified.password
                or role_code(current) != role_code(verified)
            ):
                form.add_error(None, form.get_invalid_login_error())
                return self.form_invalid(form)
            response = super().form_valid(form)
            self.request.session.set_expiry(30 * 86400 if form.cleaned_data["remember"] else 0)
            self.request.session.save()
        release_login(self.keys)
        return response


@method_decorator(never_cache, name="dispatch")
class SendReset(auth_views.PasswordResetView):
    email_template_name = "registration/password_reset_email.txt"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "mail_ready": bool(settings.EMAIL_HOST),
        }

    def post(self, request, *args, **kwargs):
        if not settings.EMAIL_HOST:
            return self.get(request, *args, **kwargs)
        if not reserve(request, "reset", request.POST.get("email", ""), limit=3, max_per_origin=25):
            return _slow_down(request)
        return super().post(request, *args, **kwargs)


class ChangePassword(auth_views.PasswordChangeView):
    success_url = reverse_lazy("profile")

    def post(self, request, *args, **kwargs):
        if not reserve(request, "password-change", str(request.user.pk), limit=10):
            return _slow_down(request)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request, "تغيّرت كلمة المرور. استخدم الكلمة الجديدة عند تسجيل الدخول مجددًا."
        )
        return response


@never_cache
@login_required
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST":
        if "email" in form.changed_data and not reserve(request, "profile-email", str(request.user.pk)):
            return _slow_down(request)
        if form.is_valid():
            with transaction.atomic():
                # Only the editable fields change. Never rewrite the password,
                # role or activation state from an older browser tab.
                form.save(commit=False).save(update_fields=("first_name", "last_name", "email"))
                if form.cleaned_data.get("remove_picture"):
                    Portrait.objects.filter(user=request.user).delete()
                elif form.cleaned_data.get("picture"):
                    Portrait.objects.update_or_create(
                        user=request.user, defaults={"png": form.cleaned_data["picture"]}
                    )
            messages.success(request, "حُفظت بيانات حسابك.")
            return redirect("profile")
    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "role_label": dict(ROLES)[role_code(request.user)],
        },
    )


@never_cache
@login_required
def avatar(request):
    payload = Portrait.objects.filter(user=request.user).values_list("png", flat=True).first()
    if payload is None:
        picture = Image.new("RGB", (144, 144), "#ede8ff")
        draw = ImageDraw.Draw(picture)
        draw.ellipse((47, 24, 97, 74), fill="#7556c8")
        draw.rounded_rectangle((23, 82, 121, 155), radius=32, fill="#7556c8")
        buf = BytesIO()
        picture.save(buf, "PNG")
        payload = buf.getvalue()
    return HttpResponse(bytes(payload), content_type="image/png")


def _save_signup(form, grant="voter"):
    account = form.save(commit=False)
    set_role(account, grant)
    try:
        with transaction.atomic():
            account.save()
    except IntegrityError:
        form.add_error("username", "الاسم مستخدم حاليًا. اختر اسمًا آخر.")
        return None
    return account


@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def register(request):
    if not settings.INS_REGISTRATION:
        raise Http404
    if request.user.is_authenticated:
        return redirect("/")
    form = SignupForm(request.POST or None)
    if request.method == "POST":
        if not reserve(request, "register", max_per_origin=12):
            return _slow_down(request)
        if form.is_valid() and _save_signup(form):
            messages.success(request, "حسابك جاهز. سجّل الدخول للبدء بالتصويت.")
            return redirect("login")
    return render(request, "registration/signup.html", {"form": form})


@never_cache
@managers_only
def users(request):
    role = request.GET.get("role", "")
    term = request.GET.get("q", "").replace("\x00", "").strip()[:150]
    qs = User.objects.order_by("-date_joined")
    filters = {
        "admin": Q(is_superuser=True),
        "supervisor": Q(is_superuser=False, is_staff=True),
        "voter": Q(is_staff=False, is_superuser=False),
        "disabled": Q(is_active=False),
    }
    if role in filters:
        qs = qs.filter(filters[role])
    if term:
        qs = qs.filter(
            Q(username__icontains=term)
            | Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(email__icontains=term)
        )
    page = Paginator(qs, 24).get_page(request.GET.get("page"))
    return render(
        request,
        "accounts/users.html",
        {
            "page": page,
            "q": term,
            "role": role,
            "roles": ROLES,
            "open_enrollment": settings.INS_REGISTRATION,
        },
    )


@never_cache
@managers_only
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def create_member(request):
    form = CreateMemberForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if _save_signup(form, form.cleaned_data["role"]):
            messages.success(request, "أُنشئ الحساب. يمكن للمستخدم تسجيل الدخول الآن.")
            return redirect("users")
    return render(request, "accounts/member.html", {"form": form, "heading": "إضافة مستخدم"})


@never_cache
@managers_only
@require_http_methods(["GET", "POST"])
def update_member(request, pk):
    own = request.user.pk == pk
    with transaction.atomic():
        if request.method == "POST":
            # A stale administrative session must not undo a concurrent role change.
            locked = {
                u.pk: u
                for u in User.objects.select_for_update()
                .filter(pk__in=(request.user.pk, pk))
                .order_by("pk")
            }
            current, member = locked.get(request.user.pk), locked.get(pk)
            if not current or not current.is_active or not current.is_superuser or not member:
                raise Http404
        else:
            member = get_object_or_404(User, pk=pk)
        old_role, was_active = role_code(member), member.is_active
        form = UpdateMemberForm(request.POST or None, instance=member, own=own)
        if request.method == "POST" and form.is_valid():
            member = form.save(commit=False)
            set_role(member, form.cleaned_data["role"])
            member.save(
                update_fields=(
                    "first_name",
                    "last_name",
                    "email",
                    "is_staff",
                    "is_superuser",
                    "is_active",
                )
            )
            if old_role != role_code(member) or was_active != member.is_active:
                revoke_sessions(member.pk)
            if not member.is_active or not member.is_superuser:
                now = timezone.now()
                Invitation.objects.filter(
                    created_by=member,
                    accepted_at__isnull=True,
                    revoked_at__isnull=True,
                    expires_at__gt=now,
                ).update(revoked_at=now)
            messages.success(request, "حُفظت بيانات المستخدم.")
            return redirect("users")
    return render(
        request,
        "accounts/member.html",
        {
            "form": form,
            "heading": "تعديل مستخدم",
            "member": member,
            "own": own,
        },
    )


@never_cache
@managers_only
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def set_member_password(request, pk):
    if pk == request.user.pk:
        return redirect("password_change")
    member = get_object_or_404(User, pk=pk)
    form = SetPasswordForm(member, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save(commit=False).save(update_fields=("password",))
        messages.success(request, "حُفظت كلمة المرور الجديدة. أبلغ المستخدم بها في قناة خاصة.")
        return redirect("users")
    return render(
        request,
        "accounts/member.html",
        {
            "form": form,
            "heading": "تعيين كلمة مرور",
            "member": member,
            "password_mode": True,
        },
    )


def _digest(code):
    return sha256(code.encode("utf-8")).hexdigest()


@never_cache
@managers_only
@require_http_methods(["GET", "POST"])
def invitations(request):
    form = InviteForm(request.POST or None)
    url = None
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        code = token_urlsafe(32)
        now = timezone.now()
        with transaction.atomic():
            # Recheck the issuer after any concurrent account change.
            if (
                not User.objects.select_for_update()
                .filter(pk=request.user.pk, is_active=True, is_superuser=True)
                .exists()
            ):
                raise Http404
            # A fresh invite for this address supersedes pending links.
            Invitation.objects.filter(
                email__iexact=values["email"],
                revoked_at__isnull=True,
                accepted_at__isnull=True,
                expires_at__gt=now,
            ).update(revoked_at=now)
            Invitation.objects.create(
                email=values["email"],
                created_by=request.user,
                digest=_digest(code),
                supervisor=values["role"] == "supervisor",
                expires_at=now + timedelta(days=values["lifetime"]),
            )
        url = request.build_absolute_uri(reverse("invite_open", args=(code,)))
        form = InviteForm()
    page = Paginator(Invitation.objects.all(), 20).get_page(request.GET.get("page"))
    return render(request, "accounts/invitations.html", {"form": form, "page": page, "invite_url": url})


@managers_only
@require_POST
def revoke_invitation(request, pk):
    affected = Invitation.objects.filter(
        pk=pk,
        revoked_at__isnull=True,
        accepted_at__isnull=True,
    ).update(revoked_at=timezone.now())
    if affected:
        messages.success(request, "أُلغي رابط الدعوة.")
    return redirect("invitations")


@never_cache
@require_http_methods(["GET"])
def invite_open(request, code):
    if len(code) > 128:
        raise Http404
    # Never render a form at a URL containing the original bearer token.
    digest = _digest(code)
    if Invitation.pending().filter(digest=digest).exists():
        request.session["invite_digest"] = digest
    else:
        # Do not allocate database sessions for arbitrary, invalid links.
        request.session.pop("invite_digest", None)
    return redirect("invite_accept")


@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def invite_accept(request):
    if request.user.is_authenticated:
        return render(request, "registration/invite_signout.html")
    if request.method == "POST" and not reserve(request, "invite", max_per_origin=30):
        return _slow_down(request)
    with transaction.atomic():
        invitation = (
            Invitation.pending()
            .select_for_update(of=("self",))
            .filter(digest=request.session.get("invite_digest"))
            .first()
        )
        if not invitation or invitation.status != "pending":
            request.session.pop("invite_digest", None)
            return render(
                request,
                "registration/info.html",
                {
                    "heading": "الرابط غير متاح",
                    "description": "ربما انتهت الدعوة أو استُخدمت أو أُلغيَت. اطلب رابطًا جديدًا من مدير المنصة.",
                },
                status=410,
            )
        form = SignupForm(request.POST or None, invitation=invitation)
        if request.method == "POST" and form.is_valid():
            member = _save_signup(form, "supervisor" if invitation.supervisor else "voter")
            if member:
                invitation.accepted_by = member
                invitation.accepted_at = timezone.now()
                invitation.save(update_fields=("accepted_by", "accepted_at"))
                request.session.pop("invite_digest", None)
                messages.success(request, "فُعّل حسابك. سجّل الدخول للمتابعة.")
                return redirect("login")
    return render(request, "registration/signup.html", {"form": form, "invitation": invitation})
