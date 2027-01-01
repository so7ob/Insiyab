"""Catalog references and private, content-addressed pack storage."""
from pathlib import Path

from django.conf import settings
from django.core.cache import cache

from .archive import check, digest, ROLES
from ..domain import HEX
from ..models import ArtworkPack


def url(sha, style, slot="native", role="preview"):
    return f"/media/artwork/{sha}/{style}/{slot}/{role}"


def path_for(ref):
    sha = ref["sha256"]
    root = Path(settings.MEDIA_ROOT).resolve()
    path = root / "artwork" / sha[:2] / sha
    check(path.resolve() == path, ref["file"])
    return path


def refs(records):
    for slot in records.values():
        for role in ROLES:
            if role in slot:
                yield slot[role]


def failures(records):
    errors = []
    for ref in refs(records):
        try:
            if digest(path_for(ref).read_bytes()) != ref["sha256"]:
                errors.append(ref["file"])
        except (OSError, ValueError):
            errors.append(ref["file"])
    return errors


def verify_catalog(catalog, keys=None):
    """Check bytes again at review/publication, including already installed revisions."""
    needed = {}
    for app in catalog["apps"]:
        for key, sha in app.get("artwork", {}).items():
            if keys is None or key in keys:
                needed.setdefault(sha, []).append((key, app["slug"]))
    packs = ArtworkPack.objects.in_bulk(needed)
    for sha, pairs in needed.items():
        for key, slug in pairs:
            check(sha in packs and packs[sha].slug == slug, slug)
            rows = packs[sha].records[key]
            bad = failures(rows)
            check(len(rows) == 21 and not bad, f"{slug}/{key} {' '.join(bad)}")


def tones(palette):
    values = []
    for role in ("primary", "secondary", "point", "intersection", "accent"):
        group = palette.get(role, [])
        if group:
            check(isinstance(group, list) and HEX.fullmatch(group[0]), role)
            values.append(group[0].upper())
    check(values, "palette")
    return values


def bind(app, key, pack):
    """Only replace the selected built-in style. User-added options keep their tokens."""
    sha = pack["sha"]
    records = pack["index"][key]
    meta = next(s for s in pack["manifest"]["styles"] if s["id"] == key)
    palette = meta["palette"]
    app.setdefault("artwork", {})[key] = sha
    app["native"][key] = [None, None, records["native"]["name"]]
    app["images"][key] = url(sha, key)
    app["tones"][key] = tones(palette)
    if key == "nuqta":
        app["images"]["nuqtaDark"] = url(sha, key, role="dark")
        app["tones"]["nuqtaDark"] = tones(palette.get("dark", palette))
    for code in (key, key+"Dark"):
        app.get("repaint", {}).pop(code, None)
    for row in records.values():
        if "palette" in row:
            tones(row["palette"])


def retire_raff(catalog):
    """For newly created catalogs only. Historical records remain readable verbatim."""
    from ..removal import _clear_art
    catalog["styles"].pop("raff", None)
    for app in catalog["apps"]:
        _clear_art(app, "raff")
        for extra in app.get("extras", {}).values():
            extra.get("byStyle", {}).pop("raff", None)
    return catalog


def sheet(records):
    """Expose identities, swatches and camera settings, never source/other-style data."""
    result = {}
    for slot, row in records.items():
        entry = {"id": row["id"]}
        if "palette" in row:
            entry["colors"] = tones(row["palette"])
        if "view" in row:
            entry["view"] = row["view"]
        result[slot] = entry
    return result


def expand(catalog):
    hashes = {sha for a in catalog["apps"] for sha in a.get("artwork", {}).values()}
    # Packs are immutable. Only memoize their display metadata, never a
    # round's enabled styles, the full catalog or a user's voting state.
    slugs = dict(ArtworkPack.objects.filter(pk__in=hashes).values_list("sha", "slug"))
    keys = {sha: f"insiyab:sheet:1:{sha}" for sha in slugs}
    sheets = cache.get_many(keys.values())
    missing = [sha for sha, key in keys.items() if key not in sheets]
    if missing:
        additions = {
            keys[sha]: {style: sheet(rows) for style, rows in records.items()}
            for sha, records in ArtworkPack.objects.filter(pk__in=missing).values_list("sha", "records")
        }
        cache.set_many(additions, timeout=3600)
        sheets.update(additions)
    for a in catalog["apps"]:
        if a.get("artwork"):
            a["sheets"] = {}
            for style, sha in a["artwork"].items():
                check(sha in slugs and slugs[sha] == a["slug"], style)
                available = sheets.get(keys[sha], {})
                check(style in available, style)
                a["sheets"][style] = available[style]
            if "naht" in a["artwork"]:
                a.pop("orbit", None)
    return catalog
