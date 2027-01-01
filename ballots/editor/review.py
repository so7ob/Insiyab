"""Immutable submissions. Only a style publication can extend a new ballot."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .. import editions
from ..design import published, workspace
from ..models import (Collection, CollectionIcon, DesignEvent, DesignSubmission, IconRevision)
from .sources import authorize
from .svg import check


def app_for(catalog, slug, key):
    check(key!="raff" and catalog["styles"][key]["enabled"], "النمط غير متاح")
    return next(a for a in catalog["apps"] if a["slug"]==slug)


def version_for(request, data):
    from .api import positive
    version = get_object_or_404(IconRevision.objects.select_related("project"),pk=positive(data["version"]),
                                project__owner=request.user,project__archived=False)
    authorize(request,version.project.source)
    return version


def submit(request, data):
    v = version_for(request,data)
    src = v.project.source
    slug, key, idea = data["app"], data["style"], data["idea"]
    app = app_for(published().catalog,slug,key)
    check(data["rights"] is True and type(idea) is int and 1<=idea<=len(app["ideas"]))
    check(src.get("app",slug)==slug and src.get("key",key)==key, "اختر تطبيق المصدر ونمطه")
    check((src["format"]=="glb")== (key=="naht"),"يلزم مجسّم صالح لنمط نحت")
    check(key!="nuqta" or "dark" in src["hashes"] and "preview" in src["hashes"],
          "يلزم مصدر نهاري وليلي لنمط نقطة")
    item, created = DesignSubmission.objects.get_or_create(version=v, defaults=dict(
        app=slug, style=key, idea=idea, anchor=app["ideas"][idea-1][2][1],title=v.project.name))
    check((item.app,item.style,item.idea)==(slug,key,idea), "قُدّمت المراجعة من قبل")
    return dict(id=item.pk, version=v.pk, number=v.number, status=item.status, created=created)


def asset(version, key, app, submission=None):
    def link(role):
        if submission:
            return reverse("review_media",args=(submission.pk,role))
        return reverse("editor_media",args=(version.pk,role))
    source = version.project.source
    result = dict(url=link("preview"), colors=app["tones"][key][:6],onlyStyle=key,
                  iconRevision=version.pk,identity=f'icon/{version.pk}/{version.digest}',license=source["license"])
    if source["format"]=="glb":
        model = version.document["model"]
        c = model.get("defaultView",model["camera"])
        result.update(model=link("model"),view=[c["az"],c["el"]],zoom=c["zoom"])
    if key=="nuqta" and "dark" in source["hashes"] and "preview" in source["hashes"]:
        if source["role"]=="dark":
            result.update(dark=result["url"],url=link("peer"))
        else:
            result["dark"]=link("peer")
    return result


@transaction.atomic
def collect(request,data,version=None):
    from .api import Conflict, positive
    v = version or version_for(request,data)
    src = v.project.source
    slug = src.get("app",data.get("app"))
    key = src.get("key",data.get("style"))
    cat = published().catalog
    app = app_for(cat,slug,key)
    check(src["format"]=="glb" or key!="naht")
    group = get_object_or_404(Collection.objects.select_for_update(),user=request.user,pk=positive(data["group"]))
    current = group.icons.filter(slug=slug).first()
    revision=data.get("groupRevision",data.get("revision"))
    check(type(revision) is int and revision>=0)
    if current and current.art.get("projectVersion")==v.pk and group.revision==revision+1:
        return dict(id=group.pk,revision=group.revision)
    if group.revision!=revision or current and data.get("replace") is not True:
        raise Conflict
    extra = asset(v,key,app)
    choice = dict(appId=app["id"],ref="",style=key,palette="default",colors=extra["colors"],idea=1,variant=0)
    item = dict(projectVersion=v.pk,choice=choice,name=v.project.name,edition=src.get("edition"),
                style=cat["styles"][key]["name"],engine=cat["styles"][key]["engine"],
                app=dict(id=app["id"],slug=slug,ar=app["ar"],images={}),token="private_"+str(v.pk),extra=extra)
    CollectionIcon.objects.update_or_create(group=group,slug=slug,defaults={"art":item})
    group.revision+=1
    group.save()
    return dict(id=group.pk,revision=group.revision)


def expand(catalog):
    """Append at the end of an existing idea, preserving every earlier slot."""
    for app in catalog["apps"]:
        for key, items in app.get("approvedArt",{}).items():
            if not catalog["styles"].get(key,{}).get("enabled"):
                continue
            for token, entry in sorted(items.items()):
                if token in app.get("extras",{}):
                    continue
                row = next((r for r in app["ideas"] if r[2][1]==entry["anchor"]),None)
                check(row is not None,"تغيّر ارتباط فكرة الرمز المعتمد")
                row.append([entry["name"],token])
                app.setdefault("extras",{})[token]=entry["asset"]


def accept(work, proposal, actor):
    key=proposal.style
    app=app_for(work.catalog,proposal.app,key)
    check(app["ideas"][proposal.idea-1][2][1]==proposal.anchor,"تغيّرت الفكرة")
    edition=editions.heads().get(key)
    if not edition or edition.state=="published":
        edition=editions.start(work,key,actor,edition.number+1 if edition else 1)
    check(edition.state=="draft","أعد فتح مسودة النمط قبل قبول التعديل")
    entries=app.setdefault("approvedArt",{}).setdefault(key,{})
    entries["proposal_"+str(proposal.pk)]=dict(anchor=proposal.anchor,name=proposal.title,
                                             asset=asset(proposal.version,key,app,proposal))
    editions.record_edits(work)
    work.save(update_fields=["catalog","updated_at"])
    proposal.edition=edition


@transaction.atomic
def decide(request):
    from .api import positive
    work=workspace(True)
    item=get_object_or_404(DesignSubmission.objects.select_for_update(),pk=positive(int(request.POST["submission"])))
    if request.POST["revision"]!=work.updated_at.isoformat() or item.status!="pending":
        return review_page(request, "تغيّرت المراجعة. راجع القرار الحالي قبل المتابعة.", 409)
    action=request.POST["action"]
    reason=request.POST.get("reason","").strip()
    check(action in ("accept","reject","change") and len(reason)<=600 and (reason or action=="accept"),
          "اختر قرارًا واكتب سبب الرفض أو طلب التعديل")
    if action=="accept":
        accept(work,item,request.user)
    item.status,item.reason,item.reviewer,item.decided_at=action,reason,request.user,timezone.now()
    item.save()
    DesignEvent.objects.create(actor=request.user,action=f"{item.get_status_display()} · {item.pk} · {item.style}")
    return redirect("editor_review")


@never_cache
@login_required
@require_http_methods(["GET","POST"])
def review(request):
    if not settings.INS_ICON_EDITOR:
        raise Http404
    if request.method=="POST":
        if not request.user.is_superuser:
            raise PermissionDenied
        try:
            return decide(request)
        except (ValueError,KeyError,StopIteration,IndexError):
            return review_page(request, "راجع الفكرة وحالة مسودة النمط وسبب القرار", 400)
    return review_page(request)


def review_page(request, warning="", status=200):
    rows=DesignSubmission.objects.select_related("version","edition","reviewer","version__project").defer(
        "version__project__draft","version__project__source",
        "version__model","version__preview","version__document","edition__catalog")
    if not request.user.is_superuser:
        rows=rows.filter(version__project__owner=request.user)
    items = list(rows.order_by("-pk"))
    if items:
        catalog = published().catalog
        apps = {a["slug"]: a["ar"] for a in catalog["apps"]}
        for row in items:
            row.app_label = apps.get(row.app, row.app)
            row.style_label = catalog["styles"].get(row.style, {}).get("name", row.style)
    return render(request, "review.html", dict(
        items=items, warning=warning, reason=request.POST.get("reason", "")[:600],
        target=request.POST.get("submission"),
        revision=workspace().updated_at.isoformat() if request.user.is_superuser else "",
    ), status=status)


def accessible(request,item):
    from ..views import rounds
    if settings.INS_ICON_EDITOR and (request.user.is_superuser or item.version.project.owner_id==request.user.pk):
        return True
    if item.status!="accept":
        return False
    key="proposal_"+str(item.pk)
    def visible(record):
        return record.catalog["styles"].get(item.style,{}).get("enabled") and any(
            key in a.get("approvedArt",{}).get(item.style,{}) for a in record.catalog["apps"])
    return (visible(published()) or any(visible(rr) for rr in rounds(request.user).filter(catalog__icontains=key))
            or CollectionIcon.objects.filter(group__user=request.user,art__extra__iconRevision=item.version_id).exists())
