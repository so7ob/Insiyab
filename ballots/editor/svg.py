"""Small SVG document language for private projects, including the sales glass filters."""
import re
from xml.etree import ElementTree as ET
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException

NS = "http://www.w3.org/2000/svg"
LINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", NS)
ET.register_namespace("xlink", LINK)
TAGS = set(("svg defs title desc g clipPath use path rect circle ellipse polygon polyline line "
            "linearGradient radialGradient stop mask filter feGaussianBlur feComposite feOffset "
            "feFlood feComponentTransfer feFuncA feColorMatrix image").split())
ATTRS = set(("id d x y x1 y1 x2 y2 r rx ry cx cy fx fy fr width height points viewBox "
             "transform opacity fill fill-rule fill-opacity color clip-path clip-rule clipPathUnits "
             "stroke stroke-width stroke-opacity stroke-linecap stroke-linejoin stroke-miterlimit "
             "stroke-dasharray stroke-dashoffset paint-order vector-effect shape-rendering "
             "offset stop-color stop-opacity gradientUnits gradientTransform spreadMethod "
             "filter filterUnits color-interpolation-filters in in2 stdDeviation operator dx dy "
             "result flood-color flood-opacity slope type role mask maskUnits visibility display "
             "pointer-events pathLength preserveAspectRatio values").split())
DATA = set(("border freebar kind l name old source-name start-gradient anchors base color-source "
            "flat-base invisible lock minpts paint-channel refprefix ribbon rim selection-group "
            "soft-shadow tint layer raster brightness contrast crop mix").split())
ID = r"[\w.:-]{1,160}"


def check(ok, message="بنية SVG غير مدعومة"):
    if not ok:
        raise ValueError(message)


def sanitize(text, *, original=False, raster=None):
    check(type(text) is str and len(text.encode()) <= (262144 if original else 1024*1024),
          "حجم SVG يتجاوز الحد")
    check("<!" not in text and "<?" not in text)
    try:
        root = fromstring(text, forbid_dtd=True)
    except (ET.ParseError, DefusedXmlException) as exc:
        raise ValueError("تحقق من بنية SVG") from exc
    check(root.tag == "{"+NS+"}svg" and root.get("viewBox"))
    ids, edges, layers = {}, {}, set()
    for n, el in enumerate(root.iter()):
        tag = el.tag.removeprefix("{"+NS+"}")
        check(n < 3000 and tag in TAGS and el.tag == "{"+NS+"}"+tag and
              (tag != "svg" or el is root), "عنصر غير مسموح أو مستند معقد")
        check(not (el.tail or "").strip())
        if tag not in ("title","desc"):
            check(not (el.text or "").strip())
        edges[el] = []
        for key, value in list(el.attrib.items()):
            if key == "id":
                check(re.fullmatch(ID, value) and value not in ids)
                ids[value] = el
            elif key in ("href","{"+LINK+"}href"):
                if tag == "image":
                    check(raster and value == "urn:insiyab:raster")
                    el.set(key, raster)
                else:
                    check(tag in ("use","linearGradient","radialGradient") and re.fullmatch("#"+ID,value))
                    edges[el].append(value[1:])
            elif key.startswith("data-"):
                check(key[5:] in DATA and len(value) <= 4096, "بيانات الطبقة غير صالحة")
                if key=="data-l":
                    check(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",value) and value not in layers)
                    layers.add(value)
            elif key=="style":
                check(re.fullmatch(r"(?:\s*(?:display:\s*none|pointer-events:\s*none);?\s*)*",value))
            elif key.startswith("aria-"):
                continue
            else:
                check(key in ATTRS, "خاصية غير مدعومة "+key)
                check(not re.search(r"[\\;{}<>]|/\*|://|@|javascript:|data:",value,re.I))
                if "url" in value.lower():
                    match = re.fullmatch(r"url\(#("+ID+r")\)",value)
                    check(match)
                    edges[el].append(match[1])
                if key=="stdDeviation":
                    check(0 <= float(value) <= 64)
                if key in ("d","points"):
                    check(len(value) <= 200000 and re.fullmatch(r"[-+0-9.,eEmMaAlLsSqQtThHvVcCzZ\s]*",value))
                else:
                    check(len(value) <= 2048)
        if tag=="image":
            check(raster and el.get("href")==raster)
    # Reject cycles and exponentially shared subtrees before a browser sees the result.
    active, measured = set(), {}
    def cost(node, depth=0):
        check(depth < 48 and node not in active, "مراجع دائرية أو متداخلة")
        if node in measured:
            return measured[node]
        active.add(node)
        count = 1
        for target in set(edges[node]):
            check(target in ids, "مرجع مفقود "+target)
            count += cost(ids[target], depth+1)
        for child in node:
            count += cost(child, depth+1)
        check(count <= 20000, "توسع مفرط في المراجع")
        active.remove(node)
        measured[node] = count
        return count
    cost(root)
    return ET.tostring(root,encoding="unicode")
