import json
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction, IntegrityError
from django.db.models import F
from .studio import ordered_styles, select_styles
from django.http import Http404, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .preview import preview_sources
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_POST, require_GET
from .models import Round, Ballot, Event, Approval
from .angles import policy
from .design import source_info, voting_copy
from .artwork.library import expand, retire_raff, verify_catalog
from .domain import application, clean_vote, clean_choice
from .tally import ratings, runoff
from .export import download


def require_admin(request):
    if not request.user.is_superuser:
        raise PermissionDenied


def body(request):
    if len(request.body) > 1024 * 1024:
        raise ValueError
    data = json.loads(request.body)
    if type(data) is not dict:
        raise ValueError
    return data


def error(msg, status=400):
    return JsonResponse(dict(error=msg), status=status)


def record(row):
    return dict(
        appId=row.app,
        revision=row.revision,
        modified=row.modified,
        submitted=row.submitted,
        submittedAt=row.submitted_at,
        draft=row.draft,
    )


def rounds(user):
    qs = Round.objects.all()
    if not user.is_superuser:
        qs = qs.exclude(status="draft")
    if not (user.is_staff or user.is_superuser):
        qs = qs.exclude(status="closed", show_when_closed=False)
    return qs


def default_round(qs):
    return qs.filter(status="open").first() or qs.filter(status="closed").first() or qs.first()


def get_round(request, rid, write=False):
    if not 0 < rid < 2**63:
        raise Http404
    qs = rounds(request.user)
    if write:
        qs = qs.select_for_update()
    return get_object_or_404(qs, pk=rid)


def visible_catalog(catalog):
    """Strip inaccessible designs from an in-memory copy before serializing."""
    for key, meta in list(catalog["styles"].items()):
        if meta["enabled"]:
            continue
        del catalog["styles"][key]
        for app in catalog["apps"]:
            for mapping in ("approvedArt", "artwork", "images", "native", "tones", "repaint", "size"):
                app.get(mapping, {}).pop(key, None)
                app.get(mapping, {}).pop(key + "Dark", None)
            for meta_item in app.get("extras", {}).values():
                meta_item.get("byStyle", {}).pop(key, None)
            if key in app.get("customImages", []):
                app["customImages"].remove(key)
            if key == "naht":
                app.pop("orbit", None)
    for app in catalog["apps"]:
        app.pop("baseArtwork", None)
    return expand(catalog)


@login_required
@require_GET
@gzip_page
def launcher(request):
    user = request.user
    qs = rounds(user)
    rid = request.GET.get("round")
    if rid:
        if not rid.isdecimal() or len(rid) > 16:
            raise Http404()
        rr = get_round(request, int(rid))
    else:
        rr = default_round(qs)
    # Keep navigation back to a chosen round without changing how / selects a round.
    if rid and request.session.get("sidebar_round") != rr.pk:
        request.session["sidebar_round"] = rr.pk
    elif not rid:
        request.session.pop("sidebar_round", None)
    if not rr:
        return render(request, "empty.html")
    mine = [record(row) for row in rr.votes.filter(user=user).order_by("-modified")]
    neutral = preview_sources(rr)
    visible_catalog(rr.catalog)
    boot = dict(
        id=rr.pk, editor=settings.INS_ICON_EDITOR, savedViews=settings.INS_SAVED_VIEWS,
        angleVoting=bool(rr.angle_policy and settings.INS_ANGLE_VOTING),
        title=rr.title,
        status=rr.status,
        visibility=rr.visibility,
        canSee=rr.can_see(user),
        staff=user.is_staff,
        admin=user.is_superuser,
        userId=user.pk,
        previewSources=neutral,
        previewScope=salted_hmac(
            "insiyab.preview", request.session.session_key, algorithm="sha256"
        ).hexdigest()[:24],
        name=user.get_full_name() or user.username,
        catalog=rr.catalog,
        shortlist=rr.shortlist,
        editions={k: n for k, n in (rr.style_versions or {}).items() if k in rr.catalog["styles"]},
        mine=mine,
    )
    return render(
        request, "launcher.html", dict(boot=boot, rounds=qs.only("title", "status"), rr=rr)
    )


@login_required
@require_POST
@transaction.atomic
def save(request, rid, app):
    rr = get_round(request, rid, True)
    if rr.status != "open":
        return error("انتهى التصويت في هذه الجولة. أعد تحميل الشاشة.", 409)
    try:
        d = body(request)
        op = d["operation"]
        if op not in ("draft", "submit", "discard") or type(d["revision"]) is not int:
            raise ValueError
        data = None if op == "discard" else clean_vote(rr, app, d["vote"])
    except (IndexError, ValueError, TypeError, KeyError, RecursionError):
        return error("تحقّق من الاختيار والتقييمات. لم تُحفظ التغييرات.")
    row = rr.votes.select_for_update().filter(user=request.user, app=app).first()
    if (row.revision if row else 0) != d["revision"]:
        return error(
            "تغيّرت البطاقة في نافذة أخرى. أعد تحميل الصفحة لمراجعة آخر نسخة قبل التعديل.", 409
        )
    if (row and data is not None and "viewVote" not in data and
            any("viewVote" in (v or {}) for v in (row.draft, row.submitted)) and
            (type(d.get("viewProtocol")) is not int or d["viewProtocol"] != 1 or
             not settings.INS_ANGLE_VOTING)):
        return error("توجد زاوية محفوظة. حدّث الصفحة قبل استبدال البطاقة.", 409)
    if not row:
        if op == "discard":
            return error("لا توجد مسودة.")
        row = Ballot(user=request.user, election=rr, app=app)
    row.revision += 1
    if op == "submit":
        row.submitted = data
        row.submitted_at = timezone.now()
        row.draft = None
    else:
        row.draft = data
    row.save()
    return JsonResponse(record(row))


@login_required
@require_GET
def results(request, rid):
    rr = get_round(request, rid)
    if not rr.can_see(request.user):
        raise PermissionDenied
    return JsonResponse(ratings(rr, request.user.is_staff))


@login_required
@require_GET
def export(request, rid, scope, fmt):
    rr = get_round(request, rid)
    if scope not in ("mine", "all") or fmt not in ("xlsx", "json", "csv"):
        raise Http404
    require_admin(request)
    app = request.GET.get("app", "")
    if app and (
        len(app) > 5 or not app.isdecimal() or not any(a["id"] == int(app) for a in rr.catalog["apps"])
    ):
        raise Http404
    return download(rr, fmt, request.user if scope == "mine" else None, int(app) if app else None)


@login_required
@require_POST
@transaction.atomic
def approve(request, rid, app):
    require_admin(request)
    rr = get_round(request, rid, True)
    if rr.status != "closed":
        return error("الاعتماد بعد إغلاق الجولة فقط.", 409)
    try:
        c = clean_choice(rr, app, body(request)["choice"])
    except (TypeError, KeyError, IndexError, ValueError, RecursionError):
        return error("اختيار غير صالح.")
    if not (
        rr.votes.filter(app=app, submitted__choice=c).exists()
        or rr.imports.filter(app=app, submitted__choice=c).exists()
    ):
        return error("هذا التصميم لم يختره أي مشارك.")
    decision = rr.decisions.filter(app=app).last()
    if decision and decision.view:
        from .naht import scene
        try:
            compatible = scene(c, election=rr, read=False)[0] == decision.source
        except (ValueError, KeyError):
            compatible = False
        if not compatible:
            rr.decisions.create(actor=request.user, app=app, source=decision.source)
    Approval.objects.update_or_create(
        election=rr, app=app, defaults={"choice": c, "approved_by": request.user}
    )
    Event.objects.create(
        actor=request.user,
        election=rr,
        action="اعتماد رمز " + application(rr.catalog, app)["full"] + " · " + c["style"],
    )
    return JsonResponse(dict(approved=c))


@login_required
@require_POST
@transaction.atomic
def load_files(request, rid):
    from .legacy import import_legacy

    require_admin(request)
    rr = get_round(request, rid, True)
    if rr.status != "open" or rr.shortlist:
        return error("الاستيراد متاح للجولة العامة المفتوحة فقط.")
    files = request.FILES.getlist("files")
    if not files or len(files) > 100 or sum(f.size for f in files) > 24 * 1024**2:
        return error("اختر حتى ١٠٠ ملف بحجم إجمالي لا يتجاوز ٢٤ ميغابايت.")
    try:
        with transaction.atomic():
            report = import_legacy(rr, request.user, files)
    except ValueError as exc:
        return error(str(exc))
    Event.objects.create(election=rr, actor=request.user, action=("استيراد · " + report)[:240])
    return JsonResponse({"message": report})


@login_required
def manage(request):
    require_admin(request)
    if request.method == "POST":
        try:
            with transaction.atomic():
                result = change_round(request)
            messages.success(request, result)
        except (ValueError, IntegrityError, TypeError, KeyError, Round.DoesNotExist, OverflowError):
            messages.error(
                request,
                "تعذّر تنفيذ الإجراء. تحقّق من بيانات الجولة وحالتها. يمكن فتح جولة واحدة فقط.",
            )
        return redirect("manage")
    source = "work" if request.GET.get("source") == "work" else "published"
    catalog, revision, source_title, numbers = source_info(source)
    for code, style in catalog["styles"].items():
        style["edition"] = numbers.get(code)
    items = list(Round.objects.defer("catalog").annotate(style_data=F("catalog__styles")))
    for rr in items:
        rr.entries = ordered_styles(rr.style_data or {})
        rr.participating = [
            st["name"] + (f" (إصدار {rr.style_versions[k]})" if k in (rr.style_versions or {}) else "")
            for k, st in rr.entries if st["enabled"]
        ]
        rr.count = rr.votes.exclude(submitted=None).count() + rr.imports.count()
        rr.drafts = rr.votes.exclude(draft=None).count()
    return render(
        request,
        "manage.html",
        dict(
            angle_feature=settings.INS_ANGLE_VOTING, rounds=items,
            open_round=next((rr for rr in items if rr.status == "open"), None),
            events=Event.objects.select_related("actor", "election").defer("election__catalog")[
                :40
            ],
            visibilities=Round.Visibility.choices,
            default_styles=ordered_styles(catalog["styles"]),
            applications=catalog["apps"], source=source, source_revision=revision,
            source_title=source_title,
        ),
    )


def change_round(request):
    d = request.POST
    op = d["operation"]
    parent = None
    if d.get("rid"):
        parent = Round.objects.select_for_update().get(pk=int(d["rid"]))
    if parent and "revision" in d and d["revision"] != parent.updated_at.isoformat():
        return "تغيّرت الجولة منذ فتح الصفحة. راجع آخر إعداداتها وحاول مجددًا."
    if "show_when_closed" in d and d["show_when_closed"] not in ("0", "1"):
        raise ValueError
    if op != "new" and parent is None:
        raise ValueError
    if op in ("new", "copy", "runoff", "settings"):
        title = d["title"].strip()
        minimum = int(d["minimum"])
        visibility = d["visibility"]
        if (
            not 1 <= len(title) <= 120
            or visibility not in Round.Visibility.values
            or not 1 <= minimum <= 100000
        ):
            raise ValueError
        if op == "settings":
            rr = parent
            msg = "تم تحديث إعدادات الجولة."
        else:
            if op == "new":
                rr = voting_copy(d)
            else:
                rr = Round(catalog=parent.catalog, parent=parent,
                           design_source=f"نسخة من الجولة {parent.pk}", style_versions=parent.style_versions)
            msg = "تم إنشاء مسودة جديدة. يمكنك معاينتها قبل فتح التصويت."
            if op == "runoff":
                if (
                    parent.status != "closed"
                    or d.get("limit") not in ("2", "5")
                    or d.get("order") not in ("votes", "avg")
                ):
                    raise ValueError
                rr.shortlist = runoff(parent, int(d["limit"]), d["order"])
                if not rr.shortlist:
                    return "لم تتأهّل أي تركيبة لهذه التصفية. راجع نصاب الجولة السابقة."
        if rr is None:
            raise ValueError
        if "choose_styles" in d or "styles" in d:
            if op == "settings" and rr.design_source:
                raise ValueError
            select_styles(rr, d.getlist("styles"))
        if op in ("copy", "new", "runoff"):
            if op == "runoff":
                rr.shortlist = {app: kept for app, choices in rr.shortlist.items()
                                if (kept := [c for c in choices if c["style"] != "raff"])}
                if not rr.shortlist:
                    raise ValueError
            retire_raff(rr.catalog)
            if rr.style_versions:
                rr.style_versions.pop("raff", None)
            if not any(st["enabled"] for st in rr.catalog["styles"].values()):
                raise ValueError
        rr.show_when_closed = (
            d.get("show_when_closed") == "1"
            if "show_when_closed" in d
            else parent.show_when_closed
            if parent
            else True
        )
        if settings.INS_ANGLE_VOTING and rr.status == "draft" and (op != "settings" or "angles" in d):
            require_angles = d.get("angles", "1")
            if require_angles not in ("0", "1"):
                raise ValueError
            allowed = rr.catalog["styles"].get("naht", {}).get("enabled")
            rr.angle_policy = policy() if allowed and require_angles == "1" else None
        rr.title, rr.minimum, rr.visibility = title, minimum, visibility
        rr.save()
    elif (
        op == "open"
        and parent
        and parent.status == "draft"
        and not Round.objects.filter(status="open").exists()
    ):
        rr = parent
        if not any(st["enabled"] for st in rr.catalog["styles"].values()):
            return "اختر نمطًا واحدًا على الأقل قبل فتح التصويت."
        verify_catalog(rr.catalog, {k for k, s in rr.catalog["styles"].items() if s["enabled"]})
        if not rr.catalog["styles"].get("naht", {}).get("enabled"):
            rr.angle_policy = None
        rr.status = "open"
        rr.opened_at = timezone.now()
        rr.save()
        msg = "فُتح التصويت على نسخة الجولة المحفوظة."
    elif op == "close" and parent and parent.status == "open":
        rr = parent
        if "show_when_closed" in d:
            rr.show_when_closed = d["show_when_closed"] == "1"
        rr.status = "closed"
        rr.closed_at = timezone.now()
        rr.save()
        msg = "أُغلق التصويت. يمكنك اعتماد الرموز من شاشة النتائج."
    elif op == "archive_visibility" and parent and parent.status == "closed":
        rr = parent
        rr.show_when_closed = d["show_when_closed"] == "1"
        rr.save(update_fields=["show_when_closed", "updated_at"])
        msg = "أُظهرت الجولة للمصوّتين." if rr.show_when_closed else "أُخفيت الجولة عن المصوّتين."
    else:
        raise ValueError
    Event.objects.create(election=rr, actor=request.user, action=msg)
    return msg


@login_required
@require_POST
@transaction.atomic
def design_from(request, rid):
    """Take a fresh snapshot before creating a style without touching a live ballot."""
    require_admin(request)
    source = get_round(request, rid, True)
    if source.design_source:
        return redirect("design")
    if source.status == "draft" and not source.shortlist:
        return redirect("studio_style_new", rid=source.pk)
    name = request.POST.get("title", "").strip()
    if not name or len(name) > 120:
        messages.error(request, "أدخل اسم المسودة في حدود ١٢٠ حرفًا.")
        return redirect("manage")
    draft = Round.objects.create(
        parent=source,
        title=name,
        catalog=retire_raff(source.catalog),
        minimum=source.minimum,
        visibility=source.visibility,
        show_when_closed=source.show_when_closed,
    )
    Event.objects.create(election=draft, actor=request.user, action="نسخ التصاميم لإنشاء نمط جديد")
    messages.success(request, "تم نسخ التصاميم. عدّل النمط هنا وعاين المسودة قبل فتح الجولة.")
    return redirect("studio_style_new", rid=draft.pk)


@login_required
@require_POST
@transaction.atomic
def approve_direction(request, rid, app):
    from .angles import validate
    from .naht import normalize, scene
    require_admin(request)
    rr = get_round(request, rid, True)
    if rr.status != "closed" or not settings.INS_ANGLE_VOTING or not rr.angle_policy:
        return error("اعتماد المنظر متاح بعد إغلاق جولة الزوايا.", 409)
    try:
        chosen = rr.approvals.get(app=app).choice
        source = scene(chosen, election=rr)[0]
        view = normalize(body(request)["view"])
        for rows in (rr.votes, rr.imports):
            for vote in rows.filter(app=app, submitted__viewVote__view=view).values_list("submitted", flat=True):
                direction = validate(rr, vote["choice"], vote["viewVote"], stored=True)
                if direction["source"] == source:
                    rr.decisions.create(app=app, source=source, view=view, actor=request.user)
                    rr.events.create(actor=request.user, action=f"اعتماد زاوية التطبيق {app}")
                    return JsonResponse({"approvedView": view})
    except (ValueError, KeyError, TypeError, OSError, Approval.DoesNotExist):
        pass
    return error("اختر اتجاهًا مقدّمًا للرسم المعتمد نفسه.")
