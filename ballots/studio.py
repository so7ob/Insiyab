"""Design system and legacy draft editor. Identifiers/slot order never change after publication."""

import io
import math
import re
import uuid
import warnings
from functools import wraps
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import DesignEvent, Event, Round

ENGINES = ("odoo", "classic", "nuqta", "raff", "tadakhul", "v1", "v3", "naht")
PROTECTED = {"odoo", "naht"}
MAX_SIZE = 5 * 1024 * 1024
COLOR = re.compile(r"#[\da-fA-F]{6}", re.ASCII)
SVG_NS = "http://www.w3.org/2000/svg"
SVG_TAGS = {
    "svg",
    "g",
    "path",
    "rect",
    "circle",
    "ellipse",
    "polygon",
    "polyline",
    "line",
    "defs",
    "linearGradient",
    "radialGradient",
    "stop",
    "title",
    "desc",
}
SVG_ATTRS = set(
    "viewBox width height x y x1 y1 x2 y2 cx cy rx ry r fx fy fr d points "
    "fill fill-opacity opacity fill-rule stroke stroke-width stroke-opacity "
    "stroke-linecap stroke-linejoin stroke-miterlimit stroke-dasharray "
    "stroke-dashoffset transform id gradientUnits gradientTransform offset "
    "stop-color stop-opacity spreadMethod preserveAspectRatio vector-effect "
    "color color-interpolation paint-order version".split()
)
SVG_BAD = (
    "ملف SVG غير مدعوم. استخدم مسارات وأشكالًا وتدرّجات بسيطة بلا روابط أو نصوص برمجية، أو ارفع PNG."
)
MAX_COUNT = 50


def _safe_svg(data):
    """Accept a small declarative SVG subset. Rebuild instead of serving any original markup."""
    if len(data) > 1024 * 1024:
        raise ValidationError("الحد الأقصى لملف SVG هو ١ ميغابايت.")
    try:
        src = fromstring(data, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        if src.tag not in ("svg", "{" + SVG_NS + "}svg"):
            raise ValidationError(SVG_BAD)
        if src.get("viewBox"):
            box = [float(v) for v in re.split(r"[\s,]+", src.get("viewBox").strip())]
        else:
            box = [0, 0] + [float(src.get(k, "").removesuffix("px")) for k in ("width", "height")]
        if (
            len(box) != 4
            or not all(math.isfinite(x) and abs(x) <= 100000 for x in box)
            or min(box[2:]) < 1
        ):
            raise ValidationError("أضف viewBox صالحًا إلى ملف SVG.")
        count = 0
        drawable = False
        gradients, refs = set(), set()

        def clean(node, depth):
            nonlocal count, drawable
            tag = node.tag.removeprefix("{" + SVG_NS + "}")
            count += 1
            if tag not in SVG_TAGS or count > 1800 or depth > 16 or (depth and tag == "svg"):
                raise ValidationError(SVG_BAD)
            target = ET.Element(tag)
            if tag not in {
                "svg",
                "g",
                "defs",
                "title",
                "desc",
                "linearGradient",
                "radialGradient",
                "stop",
            }:
                drawable = True
            if tag in ("linearGradient", "radialGradient"):
                gradients.add(node.get("id"))
            for k, raw in node.items():
                value = raw.strip()
                if k not in SVG_ATTRS or len(value) > 131072:
                    raise ValidationError(SVG_BAD)
                if k == "id":
                    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.:-]{0,127}", value):
                        raise ValidationError(SVG_BAD)
                elif k in {"stroke", "fill", "stop-color", "color"}:
                    ref = re.fullmatch(r"url\(#([a-zA-Z_][a-zA-Z0-9_.:-]{0,127})\)", value)
                    if ref:
                        refs.add(ref.group(1))
                    elif not re.fullmatch(
                        r"#[a-fA-F0-9]{3,8}|[a-zA-Z]+|(?:rgb|rgba|hsl|hsla)\([0-9.% ,+-]+\)",
                        value,
                    ):
                        raise ValidationError(SVG_BAD)
                elif not re.fullmatch(r"[a-zA-Z0-9,._+% ()-]*", value) or "url" in value.lower():
                    raise ValidationError(SVG_BAD)
                target.set(k, value)
            for child in node:
                target.append(clean(child, depth + 1))
            return target

        root = clean(src, 0)
        if not drawable or not refs.issubset(gradients):
            raise ValidationError(SVG_BAD)
        root.set("xmlns", SVG_NS)
        root.set("viewBox", " ".join(str(x) for x in box))
        root.set("width", str(max(1, round(1024 * box[2] / max(box[2:])))))
        root.set("height", str(max(1, round(1024 * box[3] / max(box[2:])))))
        return ET.tostring(root, encoding="utf-8"), "svg"
    except (
        DefusedXmlException,
        ET.ParseError,
        ValueError,
        OverflowError,
        LookupError,
    ) as exc:
        raise ValidationError(SVG_BAD) from exc


def clean_art(upload):
    if upload.size > MAX_SIZE:
        raise ValidationError("يتجاوز الملف الحد المسموح به، وهو ٥ ميغابايت.")
    data = upload.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise ValidationError("الملف كبير جدًا.")
    if upload.name.lower().endswith(".svg"):
        return _safe_svg(data)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as im:
                if min(im.size) < 16 or max(im.size) > 4096 or getattr(im, "is_animated", False):
                    raise ValidationError("استخدم صورة ثابتة يتراوح كل بُعد فيها بين ١٦ و٤٠٩٦ بكسل.")
                im.load()
                image = ImageOps.exif_transpose(im).convert("RGBA")
                if not image.getbbox():
                    raise ValidationError("الصورة شفافة بالكامل.")
                image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                image.info.clear()
                buf = io.BytesIO()
                image.save(buf, "PNG")
                return buf.getvalue(), "png"
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        OverflowError,
        ValueError,
    ) as exc:
        raise ValidationError("تعذّرت قراءة الصورة. ارفع PNG أو WebP أو JPEG أو SVG بسيطًا.") from exc


def bucket(rid):
    return 9223372036854775807 if rid == "work" else rid


def _save(art, rid):
    rid = bucket(rid)
    data, ext = art
    path = default_storage.save(f"studio/{rid}/{uuid.uuid4().hex}.{ext}", ContentFile(data))
    return default_storage.url(path)


def _text(value):
    if re.search(r"""[<>&"'\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069]""", value):
        raise ValidationError(
            "استخدم نصًا عاديًا دون أقواس زاوية أو علامات اقتباس أو علامة العطف اللاتينية."
        )


def title(label):
    return forms.CharField(label=label, max_length=70, validators=[_text])


def description(label):
    return forms.CharField(
        label=label,
        max_length=350,
        validators=[_text],
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class ArtworkField(forms.FileField):
    def __init__(self, label):
        super().__init__(
            label=label,
            required=False,
            widget=forms.FileInput(
                attrs={"accept": ".jpg,.jpeg,.webp,.png,.svg", "class": "art-input"}
            ),
        )

    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        return clean_art(upload) if upload else None


class ColorForm(forms.Form):
    colors = forms.CharField(
        label="الألوان",
        max_length=90,
        widget=forms.TextInput(
            attrs={"dir": "ltr", "spellcheck": "false", "class": "colors-input"}
        ),
    )

    def clean_colors(self):
        values = [c.upper() for c in re.split(r"[,،\s]+", self.cleaned_data["colors"])]
        if not 1 <= len(values) <= 6 or not all(COLOR.fullmatch(c) for c in values):
            raise ValidationError("أدخل من لون واحد إلى ستة ألوان بصيغة HEX مثل ‎#6547BC.")
        return values


class StyleForm(ColorForm):
    name = title("اسم النمط")
    description = description("فلسفة النمط")
    engine = forms.ChoiceField(label="أساس الرسم")
    enabled = forms.BooleanField(required=False, label="إظهار النمط في شريط التصويت")

    def __init__(self, *args, key, styles, **kwargs):
        super().__init__(*args, **kwargs)
        self.key, self.styles = key, styles
        self.fields["engine"].choices = [(k, styles[k]["name"]) for k in ENGINES if k in styles]
        if key:
            self.fields["engine"].disabled = True
        if key in ENGINES:
            self.fields.pop("colors")
        if key == "odoo":
            self.fields["enabled"].disabled = True

    def clean_enabled(self):
        enabled = self.cleaned_data["enabled"]
        if not enabled and not any(s["enabled"] for k, s in self.styles.items() if k != self.key):
            raise ValidationError("اختر نمطًا آخر للمشاركة قبل إخفاء هذا النمط.")
        return enabled

    def clean_name(self):
        name = self.cleaned_data["name"]
        if any(
            st["name"].casefold() == name.casefold()
            for key, st in self.styles.items()
            if key != self.key
        ):
            raise ValidationError("يوجد نمط بهذا الاسم.")
        return name


class PaletteForm(ColorForm):
    name = title("اسم لوحة الألوان")

    def clean_colors(self):
        values = super().clean_colors()
        if len(values) != 3:
            raise ValidationError("تتكوّن اللوحة من ثلاثة ألوان.")
        return values


class IdeaForm(forms.Form):
    name = title("عنوان الفكرة")
    description = description("المعنى الذي تعبّر عنه")


class IconForm(ColorForm):
    name = title("اسم الرمز")
    image = ArtworkField("صورة الرمز")
    dark = ArtworkField("الصورة في الوضع الداكن")
    clear_dark = forms.BooleanField(label="استخدام الصورة نفسها في الوضعين", required=False)

    def clean(self):
        data = super().clean()
        if data.get("dark") and data.get("clear_dark"):
            self.add_error("dark", "ألغِ خيار الصورة الواحدة قبل رفع نسخة داكنة.")
        return data


class NativeForm(IconForm):
    slot = forms.ChoiceField(label="موقع الرمز في بطاقة التصويت")

    def __init__(self, *args, app, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slot"].choices = [
            (f"{i}:{j}", f"{i} · {idea[0]}  —  {j + 1} · {opt[0]}")
            for i, idea in enumerate(app["ideas"], 1)
            for j, opt in enumerate(idea[2:])
            if ((i, j) == (1, 0)) == bool(app.get("customApp"))
        ]


class AddIdeaForm(IconForm):
    heading = title("عنوان الفكرة")
    description = description("المعنى الذي تعبّر عنه")


def _manager(view):
    @wraps(view)
    def wrapped(request, rid, *args, **kwargs):
        if not request.user.is_superuser:
            raise PermissionDenied
        from .design import workspace
        if rid != "work" and (type(rid) is not int or not 0 < rid < 2**63):
            raise Http404
        if request.method == "GET":
            rr = workspace() if rid == "work" else get_object_or_404(Round, pk=rid)
            return view(request, rr, *args, **kwargs)
        with transaction.atomic():
            rr = workspace(True) if rid == "work" else get_object_or_404(Round.objects.select_for_update(), pk=rid)
            if rr.design_source or rr.status != "draft" or rr.shortlist:
                return render(
                    request,
                    "studio/conflict.html",
                    {"rr": rr, "conflict": True, "locked": True},
                    status=409,
                )
            if request.POST.get("revision") != rr.updated_at.isoformat():
                return render(
                    request,
                    "studio/conflict.html",
                    {"rr": rr, "conflict": True},
                    status=409,
                )
            if rr.pk == "work":
                from .editions import permitted_edit
                if not permitted_edit(view.__name__, request, kwargs.get("key"), kwargs.get("specific")):
                    return render(request, "studio/conflict.html", {
                        "rr": rr, "needs_edition": kwargs.get("key"), "conflict": True,
                    }, status=409)
            return view(request, rr, *args, **kwargs)

    return login_required(require_http_methods(["GET", "POST"])(wrapped))


def _commit(request, rr, text, view, *args):
    from .ideas import validate_links
    if rr.pk == "work":
        try:
            validate_links(rr.catalog)
        except ValueError as error:
            transaction.set_rollback(True)
            return HttpResponse(str(error), status=400)
    rr.save(update_fields=["catalog", "updated_at"])
    detail = []
    if view in ("studio_app", "studio_style"):
        detail.append(rr.catalog["styles"][args[0]]["name"])
    if view == "studio_app":
        detail.append(_app(rr, args[1])["ar"])
    if request.POST.get("name") and view != "studio_style":
        detail.append(request.POST["name"].strip())
    action = (text + " " + " · ".join(detail))[:240]
    if rr.pk == "work":
        from .editions import record_edits
        record_edits(rr)
        DesignEvent.objects.create(actor=request.user, action=action)
    else:
        Event.objects.create(election=rr, actor=request.user, action=action)
    messages.success(request, text)
    return redirect(view, rr.pk, *args)


def _app(rr, aid):
    for app in rr.catalog["apps"]:
        if app["id"] == aid:
            return app
    raise Http404


def _style(rr, key):
    if key not in rr.catalog["styles"]:
        raise Http404
    return rr.catalog["styles"][key]


def _idea(app, idx):
    if not (1 <= idx <= len(app["ideas"])):
        raise Http404
    return app["ideas"][idx - 1]


def _art(app, key):
    dark_key = key + "Dark"
    return {
        "url": app["images"][key],
        "dark": app["images"].get(dark_key, ""),
        "colors": " ".join(app["tones"][key]),
        "source": " ".join(app.get("repaint", {}).get(key, [])),
        "colors_dark": " ".join(app["tones"].get(dark_key, [])),
        "source_dark": " ".join(app.get("repaint", {}).get(dark_key, [])),
        "label": app["native"][key][2],
        "code": key,
    }


def _context(rr, key=None, app=None):
    styles = rr.catalog["styles"]
    if not key:
        key = "naht" if "naht" in styles else next(iter(styles))
    st = _style(rr, key)
    edition = None
    if rr.pk == "work":
        from .models import StyleEdition
        edition = StyleEdition.objects.filter(key=key).defer("catalog").first()
    return {
        "edition": edition,
        "edition_locked": rr.pk == "work" and (not edition or edition.state != "draft"),
        "rr": rr,
        "draft": rr.status == "draft" and not rr.shortlist and not rr.design_source,
        "revision": rr.updated_at.isoformat(),
        "key": key,
        "style": st,
        "app": app,
        "can_upload": (key not in PROTECTED or bool(app and app.get("customApp")))
                      and not (app and key in app.get("artwork", {})),
        "builtin": key in ENGINES,
        "can_delete_style": key.startswith("s_") and key not in ENGINES,
        "can_reset": app is not None
        and (key not in PROTECTED or app.get("customApp"))
        and key in app.get("customImages", []),
        "art": _art(app, key) if app else None,
    }


def _fields(request, form_cls, defaults, **kwargs):
    return form_cls(
        request.POST if request.method == "POST" else None,
        request.FILES or None,
        initial=defaults,
        **kwargs,
    )


@_manager
def studio(request, rr, key=None):
    if request.method != "GET":
        return HttpResponse(status=405)
    ctx = _context(rr, key)
    apps, styles = rr.catalog["apps"], rr.catalog["styles"]
    ref = next((a for a in apps if a["id"] == 14), apps[0])
    order = [k for k in ENGINES if k in styles] + sorted(k for k in styles if k not in ENGINES)
    ctx["style_list"] = [(k, styles[k], _art(ref, k)) for k in order]
    ctx["tiles"] = [
        (
            a,
            _art(a, ctx["key"]),
            len(a["ideas"]),
            sum(len(row) - 2 for row in a["ideas"]),
        )
        for a in apps
    ]
    ctx["edited"] = sum(1 for a in apps if ctx["key"] in a.get("customImages", []))
    ctx["available"] = sum(1 for st in styles.values() if st["enabled"])
    ctx["baseline"] = styles[ctx["style"]["engine"]]["name"]
    return render(request, "studio/gallery.html", ctx)


def _change_style(rr, key, data, creating):
    source = data["engine"]
    style = rr.catalog["styles"].setdefault(key, {})
    style.update({k: data[k] for k in ("name", "description", "enabled", "engine")})
    if key in ENGINES:
        return
    old_colors = style.get("colors")
    style["colors"] = data["colors"]
    from .domain import initial as original_catalog
    bases = original_catalog()["apps"] if creating else ()
    for app in rr.catalog["apps"]:
        repaints = app.setdefault("repaint", {})
        if creating:
            number, variant, title = app["native"][source]
            if source in app.get("artwork", {}):
                # Custom styles retain their own pre-pack drawing engine.
                base = bases[app["id"] - 1]
                number, variant, title = base["native"][source]
            else:
                base = app
            if (number, variant) == (1, 0) and not app.get("customApp"):
                variant = 1
            app["native"][key] = [number, variant, title]
            for suffix in ("", "Dark"):
                old, new = source + suffix, key + suffix
                if old not in base["images"]:
                    continue
                app["images"][new] = base["images"][old]
                app["size"][new] = app["size"].get(old, 1.15)
                repaints[new] = list(
                    repaints.get(old) or base["tones"].get(old) or base["tones"][source]
                )
                app["tones"][new] = list(data["colors"])
        elif old_colors != data["colors"] and key not in app.get("customImages", []):
            for new in (key, key + "Dark"):
                if app.get("customApp") and new in app["images"]:
                    repaints.setdefault(new, list(app["baseArtwork"]["colors"]))
                if new in repaints:
                    app["tones"][new] = list(data["colors"])


@_manager
def style_form(request, rr, key=None):
    ctx = _context(rr, key)
    source = request.GET.get("source", "naht")
    if source not in ENGINES or source not in rr.catalog["styles"]:
        source = "odoo"
    creation = not key
    existing = _style(rr, key) if key else {}
    samples = [a for a in rr.catalog["apps"] if a["id"] in (1, 9, 14, 34)]
    if not samples:
        samples = rr.catalog["apps"][:4]
    initial = {
        "engine": existing.get("engine", source),
        "name": existing.get("name"),
        "description": existing.get("description"),
        "enabled": existing.get("enabled", True),
        "colors": " ".join(existing.get("colors") or ["#684AC7", "#39D3BB", "#F6B451"]),
    }
    form = _fields(request, StyleForm, initial, key=key, styles=rr.catalog["styles"])
    if rr.pk == "work":
        form.fields["enabled"].label = "إتاحة النمط عند نشر المكتبة"
    if form.is_valid():
        selected_key = key or "s_" + uuid.uuid4().hex[:12]
        _change_style(rr, selected_key, form.cleaned_data, creation)
        if creation and rr.pk == "work":
            from .editions import start
            start(rr, selected_key, request.user, 1)
        message = (
            "أُنشئ النمط وطُبّقت ألوانه على جميع التطبيقات." if creation else "حُفظت إعدادات النمط."
        )
        return _commit(request, rr, message, "studio_style", selected_key)
    ctx.update(form=form, creation=creation)
    # A style inherits the source images only at creation. Its later edits must
    # preview its own snapshot, including any manually uploaded replacements.
    engines = ENGINES if creation else (initial["engine"],)
    ctx["samples"] = [
        (
            k,
            [(a["ar"], _art(a, key or k), key in a.get("customImages", [])) for a in samples],
        )
        for k in engines
        if k in rr.catalog["styles"]
    ]
    return render(request, "studio/style.html", ctx)


@_manager
def palettes(request, rr, code=None):
    all_colors = rr.catalog["palettes"]
    if code and code not in all_colors:
        raise Http404
    sample = all_colors.get(code, ["", "#6547BC", "#24C3AA", "#ECA33B"])
    form = _fields(request, PaletteForm, {"name": sample[0], "colors": " ".join(sample[1:])})
    if form.is_valid():
        name = form.cleaned_data["name"]
        if any(k != code and p[0].casefold() == name.casefold() for k, p in all_colors.items()):
            form.add_error("name", "توجد لوحة بهذا الاسم.")
        else:
            chosen = code or "p_" + uuid.uuid4().hex[:12]
            all_colors[chosen] = [name] + form.cleaned_data["colors"]
            return _commit(request, rr, "حُفظت اللوحة في شريط الألوان.", "studio_palettes")
    ctx = _context(rr)
    ctx.update(
        form=form,
        palette_key=code,
        palette_list=all_colors.items(),
        can_delete_palette=bool(code and code.startswith("p_")),
    )
    return render(request, "studio/palettes.html", ctx)


def _change_native(rr, app, key, data):
    idea, variant = map(int, data["slot"].split(":"))
    changed_slot = app["native"][key] != [idea, variant, data["name"]]
    app["native"][key] = [idea, variant, data["name"]]
    dark = key + "Dark"
    maps = app["images"], app["tones"], app["size"], app.setdefault("repaint", {})
    images, tones, sizes, repaints = maps
    recolor = data["colors"] != tones[key]
    if data["clear_dark"] or (data["image"] and not data["dark"]):
        for mapping in maps:
            mapping.pop(dark, None)
    for code, upload in ((key, data["image"]), (dark, data["dark"])):
        if upload:
            images[code] = _save(upload, rr.pk)
            sizes[code] = 1.15
            repaints.pop(code, None)
        elif recolor and code in images:
            repaints.setdefault(code, tones.get(code, tones[key]))
        if code in images and (recolor or upload):
            tones[code] = list(data["colors"])
    if recolor or data["image"] or data["dark"] or data["clear_dark"] or changed_slot:
        info = app.setdefault("customImages", [])
        if key not in info:
            info.append(key)


@_manager
def app_editor(request, rr, key, aid):
    app = _app(rr, aid)
    ctx = _context(rr, key, app)
    i, v, label = app["native"][key]
    form = _fields(
        request,
        NativeForm,
        {
            "name": label,
            "slot": f"{i}:{v}",
            "colors": ctx["art"]["colors"],
        },
        app=app,
    )
    if request.method == "POST" and not ctx["can_upload"]:
        raise PermissionDenied
    if form.is_valid():
        _change_native(rr, app, key, form.cleaned_data)
        return _commit(request, rr, "حُفظ أصل التطبيق في النمط المحدّد.", "studio_app", key, aid)
    from .artwork.library import url
    pack = app.get("artwork", {}).get(key)
    ctx.update(form=form, rows=[], pack=pack)
    for no, row in enumerate(app["ideas"], 1):
        variants = []
        for index, (label, token) in enumerate(row[2:]):
            extra = app.get("extras", {}).get(token)
            version = extra.get("byStyle", {}).get(key) if extra else None
            extra = version or extra
            bundled = pack and no <= 5 and index < 4
            if bundled:
                slot = f"{no}-{index}"
                extra = {"url": url(pack, key, slot)}
                if key == "nuqta":
                    extra["dark"] = url(pack, key, slot, "dark")
            variants.append(
                {
                    "label": label,
                    "token": token,
                    "index": index,
                    "is_native": (no, index) == (i, v),
                    "fixed": not bundled and token in ("@official", "@app"),
                    "bundled": bundled,
                    "version": bool(version),
                    "deletable": bool(extra and token.startswith("user_")),
                    "src": extra.get("url") if extra else "",
                    "night": extra.get("dark", "") if extra else "",
                    "native_label": label != app["native"][key][2],
                }
            )
        ctx["rows"].append({"heading": row[0], "desc": row[1], "number": no, "variants": variants})
    ctx["uploads"] = len(app.get("extras", {}))
    ctx["style_list"] = [(s, st["name"]) for s, st in ordered_styles(rr.catalog["styles"])]
    apps = rr.catalog["apps"]
    index = apps.index(app)
    ctx["prev"] = apps[index - 1] if index else None
    ctx["next"] = apps[index + 1] if index + 1 < len(apps) else None
    return render(request, "studio/application.html", ctx)


def _label_taken(app, value, skip=None):
    return any(
        name.casefold() == value.casefold() and token != skip
        for row in app["ideas"]
        for name, token in row[2:]
    )


def _heading_taken(app, value, skip=None):
    return any(
        r[0].casefold() == value.casefold() and i != skip for i, r in enumerate(app["ideas"], 1)
    )


@_manager
def proposal(request, rr, key, aid, idx=None, pos=None, specific=False):
    app = _app(rr, aid)
    ctx = _context(rr, key, app)
    row = _idea(app, idx) if idx is not None else None
    edit_idea = bool(row) and pos is None
    if edit_idea:
        initial = {"name": row[0], "description": row[1]}
        form = _fields(request, IdeaForm, initial)
        if form.is_valid():
            name = form.cleaned_data["name"]
            if _heading_taken(app, name, idx):
                form.add_error("name", "توجد فكرة بهذا العنوان.")
            else:
                row[:2] = [name, form.cleaned_data["description"]]
                return _commit(request, rr, "حُفظت الفكرة.", "studio_app", key, aid)
        ctx.update(form=form, edit_idea=True, subtitle="تحرير الفكرة")
        return render(request, "studio/proposal.html", ctx)

    add_idea, add_icon = row is None, pos == -1
    item, art = None, {}
    if not (add_icon or add_idea):
        if pos is None or not 0 <= pos < len(row) - 2:
            raise Http404
        item = row[pos + 2]
        if item[1] in ("@official", "@app"):
            raise PermissionDenied
        art = app.get("extras", {}).get(item[1], {})
        if specific:
            if not art or not item[1].startswith("user_"):
                raise Http404
            ctx["has_version"] = key in art.get("byStyle", {})
            art = art.get("byStyle", {}).get(key, art)
    initial = {
        "name": item[0] if item else "",
        "colors": " ".join(art.get("colors") or app["tones"][key]),
    }
    form = _fields(request, AddIdeaForm if add_idea else IconForm, initial)
    if specific:
        form.fields["name"].disabled = True
        if not ctx["has_version"]:
            form.fields["image"].required = True
    if item and not art:
        # Changing the drawing in an existing style reference would silently
        # detach the other renderers from it. New drawings use a new slot.
        for k in ("colors", "image", "dark", "clear_dark"):
            form.fields.pop(k)
    elif not art:
        form.fields["image"].required = True
    if form.is_valid():
        data = form.cleaned_data
        if add_idea and len(app["ideas"]) >= MAX_COUNT:
            form.add_error(None, "بلغ عدد الأفكار حدّه الأقصى.")
        elif add_idea and _heading_taken(app, data["heading"]):
            form.add_error("heading", "توجد فكرة بهذا العنوان.")
        elif add_icon and len(row) - 2 >= MAX_COUNT:
            form.add_error(None, "بلغ عدد الرموز حدّه الأقصى لهذه الفكرة.")
        elif _label_taken(app, data["name"], item[1] if item else None):
            form.add_error("name", "يوجد رمز بهذا الاسم في التطبيق.")
        else:
            token = item[1] if item else "user_" + uuid.uuid4().hex
            if not item or art:
                meta = app.setdefault("extras", {}).setdefault(token, {})
                if specific:
                    meta = meta.setdefault("byStyle", {}).setdefault(key, {})
                if data["image"]:
                    meta["url"] = _save(data["image"], rr.pk)
                    meta.pop("dark", None)
                if data["dark"]:
                    meta["dark"] = _save(data["dark"], rr.pk)
                if data["clear_dark"]:
                    meta.pop("dark", None)
                meta["colors"] = data["colors"]
            if add_idea:
                app["ideas"].append([data["heading"], data["description"], [data["name"], token]])
            elif add_icon:
                row.append([data["name"], token])
            else:
                item[0] = data["name"]
            return _commit(request, rr, "حُفظ التعديل في بطاقة التطبيق.", "studio_app", key, aid)
    ctx.update(
        form=form,
        extra=art,
        specific=specific,
        optional_image=bool(art and (not specific or ctx.get("has_version"))),
        removable_token=item[1] if item and art and item[1].startswith("user_") else "",
        add_idea=add_idea,
        heading=row[0] if row else "",
        subtitle="إضافة فكرة مع رمزها الأول"
        if add_idea
        else (
            "إضافة رمز"
            if add_icon
            else ("نسخة الرمز لهذا النمط" if specific else "تحرير الرمز المشترك")
        ),
    )
    return render(request, "studio/proposal.html", ctx)


def ordered_styles(styles):
    order = [k for k in ENGINES if k in styles] + sorted(set(styles) - set(ENGINES))
    return [(k, styles[k]) for k in order]


def select_styles(rr, keys):
    styles = rr.catalog["styles"]
    chosen = set(keys)
    if "raff" in chosen or not chosen or not chosen.issubset(styles) or rr.status != "draft" or rr.shortlist:
        raise ValueError("اختر نمطًا واحدًا على الأقل من أنماط المسودة.")
    for k, st in styles.items():
        st["enabled"] = k in chosen


@_manager
def participation(request, rr):
    ctx = _context(rr)
    ctx.pop("key")
    if request.method == "POST":
        try:
            select_styles(rr, request.POST.getlist("styles"))
        except ValueError as exc:
            ctx["problem"] = str(exc)
        else:
            return _commit(request, rr, "حُفظت الأنماط المشاركة في الجولة.", "studio")
    ctx["entries"] = ordered_styles(rr.catalog["styles"])
    return render(
        request, "studio/participation.html", ctx, status=400 if ctx.get("problem") else 200
    )
