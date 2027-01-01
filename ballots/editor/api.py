"""Authenticated private documents. Rendering and source IO precede the short write transaction."""
import json
import re
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist, RequestDataTooBig
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET, require_POST

from ..models import EditorReceipt, IconProject, IconRevision
from ..naht import fingerprint
from .sources import authorize, catalog, data_url, open_source, options, resolve
from . import scenes, review
from .svg import check, sanitize


class Conflict(Exception):
    pass


def enabled():
    if not settings.INS_ICON_EDITOR:
        raise Http404


def positive(pk):
    if type(pk) is not int or not 0 < pk < 2**63:
        raise Http404
    return pk


@never_cache
@login_required
@require_GET
@gzip_page
def page(request):
    enabled()
    locator = dict(scope="library")
    query = request.GET
    if "round" in query:
        try:
            locator = dict(scope="round", **{"round":positive(int(query["round"]))})
        except ValueError:
            raise Http404
    elif "work" in query:
        if not request.user.is_superuser:
            raise Http404
        locator = dict(scope="work")
    context = catalog(request, locator)
    context.update(initial={k: query[k] for k in ("app","slot","style","project","group") if k in query},
                   profile=reverse("profile"), user=request.user.pk)
    return render(request, "editor.html", {"editor":context})


def document(source, value):
    check(type(value) is dict and value["schema"] == "insiyab.icon/1")
    selected = value.get("selected","")
    check(type(selected) is str and len(selected)<=80)
    if source["format"]=="glb":
        model = scenes.clean(source,value["model"])
        check(selected.isdecimal() and int(selected)<len(model["parts"]))
        return dict(schema=value["schema"], model=model, selected=selected)
    check(source["format"] in ("svg","raster"), "نوع الملف غير مدعوم")
    raster = "urn:insiyab:raster" if source["format"]=="raster" else None
    return dict(schema=value["schema"], svg=sanitize(value["svg"], raster=raster), selected=selected)


def picture(source, doc):
    raster = data_url(source) if source["format"]=="raster" else None
    return HttpResponse(sanitize(doc["svg"], raster=raster), content_type="image/svg+xml")


@never_cache
@login_required
@require_GET
def media(request, rid, role):
    if not settings.INS_ICON_EDITOR:
        from ..models import CollectionIcon
        if not CollectionIcon.objects.filter(group__user=request.user,art__projectVersion=positive(rid)).exists():
            raise Http404
    version = get_object_or_404(IconRevision.objects.select_related("project"),
                                pk=positive(rid), project__owner=request.user)
    source = version.project.source
    authorize(request, source)
    return deliver(version,role)


@never_cache
@login_required
@require_GET
def review_media(request, rid, role):
    from ..models import DesignSubmission
    item=get_object_or_404(DesignSubmission.objects.select_related("version__project"),pk=positive(rid))
    if not review.accessible(request,item):
        raise Http404
    return deliver(item.version,role)


def deliver(version,role):
    from .sources import material
    source = version.project.source
    if role=="peer" and source.get("key")=="nuqta" and "dark" in source["hashes"]:
        peer = "preview" if source["role"]=="dark" else "dark"
        response = HttpResponse(sanitize(material(source,peer).decode()),content_type="image/svg+xml")
    elif source["format"]=="glb" and role=="model":
        response = HttpResponse(scenes.exported(version), content_type="model/gltf-binary")
    elif source["format"]=="glb" and role=="preview":
        response = HttpResponse(bytes(version.preview), content_type="image/png")
    elif role=="preview":
        response = picture(source, document(source, version.document))
    else:
        raise Http404
    return protected_media(response)


@never_cache
@login_required
@require_GET
def draft_preview(request, pk):
    enabled()
    project = get_object_or_404(IconProject, pk=positive(pk), owner=request.user, source__scope="import")
    source = project.source
    authorize(request, source)
    return protected_media(picture(source, document(source, project.draft)))


def protected_media(response):
    response["Content-Security-Policy"] = "sandbox; default-src 'none'; img-src data:; style-src 'unsafe-inline'"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def summary(project, version=None):
    src = project.source
    result = dict(id=project.pk, name=project.name, revision=project.revision, archived=project.archived,
                  app=src.get("app"), label=src.get("filename") or src.get("name","SVG"), style=src["style"], slot=src["slot"],
                  modified=project.modified.isoformat())
    if version is None:
        version = project.versions.only("number", "digest").order_by("-number").first()
    if version:
        if src["format"]=="glb":
            result["model"]=reverse("editor_media",args=(version.pk,"model"))
        result.update(saved=version.number, version=version.pk,
                      draftChanged=fingerprint(project.draft) != version.digest,
                      preview=reverse("editor_media",args=(version.pk,"preview")))
    if src["scope"] == "import":
        result["preview"] = reverse("draft_preview", args=(project.pk,))
    return result


def load(source, project=None, number=None):
    result = dict(source=source, content=open_source(source), revision=0)
    if project:
        result.update(summary(project))
        if number:
            value = get_object_or_404(project.versions, number=positive(number)).document
        else:
            value = project.draft
        result["document"] = document(source,value)
    return result


def label(data):
    name = data["name"]
    check(type(name) is str and 0 < len(name.strip()) <= 70, "تحقق من اسم النسخة")
    return name.strip()


def persist(request, data, rows):
    token, key, op = data["token"], fingerprint(data), data["op"]
    check(re.fullmatch("[0-9a-f]{32,64}",token))
    receipts = EditorReceipt.objects.filter(owner=request.user)
    def replay():
        hit = receipts.filter(token=token).first()
        if hit:
            if hit.fingerprint != key:
                raise Conflict
            return hit.response
    hit = replay()
    if hit:
        return hit
    pk = positive(data["project"]) if data.get("project") is not None else None
    revision = data["revision"]
    check(type(revision) is int and revision >= 0)
    source = get_object_or_404(rows,pk=pk).source if pk else resolve(request,data["source"])
    authorize(request,source)
    draft = op in ("draft","save","fork")
    if draft:
        doc = document(source,data["document"])
    writing = op in ("save","fork")
    if writing:
        name, note = label(data), data.get("note","")
        check(type(note) is str and len(note)<=600)
    files = scenes.artifacts(source,doc["model"]) if writing and source["format"]=="glb" else {}
    with transaction.atomic():
        request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
        hit = replay()
        if hit:
            return hit
        if pk:
            item = get_object_or_404(rows.select_for_update(),pk=pk)
            if op != "fork" and item.revision != revision:
                raise Conflict
            check(not item.archived or op in ("restore","fork"), "هذه النسخة مؤرشفة")
        elif not draft or revision:
            raise Conflict
        if not pk or op=="fork":
            item = IconProject(owner=request.user,source=source,fingerprint=fingerprint(source))
        if draft:
            item.draft = doc
            if writing:
                check(not item.name or item.name==name, "اختر حفظ باسم لإنشاء نسخة مختلفة")
                item.name = name
        elif op=="rename":
            item.name = label(data)
        else:
            check(op in ("archive","restore") and item.name)
            item.archived = op=="archive"
        item.revision += 1
        item.save()
        version = None
        if writing:
            version = IconRevision.objects.create(project=item, document=doc, digest=fingerprint(doc),
                                                  number=item.versions.count()+1, note=note, **files)
        if version and data.get("group"):
            review.collect(request,data,version)
        result = summary(item,version)
        receipts.create(owner=request.user, token=token, fingerprint=key, response=result)
        return result


def dispatch(request, data):
    op = data["op"]
    if op=="submit":
        return review.submit(request,data)
    if op=="collect":
        return review.collect(request,data)
    rows = IconProject.objects.filter(owner=request.user)
    if op=="list":
        return dict(items=[summary(x) for x in rows.order_by("-modified").iterator(chunk_size=10)])
    if op=="options":
        return dict(images=options(request,data["source"]))
    if op=="open":
        item = get_object_or_404(rows, pk=positive(data["project"]))
        authorize(request,item.source)
        check(not item.archived, "استعد المشروع المؤرشف أولًا")
        return load(item.source,item,data.get("number"))
    if op=="load":
        locator = data["source"]
        source = resolve(request,locator)
        item = rows.filter(fingerprint=fingerprint(source),name=None).first()
        return load(source,item)
    return persist(request,data,rows)


@never_cache
@login_required
@require_POST
def api(request):
    enabled()
    try:
        if len(request.body)>2*1024*1024:
            raise RequestDataTooBig
        data = json.loads(request.body)
        check(type(data) is dict)
        return JsonResponse(dispatch(request,data))
    except RuntimeError:
        return JsonResponse(dict(error="تعذّر التصيير. حاول ثانية."),status=503)
    except RequestDataTooBig:
        return JsonResponse(dict(error="تجاوز المستند حد الحجم"),status=413)
    except (Conflict, IntegrityError) as exc:
        message = "الاسم مستخدم أو توجد مسودة أحدث" if isinstance(exc,IntegrityError) else "تغيّرت النسخة في نافذة أخرى"
        return JsonResponse(dict(error=message),status=409)
    except (ObjectDoesNotExist, StopIteration, OSError, Http404):
        return JsonResponse(dict(error="تعذر الوصول إلى المصدر أو النسخة"),status=404)
    except (TypeError, ValueError, KeyError, IndexError, OverflowError, RecursionError, AttributeError) as exc:
        message = str(exc) if type(exc) is ValueError and str(exc)[:1] >= "ء" else "بيانات المستند غير صالحة"
        return JsonResponse(dict(error=message),status=400)
