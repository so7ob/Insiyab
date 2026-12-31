"""Read the offline 3.0 and POS 2.1 JSON exports without creating login accounts."""

import json
import re
from datetime import datetime

from .domain import COLOR_TAG, FIELDS, clean_vote, initial, require, tags
from .models import ImportedVote, Round

MAX_BYTES = 24 * 1024 * 1024
MAX_ROWS = 10_000
RESERVED = {
    "__proto__",
    "prototype",
    "constructor",
    "toString",
    "toLocaleString",
    "valueOf",
    "isPrototypeOf",
    "hasOwnProperty",
    "propertyIsEnumerable",
    "__defineGetter__",
    "__defineSetter__",
    "__lookupGetter__",
    "__lookupSetter__",
}
POS_COLORS = ["#985184", "#FBB945", "#F78613", "#712258"]
EARLY_POS_COLORS = ["#985184", "#F9BA48", "#F58713", "#702457"]


def _upgrade_pos(row, original):
    """Translate the original trial format's selected rating keys into V3 keys."""
    require(row["appId"] == 14)
    old = row["choice"]
    style, idea, variant, palette, colors, ref = (
        old[k] for k in ("style", "idea", "variant", "palette", "colors", "ref")
    )
    require(type(idea) is int and 1 <= idea <= 5 and type(variant) is int and 0 <= variant <= 3)
    require(style in original["styles"] or style in ("v2", "v4"))
    require(palette in original["palettes"] or palette in ("custom", "reference"))
    require(ref == ("odoo" if (idea, variant) == (1, 0) else ""))
    require((palette == "reference") == bool(ref))
    if ref:
        require(style == "odoo" and colors in (EARLY_POS_COLORS, POS_COLORS))
        colors, palette = POS_COLORS.copy(), "default"
    else:
        require(
            type(colors) is list and len(colors) == (3 if style in ("odoo", "nuqta", "raff") else 2)
        )
        require(all(type(h) is str and re.fullmatch(r"#[A-F0-9]{6}", h) for h in colors))

    # The original V3 importer consolidated archived styles into the retained v3.
    new_style = style if style in original["styles"] else "v3"
    native = original["apps"][13]["native"][new_style]
    choice = dict(
        appId=14,
        idea=idea,
        variant=variant,
        style=new_style,
        palette=palette,
        colors=colors,
        ref=new_style if [idea, variant] == native[:2] else "",
    )
    old_tags = tags(old)
    if ref:
        old_tags["palette"] = "ref-odoo"
    new_tags = tags(choice)
    scores = {}
    for field in FIELDS:
        source = row["ratings"][field]
        require(type(source) is dict and len(source) <= 3000)
        scores[field] = {}
        for key, value in source.items():
            require(type(value) is int and 1 <= value <= 5 and key not in RESERVED)
            require(re.fullmatch(r"[a-zA-Z0-9_#/,.:_-]{1,120}", key))
            if field == "style" and key not in original["styles"]:
                continue
            if field == "palette" and not COLOR_TAG.fullmatch(key):
                continue
            scores[field][key] = value
        if old_tags[field] in source:
            scores[field].pop(old_tags[field], None)
            scores[field][new_tags[field]] = source[old_tags[field]]
    return dict(choice=choice, ratings=scores, note=row.get("note", ""))


def _parse(row, original, election):
    if type(row) is dict and row.get("schema") in ("insiyab.vote/4.0", "insiyab.vote/4.1"):
        from django.utils.timezone import is_aware
        identity, name = row["id"], row["voter"]
        require(type(identity) is str and re.fullmatch(r"(?:external:)?[A-Za-z0-9_-]{1,80}", identity))
        require(type(name) is str and len(name) <= 120 and name.isprintable())
        stamp = datetime.fromisoformat(row["updatedAt"])
        require(is_aware(stamp) and ("viewVote" not in row or row["schema"] == "insiyab.vote/4.1"))
        return identity.removeprefix("external:"), row["appId"], stamp, name, clean_vote(election, row["appId"], row)
    require(type(row) is dict and row["schema"] in ("insiyab.vote/3.0", "insiyab.vote/2.1"))
    identity, app, stamp = row["id"], row["appId"], row["updatedAt"]
    require(
        type(identity) is str
        and re.fullmatch(r"[a-zA-Z0-9_-]{8,80}", identity)
        and identity not in RESERVED
    )
    require(type(app) is int and 1 <= app <= 74)
    require(
        type(stamp) is str
        and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", stamp)
    )
    timestamp = datetime.fromisoformat(stamp)
    name = row.get("voter", "")
    require(
        type(name) is str
        and len(name) <= 60
        and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", name)
    )
    require(type(row["choice"]) is dict and type(row["ratings"]) is dict)
    if row["schema"] == "insiyab.vote/2.1":
        raw = _upgrade_pos(row, original.catalog)
    else:
        # Offline exports always carry the canonical app number at the top level.
        choice = row["choice"].copy()
        choice.setdefault("appId", app)
        raw = dict(choice=choice, ratings=row["ratings"], note=row.get("note", ""))
    # Old pickers sometimes retained a previous color array when changing
    # presets. In that case preserve the exact colors as a custom selection.
    from .domain import palette_variants

    c = raw["choice"]
    if c["palette"] in original.catalog["palettes"] or c["palette"] == "default":
        vals = c["colors"]
        if (
            type(vals) is list
            and 1 <= len(vals) <= 6
            and c["style"] in original.catalog["styles"]
            and vals
            not in palette_variants(
                original.catalog, original.catalog["apps"][app - 1], c, len(vals), None
            )
        ):
            c["palette"] = "custom"
    # Require both the historical schema and a valid choice in the destination.
    submitted = clean_vote(election, app, clean_vote(original, app, raw))
    return identity, app, timestamp, name.strip(), submitted


def import_legacy(election, actor, files):
    """Caller holds the open round's row lock in an atomic transaction."""
    if election.status != Round.Status.OPEN or election.shortlist:
        raise ValueError("يقتصر الاستيراد على جولة مفتوحة دون قائمة مختصرة.")
    if not files:
        raise ValueError("اختر ملف تصويت بصيغة JSON.")
    if sum(f.size for f in files) > MAX_BYTES:
        raise ValueError("قسّم الملفات إلى دفعات لا تتجاوز كل منها 24 ميغابايت.")
    original = Round(catalog=initial())
    added = updated = skipped = invalid = total = 0
    pending = {}
    for upload in files:
        try:
            content = json.loads(upload.read().decode("utf-8-sig"))
        except (ValueError, RecursionError):
            invalid += 1
            continue
        if type(content) is dict and content.get("schema") in (
            "insiyab.bundle/4.0", "insiyab.bundle/4.1",
            "insiyab.bundle/2.1",
            "insiyab.bundle/3.0",
        ):
            rows = content.get("ballots")
            if type(rows) is not list or not rows:
                invalid += 1
                continue
        else:
            rows = [content]
        total += len(rows)
        if total > MAX_ROWS:
            raise ValueError("قسّم البطاقات إلى دفعات لا تتجاوز كل منها عشرة آلاف بطاقة.")
        for row in rows:
            try:
                identity, app, timestamp, name, vote = _parse(row, original, election)
            except (KeyError, ValueError, TypeError, IndexError, OverflowError):
                invalid += 1
                continue
            pending.setdefault((identity, app), []).append((timestamp, name, vote))

    # Scope identities to this round and app. Read only metadata from the database.
    ids = {key[0] for key in pending}
    existing = {
        (uid, app): (pk, stamp)
        for uid, app, pk, stamp in election.imports.filter(external_id__in=ids)
        .values_list("external_id", "app", "pk", "submitted_at")
        .iterator()
    }
    creates, changes = [], []
    for (uid, app), records in pending.items():
        pk, previous = existing.get((uid, app), (None, None))
        latest = None
        for stamp, name, vote in records:
            if previous is not None and stamp <= previous:
                skipped += 1
                continue
            if previous is None:
                added += 1
            else:
                updated += 1
            previous = stamp
            latest = ImportedVote(
                pk=pk,
                election=election,
                external_id=uid,
                app=app,
                name=name,
                submitted=vote,
                submitted_at=stamp,
                imported_by=actor,
            )
        if latest is not None:
            (changes if pk else creates).append(latest)
    ImportedVote.objects.bulk_create(creates, batch_size=250)
    ImportedVote.objects.bulk_update(
        changes, ["name", "submitted", "submitted_at", "imported_by"], batch_size=250
    )
    return f"أُضيفت {added}، حُدّثت {updated}، تم تخطّي {skipped}، غير صالحة {invalid}."
