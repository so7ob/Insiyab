"""A model recipe is bound to the source digest, scene node and primitive."""
import json
import struct

from ..artwork.archive import glb
from ..domain import HEX, require
from ..naht import normalize, number, VIEW
from ..rendering import render, worker
from .sources import material
from .svg import check


def parts(src, raw):
    n, = struct.unpack_from("<I",raw,12)
    doc = json.loads(raw[20:20+n])
    seen = set()
    def visit(index):
        require(index not in seen and len(seen)<1024)
        seen.add(index)
        node = doc["nodes"][index]
        if "mesh" in node:
            for i, prim in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
                require(prim.get("mode",4)==4)
                yield f'{src["hashes"]["model"]}:{index}:{i}', node.get("name","").startswith("Lid.")
        for child in node.get("children",[]):
            yield from visit(child)
    for root in doc["scenes"][doc.get("scene",0)]["nodes"]:
        yield from visit(root)


def initial(src):
    az, el = src["origin"]
    return dict(camera=dict(az=az%360,el=el,zoom=1),light=1,shadow=1,lid=18,
                parts=[dict(id=key,x=0,y=0,z=0,rx=0,ry=0,rz=0,scale=1,rough=None,metallic=None,
                            color=None,hidden=False) for key, lid in parts(src,material(src))])


def camera(raw):
    view = normalize(dict(schema=VIEW,azimuthDeg=raw["az"],elevationDeg=raw["el"],zoom=raw["zoom"]))
    return dict(az=view["azimuthDeg"],el=view["elevationDeg"],zoom=view["zoom"])


def clean(src, raw):
    keys = list(parts(src,material(src)))
    require(type(raw) is dict and type(raw["parts"]) is list and 0<len(keys)==len(raw["parts"])<=1024)
    out = dict(light=number(raw["light"],.45,1.6),shadow=number(raw["shadow"],0,1),
               camera=camera(raw["camera"]),lid=number(raw["lid"],0,77),parts=[])
    require(out["lid"]==18 or any(is_lid for _,is_lid in keys))
    for key in ("held","defaultView"):
        if key in raw:
            out[key] = camera(raw[key])
    for (identity,_),p in zip(keys,raw["parts"]):
        require(p["id"]==identity and type(p["hidden"]) is bool and type(p.get("locked",False)) is bool)
        item = dict(id=identity,hidden=p["hidden"],locked=p.get("locked",False),
                    scale=number(p["scale"],.1,3),color=p["color"])
        require(item["color"] is None or HEX.fullmatch(item["color"]))
        if "name" in p:
            require(type(p["name"]) is str and 0<len(p["name"])<=70)
            item["name"]=p["name"]
        for field in ("x","y","z"):
            item[field]=number(p[field],-125,125)
            item["r"+field]=number(p["r"+field],-180,180)
        for field in ("rough","metallic"):
            item[field]=None if p[field] is None else number(p[field],0,1)
        out["parts"].append(item)
    return out


def artifacts(src, model):
    raw = material(src)
    check(any(not p["hidden"] for p in model["parts"]), "أظهر جزءًا واحدًا على الأقل")
    edited = model["lid"]!=18 or any(
        any(p[k] for k in ("hidden","x","y","z","rx","ry","rz","color")) or
        p["rough"] is not None or p["metallic"] is not None or p["scale"]!=1 for p in model["parts"])
    derived = None
    if edited:
        derived = worker(raw,dict(origin=src["origin"],derive=True,model=model))
        glb(derived)
    c = model.get("defaultView",model["camera"])
    view = dict(azimuthDeg=c["az"],elevationDeg=c["el"],zoom=c["zoom"])
    # Force a second parse and render of the actual exported GLB.
    image = render(derived or raw,src["origin"],view,model={k:model[k] for k in ("light","shadow")})
    return dict(model=derived,preview=image)


def exported(version):
    return bytes(version.model) if version.model else material(version.project.source)
