"""Add a round-local application with a shared, replaceable first icon."""

import unicodedata
import uuid

from django.core.exceptions import ValidationError
from django.shortcuts import render

from . import studio


def _identity(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(
        "".join(
            c for c in value if c != "ـ" and unicodedata.category(c) not in {"Mn", "Cf"}
        ).split()
    )


class ApplicationForm(studio.ColorForm):
    ar = studio.title("اسم التطبيق بالعربية")
    en = studio.title("الاسم بالإنجليزية")
    group = studio.title("مجموعة التطبيقات")
    heading = studio.title("عنوان الفكرة الأولى")
    description = studio.description("ماذا يعبّر عنه الرمز؟")
    name = studio.title("اسم الرمز")
    image = studio.ArtworkField("صورة الرمز")
    dark = studio.ArtworkField("الصورة في الوضع الداكن")

    def __init__(self, *args, apps, **kwargs):
        super().__init__(*args, **kwargs)
        self.taken = {
            _identity(app.get(k) or "") for app in apps for k in ("ar", "full", "en")
        }
        for field in ("en", "group", "heading", "description", "name"):
            self.fields[field].required = False
        self.fields["image"].required = True
        self.fields["ar"].widget.attrs["placeholder"] = "مثال: إدارة العقود"
        self.fields["en"].widget.attrs.update(dir="ltr", placeholder="Contracts")
        self.fields["group"].widget.attrs.update(
            list="st-app-groups", placeholder="اختر مجموعة أو اكتب اسمًا جديدًا"
        )
        self.fields["heading"].widget.attrs["placeholder"] = "هوية التطبيق"
        self.fields["name"].widget.attrs["placeholder"] = "اسم الرمز في بطاقة التصويت"

    def clean(self):
        data = super().clean()
        for k in ("ar", "en"):
            if not data.get(k):
                continue
            name = _identity(data[k])
            if not name:
                self.add_error(k, ValidationError("أدخل اسمًا واضحًا للتطبيق."))
            elif name in self.taken:
                self.add_error(k, ValidationError("يوجد تطبيق بهذا الاسم."))
        return data


def _new_app(rr, data):
    ar = data["ar"]
    name = data["name"] or ("رمز " + ar)[:70].strip()
    heading = data["heading"] or "هوية التطبيق"
    meaning = data["description"] or f"يمثّل الرمز تطبيق {ar} على شاشة التطبيقات."
    source = {
        "url": studio._save(data["image"], rr.pk),
        "colors": list(data["colors"]),
        "name": name,
    }
    if data["dark"]:
        source["dark"] = studio._save(data["dark"], rr.pk)
    app = {
        "id": max(74, max(a["id"] for a in rr.catalog["apps"])) + 1,
        "slug": "app_" + uuid.uuid4().hex,
        "customApp": True,
        "ar": ar,
        "full": ar,
        "en": data["en"],
        "group": data["group"] or "تطبيقات مخصّصة",
        "view": [24, 19],
        "f": 1,
        "idea": meaning,
        "ideas": [[heading, meaning, [name, "@app"]]],
        "baseArtwork": source,
        "images": {},
        "size": {},
        "tones": {},
        "native": {},
        "extras": {},
        "repaint": {},
        "customImages": [],
    }
    for key, style in rr.catalog["styles"].items():
        app["native"][key] = [1, 0, name]
        tones = style.get("colors") or source["colors"]
        for field, suffix in (("url", ""), ("dark", "Dark")):
            if field not in source:
                continue
            code = key + suffix
            app["images"][code] = source[field]
            app["size"][code] = 1.15
            app["tones"][code] = list(tones)
            if tones != source["colors"]:
                app["repaint"][code] = list(source["colors"])
    return app


@studio._manager
def application_new(request, rr):
    ctx = studio._context(rr)
    apps = rr.catalog["apps"]
    form = studio._fields(
        request, ApplicationForm, {"colors": "#056563 #56D6A5"}, apps=apps
    )
    if form.is_valid():
        app = _new_app(rr, form.cleaned_data)
        apps.append(app)
        return studio._commit(
            request,
            rr,
            "أُضيف التطبيق. يمكنك الآن تخصيص رموزه وإضافة أفكار أخرى.",
            "studio_app",
            ctx["key"],
            app["id"],
        )
    ctx.update(form=form, groups=sorted({a["group"] for a in apps}))
    return render(request, "studio/new_application.html", ctx)


@studio._manager
def application_edit(request, rr, aid):
    from .removal import _restored

    app = studio._app(rr, aid)
    others = [a for a in rr.catalog["apps"] if a["id"] != aid]
    base = app.get("baseArtwork", {})
    initial = {k: app.get(k, "") for k in ("ar", "en", "group", "full")}
    initial.update(name=base.get("name"), colors=" ".join(base.get("colors", [])))
    form = studio._fields(request, ApplicationForm, initial, apps=others)
    for key in ("heading", "description"):
        form.fields.pop(key)
    form.fields["full"] = studio.title("الاسم الكامل")
    form.initial["full"] = app.get("full") or app["ar"]
    if app.get("customApp"):
        form.fields["image"].required = False
        form.fields["name"].required = True
    else:
        for key in ("image", "dark", "name", "colors"):
            form.fields.pop(key)
    if form.is_valid() and _identity(form.cleaned_data["full"]) in form.taken:
        form.add_error("full", "يوجد تطبيق بهذا الاسم.")
    if form.is_valid():
        data = form.cleaned_data
        app.update({k: data[k] for k in ("ar", "en", "full")})
        app["group"] = data.get("group") or "تطبيقات مخصّصة"
        if app.get("customApp"):
            base.update(name=data["name"], colors=data["colors"])
            for field, dest in (("image", "url"), ("dark", "dark")):
                if data[field]:
                    base[dest] = studio._save(data[field], rr.pk)
            app["ideas"][0][2][0] = base["name"]
            for key, style in rr.catalog["styles"].items():
                if key not in app.get("customImages", []):
                    app = _restored(app, key, style, None)
            rr.catalog["apps"] = [app if a["id"] == aid else a for a in rr.catalog["apps"]]
        return studio._commit(request, rr, "حُفظت بيانات التطبيق.", "design_application", aid)
    ctx = studio._context(rr)
    ctx.update(form=form, edited=app, groups=sorted({a["group"] for a in others}))
    return render(request, "studio/edit_application.html", ctx)
