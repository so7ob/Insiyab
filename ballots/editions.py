"""Per-style review. A save updates an open draft but never allocates a number."""
from copy import deepcopy

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from . import studio
from .ideas import validate_links
from .models import DesignEvent, DesignVersion, StyleEdition

from .artwork.library import verify_catalog, retire_raff

FIELDS = ("artwork", "images", "size", "tones", "repaint", "native", "approvedArt")


def isolate(catalog, key):
    """Store only this style, with its own light/dark art and variant overrides."""
    snapshot = deepcopy(catalog)
    snapshot["styles"] = {key: snapshot["styles"][key]}
    for app in snapshot["apps"]:
        if key != "naht":
            app.pop("orbit", None)
        for field in FIELDS:
            if field in app:
                app[field] = {k: v for k, v in app[field].items() if k in (key, key + "Dark")}
        app["customImages"] = [key] if key in app.get("customImages", ()) else []
        for extra in app.get("extras", {}).values():
            versions = extra.pop("byStyle", {})
            if key in versions:
                extra["byStyle"] = {key: versions[key]}
    return snapshot


def heads():
    # The workspace row serializes all transitions, including allocation.
    return {v.key: v for v in StyleEdition.objects.order_by("key", "-number")
            .distinct("key").defer("catalog")}


def numbers():
    return {key: v.number for key, v in heads().items()}


def start(work, key, actor, number):
    return StyleEdition.objects.create(key=key, number=number, author=actor,
                                       catalog=isolate(work.catalog, key))


def record_edits(work):
    for edition in StyleEdition.objects.filter(state="draft"):
        if edition.key in work.catalog["styles"]:
            snapshot = isolate(work.catalog, edition.key)
            if snapshot != edition.catalog:
                edition.catalog = snapshot
                edition.save(update_fields=["catalog", "updated_at"])


def permitted_edit(view, request, key, specific):
    keys = set()
    if key and (view in ("style_form", "app_editor", "native_reset", "variant_reset") or specific):
        keys.add(key)
    if view == "batch":
        keys.update(f.split("_", 2)[-1] for f in request.FILES if f.startswith("override_"))
    if not keys:
        return True
    return set(StyleEdition.objects.filter(key__in=keys, state="draft")
               .values_list("key", flat=True)) == keys


def overlay(target, source, key):
    """Copy a single style onto shared data, resolving slots by token, never by offset."""
    from .removal import _clear_art, _restored
    from .domain import initial

    style = source["styles"][key]
    target["styles"][key] = deepcopy(style)
    originals = {a["slug"]: a for a in initial()["apps"]}
    apps = {a["slug"]: a for a in source["apps"]}
    for dest in target["apps"]:
        src = apps.get(dest["slug"])
        _clear_art(dest, key)
        for extra in dest.get("extras", {}).values():
            extra.get("byStyle", {}).pop(key, None)
        if not src or (dest.get("customApp") and key not in src.get("customImages", [])):
            dest.update(_restored(dest, key, style, originals.get(dest["slug"])))
            if not src:
                continue
        else:
            for field in FIELDS:
                for code in (key, key + "Dark"):
                    if code in src.get(field, {}):
                        dest.setdefault(field, {})[code] = deepcopy(src[field][code])
            if key in src.get("customImages", []):
                dest.setdefault("customImages", []).append(key)
            i, v, label = src["native"][key]
            if key not in src.get("artwork", {}) and dest["ideas"] != src["ideas"]:
                token = src["ideas"][i-1][2+v][1]
                slot = next(((idx, pos) for idx, row in enumerate(dest["ideas"], 1)
                             for pos, option in enumerate(row[2:]) if option[1] == token), None)
                if not slot:
                    raise ValueError("رمز أساسي غير موجود. راجع الرموز المشتركة قبل النشر.")
                dest["native"][key] = [*slot, label]
        for token, extra in src.get("extras", {}).items():
            version = extra.get("byStyle", {}).get(key)
            if version:
                if token not in dest.get("extras", {}):
                    raise ValueError("انشر الرموز المشتركة قبل نشر تخصيصاتها.")
                dest["extras"][token].setdefault("byStyle", {})[key] = deepcopy(version)


def shared_release(work, previous):
    """Publish applications, common options and palettes without leaking draft styles."""
    from .removal import _clear_art

    target = deepcopy(work.catalog)
    for key in list(target["styles"]):
        if key not in previous.catalog["styles"]:
            del target["styles"][key]
            for app in target["apps"]:
                _clear_art(app, key)
                for extra in app.get("extras", {}).values():
                    extra.get("byStyle", {}).pop(key, None)
    pending = set(StyleEdition.objects.exclude(state="published").values_list("key", flat=True))
    for key in list(target["styles"]):
        enabled = target["styles"][key]["enabled"]
        overlay(target, previous.catalog, key)
        if key not in pending:
            target["styles"][key]["enabled"] = enabled
    if not any(s["enabled"] for s in target["styles"].values()):
        raise ValueError("اختر نمطًا منشورًا واحدًا على الأقل.")
    return target


def publish_style(edition, actor):
    from .design import published
    previous = published()
    target = previous.catalog
    key = edition.key
    if {a["slug"] for a in target["apps"]} != {a["slug"] for a in edition.catalog["apps"]}:
        raise ValueError("انشر التطبيقات المشتركة أولًا ثم راجع الإصدار.")
    verify_catalog(edition.catalog)
    overlay(target, edition.catalog, key)
    if key != "raff" and any(a.get("artwork") for a in target["apps"]):
        retire_raff(target)
    validate_links(target)
    if not any(s["enabled"] for s in target["styles"].values()):
        raise ValueError("يجب أن يبقى نمط واحد على الأقل متاحًا.")
    numbers = {k: n for k, n in (previous.style_versions or {}).items() if k in target["styles"]}
    numbers[key] = edition.number
    DesignVersion.objects.create(
        catalog=target, style_versions=numbers, published=True, actor=actor,
        description=f"نشر {target['styles'][key]['name']} · الإصدار {edition.number}",
    )
    edition.state, edition.published_by, edition.published_at = "published", actor, timezone.now()
    edition.save()


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def history(request, key):
    from .design import workspace
    if not request.user.is_superuser:
        raise PermissionDenied
    work = workspace(request.method == "POST")
    style = studio._style(work, key)
    series = StyleEdition.objects.filter(key=key).order_by("-number")
    head = series.first()
    if request.method == "GET":
        current = head
        if request.GET.get("version"):
            value = request.GET["version"]
            if not value.isdecimal() or len(value) > 9:
                raise Http404
            current = get_object_or_404(series, number=int(value))
        ctx = studio._context(work, key)
        ctx.update(series=series.defer("catalog").select_related("author", "approved_by", "published_by"),
                   selected=current, head=head,
                   previews=[(a, studio._art(a, key)) for a in current.catalog["apps"]] if current else [])
        return render(request, "studio/history.html", ctx)

    if request.POST.get("revision") != work.updated_at.isoformat():
        return render(request, "studio/conflict.html", {"rr": work, "conflict": True}, status=409)
    op = request.POST.get("operation")
    try:
        if op == "start" and (not head or head.state == "published"):
            source = request.POST.get("base")
            if source:
                if not source.isdecimal() or len(source) > 9:
                    raise Http404
                old = get_object_or_404(series, number=int(source), state="published")
                overlay(work.catalog, old.catalog, key)
            head = start(work, key, request.user, head.number + 1 if head else 1)
            action = "إنشاء إصدار"
        elif op == "approve" and head and head.state == "draft":
            validate_links(head.catalog)
            verify_catalog(head.catalog)
            head.state, head.approved_by, head.approved_at = "approved", request.user, timezone.now()
            head.save()
            action = "اعتماد"
        elif op == "revise" and head and head.state == "approved":
            head.state, head.approved_by, head.approved_at = "draft", None, None
            head.catalog = isolate(work.catalog, key)
            head.save()
            action = "إعادة للتحرير"
        elif op == "publish" and head and head.state == "approved":
            publish_style(head, request.user)
            action = "نشر"
        else:
            return render(request, "studio/conflict.html", {"rr": work, "conflict": True}, status=409)
    except ValueError as error:
        messages.error(request, str(error))
        return redirect("edition_history", key)
    work.save(update_fields=["catalog", "updated_at"])
    text = f"{action} · {style['name']} · {head.number}"
    DesignEvent.objects.create(actor=request.user, action=text)
    messages.success(request, text)
    target = request.POST.get("return_to")
    if target and op == "start":
        try:
            route = resolve(target)
        except Resolver404:
            route = None
        if (route and route.url_name in {"studio_app", "studio_icon_version"}
                and route.kwargs.get("key") == key and route.kwargs.get("rid") == "work"):
            return redirect(reverse(route.url_name, kwargs=route.captured_kwargs))
    return redirect("edition_history", key)
