"""Display-only sources, separate from the voting catalog and its enabled styles."""

from functools import lru_cache

from config.media import ART_FILE

from .domain import initial


@lru_cache(maxsize=1)
def _originals():
    return {
        (app["id"], app["slug"]): {
            "url": app["images"]["odoo"],
            "size": app["size"]["odoo"],
        }
        for app in initial()["apps"]
    }


def _studio_url(url):
    if not isinstance(url, str):
        return False
    parts = url.split("/")
    return (
        len(parts) == 5 and parts[:3] == ["", "media", "studio"]
        and parts[3].isascii() and parts[3].isdecimal() and len(parts[3]) <= 19
        and 0 < int(parts[3]) < 2**63 and ART_FILE.fullmatch(parts[4])
    )


def preview_sources(election):
    sources = {}
    for app in election.catalog["apps"]:
        key = app["id"]
        if election.shortlist and str(key) not in election.shortlist:
            continue
        if app.get("customApp"):
            base = app.get("baseArtwork") or {}
            sources[key] = {
                field: base[field] for field in ("url", "dark") if _studio_url(base.get(field))
            }
        else:
            sources[key] = _originals().get((key, app["slug"]), {})
    return sources
