"""Administrator-only previews. A preview stores no uploaded ZIP on the server."""
from base64 import b64encode
from zipfile import BadZipFile, ZipFile

from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from .archive import STYLES, MIB
from .importer import process, scan
from .library import failures, path_for, refs, url
from ..design import workspace
from ..editions import heads
from ..models import ArtworkImport, ArtworkPack
from ..studio import _context


def upload(request, work):
    data = request.POST
    file = request.FILES.get("archive")
    style = data.get("style") or None
    draft = data.get("draft", "").strip()
    stamp = data.get("revision")
    apply = data.get("operation") == "apply"
    if (not file or file.size > 39*MIB or (style and style not in STYLES) or
            draft and (not style or not draft.isdecimal() or len(draft) > 9)):
        return JsonResponse({"error": "راجع الملف والنمط ورقم الإصدار قيد التطوير."}, status=400)
    if stamp != work.updated_at.isoformat():
        return JsonResponse({"error": "تغيّرت نسخة العمل. أعد تحميل الصفحة."}, status=409)
    try:
        packs, report = scan([file])
        if report["errors"]:
            return JsonResponse({"error": "تعذّر قراءة الحزمة. اختر ملف ZIP صالحًا لحزم انسياب ثم أعد المحاولة.",
                                 "field": "archive"}, status=400)
        slug, pack = next(iter(packs.items()))
        fingerprint = [request.user.pk, stamp, pack["sha"], style, draft]
        if apply:
            previous = signing.loads(data.get("preview", ""), salt="artwork.preview", max_age=900)
            if previous != fingerprint:
                raise ValueError("تغيّر الملف أو النمط. أعد المعاينة.")
        process(packs, report, apply=apply, actor=request.user, stamp=stamp,
                style=style, draft=int(draft) if draft else None)
    except (ValueError, signing.BadSignature, OSError, BadZipFile):
        message = "تعذّر تطبيق الحزمة. راجع إصدار النمط ورقم المسودة وجدّد المعاينة."
        if apply:
            ArtworkImport.objects.create(actor=request.user, report={"errors": [message]})
        return JsonResponse({"error": message}, status=400)
    if apply:
        return JsonResponse({"applied": True})
    samples = []
    with ZipFile(file) as z:
        for key in [style] if style else STYLES:
            ref = pack["index"][key]["1-0"]["preview"]
            raw = z.read(pack["root"]+ref["file"])
            samples.append({"name": work.catalog["styles"][key]["name"],
                            "src": f'data:{ref["mime"]};base64,{b64encode(raw).decode()}'})
    return JsonResponse({
        "slug": slug, "revision": pack["manifest"]["revision"], "editions": report["editions"],
        "samples": samples, "preview": signing.dumps(fingerprint, salt="artwork.preview"),
    })


def details(pack, key, choices):
    items = pack.records[key]
    bad = failures(items)
    names = {s["slot"]: s["name"] for row in pack.metadata["ideas"] for s in row["symbols"]}
    rows = []
    for slot, item in sorted(items.items(), key=lambda x: (x[0] != "native", x[0])):
        rows.append(dict(
            slot=slot, name=item.get("name") or names.get(slot), item=item,
            src=url(pack.sha, key, slot), dark=url(pack.sha, key, slot, "dark") if "dark" in item else "",
            missing=any(ref["file"] in bad for ref in refs({slot: item})),
        ))
    return dict(pack=pack, key=key, selected=dict(choices)[key], rows=rows, failures=bad)


@login_required
@require_http_methods(["GET", "POST"])
def management(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    work = workspace()
    if request.method == "POST":
        return upload(request, work)
    choices = [(s, work.catalog["styles"][s]["name"]) for s in STYLES]
    ctx = {**_context(work), "choices": choices}
    if request.GET.get("pack"):
        key = request.GET.get("style", "odoo")
        if key not in STYLES:
            raise Http404
        pack = get_object_or_404(ArtworkPack, pk=request.GET["pack"])
        return render(request, "studio/pack.html", {**ctx, **details(pack, key, choices)})

    full = request.GET.get("verify") == "1"
    packs = ArtworkPack.objects.defer("metadata", "licenses").order_by("-created_at")
    found = {p.sha: p for p in packs}
    matrix, complete, issues = [], 0, []
    for app in work.catalog["apps"]:
        if app.get("customApp"):
            continue
        cells = []
        for key in STYLES:
            sha = app.get("artwork", {}).get(key)
            pack = found.get(sha)
            bad = []
            if pack:
                records = pack.records[key]
                if full:
                    bad = failures(records)
                else:
                    for ref in refs(records):
                        try:
                            if path_for(ref).stat().st_size != ref["bytes"]:
                                bad.append(ref["file"])
                        except (ValueError, OSError):
                            bad.append(ref["file"])
                if not bad:
                    complete += 1
            elif sha:
                bad = ["manifest.json"]
            if bad:
                issues.append((app["ar"], key, bad))
            versions = sorted({r["revision"] for r in pack.records[key].values()
                               if r["kind"] == "design"}) if pack else []
            cells.append((key, pack, bad, " · ".join(versions), work.catalog["styles"][key]["name"]))
        matrix.append((app, cells))
    ctx.update(missing=len(matrix)*len(STYLES)-complete, matrix=matrix, packs=list(found.values()), complete=complete, full=full, issues=issues,
               total=len(matrix)*len(STYLES), history=ArtworkImport.objects.select_related("actor")[:50],
               drafts=[e for k, e in heads().items() if k in STYLES and e.state != "published"])
    return render(request, "studio/packs.html", ctx)
