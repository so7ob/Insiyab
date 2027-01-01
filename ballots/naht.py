"""Absolute Naht views. Resolve every request against an authorized, pinned source."""
from hashlib import sha256
import json
import math
import zlib

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from .artwork.archive import digest
from .artwork.library import path_for
from .domain import application, clean_choice, require, records_for
from .models import ArtworkPack, CollectionIcon, SavedView

VIEW = "insiyab.view/1"


def number(value, low, high):
    require(type(value) in (int, float) and low <= value <= high and math.isfinite(value))
    return value


def normalize(raw):
    require(type(raw) is dict and set(raw) == {"schema", "azimuthDeg", "elevationDeg", "zoom"}
            and raw["schema"] == VIEW)
    return dict(schema=VIEW, azimuthDeg=round(number(raw["azimuthDeg"], -360, 360) % 360, 2) % 360,
                elevationDeg=round(number(raw["elevationDeg"], -89.38, 89.38), 2),
                zoom=round(number(raw["zoom"], .48, 2.7), 4))


def identity(choice, edition, pack, slot, row):
    require(row["id"] == choice["artworkId"] and "model" in row)
    return dict(artworkId=row["id"], kind=choice["kind"], edition=edition, pack=pack,
                slot=slot, modelSha=row["model"]["sha256"], revision=row["revision"])


def scene(choice, *, election=None, frozen=None, read=True):
    """choice has already been validated or comes from an owner-scoped snapshot."""
    require(choice["style"] == "naht")
    if frozen:
        app, edition = frozen["app"], frozen["edition"]
    else:
        app = application(election.catalog, choice["appId"])
        edition = (election.style_versions or {}).get("naht")
    if not choice.get("ref") and "artworkId" not in choice:
        from .editor.scenes import exported
        from .models import IconRevision
        if frozen:
            extra = frozen.get("extra") or {}
        else:
            token = app["ideas"][choice["idea"]-1][choice["variant"]+2][1]
            extra = app.get("extras",{}).get(token,{})
        require(extra.get("model") and extra["onlyStyle"]=="naht")
        version = get_object_or_404(IconRevision,pk=extra["iconRevision"])
        raw = exported(version)
        ref = dict(artworkId=extra["identity"],kind="design",edition=edition,pack=None,
                   slot=extra["identity"],modelSha=digest(raw),revision=str(version.pk))
        return ref,extra["view"],raw
    if "artworkId" in choice:
        slot = "native" if choice["kind"] == "native" else f'{choice["idea"]}-{choice["variant"]}'
        if frozen:
            pack = frozen["pack"]
            row = ArtworkPack.objects.get(pk=pack, slug=app["slug"]).records["naht"][slot]
        else:
            pack = app["artwork"]["naht"]
            row = records_for(election, app, "naht")[slot]
        ref = identity(choice, edition, pack, slot, row)
        data = path_for(row["model"]).read_bytes() if read else None
        if read:
            require(digest(data) == ref["modelSha"])
        return ref, row["view"], data

    # The bundled orbit belongs only to the original, never to an alternative.
    require(choice["ref"] == "naht" and not app.get("customApp") and
            "naht" not in app.get("customImages", []) and app.get("orbit") ==
            f'/static/art/glb/{app["slug"]}.bin')
    data = zlib.decompress((settings.BASE_DIR / app["orbit"][1:]).read_bytes())
    ref = dict(artworkId=app["slug"]+"/native/naht/legacy", kind="native", slot="native",
               edition=edition, pack=None, modelSha=digest(data), revision="legacy")
    return ref, app["view"], data


def resolve(request, source):
    from .design import published
    from .views import get_round
    require(type(source) is dict)
    if "editor" in source and settings.INS_ICON_EDITOR:
        from .editor import sources
        from .models import IconProject
        if "project" in source:
            pid = source["project"]
            require(type(pid) is int and 0<pid<2**63)
            src = get_object_or_404(IconProject,owner=request.user, pk=pid).source
            sources.authorize(request,src)
        else:
            src = sources.resolve(request,source["editor"])
        require(src["format"]=="glb")
        raw = sources.material(src)
        ref = dict(artworkId=src["artworkId"] if src.get("pack") else src["app"]+"/native/naht/legacy",
                   kind=src["kind"],slot=src.get("recordSlot","native"),edition=src["edition"],
                   pack=src.get("pack"),modelSha=digest(raw),revision=src.get("revision","legacy"))
        if src.get("revisionSource"):
            ref.update(artworkId=src["artworkId"],slot=src["artworkId"],revision=str(src["revisionSource"]))
        return {"palette":"default"}, (ref,src["origin"],raw)
    if "group" in source:
        require(type(source["group"]) is int and 0 < source["group"] < 2**63)
        item = get_object_or_404(CollectionIcon, group_id=source["group"], group__user=request.user,
                                 slug=source["slug"])
        c = item.art["choice"]
        return c, scene(c, frozen=item.art)
    if "round" in source:
        require(type(source["round"]) is int)
        scope = get_round(request, source["round"])
    else:
        scope = published()
        from .editor.review import expand
        expand(scope.catalog)
        require(source["version"] == scope.pk)
    c = clean_choice(scope, source["choice"]["appId"], source["choice"])
    return c, scene(c, election=scope)


def fingerprint(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def preview(user, choice, resolved, view, dark):
    from .rendering import render
    ref, origin, raw = resolved
    colors = choice["colors"] if choice["palette"] != "default" else None
    key = "naht-1-" + fingerprint([user.pk, ref, origin, colors, view, dark])
    png = cache.get(key)
    if png is None:
        png = render(raw, origin, view, colors=colors, dark=dark)
        cache.set(key, png, 900)
    return HttpResponse(png, content_type="image/png")


@transaction.atomic
def update(user, rows, data, key, ref):
    # Serialize the first favorite as well as edits to existing rows.
    user.__class__._default_manager.select_for_update().get(pk=user.pk)
    op = data["op"]
    if "id" in data:
        require(type(data["id"]) is int and 0 < data["id"] < 2**63)
        record = get_object_or_404(rows.select_for_update(), pk=data["id"])
    else:
        require(op == "save")
        record = SavedView(owner=user, fingerprint=key, source=ref)
    if op == "delete":
        record.delete()
        return
    require(op == "save")
    name = data.get("name", record.name)
    require(type(name) is str and 0 < len(name.strip()) <= 70 and name.isprintable())
    record.name = name.strip()
    record.view = normalize(data.get("view", record.view))
    record.favorite = data.get("favorite", record.favorite)
    require(type(record.favorite) is bool)
    if record.favorite:
        rows.filter(favorite=True).exclude(pk=record.pk).update(favorite=False)
    record.save()
    return record.pk


@login_required
@require_POST
def views_api(request):
    from .views import body, error
    try:
        data = body(request)
        op = data["op"]
        if op != "preview" and not settings.INS_SAVED_VIEWS:
            raise Http404
        c, resolved = resolve(request, data["source"])
        ref, origin, raw = resolved
        if op == "preview":
            return preview(request.user, c, resolved, normalize(data["view"]), data.get("dark") is True)
        key = fingerprint(ref)
        rows = SavedView.objects.filter(owner=request.user, fingerprint=key)
        selected = update(request.user, rows, data, key, ref) if op != "list" else None
        return JsonResponse(dict(selected=selected, source=ref, origin=origin, views=list(
            rows.order_by("-modified", "-pk").values("id", "name", "favorite", "view"))))
    except IntegrityError:
        return error("لديك زاوية بهذا الاسم. اختر اسمًا آخر.", 409)
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, ArtworkPack.DoesNotExist):
        return error("تعذّر التحقق من الرسم أو الزاوية.")
    except (OSError, RuntimeError, zlib.error):
        return error("تعذّرت معاينة المجسّم. لم تتغيّر الزاوية المحفوظة.", 503)
