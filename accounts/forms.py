from io import BytesIO

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import Invitation

ROLES = (
    ("voter", "مصوّت"),
    ("supervisor", "مشرف"),
    ("admin", "مدير"),
)


def role_code(user):
    return "admin" if user.is_superuser else "supervisor" if user.is_staff else "voter"


def set_role(user, value):
    user.is_superuser = value == "admin"
    user.is_staff = value in ("admin", "supervisor")


def check_email(email, exclude=None, *, allow_pending=False):
    clean = email.strip().lower()
    existing = User.objects.filter(email__iexact=clean)
    if exclude is not None:
        existing = existing.exclude(pk=exclude)
    if clean and existing.exists():
        raise ValidationError("البريد الإلكتروني مرتبط بحساب آخر.")
    if clean and not allow_pending and Invitation.pending().filter(email__iexact=clean).exists():
        raise ValidationError("البريد الإلكتروني غير متاح. استخدم رابط الدعوة إن وُجد.")
    return clean


class LoginForm(AuthenticationForm):
    remember = forms.BooleanField(label="تذكّرني لمدة ٣٠ يومًا", required=False)
    error_messages = {
        "invalid_login": "تعذّر تسجيل الدخول. راجع اسم المستخدم وكلمة المرور أو تواصل مع المدير.",
        "inactive": "تعذّر تسجيل الدخول. تواصل مع المدير.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "اسم المستخدم"
        self.fields["username"].widget.attrs.update(autocomplete="username", dir="auto")
        self.fields["password"].label = "كلمة المرور"


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="البريد الإلكتروني", max_length=254)
    first_name = forms.CharField(label="الاسم المعروض", max_length=150)
    field_order = ("first_name", "username", "email", "password1", "password2")

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email", "first_name")

    def __init__(self, *args, invitation=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[
            "username"
        ].help_text = "استخدم أحرفًا أو أرقامًا دون مسافات. يُستخدم هذا الاسم لتسجيل الدخول."
        self.fields["username"].widget.attrs.update(autocomplete="username", dir="auto")
        self.fields["first_name"].widget.attrs.update(autocomplete="name")
        self.fields["email"].widget.attrs.update(autocomplete="email", dir="ltr")
        if invitation is not None:
            self.fields["email"].disabled = True
            self.initial["email"] = invitation.email

    def clean_email(self):
        return check_email(self.cleaned_data["email"], allow_pending=self.fields["email"].disabled)


class CreateMemberForm(SignupForm):
    role = forms.ChoiceField(label="الصلاحية", choices=ROLES, initial="voter")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = False
        self.fields["email"].label = "البريد الإلكتروني (اختياري)"


class UpdateMemberForm(forms.ModelForm):
    role = forms.ChoiceField(label="الصلاحية", choices=ROLES)
    is_active = forms.BooleanField(label="السماح بتسجيل الدخول", required=False)

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "is_active")
        labels = {"first_name": "الاسم", "last_name": "اللقب", "email": "البريد الإلكتروني"}

    def __init__(self, *args, own=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["role"] = role_code(self.instance)
        if own:
            self.fields["role"].disabled = True
            self.fields["is_active"].disabled = True

    def clean_email(self):
        return check_email(self.cleaned_data["email"], self.instance.pk)


class InviteForm(forms.Form):
    email = forms.EmailField(label="بريد المدعو", max_length=254)
    role = forms.ChoiceField(label="الصلاحية", choices=ROLES[:2], initial="voter")
    lifetime = forms.TypedChoiceField(
        label="مدة الصلاحية",
        coerce=int,
        initial=7,
        choices=((1, "يوم واحد"), (3, "٣ أيام"), (7, "أسبوع"), (14, "أسبوعان")),
    )

    def clean_email(self):
        return check_email(self.cleaned_data["email"], allow_pending=True)


class ProfileForm(forms.ModelForm):
    picture = forms.FileField(
        label="صورة الحساب (اختياري)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        help_text="PNG أو JPEG أو WebP حتى ٣ ميغابايت. تُقص الصورة إلى مربّع من المنتصف.",
    )
    remove_picture = forms.BooleanField(label="إزالة الصورة الحالية", required=False)
    current_password = forms.CharField(
        label="كلمة المرور الحالية عند تغيير البريد",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        required=False,
        strip=False,
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")
        labels = {"first_name": "الاسم", "last_name": "اللقب", "email": "البريد الإلكتروني"}

    def clean_email(self):
        return check_email(self.cleaned_data.get("email", ""), self.instance.pk)

    def clean_picture(self):
        upload = self.cleaned_data.get("picture")
        if not upload:
            return None
        if upload.size > 3 * 1024 * 1024:
            raise ValidationError("حجم الصورة يتجاوز ٣ ميغابايت.")
        try:
            with Image.open(upload, formats=("PNG", "JPEG", "WEBP")) as image:
                if image.width * image.height > 16_000_000:
                    raise ValidationError("اختر صورة بدقة لا تتجاوز ١٦ مليون بكسل.")
                resized = ImageOps.fit(
                    ImageOps.exif_transpose(image).convert("RGBA"),
                    (144, 144),
                    method=Image.Resampling.LANCZOS,
                )
                resized.info.clear()
                content = BytesIO()
                resized.save(content, format="PNG")
                return content.getvalue()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
            raise ValidationError("تعذّرت قراءة الصورة. اختر ملف PNG أو JPEG أو WebP صالحًا.")

    def clean(self):
        values = super().clean()
        if "email" in self.changed_data and not self.instance.check_password(
            values.get("current_password", "")
        ):
            self.add_error("current_password", "أدخل كلمة المرور الحالية لتأكيد تغيير البريد.")
        if values.get("picture") and values.get("remove_picture"):
            self.add_error("picture", "اختر رفع صورة أو حذف الصورة الحالية.")
        return values
