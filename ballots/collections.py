"""Private named sets store rendering inputs only, never a ballot or a writable media URL."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET, require_http_methods

from . import views
from .design import published, workspace
from .domain import application, clean_choice, require, HEX
from .models import Collection, CollectionIcon
from .preview import preview_sources
from .studio import title


class Conflict(Exception):
    pass


def freeze(catalog, choice, versions):
    a = application(catalog, choice["appId"])
    key, i, v = choice["style"], choice["idea"], choice["variant"]
    if "artworkId" in choice:
        from .domain import drawings
        slot = "native" if choice["kind"] == "native" else f"{i}-{v}"
        style = catalog["styles"][key]
        app = {k: a[k] for k in ("id", "slug", "ar")}
        app["images"] = {}
        for field in ("tones", "images"):
            app[field] = {k: value for k, value in a[field].items() if k in (key, key+"Dark")}
        return {
            "app": app, "choice": choice, "engine": style["engine"], "style": style["name"],
            "edition": (versions or {}).get(key), "slot": slot, "pack": a["artwork"][key],
            "record": drawings(None, a, key)[slot],
            "name": a["native"][key][2] if slot == "native" else a["ideas"][i-1][v+2][0],
        }
    row = a["ideas"][i - 1]
    label, token = row[v + 2]
    style = catalog["styles"][key]
    # Only include the chosen image and its painting parameters. This record is
    # sufficient even when its originating application or style is no longer listed.
    app = {k: a[k] for k in ("id", "slug", "ar")}
    if choice["ref"] == "naht" and "naht" not in a.get("customImages", []) and a.get("orbit"):
        app.update(orbit=a["orbit"], view=a["view"])
    if choice["ref"]:
        label = a["native"][key][2]
        for field in ("images", "repaint", "tones", "size"):
            app[field] = {k: val for k, val in a.get(field, {}).items()
                          if k in (key, key + "Dark")}
    else:
        app["images"] = {}
    extra = None if choice["ref"] else a.get("extras", {}).get(token)
    if extra:
        extra = extra.get("byStyle", {}).get(key, extra)
        extra = {k: extra[k] for k in ("url", "dark", "colors", "identity", "model", "view", "iconRevision", "onlyStyle") if k in extra}
    return {
        "app": app, "choice": choice, "name": label, "engine": style["engine"],
        "style": style["name"], "edition": (versions or {}).get(key),
        "token": token, "extra": extra,
        "index": sum(len(idea) - 2 for idea in a["ideas"][:i - 1]) + v + 1,
    }


def from_round(request, data):
    rid = data["round"]
    require(type(rid) is int)
    rr = views.get_round(request, rid, True)
    require(rr.status in ("open", "closed"))
    items = data["items"]
    require(type(items) is list and 0 < len(items) <= len(rr.catalog["apps"]))
    rows = {r.app: r for r in rr.votes.filter(user=request.user)}
    frozen = {}
    for item in items:
        app = item["app"]
        require(type(app) is int and app in rows and type(item["revision"]) is int)
        row = rows[app]
        if row.revision != item["revision"]:
            raise Conflict
        field = item["field"]
        require(field == "submitted" or (field == "draft" and rr.status == "open"))
        vote = getattr(row, field)
        require(vote is not None)
        c = clean_choice(rr, app, vote["choice"])
        art = freeze(rr.catalog, c, rr.style_versions)
        if vote.get("viewVote"):
            art["view"] = vote["viewVote"]["view"]
        frozen[art["app"]["slug"]] = art
    require(len(frozen) == len(items))
    return frozen


def from_library(data):
    workspace(True)
    library = published()
    from .editor.review import expand
    expand(library.catalog)
    if data["version"] != library.pk:
        raise Conflict
    choice = data["choice"]
    require(choice["style"] != "raff")
    checked = clean_choice(library, choice["appId"], choice)
    art = freeze(library.catalog, checked, library.style_versions)
    return {art["app"]["slug"]: art}


def mine(user):
    return Collection.objects.filter(user=user)


def serialize(group):
    return dict(id=group.pk, name=group.name, revision=group.revision)


@login_required
@require_GET
def listing(request):
    groups = mine(request.user).annotate(total=Count("icons"))
    if request.GET.get("format") == "json":
        return JsonResponse({"groups": [
            {**serialize(group), "apps": [i.slug for i in group.icons.all()]}
            for group in groups.prefetch_related("icons")
        ]})
    return render(request, "collections/list.html", {"groups": groups})


@login_required
@require_GET
@gzip_page
def detail(request, pk):
    if not 0 < pk < 2**63:
        raise Http404
    group = get_object_or_404(mine(request.user), pk=pk)
    library = published()
    from .editor.review import expand
    expand(library.catalog)
    from .artwork.library import retire_raff
    retire_raff(library.catalog)
    boot = {
        "savedViews": settings.INS_SAVED_VIEWS,
        "userId": request.user.pk, "id": library.pk, "name": request.user.get_username(),
        "status": "library", "mine": [], "shortlist": {}, "group": serialize(group),
        "items": [item.art for item in group.icons.all()],
        "previewSources": preview_sources(library),
        "catalog": views.visible_catalog(library.catalog),
    }
    return render(request, "collections/detail.html", {"group": group, "boot": boot})


@transaction.atomic
def write(request, data):
    pk = data.get("id")
    if pk is None:
        require(data["op"] in ("create", "round"))
        group = Collection(user=request.user)
    else:
        require(type(pk) is int and 0 < pk < 2**63)
        group = get_object_or_404(mine(request.user).select_for_update(), pk=pk)
        if type(data.get("revision")) is not int or data["revision"] != group.revision:
            raise Conflict
    op = data["op"]
    if op == "delete" and pk:
        group.delete()
        return {"deleted": True}
    if not pk or op == "rename":
        require(type(data["name"]) is str)
        group.name = title("اسم المجموعة").clean(data["name"])
    incoming = {}
    if op == "round":
        incoming = from_round(request, data)
    elif op == "library" and pk:
        incoming = from_library(data)
    elif op == "recolor" and pk:
        require(type(data["slug"]) is str)
        item = get_object_or_404(group.icons, slug=data["slug"])
        colors = data["colors"]
        choice = item.art["choice"]
        require(type(colors) is list and len(colors) == len(choice["colors"]))
        require(all(type(c) is str and HEX.fullmatch(c) for c in colors))
        if choice["colors"] != colors:
            choice.update(palette="custom", colors=[c.upper() for c in colors])
        incoming = {item.slug: item.art}
    elif op == "remove" and pk:
        require(type(data["slug"]) is str)
        get_object_or_404(group.icons, slug=data["slug"]).delete()
    else:
        require(op == "create" and not pk or op == "rename" and pk)
    if "view" in data:
        from .naht import normalize, scene
        require(settings.INS_SAVED_VIEWS and op in ("recolor", "library"))
        art = next(iter(incoming.values()))
        scene(art["choice"], frozen=art)
        art["view"] = normalize(data["view"])
    group.revision += 1
    group.save()
    if incoming:
        CollectionIcon.objects.bulk_create(
            [CollectionIcon(group=group, slug=k, art=v) for k, v in incoming.items()],
            update_conflicts=True, unique_fields=["group", "slug"], update_fields=["art"],
        )
    result = serialize(group)
    if op in ("recolor", "library"):
        result["item"] = next(iter(incoming.values()))
    return result


@login_required
@require_http_methods(["POST"])
def save(request):
    try:
        return JsonResponse(write(request, views.body(request)))
    except Conflict:
        return views.error("تغيّرت المجموعة أو الرموز منذ فتح الصفحة. أعد تحميلها قبل الحفظ.", 409)
    except IntegrityError:
        return views.error("لديك مجموعة بهذا الاسم. اختر اسمًا آخر.", 409)
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, ValidationError, OSError):
        return views.error("راجع اسم المجموعة والرموز المتاحة قبل الحفظ.")
