"""Plan against a locked workspace, then install immutable files and draft editions."""
from contextlib import ExitStack
from zipfile import ZipFile

from django.db import transaction

from .archive import check, digest, inventory, ROLES, STYLES
from .library import bind, path_for, refs, retire_raff
from .. import editions
from ..domain import initial
from ..ideas import validate_links
from ..models import ArtworkImport, ArtworkPack, DesignEvent, DesignWorkspace


def scan(sources, **filters):
    return inventory(sources, {a["slug"]: a["id"] for a in initial()["apps"]}, **filters)


def identities(records):
    return {row["id"]: [row.get(role, {}).get("sha256") for role in ROLES]
            for items in records.values() for row in items.values()}


def tokens(row):
    return row["id"], {s["slot"]: s["id"] for s in row["symbols"]}


def palette(metadata, key):
    return next(s["palette"] for s in metadata["styles"] if s["id"] == key)


def plan(work, packs, style=None, draft=None):
    keys = (style,) if style else STYLES
    heads = editions.heads()
    current = {a["slug"]: a for a in work.catalog["apps"]}
    previous = {}
    for old in ArtworkPack.objects.filter(slug__in=packs):
        previous[old.sha] = old
        candidate = packs[old.slug]
        m = candidate["manifest"]
        if old.revision == m["revision"]:
            check(old.sha == candidate["sha"], f"تعارض الإصدار {m['packId']}")
        known = identities(old.records)
        for identifier, files in identities(candidate["index"]).items():
            check(identifier not in known or files == known[identifier], f"تعارض الرسم {identifier}")
    changes = {}
    if "raff" in heads and heads["raff"].state == "published":
        retire_raff(work.catalog)
    for slug, pack in packs.items():
        app = current.get(slug)
        m = pack["manifest"]
        check(app and not app.get("customApp") and len(app["ideas"]) >= 5, slug)
        for i, idea in enumerate(sorted(m["ideas"], key=lambda x: x["order"])):
            check(len(app["ideas"][i]) >= 6, slug)
            for prev_sha in set(app.get("artwork", {}).values()):
                old_ideas = sorted(previous[prev_sha].metadata["ideas"], key=lambda x: x["order"])
                check(tokens(idea) == tokens(old_ideas[i]), f"تغيّر ربط الأفكار {slug}")
        for key in keys:
            check(key in STYLES and key in work.catalog["styles"], key)
            sha = app.get("artwork", {}).get(key)
            if sha == pack["sha"]:
                continue
            if sha:
                check(sha in previous and int(previous[sha].revision[1:]) < int(m["revision"][1:]),
                      f"إصدار أقدم {slug}/{key}")
                # A pack revision can change a single style (e.g. Meeting Rooms R03).
                # Do not disturb other drafts or issue editions for unchanged rows.
                old = previous[sha]
                if old.records[key] == pack["index"][key] and palette(old.metadata, key) == palette(m, key):
                    continue
            check(key not in app.get("customImages", []), f"أصل مخصص {slug}/{key}")
            head = heads[key]
            check(head.state == "published" and draft is None or
                  head.state == "draft" and style == key and draft == head.number,
                  f"{key} · {head.number} · راجع الإصدار المفتوح")
            changes.setdefault(key, []).append(slug)
            bind(app, key, pack)
    validate_links(work.catalog)
    return changes, heads


def install(pack, keys, cleanup):
    # Never extract ZIP paths. Re-check bytes on the second pass, including existing files.
    with ZipFile(pack["source"]) as archive:
        for key in keys:
            for ref in refs(pack["index"][key]):
                path = path_for(ref)
                if path.exists():
                    check(digest(path.read_bytes()) == ref["sha256"], ref["file"])
                    continue
                data = archive.read(pack["root"]+ref["file"])
                check(digest(data) == ref["sha256"], ref["file"])
                path.parent.mkdir(mode=0o750, parents=True, exist_ok=True)
                with path.open("xb") as handle:
                    cleanup.callback(path.unlink, missing_ok=True)
                    handle.write(data)


def process(packs, report, *, apply=False, style=None, draft=None, stamp=None, actor=None):
    if report["errors"]:
        return report
    with ExitStack() as cleanup:
        with transaction.atomic(durable=True):
            query = DesignWorkspace.objects
            if apply:
                query = query.select_for_update()
            work = query.get(pk="work")
            check(stamp is None or stamp == work.updated_at.isoformat(), "تغيّرت نسخة العمل")
            changes, heads = plan(work, packs, style, draft)
            report.update(changes=changes, editions={
                k: heads[k].number + int(heads[k].state == "published") for k in changes
            }, applied=False)
            if not apply:
                return report
            for slug, pack in packs.items():
                install(pack, [style] if style else STYLES, cleanup)
                m = pack["manifest"]
                ArtworkPack.objects.get_or_create(sha=pack["sha"], defaults={
                    "slug": slug, "revision": m["revision"], "licenses": pack["licenses"],
                    "records": pack["index"],
                    "metadata": {k: v for k, v in m.items() if k not in ("designs", "native")},
                })
            for key in changes:
                head = heads[key]
                if head.state == "published":
                    editions.start(work, key, actor, head.number+1)
                else:
                    head.catalog = editions.isolate(work.catalog, key)
                    head.save(update_fields=["catalog", "updated_at"])
            if changes:
                work.save(update_fields=["catalog", "updated_at"])
                DesignEvent.objects.create(actor=actor, action=f"استيراد حزم الرموز · {len(packs)} · "
                                           + "، ".join(changes))
            report["applied"] = True
            ArtworkImport.objects.create(actor=actor, report=report)
        cleanup.pop_all()
    return report
