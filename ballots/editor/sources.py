"""Only the server turns an editor locator into an immutable source snapshot."""
import base64
import io
import re
import zlib
from pathlib import Path

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from PIL import Image

from .. import editions, views
from ..design import published, workspace
from ..domain import require
from ..artwork.archive import digest
from ..artwork.library import path_for, url
from ..models import ArtworkPack, CollectionIcon
from .svg import sanitize, check


def scope(request, locator):
    kind = locator["scope"]
    if kind == "round":
        rid = locator["round"]
        require(type(rid) is int)
        rr = views.get_round(request, rid)
        return rr, dict(scope=kind, round=rid)
    if kind == "work" and request.user.is_superuser:
        work = workspace()
        work.style_versions = editions.numbers()
        return work, dict(scope=kind)
    require(kind == "library")
    from .review import expand
    version = published()
    expand(version.catalog)
    if locator.get("version", version.pk) != version.pk:
        raise Http404
    return version, dict(scope=kind, version=version.pk)


def variant(app, style, slot):
    if slot == "n":
        return app["images"].get(style)
    i, v = map(int, slot.split("-"))
    token = app["ideas"][i-1][v+2][1]
    key = "nuqta" if style == "nuqtaDark" else style
    if key in app.get("artwork", {}) and i <= 5 and v < 4:
        return url(app["artwork"][key], key, slot, "dark" if style != key else "preview")
    extra = app.get("extras", {}).get(token, {})
    if extra.get("onlyStyle",key)!=key:
        return None
    extra = extra.get("byStyle", {}).get(key, extra)
    return extra.get("dark" if style != key else "url")


def catalog(request, locator):
    library, locator = scope(request, locator)
    cat = library.catalog
    styles = {s:info["name"] for s, info in cat["styles"].items()
              if info["enabled"] and (s != "raff" or locator["scope"] == "round")}
    if "nuqta" in styles:
        styles["nuqtaDark"] = "نقطة · ليلي"
    apps = {}
    for a in cat["apps"]:
        icons = {s:a["images"][s] for s in styles if s in a["images"]}
        if not icons:
            continue
        apps[a["slug"]] = dict(i=a["id"], n=a["ar"], en=a.get("en",""), icons=icons,
                               icon=icons.get("v1", next(iter(icons.values()))),
                               thumb=icons.get("naht",""), ideas=[dict(n=r[0], s=[x[0] for x in r[2:]])
                                                                for r in a["ideas"]])
    return dict(scope=locator, apps=apps, styles=styles, views=settings.INS_SAVED_VIEWS)


def options(request, locator):
    library, _ = scope(request, locator)
    app = next(a for a in library.catalog["apps"] if a["slug"] == locator["app"])
    slots = ["n"] + [f"{i}-{j}" for i,row in enumerate(app["ideas"],1) for j in range(len(row)-2)]
    result = {}
    for key, info in library.catalog["styles"].items():
        if not info["enabled"] or (key == "raff" and locator["scope"] != "round"):
            continue
        for style in ([key, key+"Dark"] if key=="nuqta" else [key]):
            for slot in slots:
                image = variant(app, style, slot)
                if image:
                    result[f"{style}/{slot}"] = image
    return result


def local_file(path):
    if path.startswith("/static/art/"):
        root = settings.BASE_DIR / "static/art"
        file = root / path.removeprefix("/static/art/")
    else:
        require(re.fullmatch(r"/media/studio/[0-9]+/[0-9a-f]{32}\.(png|svg)",path))
        root = Path(settings.MEDIA_ROOT) / "studio"
        file = root / path.removeprefix("/media/studio/")
    require(file.resolve().is_relative_to(root.resolve()) and file.is_file())
    return file.read_bytes()


def material(source, role=None):
    if source["scope"] == "import":
        return source["svg"].encode()
    role = role or source["role"]
    if source.get("revisionSource"):
        from .api import deliver
        from ..models import IconRevision
        version = IconRevision.objects.select_related("project").get(pk=source["revisionSource"])
        data = deliver(version,source["roles"][role]).content
    elif source.get("pack"):
        row = ArtworkPack.objects.get(pk=source["pack"],slug=source["app"]).records[
            source["key"]][source["recordSlot"]]
        require(row["id"] == source["artworkId"])
        data = path_for(row[role]).read_bytes()
        require(digest(data) == row[role]["sha256"])
    elif role == "model":
        data = zlib.decompress(local_file(source["orbit"]))
    else:
        data = local_file(source.get("peers",{}).get(role,source["url"]))
    if source.get("hashes"):
        require(digest(data) == source["hashes"][role])
    return data


def authorize(request, source):
    if source["scope"] == "round":
        views.get_round(request, source["round"])
    if source["scope"] == "work" and not request.user.is_superuser:
        raise Http404


def resolve(request, locator):
    require(type(locator) is dict)
    kind = locator["scope"]
    if kind == "import":
        svg = sanitize(locator["svg"], original=True)
        filename = locator.get("filename", "")
        require(type(filename) is str)
        # Keep only a display label. Never use user input as a filesystem path.
        leaf = re.split(r"[/\\]", filename)[-1]
        stem = re.sub(r"[^\w .()-]", "", re.sub(r"\.svg$", "", leaf, flags=re.I)).strip(" .")[:64]
        label = {"filename": stem + ".svg"} if stem else {}
        return dict(scope=kind, svg=svg, style="import", slot="user", format="svg", **label,
                    license="user", hashes={"preview":digest(svg.encode())})
    if kind=="collection":
        group = locator["group"]
        require(type(group) is int and 0 < group < 2**63)
        item = get_object_or_404(CollectionIcon,group__user=request.user,group_id=group,slug=locator["app"])
        art = item.art
        if "projectVersion" in art:
            from ..models import IconRevision
            version=get_object_or_404(IconRevision,pk=art["projectVersion"],project__owner=request.user)
            authorize(request,version.project.source)
        c = art["choice"]
        app, style, edition = art["app"], c["style"], art["edition"]
        slot = "n" if c["ref"] else f'{c["idea"]}-{c["variant"]}'
        pack = art.get("pack")
        extra = art.get("extra") or {}
        image = (art.get("extra") or {}).get("url") or app["images"].get(style)
        src = dict(scope=kind,group=group)
    else:
        library, src = scope(request, locator)
        style, slot = locator["style"], locator["slot"]
        key = "nuqta" if style == "nuqtaDark" else style
        require(library.catalog["styles"][key]["enabled"] and (key!="raff" or kind=="round"))
        app = next(a for a in library.catalog["apps"] if a["slug"]==locator["app"])
        edition = (library.style_versions or {}).get(key)
        require(slot=="n" or re.fullmatch(r"[1-9]\d{0,4}-\d{1,5}",slot))
        image = variant(app,style,slot)
        extra = {}
        if slot!="n":
            i,v = map(int,slot.split("-"))
            token = app["ideas"][i-1][v+2][1]
            extra = app.get("extras",{}).get(token,{})
            require(extra.get("onlyStyle",key)==key)
        pack = app.get("artwork",{}).get(key) if slot=="n" or re.fullmatch("[1-5]-[0-3]",slot) else None
    key = "nuqta" if style == "nuqtaDark" else style
    src.update(app=app["slug"],appId=app["id"],style=style,key=key,slot=slot,edition=edition,
               kind="native" if slot=="n" else "design", role="dark" if key!=style else "preview",
               license=pack or "Insiyab", url=image, name=app["ar"])
    if extra.get("iconRevision"):
        src.update(revisionSource=extra["iconRevision"],artworkId=extra["identity"],license=extra.get("license","user"),
                   roles={r:u.rstrip("/").rsplit("/",1)[1] for r,u in
                          (("preview",extra["url"]),("model",extra.get("model")),("dark",extra.get("dark"))) if u})
        if extra.get("model"):
            src.update(role="model",origin=extra["view"])
    elif pack:
        record_slot = "native" if slot=="n" else slot
        row = ArtworkPack.objects.get(pk=pack,slug=app["slug"]).records[key][record_slot]
        src.update(pack=pack,recordSlot=record_slot,artworkId=row["id"],revision=row["revision"],
                   url=url(pack,key,record_slot,src["role"]))
        if "model" in row:
            src.update(role="model", origin=row["view"])
    else:
        check(image, "لا يوجد ملف مستقل لهذا الرسم")
        if style=="naht" and slot=="n" and "naht" not in app.get("customImages",[]) and app.get("orbit"):
            src.update(orbit=app["orbit"],role="model",origin=app["view"])
        src["artworkId"] = f'{app["slug"]}/{slot}/{key}/legacy'
    roles = [src["role"]]
    if src["role"]=="model":
        roles.append("preview")
    if key=="nuqta":
        if not pack and not src.get("revisionSource") and slot=="n" and app["images"].get("nuqtaDark"):
            src["peers"] = dict(preview=app["images"]["nuqta"],dark=app["images"]["nuqtaDark"])
        if pack or src.get("peers") or src.get("roles",{}).get("dark"):
            roles = ["preview","dark"]
    raw = material(src)
    if "hashes" in locator:
        require(locator["hashes"].get(src["role"])==digest(raw))
    src["hashes"] = {r:digest(material(src,r)) for r in roles}
    if raw[:4]==b"glTF":
        src["format"]="glb"
    elif raw.lstrip().startswith(b"<"):
        src["format"]="svg"
    else:
        with Image.open(io.BytesIO(raw), formats=["PNG","WEBP"]) as image_file:
            src.update(format="raster", mime=Image.MIME[image_file.format], size=image_file.size)
    return src


def data_url(src):
    return "data:"+src["mime"]+";base64,"+base64.b64encode(material(src)).decode()


def open_source(src):
    if src["format"]=="svg":
        return sanitize(material(src).decode())
    if src["format"]=="raster":
        return data_url(src)
    return base64.b64encode(material(src)).decode()
