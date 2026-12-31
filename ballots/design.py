"""The editable catalog, releases and independent voting snapshots."""
from copy import deepcopy

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from . import studio, editions
from .domain import initial
from .artwork.library import retire_raff
from .ideas import validate_links
from .models import DesignWorkspace, DesignVersion, DesignEvent, Round, StyleEdition


@transaction.atomic
def workspace(lock=False):
    # Also support an empty database after a flush (e.g. isolated browser tests).
    manager = DesignWorkspace.objects
    if lock:
        manager = manager.select_for_update()
    work, created = manager.get_or_create(pk="work", defaults={"catalog": initial})
    if created:
        from django.utils.timezone import now
        for key in work.catalog["styles"]:
            StyleEdition.objects.create(key=key, number=1, state="published",
                                        catalog=editions.isolate(work.catalog, key),
                                        approved_at=now(), published_at=now())
        DesignVersion.objects.create(
            published=True, catalog=work.catalog, description="الأصول المرفقة",
            style_versions=editions.numbers()
        )
    return work


def published():
    version = DesignVersion.objects.filter(published=True).first()
    if not version:
        workspace()
        version = DesignVersion.objects.filter(published=True).first()
    return version


def source_info(source, lock=False):
    if source == "work":
        work = workspace(lock)
        return work.catalog, work.updated_at.isoformat(), "نسخة العمل", editions.numbers()
    if source != "published":
        raise ValueError
    if lock:
        workspace(True)
    release = published()
    return release.catalog, str(release.pk), f"الإصدار المنشور {release.pk}", release.style_versions or {}


def voting_copy(data):
    source = data.get("source", "published")
    catalog, revision, title, numbers = source_info(source, True)
    if ("source" in data or "source_revision" in data) and data.get("source_revision") != revision:
        raise ValueError("تغير المصدر")
    catalog = retire_raff(deepcopy(catalog))
    numbers = {k: v for k, v in numbers.items() if k in catalog["styles"]}
    if "choose_apps" in data or "apps" in data:
        requested = set(data.getlist("apps"))
        selected = [a for a in catalog["apps"] if str(a["id"]) in requested]
        if not selected or len(selected) != len(requested):
            raise ValueError
        catalog["apps"] = selected
        catalog["oldOrder"] = [n for n in catalog["oldOrder"] if str(n) in requested]
    if source == "work":
        title += " · " + revision
    from .editor.review import expand
    if source == "work":
        allowed = {a["slug"]:a.get("approvedArt",{}) for a in published().catalog["apps"]}
        for app in catalog["apps"]:
            if "approvedArt" in app:
                app["approvedArt"] = allowed.get(app["slug"],{})
    expand(catalog)
    validate_links(catalog)
    return Round(catalog=catalog, design_source=title, style_versions=numbers)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def versions(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    work = workspace(True) if request.method == "POST" else workspace()
    if request.method == "GET":
        return render(request, "studio/versions.html", {
            **studio._context(work),
            "versions": DesignVersion.objects.defer("catalog").select_related("actor"),
            "published": published(),
            "rounds": Round.objects.only("title", "updated_at"),
            "history": DesignEvent.objects.select_related("actor")[:50],
        })
    if request.POST.get("revision") != work.updated_at.isoformat():
        return render(request, "studio/conflict.html", {"rr": work, "conflict": True}, status=409)
    op = request.POST.get("operation")
    if op == "publish":
        description = request.POST.get("description", "").strip() or "نشر نسخة العمل"
        if len(description) > 160 or not any(s["enabled"] for s in work.catalog["styles"].values()):
            raise Http404
        previous = published()
        try:
            catalog = editions.shared_release(work, previous)
            validate_links(catalog)
        except ValueError as error:
            messages.error(request, str(error))
            return redirect("design_versions")
        version = DesignVersion.objects.create(
            published=True, catalog=catalog, description=description, actor=request.user,
            style_versions={k: n for k, n in (previous.style_versions or {}).items()
                            if k in catalog["styles"]},
        )
        action = f"نُشر الإصدار {version.pk} في المكتبة الشخصية."
    elif op in ("restore", "import"):
        if StyleEdition.objects.filter(key__in=work.catalog["styles"]).exclude(state="published").exists():
            messages.error(request, "حافظنا على الإصدارات المفتوحة. أكمل نشرها قبل استبدال المكتبة كاملة.")
            return redirect("design_versions")
        value = request.POST.get("item", "")
        if not value.isdecimal() or len(value) > 18:
            raise Http404
        model = DesignVersion if op == "restore" else Round
        item = get_object_or_404(model.objects.select_for_update(), pk=int(value))
        if op == "import" and request.POST.get("stamp") != item.updated_at.isoformat():
            return render(request, "studio/conflict.html", {"rr": work, "conflict": True}, status=409)
        try:
            validate_links(item.catalog)
        except ValueError as error:
            messages.error(request, str(error))
            return redirect("design_versions")
        DesignVersion.objects.create(
            catalog=work.catalog, description="نسخة العمل قبل الاستعادة", actor=request.user
        )
        # Imports cannot re-open or overwrite already published editions.
        work.catalog = item.catalog
        editions.record_edits(work)
        label = "الإصدار" if op == "restore" else "الجولة"
        action = f"نُسخت تصاميم {label} {item.pk} إلى نسخة العمل. لم يتغير الإصدار المنشور."
    else:
        raise Http404
    work.save(update_fields=["catalog", "updated_at"])
    DesignEvent.objects.create(actor=request.user, action=action)
    messages.success(request, action)
    return redirect("design_versions")


@login_required
def overview(request, section="applications"):
    if not request.user.is_superuser:
        raise PermissionDenied
    work = workspace()
    ctx = studio._context(work)
    apps = work.catalog["apps"]
    reference = next((a for a in apps if a["id"] == 14), apps[0])
    heads = editions.heads()
    ctx.update(
        entries=[(key, style, studio._art(reference, key), heads.get(key))
                 for key, style in studio.ordered_styles(work.catalog["styles"])],
        applications=[(a, studio._art(a, ctx["key"])) for a in apps],
        section=section,
    )
    return render(request, "studio/overview.html", ctx)


@studio._manager
def duplicate(request, rr, key):
    """Duplicate overrides as well as the base artwork of a derived style."""
    if request.method != "POST" or not getattr(rr, "library", False):
        raise Http404
    import uuid
    old = studio._style(rr, key)
    new = "s_" + uuid.uuid4().hex[:12]
    name = request.POST.get("name", "").strip()
    if not name or len(name) > 70 or any(
        s["name"].casefold() == name.casefold() for s in rr.catalog["styles"].values()
    ):
        messages.error(request, "اختر اسمًا مختلفًا للنمط.")
        return redirect("design_styles")
    if key in studio.ENGINES:
        return redirect("studio_style_new", rr.pk)
    rr.catalog["styles"][new] = dict(old, name=name)
    for app in rr.catalog["apps"]:
        for field in ("images", "native", "size", "tones", "repaint"):
            values = app.get(field, {})
            for suffix in ("", "Dark"):
                if key + suffix in values:
                    values[new + suffix] = deepcopy(values[key + suffix])
        if key in app.get("customImages", []):
            app["customImages"].append(new)
        for extra in app.get("extras", {}).values():
            overrides = extra.get("byStyle", {})
            if key in overrides:
                overrides[new] = deepcopy(overrides[key])
    editions.start(rr, new, request.user, 1)
    return studio._commit(request, rr, "نُسخ النمط.", "studio_style_edit", new)
