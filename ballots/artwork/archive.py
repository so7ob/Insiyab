"""Read untrusted artwork-pack/1 deliveries without extracting or executing them."""
import hashlib
import io
import json
import math
from pathlib import PurePosixPath
import re
import stat
import struct
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from defusedxml.ElementTree import fromstring
from PIL import Image

STYLES = ("odoo", "classic", "nuqta", "tadakhul", "v1", "v3", "naht")
ROLES = ("preview", "dark", "model")
TYPES = {".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png",
         ".glb": "model/gltf-binary"}
MIB = 1024**2
SIDECAR = re.compile(
    r"(README-AR\.md|index-AR\.csv|Insiyab-Codex-[\w.-]+\.txt|checks/[\w./-]+\.json|"
    r"licenses/[\w./-]+\.(txt|md)|review/[\w./-]+\.html|src/[\w./-]+\.(py|cjs|js|json|md|sh))"
)
SVG = "{http://www.w3.org/2000/svg}"
ELEMENTS = set(("svg defs g path rect circle ellipse use title desc clipPath linearGradient "
                "radialGradient stop filter feGaussianBlur feComposite feOffset feFlood "
                "feComponentTransfer feFuncA").split())
ATTRS = set(("id d x y x1 y1 x2 y2 r rx ry cx cy width height viewBox transform opacity fill "
             "fill-rule fill-opacity color clip-path clip-rule clipPathUnits stroke stroke-width "
             "stroke-opacity stroke-linecap stroke-linejoin paint-order offset stop-color stop-opacity "
             "gradientUnits gradientTransform filter filterUnits color-interpolation-filters in in2 "
             "stdDeviation operator dx dy result flood-color flood-opacity slope type role aria-hidden "
             "aria-labelledby aria-label data-layer data-name").split())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, label):
    if not condition:
        raise ValueError(f"غير صالح أو غير مكتمل · {label}")


def unique(pairs):
    result = dict(pairs)
    check(len(pairs) == len(result), "JSON")
    return result


def read_json(data):
    obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    # Reject non-finite numbers and invalid Unicode before handing values to PostgreSQL.
    text = json.dumps(obj, ensure_ascii=False, allow_nan=False)
    check(r"\u0000" not in text, "JSON")
    text.encode()
    return obj


def svg(data):
    check(b"<?xml-stylesheet" not in data.lower(), "SVG")
    root = fromstring(data.decode(), forbid_dtd=True)
    check(root.tag == SVG + "svg", "SVG")
    for el in root.iter():
        check(el.tag.startswith(SVG) and el.tag[len(SVG):] in ELEMENTS, el.tag)
        for attr, value in el.attrib.items():
            if attr in ("href", "{http://www.w3.org/1999/xlink}href"):
                check(re.fullmatch(r"#[\w.-]+", value), attr)
            else:
                check(attr in ATTRS and not re.search(r"[\\;{}]|/\*|://", value), attr)
                if "url" in value.lower():
                    check(re.fullmatch(r"url\(#[\w.-]+\)", value), attr)


def glb(data):
    magic, version, length, size, typ = struct.unpack_from("<4sIIII", data)
    check((magic, version, length, typ) == (b"glTF", 2, len(data), 0x4E4F534A), "GLB")
    doc = read_json(data[20:20+size])
    length, typ = struct.unpack_from("<II", data, 20+size)
    check(typ == 0x004E4942 and length+28+size == len(data) and not (size % 4 or length % 4), "BIN")
    buf, = doc["buffers"]
    check("uri" not in buf and 0 <= length-buf["byteLength"] <= 3, "buffers")
    views = doc["bufferViews"]
    for view in views:
        offset = view.get("byteOffset", 0)
        check(view["buffer"] == 0 and offset >= 0 and
              0 < view["byteLength"] <= buf["byteLength"]-offset, "bufferView")
    images = doc.get("images", [])
    check(len(images) <= 64 and doc["asset"]["version"] == "2.0", "glTF 2.0")
    for tex in doc.get("textures", []):
        check(0 <= tex["source"] < len(images), "texture")
    for mat in doc.get("materials", []):
        texture = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if texture:
            check(0 <= texture["index"] < len(doc["textures"]), "baseColorTexture")
    for img in images:
        check("uri" not in img and 0 <= img["bufferView"] < len(views), "images")
        view = views[img["bufferView"]]
        start = 28 + size + view.get("byteOffset", 0)
        check(img["mimeType"] == "image/png", "PNG")
        with Image.open(io.BytesIO(data[start:start+view["byteLength"]]), formats=["PNG"]) as texture:
            check(max(texture.size) <= 2048, "Naht gradient")
            texture.load()
    for acc in doc["accessors"]:
        check(0 <= acc["bufferView"] < len(views), "accessors")
        view = views[acc["bufferView"]]
        width = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}[acc["componentType"]]
        width *= {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
        stride, start = view.get("byteStride", width), acc.get("byteOffset", 0)
        check(0 < acc["count"] and start >= 0 and stride >= width and
              start+(acc["count"]-1)*stride+width <= view["byteLength"], "accessor size")
    seen = set()
    meshes = doc["meshes"]

    def visit(index):
        check(0 <= index < len(doc["nodes"]) and index not in seen, "nodes")
        seen.add(index)
        node = doc["nodes"][index]
        if "mesh" in node:
            check(0 <= node["mesh"] < len(meshes), "mesh")
            for prim in meshes[node["mesh"]]["primitives"]:
                check(prim.get("mode", 4) == 4 and "POSITION" in prim["attributes"], "triangles")
                for val in [*prim["attributes"].values(), prim.get("indices", 0)]:
                    check(0 <= val < len(doc["accessors"]), "attribute")
                if "material" in prim:
                    check(0 <= prim["material"] < len(doc["materials"]), "material")
                    pbr = doc["materials"][prim["material"]].get("pbrMetallicRoughness", {})
                    if "baseColorTexture" in pbr:
                        uv = doc["accessors"][prim["attributes"]["TEXCOORD_0"]]
                        pos = doc["accessors"][prim["attributes"]["POSITION"]]
                        check(uv["type"] == "VEC2" and uv["count"] == pos["count"], "UV")
        for child in node.get("children", []):
            visit(child)

    for idx in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(idx)
    check(any("mesh" in doc["nodes"][n] for n in seen) and doc["accessors"], "scene")


def media(data, suffix):
    if suffix == ".svg":
        svg(data)
    elif suffix == ".glb":
        glb(data)
    else:
        with Image.open(io.BytesIO(data), formats=[suffix[1:].upper()]) as image:
            check(max(image.size) <= 4096 and image.n_frames == 1, suffix)
            image.load()


def index_manifest(m, apps):
    slug, revision = m["app"]["key"], m["revision"]
    check(m["schema"] == "insiyab.artwork-pack/1" and slug in apps and
          m["app"].get("catalogIdHint", apps[slug]) == apps[slug], slug)
    check(re.fullmatch(r"R[0-9]{2,6}", revision) and m["packId"] == f"{slug}-{revision}", revision)
    check(len(m["styles"]) == 7 and {x["id"] for x in m["styles"]} == set(STYLES), "styles")
    for style in m["styles"]:
        for palette in [style["palette"], style["palette"].get("dark", {})]:
            if not palette:
                continue
            for role in ("primary", "secondary", "point", "intersection", "accent"):
                if role in palette:
                    check(isinstance(palette[role], list) and
                          all(re.fullmatch(r"#[0-9a-fA-F]{6}", h) for h in palette[role]), role)
        check(style["palette"].get("primary"), style["id"])
    slots = {}
    check(len(m["ideas"]) == 5 and len({r["id"] for r in m["ideas"]}) == 5, "ideas")
    for i, idea in enumerate(sorted(m["ideas"], key=lambda r: r["order"]), 1):
        check(i == idea["order"] and idea["name"].strip() and idea["description"].strip()
              and len(idea["symbols"]) == 4, "idea")
        for v, symbol in enumerate(sorted(idea["symbols"], key=lambda r: r["order"])):
            token = (idea["id"], symbol["id"])
            check(symbol["order"] == v+1 and symbol["slot"] == f"{i}-{v}" and
                  symbol["name"].strip() and token not in slots.values() and
                  all(re.fullmatch(r"[\w-]{1,80}", k, re.ASCII) for k in token), symbol["slot"])
            slots[symbol["slot"]] = token
    index = {k: {} for k in STYLES}
    files = {}
    for kind, rows, count in (("native", m["native"], 7), ("design", m["designs"], 140)):
        check(len(rows) == count, kind)
        for r in rows:
            key = r["styleId"]
            native = kind == "native"
            slot = "native" if native else r["slot"]
            if native:
                check(r["name"].strip() and not {"slot", "ideaId", "symbolId"}.intersection(r), key)
                token = "native"
            else:
                check(slots[slot] == (r["ideaId"], r["symbolId"]), slot)
                token = "/".join(slots[slot])
            check(r["kind"] == kind and re.fullmatch(r"(R[0-9]{2,6}|V[0-9]+(?:\.[0-9]+)+)", r["revision"])
                  and r["id"] == f"{slug}/{token}/{key}/{r['revision']}" and
                  key in index and slot not in index[key], r["id"])
            check(("model" in r) == (key == "naht") and ("dark" in r) == (key == "nuqta"), r["id"])
            if "palette" in r:
                check(isinstance(r["palette"], dict) and r["palette"].get("primary"), "palette")
                for group in r["palette"].values():
                    check(isinstance(group, list) and
                          all(re.fullmatch(r"#[0-9a-fA-F]{6}", h) for h in group), "palette")
            if key == "naht":
                check(len(r["view"]) == 2 and all(type(v) in (int, float) and
                      math.isfinite(v) for v in r["view"]), "view")
            index[key][slot] = r
            for role in ("preview", "model" if key == "naht" else "dark" if key == "nuqta" else None):
                if not role:
                    continue
                ref = r[role]
                path = ref["file"]
                suffix = PurePosixPath(path).suffix
                folder = key + ("Dark" if role == "dark" else "")
                base = f"native/{folder}" if native else f"assets/{folder}/{slot}"
                if native and role == "dark" and path == "native/nuqta-dark.svg":
                    base = "native/nuqta-dark"
                check(path == base+suffix and path not in files and TYPES[suffix] == ref["mime"]
                      and (suffix == ".glb") == (role == "model") and
                      (key != "naht" or role == "model" or suffix == ".png"), path)
                files[path] = ref
    return index, files


def inspect(source, apps):
    """Accept plain and Compact ZIPs, including a single enclosing directory."""
    with ZipFile(source) as z:
        infos = z.infolist()
        check(0 < len(infos) <= 600 and sum(i.file_size for i in infos) <= 128*MIB, "ZIP")
        paths = {}
        for info in infos:
            name = info.orig_filename
            check(len(name) <= 260 and not name.startswith("/") and
                  not set(name.rstrip("/").split("/")).intersection({"", ".", ".."}) and
                  re.fullmatch(r"[\w./ -]+", name) and not info.flag_bits & 1 and
                  info.compress_type in (ZIP_STORED, ZIP_DEFLATED) and
                  stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFDIR if info.is_dir()
                                                             else stat.S_IFREG), name)
            check(name not in paths and info.file_size <= 64*MIB, name)
            paths[name] = info
        check(len({p.casefold() for p in paths}) == len(paths), "duplicate")
        root, = [p[:-13] for p in paths if p.split("/")[-1] == "manifest.json"]
        check(root.count("/") <= 1 and all(n.startswith(root) for n in paths), "manifest.json")
        names = {n[len(root):] for n in paths if not paths[n].is_dir()}
        check(paths[root+"manifest.json"].file_size <= 2*MIB and
              paths[root+"SHA256SUMS"].file_size <= MIB, "manifest size")
        raw = z.read(root+"manifest.json")
        manifest = read_json(raw)
        index, files = index_manifest(manifest, apps)
        sums = {}
        for line in z.read(root+"SHA256SUMS").decode("utf-8-sig").splitlines():
            sha, name = line[:64], line[66:]
            check(line[64:66] in ("  ", " *") and name not in sums and
                  re.fullmatch("[a-f0-9]{64}", sha), name)
            sums[name] = sha
        check(names == set(sums) | {"SHA256SUMS"} and "SHA256SUMS" not in sums
              and files.keys() <= names, "SHA256SUMS")
        licenses = {}
        for name, sha in sums.items():
            check(name in files or name == "manifest.json" or SIDECAR.fullmatch(name), name)
            data = z.read(root+name)
            check(digest(data) == sha, name)
            if name in files:
                ref = files[name]
                check(len(data) == ref["bytes"] <= 8*MIB and sha == ref["sha256"], name)
                media(data, PurePosixPath(name).suffix)
            elif name.startswith("licenses/"):
                check(len(data) <= MIB and b"\0" not in data, name)
                licenses[name] = data.decode()
            elif name.startswith("checks/"):
                read_json(data)
        check(licenses, "licenses/")
        return dict(source=source, root=root, manifest=manifest, sha=digest(raw), index=index,
                    licenses=licenses, files=len(names), media=len(files))


def inventory(sources, apps, *, app=None, revision=None):
    """Keep scanning after individual errors. Never choose silently between revisions."""
    packs, rows, errors = {}, [], []
    for source in sources:
        name = getattr(source, "name", str(source))
        try:
            pack = inspect(source, apps)
            m = pack["manifest"]
            slug = m["app"]["key"]
            selected = (not app or app == slug) and (not revision or revision == m["revision"])
            if selected:
                if slug in packs:
                    check(pack["sha"] == packs[slug]["sha"], f"تعارض حزم {slug}")
                    status = "duplicate"
                else:
                    packs[slug] = pack
                    status = "selected"
            else:
                status = "skipped"
            rows.append(dict(file=name, status=status, app=slug, revision=m["revision"],
                             sha256=pack["sha"], files=pack["files"], media=pack["media"],
                             styles={s: sorted({r["revision"] for r in items.values()})
                                     for s, items in pack["index"].items()}))
        except Exception as error:
            # Corrupt archives, invalid manifests and decoder errors are per-delivery failures.
            errors.append(f"{name} · {type(error).__name__} · {str(error)[:300]}")
    if not packs:
        errors.append("لا توجد حزمة مطابقة.")
    return packs, dict(packs=rows, errors=errors, missing=sorted(set(apps)-packs.keys()))
