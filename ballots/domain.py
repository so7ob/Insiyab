"""Round-scoped design ids. Only catalog values and authenticated identities are authoritative."""

import json
import re
from django.conf import settings

FIELDS = ("idea", "icon", "style", "palette")
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
COLOR_TAG = re.compile(r"hex-#[0-9A-Fa-f]{6}(?:,#[0-9A-Fa-f]{6}){0,5}")


def require(test):
    if not test:
        raise ValueError("بيانات البطاقة غير متوافقة مع هذه الجولة.")


def initial(verify=False):
    cat = json.loads((settings.BASE_DIR / "catalog/initial.json").read_text(encoding="utf-8"))
    if verify:
        require(len(cat["apps"]) == 74 and len(cat["styles"]) == 8)
        for i, a in enumerate(cat["apps"], 1):
            require(i == a["id"] and len(a["ideas"]) == 5)
            require(all(len(idea) == 6 for idea in a["ideas"]))
            for key in cat["styles"]:
                require(key in a["images"] and key in a["native"] and key in a["tones"])
            for url in [a["orbit"], *a["images"].values()]:
                require((settings.BASE_DIR / url.lstrip("/")).stat().st_size > 0)
    return cat


def tags(c):
    return dict(
        idea=None if c.get("kind") == "native" else "idea-" + str(c["idea"]),
        icon=c.get("artworkId") or ("ref-" + c["ref"] if c["ref"] else f"mark-{c['idea']}-{c['variant']}"),
        style=c["style"],
        palette="hex-" + ",".join(c["colors"]),
    )


def application(cat, app_id):
    if type(app_id) is int and app_id > 0:
        for app in cat["apps"]:
            if app["id"] == app_id:
                return app
    raise ValueError("التطبيق خارج نطاق التصويت.")


def labels(cat, c):
    a = application(cat, c["appId"])
    row = None if c.get("kind") == "native" else a["ideas"][c["idea"] - 1]
    return dict(
        idea=row[0] if row else "",
        icon=a["native"][c["style"]][2] if c["ref"] else row[2 + c["variant"]][0],
        style=cat["styles"][c["style"]]["name"],
        palette=cat["palettes"].get(
            c["palette"], ["ألوان النمط" if c["palette"] == "default" else "مخصّصة"]
        )[0],
    )


def signature(c):
    if "artworkId" in c:
        return (c["artworkId"], tuple(c["colors"]))
    return (c["idea"], c["variant"], c["style"], tuple(c["colors"]))


def records_for(election, app, style):
    from .models import ArtworkPack
    sha = app["artwork"][style]
    cache = {} if election is None else election.__dict__.setdefault("_pack_records", {})
    if (sha, style) not in cache:
        records = ArtworkPack.objects.filter(pk=sha, slug=app["slug"]).values_list(
            "records__"+style, flat=True).first()
        require(records)
        cache[sha, style] = records
    return cache[sha, style]


def drawings(election, app, style):
    from .artwork.library import sheet
    return sheet(records_for(election, app, style))


def clean_choice(election, app_id, raw):
    cat = election.catalog
    require(isinstance(raw, dict))
    a = application(cat, app_id)
    require(raw.get("appId") == app_id and type(raw["appId"]) is int)
    s, i, v, p = raw["style"], raw.get("idea"), raw.get("variant"), raw["palette"]
    require(type(s) is str and cat["styles"][s]["enabled"] and type(p) is str)
    require(p in ("custom", "default") or p in cat["palettes"])
    packed = s in a.get("artwork", {})
    native = packed and raw.get("kind") == "native"
    if native:
        require(i is None and v is None)
    else:
        require(type(i) is int and 1 <= i <= len(a["ideas"]) and type(v) is int)
        row = a["ideas"][i - 1]
        require(0 <= v < len(row) - 2 and (packed or a.get("customApp") or (i, v) != (1, 0) or s == "odoo"))
    ref = s if native or not packed and [i, v] == a["native"][s][:2] else ""
    require(raw["ref"] == ref)
    identity = {}
    if packed and (native or i <= 5 and v < 4):
        kind = "native" if native else "design"
        from .artwork.library import failures, sheet
        slot = "native" if native else f"{i}-{v}"
        entry = records_for(election, a, s)[slot]
        require(not failures({slot: entry}))
        record = sheet({slot: entry})[slot]
        require(raw.get("kind") == kind and raw.get("artworkId") == record["id"])
        identity = dict(kind=kind, artworkId=record["id"])
        extra = record if "colors" in record else None
        n = len(record.get("colors", a["tones"][s]))
    else:
        require("kind" not in raw and "artworkId" not in raw)
        extra = None if ref else a.get("extras", {}).get(row[v + 2][1])
        if extra:
            require(extra.get("onlyStyle",s)==s)
            extra = extra.get("byStyle", {}).get(s, extra)
        n = len(extra["colors"]) if extra else (3 if not ref and s == "odoo" else len(a["tones"][s]))
    vals = raw["colors"]
    require(type(vals) is list and len(vals) == n and 1 <= n <= 6)
    require(all(type(h) is str and HEX.fullmatch(h) for h in vals))
    result = dict(
        **identity, appId=app_id,
        idea=i,
        variant=v,
        style=s,
        ref=ref,
        palette=p,
        colors=[h.upper() for h in vals],
    )
    if p != "custom":
        require(result["colors"] in palette_variants(cat, a, result, n, extra))
    if election.shortlist:
        require(result in election.shortlist.get(str(app_id), []))
    return result


def clean_vote(election, app_id, raw):
    require(type(raw) is dict)
    choice = clean_choice(election, app_id, raw["choice"])
    note = raw.get("note", "")
    require(
        type(note) is str
        and len(note) <= 1000
        and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", note)
    )
    a = application(election.catalog, app_id)
    styles = {s for s, info in election.catalog["styles"].items() if info["enabled"]}
    packed = styles.intersection(a.get("artwork", {}))
    legal = {
        "style": styles,
        "idea": {f"idea-{i + 1}" for i in range(len(a["ideas"]))},
        "icon": {r["id"] for s in packed for r in records_for(election, a, s).values()}
        | {f"ref-{s}" for s in styles - packed}
        | {
            f"mark-{i + 1}-{v}"
            for i, row in enumerate(a["ideas"])
            for v in range(len(row) - 2)
            if (i, v) != (0, 0) and (styles != packed or i >= 5 or v >= 4)
        },
    }
    if election.shortlist:
        legal = {f: {tags(c)[f] for c in election.shortlist[str(app_id)]} for f in FIELDS}
    scores = {}
    for field in FIELDS:
        src = (raw["ratings"].get(field, {}) if field == "idea" and choice.get("kind") == "native"
               else raw["ratings"][field])
        require(type(src) is dict and len(src) <= 3000)
        scores[field] = {}
        for tag, val in src.items():
            require(type(tag) is str and type(val) is int and 1 <= val <= 5)
            if field in legal:
                require(tag in legal[field])
            else:
                require(COLOR_TAG.fullmatch(tag))
                tag = "hex-" + tag[4:].upper()
            require(tag not in scores[field])
            scores[field][tag] = val
    samples = {}
    source = raw.get("samples", {})
    require(type(source) is dict and len(source) <= 3000)
    for tag, value in source.items():
        sample = clean_choice(election, app_id, value)
        require(tag == tags(sample)["icon"])
        if tag in scores["icon"]:
            samples[tag] = sample
    vote = dict(choice=choice, ratings=scores, samples=samples, note=note.strip())
    if "viewVote" in raw:
        from .angles import validate
        vote["viewVote"] = validate(election, choice, raw["viewVote"])
    return vote


def selected(ballot):
    return {f: ballot["ratings"][f].get(k) for f, k in tags(ballot["choice"]).items() if k is not None}


# Same palette rules as the interactive editor. Keep a user-entered HEX array
# distinct from a published preset even if the display labels are identical.
NAHT_PRESETS = {
    "ember": (["#F34C26", "#FFB435", "#FF8152"], ["#EF5128", "#FCB54A"]),
    "mint": (["#05645F", "#44D6A6", "#F0AF32"], ["#056563", "#56D6A5"]),
    "ocean": (["#265CF4", "#08BDBB", "#212C50"], ["#095B92", "#64DAD7"]),
}


def palette_variants(cat, a, c, n, extra):
    s, p = c["style"], c["palette"]
    if p == "default":
        for key in (s, s + "Dark"):
            if key not in a["tones"]:
                continue
            raw = extra["colors"] if extra else a["tones"][key]
            extra_tones = [x for x in ("#FBB945", "#985184", "#F78613") if x not in raw]
            yield [h.upper() for h in (raw + extra_tones)[:n]]
        return
    vals = cat["palettes"][p][1:]
    if not extra and n == 2:
        if s == "naht" and p in NAHT_PRESETS and vals == NAHT_PRESETS[p][0]:
            yield NAHT_PRESETS[p][1]
            return
        if s == "classic":
            yield [vals[0], "#FFFFFF"]
            return

    def adjust(h, gain):
        return "#" + "".join(
            f"{min(255, int(int(h[i : i + 2], 16) * gain + 0.5)):02X}" for i in (1, 3, 5)
        )

    yield (vals + [adjust(h, g) for h, g in zip(vals, (0.66, 1.33, 0.46))])[:n]
