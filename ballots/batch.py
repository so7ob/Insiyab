"""Atomic multi-file addition of shared options with optional per-style artwork."""

from pathlib import Path
from tempfile import TemporaryFile
from uuid import uuid4

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.shortcuts import render

from .studio import (
    MAX_COUNT,
    ColorForm,
    _app,
    _commit,
    _context,
    _fields,
    _label_taken,
    _manager,
    _save,
    clean_art,
    ordered_styles,
    title,
)


class MultipleInput(forms.FileInput):
    allow_multiple_selected = True


class ImageList(forms.FileField):
    widget = MultipleInput

    def clean(self, data, initial=None):
        if not data or len(data) > 20:
            raise ValidationError("اختر من رمز واحد إلى ٢٠ رمزًا في الدفعة.")
        return [forms.FileField.clean(self, upload) for upload in data]


class BatchForm(ColorForm):
    idea = forms.ChoiceField(label="الفكرة")
    images = ImageList(
        label="ملفات الرموز",
        widget=MultipleInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,.svg", "class": "art-input"}),
    )

    def __init__(self, *args, app, styles, **kwargs):
        super().__init__(*args, **kwargs)
        self.app = app
        self.styles = styles
        self.fields["idea"].choices = [(i, row[0]) for i, row in enumerate(app["ideas"], 1)]
        self.fields["colors"].required = False

    def clean_colors(self):
        return (
            super().clean_colors()
            if self.cleaned_data["colors"]
            else list(self.initial["colors"].split())
        )

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        files = data["images"]
        row = self.app["ideas"][int(data["idea"]) - 1]
        if len(row) - 2 + len(files) > MAX_COUNT:
            raise ValidationError(
                f"تتسع الفكرة لـ {MAX_COUNT - len(row) + 2} رموز إضافية. اختر فكرة أخرى أو قلّل عدد الملفات."
            )
        if sum(f.size for _, group in self.files.lists() for f in group) > 36 * 1024**2:
            raise ValidationError("يتجاوز مجموع الملفات ٣٦ ميغابايت. قسّمها إلى دفعات أصغر.")
        allowed = {"images"}
        names = set()
        data["rows"] = []
        for i, image in enumerate(files):
            try:
                label = title("اسم الرمز").clean(self.data.get(f"label_{i}", Path(image.name).stem))
            except ValidationError as exc:
                raise ValidationError(
                    f"راجع اسم الرمز رقم {i + 1}. " + " ".join(exc.messages)
                ) from exc
            if label.casefold() in names or _label_taken(self.app, label):
                raise ValidationError(f"اسم الرمز «{label}» مكرّر. استخدم اسمًا مميّزًا لكل رمز.")
            names.add(label.casefold())
            allowed.add(f"dark_{i}")
            overrides = {}
            for k in self.styles:
                field = f"override_{i}_{k}"
                allowed.add(field)
                if self.files.get(field):
                    overrides[k] = self.files[field]
            data["rows"].append((label, image, self.files.get(f"dark_{i}"), overrides))
        if any(
            k not in allowed or (k != "images" and len(self.files.getlist(k)) != 1)
            for k in self.files
        ):
            raise ValidationError("تعذّر ربط أحد الملفات برمزه أو نمطه. أعد اختيار الملفات.")
        return data


def _prepare(data, buffer):
    # Sanitize every upload before writing even one file to the application.
    def add(upload, label):
        try:
            content, ext = clean_art(upload)
        except ValidationError as exc:
            raise ValidationError(
                f"الرمز «{label}» · {upload.name} — " + " ".join(exc.messages)
            ) from exc
        start = buffer.tell()
        buffer.write(content)
        return start, len(content), ext

    return [
        (
            label,
            add(image, label),
            add(dark, label) if dark else None,
            {k: add(upload, label) for k, upload in overrides.items()},
        )
        for label, image, dark, overrides in data["rows"]
    ]


def _save_batch(request, rr, key, app, data, buffer, entries):
    from .studio import bucket
    uploaded = []

    def save(spec):
        start, count, ext = spec
        buffer.seek(start)
        url = _save((buffer.read(count), ext), rr.pk)
        uploaded.append(url)
        return url

    row = app["ideas"][int(data["idea"]) - 1]
    try:
        for label, main, dark, versions in entries:
            token = "user_" + uuid4().hex
            art = {"url": save(main), "colors": data["colors"]}
            if dark:
                art["dark"] = save(dark)
            if versions:
                art["byStyle"] = {
                    k: {"url": save(spec), "colors": data["colors"]} for k, spec in versions.items()
                }
            app.setdefault("extras", {})[token] = art
            row.append([label, token])
        return _commit(
            request,
            rr,
            f"أُضيفت الرموز إلى «{row[0]}» في جميع الأنماط. العدد {len(entries)}.",
            "studio_app",
            key,
            app["id"],
        )
    except Exception:
        for url in uploaded:
            if url.startswith(f"{settings.MEDIA_URL}studio/{bucket(rr.pk)}/"):
                default_storage.delete(url[len(settings.MEDIA_URL) :])
        raise


@_manager
def batch(request, rr, key, aid):
    app = _app(rr, aid)
    ctx = _context(rr, key, app)
    styles = rr.catalog["styles"]
    defaults = {"idea": request.GET.get("idea", "1"), "colors": " ".join(app["tones"][key][:3])}
    form = _fields(request, BatchForm, defaults, app=app, styles=styles)
    if form.is_valid():
        with TemporaryFile() as buffer:
            try:
                entries = _prepare(form.cleaned_data, buffer)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                return _save_batch(request, rr, key, app, form.cleaned_data, buffer, entries)
    if rr.pk == "work":
        from .models import StyleEdition
        ctx["editable_styles"] = set(StyleEdition.objects.filter(state="draft").values_list("key", flat=True))
    ctx.update(form=form, style_list=[(k, st["name"]) for k, st in ordered_styles(styles)])
    return render(request, "studio/batch.html", ctx)
