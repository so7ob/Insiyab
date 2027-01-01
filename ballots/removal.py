"""Removals are scoped to a single, unpublished design catalog."""

import re
from copy import deepcopy
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db import transaction
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse

from .domain import initial
from .models import CollectionIcon, DesignSubmission, Round, DesignWorkspace, DesignVersion, StyleEdition
from .studio import ENGINES, PROTECTED, _app, _art, _commit, _context, _manager, _style

ART_MAPS = ("approvedArt", "artwork", "images", "size", "tones", "repaint")
UPLOAD = re.compile(r"studio/[1-9][0-9]*/[0-9a-f]{32}\.(?:png|svg)")


def _urls(meta):
    return [
        url
        for item in [meta, *meta.get("byStyle", {}).values()]
        for url in (item.get("url"), item.get("dark"))
        if url
    ]


def _clean_unused(urls):
    """After commit, keep any upload shared across styles, apps, drafts or published rounds."""
    candidates = {
        u
        for u in urls
        if u and u.startswith(settings.MEDIA_URL) and UPLOAD.fullmatch(u[len(settings.MEDIA_URL) :])
    }
    if not candidates:
        return
    catalogs = (cat for model in (DesignWorkspace, DesignVersion, StyleEdition, Round)
                for cat in model.objects.values_list("catalog", flat=True).iterator(chunk_size=4))
    for catalog in catalogs:
        for app in catalog["apps"]:
            candidates.difference_update(app.get("images", {}).values())
            candidates.difference_update(_urls(app.get("baseArtwork", {})))
            for extra in app.get("extras", {}).values():
                candidates.difference_update(_urls(extra))
        if not candidates:
            return
    for art in CollectionIcon.objects.values_list("art", flat=True).iterator():
        candidates.difference_update(art["app"]["images"].values())
        candidates.difference_update(_urls(art.get("extra") or {}))
        if not candidates:
            return
    root = Path(settings.MEDIA_ROOT).resolve()
    for url in candidates:
        name = url[len(settings.MEDIA_URL) :]
        dest = root / name
        if dest.is_file() and dest.resolve() == dest:
            default_storage.delete(name)


def _finish(request, rr, event, view, *args, removed=()):
    if removed:
        transaction.on_commit(lambda: _clean_unused(removed), robust=True)
    return _commit(request, rr, event, view, *args)


def _confirm(request, context, *, title, name, action, detail, back, **extra):
    rr = context["rr"]
    if isinstance(rr, DesignWorkspace):
        allowed = rr.pk == "work" and context["draft"]
    elif isinstance(rr, Round):
        allowed = (context["draft"] and not rr.opened_at and not rr.closed_at
                   and not rr.votes.exists() and not rr.imports.exists()
                   and not rr.approvals.exists() and not rr.decisions.exists())
    else:
        raise PermissionDenied
    if not allowed:
        return render(
            request,
            "studio/conflict.html",
            {"rr": rr, "conflict": True, "locked": True},
            status=409,
        )
    if request.method == "POST":
        if request.POST.get("confirm") == "1" and (
            not extra.get("last_idea") or request.POST.get("remove_idea") == "1"
        ):
            return None
        context["missing"] = True
    context.update(
        title=title,
        target=name,
        action=action,
        detail=detail,
        cancel=reverse(back[0], args=[rr.pk, *back[1:]]),
        **extra,
    )
    return render(
        request,
        "studio/confirm.html",
        context,
        status=400 if context.get("missing") else 200,
    )


def _clear_art(app, key):
    removed = [app["images"].get(code) for code in (key, key + "Dark")]
    for field in ART_MAPS:
        for code in (key, key + "Dark"):
            app.get(field, {}).pop(code, None)
    app["native"].pop(key, None)
    if key in app.get("customImages", []):
        app["customImages"].remove(key)
    return removed


@_manager
def style_delete(request, rr, key):
    style = _style(rr, key)
    if key in ENGINES or not key.startswith("s_"):
        raise PermissionDenied
    if isinstance(rr, DesignWorkspace) and (
        StyleEdition.objects.filter(key=key, state="approved").exists()
        or DesignSubmission.objects.filter(edition__key=key, edition__state="draft").exists()
    ):
        raise PermissionDenied
    if style["enabled"] and sum(s["enabled"] for s in rr.catalog["styles"].values()) == 1:
        from django.contrib import messages
        from django.shortcuts import redirect

        messages.error(request, "فعّل نمطًا آخر في الأنماط المشاركة قبل حذف النمط الوحيد.")
        return redirect("studio_style", rr.pk, key)
    apps = rr.catalog["apps"]
    total = sum(key in app.get("customImages", []) for app in apps)
    resp = _confirm(
        request,
        _context(rr, key),
        title="حذف النمط",
        name=style["name"],
        action="حذف النمط",
        detail=f"سيختفي النمط من التطبيقات كلها في هذه المسودة ({len(apps)} تطبيقًا). "
        f"عدد الرموز المخصّصة فيه {total}. ستبقى الأفكار والرموز المشتركة والأنماط الأخرى.",
        back=("studio_style", key),
        preview=_art(next((a for a in apps if a["id"] == 14), apps[0]), key),
        swatches=style.get("colors", []),
    )
    if resp is not None:
        return resp
    removed = []
    for app in apps:
        removed.extend(_clear_art(app, key))
        for extra in app.get("extras", {}).values():
            versions = extra.get("byStyle", {})
            removed.extend(_urls(versions.pop(key, {})))
            if not versions:
                extra.pop("byStyle", None)
    if rr.pk == "work":
        # A confirmed removal discards only that style's unpublished draft.
        StyleEdition.objects.filter(key=key, state="draft").delete()
    del rr.catalog["styles"][key]
    return _finish(
        request,
        rr,
        f"حُذف النمط «{style['name']}» من المسودة.",
        "studio",
        removed=removed,
    )


@_manager
def palette_delete(request, rr, code):
    palettes = rr.catalog["palettes"]
    if code not in palettes:
        raise Http404
    if not code.startswith("p_") or code in initial()["palettes"]:
        raise PermissionDenied
    name, *swatches = palettes[code]
    context = _context(rr)
    context.pop("key")
    resp = _confirm(
        request,
        context,
        title="حذف لوحة الألوان",
        name=name,
        action="حذف اللوحة",
        detail="ستختفي اللوحة من خيارات التصويت في هذه المسودة. ستحتفظ الأنماط والرموز بالألوان التي سبق تطبيقها.",
        back=("studio_palette", code),
        swatches=swatches,
    )
    if resp is not None:
        return resp
    del palettes[code]
    return _finish(request, rr, f"حُذفت لوحة الألوان «{name}» من المسودة.", "studio_palettes")


def _default_slot(original, engine, key):
    slot = original["native"][engine].copy()
    if slot[:2] == [1, 0] and key != "odoo":
        slot[1] = 1
    return slot


def _restored(app, key, style, original):
    """Factory artwork with the derived style's own current default paint."""
    engine = style["engine"]
    result = deepcopy(app)
    _clear_art(result, key)
    if app.get("customApp"):
        source = app["baseArtwork"]
        result["native"][key] = [1, 0, source["name"]]
        for field, suffix in (("url", ""), ("dark", "Dark")):
            if source.get(field):
                code = key + suffix
                result["images"][code] = source[field]
                result["size"][code] = 1.15
                result["tones"][code] = list(style.get("colors") or source["colors"])
                if key not in ENGINES:
                    result["repaint"][code] = list(source["colors"])
        return result
    result["native"][key] = _default_slot(original, engine, key)
    for suffix in ("", "Dark"):
        source, new = engine + suffix, key + suffix
        if source not in original["images"]:
            continue
        for field in ART_MAPS:
            if source in original.get(field, {}):
                result.setdefault(field, {})[new] = original[field][source]
        if key not in ENGINES:
            result.setdefault("repaint", {})[new] = (
                original.get("repaint", {}).get(source)
                or original["tones"].get(source)
                or original["tones"][engine]
            )
            result["tones"][new] = style["colors"].copy()
            result["size"].setdefault(new, 1.15)
    return result


@_manager
def native_reset(request, rr, key, aid):
    app, style = _app(rr, aid), _style(rr, key)
    if (key in PROTECTED and not app.get("customApp")) or key not in app.get("customImages", []):
        raise PermissionDenied
    restored = _restored(
        app, key, style, None if app.get("customApp") else initial()["apps"][aid - 1]
    )
    resp = _confirm(
        request,
        _context(rr, key, app),
        title="إزالة تخصيص الرمز",
        name=app["ar"],
        action="استعادة الرمز",
        detail=f"سيُستعاد الرسم الأصلي وموضعه واسمه في نمط «{style['name']}» مع ألوان النمط الافتراضية. "
        "يشمل التغيير النسختين الفاتحة والداكنة لهذا التطبيق فقط.",
        back=("studio_app", key, aid),
        preview=_art(app, key),
        restored=_art(restored, key),
    )
    if resp is not None:
        return resp
    removed = [app["images"].get(code) for code in (key, key + "Dark")]
    app.update(restored)
    return _finish(
        request,
        rr,
        "أُزيل تخصيص الرمز واستُعيد الأصل.",
        "studio_app",
        key,
        aid,
        removed=removed,
    )


@_manager
def icon_delete(request, rr, key, aid, token):
    app = _app(rr, aid)
    context = _context(rr, key, app)
    if not token.startswith("user_") or token not in app.get("extras", {}):
        raise Http404
    matches = [
        (i, j, option[0])
        for i, row in enumerate(app["ideas"], 1)
        for j, option in enumerate(row[2:])
        if option[1] == token
    ]
    if len(matches) != 1:
        raise Http404
    idx, pos, name = matches[0]
    row = app["ideas"][idx - 1]
    original = None if app.get("customApp") else initial()["apps"][aid - 1]
    if original and idx <= len(original["ideas"]) and pos < len(original["ideas"][idx - 1]) - 2:
        raise PermissionDenied
    if original is None and (idx, pos) == (1, 0):
        raise PermissionDenied
    last = len(row) == 3
    extra = app["extras"][token]
    version = extra.get("byStyle", {}).get(key, extra)
    if any(entry["anchor"] == token for items in app.get("approvedArt", {}).values()
           for entry in items.values()):
        raise PermissionDenied
    affected = [k for k, ref in app["native"].items() if ref[:2] == [idx, pos]]
    resp = _confirm(
        request,
        context,
        title="حذف الرمز",
        name=name,
        action="حذف الرمز والفكرة" if last else "حذف الرمز",
        detail=f"سيُحذف هذا الخيار من فكرة «{row[0]}» في جميع أنماط تطبيق «{app['ar']}» ضمن المسودة.",
        back=("studio_app", key, aid),
        last_idea=row[0] if last else "",
        linked=[rr.catalog["styles"][k]["name"] for k in affected],
        preview={"url": version["url"], "dark": version.get("dark", ""), "label": name},
    )
    if resp is not None:
        return resp
    if last:
        del app["ideas"][idx - 1]
    else:
        del row[pos + 2]
    del app["extras"][token]
    for k, ref in app["native"].items():
        if k in app.get("artwork", {}):
            continue
        if k in affected:
            engine = rr.catalog["styles"][k]["engine"]
            ref[:2] = _default_slot(original, engine, k)[:2] if original else [1, 0]
        elif last and ref[0] > idx:
            ref[0] -= 1
        elif ref[0] == idx and ref[1] > pos:
            ref[1] -= 1
    event = f"حُذف الرمز «{name}»" + (f" وفكرته «{row[0]}»." if last else ".")
    return _finish(
        request,
        rr,
        event,
        "studio_app",
        key,
        aid,
        removed=_urls(extra),
    )


@_manager
def variant_reset(request, rr, key, aid, token):
    app = _app(rr, aid)
    ctx = _context(rr, key, app)
    extra = app.get("extras", {}).get(token)
    if not token.startswith("user_") or not extra or key not in extra.get("byStyle", {}):
        raise Http404
    name = next((n for row in app["ideas"] for n, t in row[2:] if t == token), None)
    if not name:
        raise Http404
    version = extra["byStyle"][key]
    resp = _confirm(
        request,
        ctx,
        title="إزالة نسخة النمط",
        name=name,
        action="استعادة الرسم المشترك",
        detail=f"سيعود هذا الرمز في نمط «{ctx['style']['name']}» إلى الرسم المشترك. ستبقى نسخ الأنماط الأخرى.",
        back=("studio_app", key, aid),
        preview=version,
        restored=extra,
    )
    if resp is not None:
        return resp
    del extra["byStyle"][key]
    if not extra["byStyle"]:
        del extra["byStyle"]
    return _finish(
        request,
        rr,
        f"استُعيد الرسم المشترك للرمز «{name}».",
        "studio_app",
        key,
        aid,
        removed=[version["url"], version.get("dark")],
    )
