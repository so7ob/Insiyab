"""Count only the last submitted record from each voter. Drafts never enter the tally."""

from collections import Counter, defaultdict
from statistics import mean
from .domain import tags, signature, selected, FIELDS


def responses(rr, personal=None):
    votes = rr.votes.exclude(submitted=None).select_related("user")
    if personal:
        votes = votes.filter(user=personal)
    for row in votes.order_by("app", "pk").iterator():
        yield (
            "u" + str(row.user_id),
            row.user.get_full_name() or row.user.username,
            row.app,
            row.submitted_at,
            row.submitted,
        )
    if personal is None:
        for row in rr.imports.order_by("app", "pk").iterator():
            yield ("external:" + row.external_id, row.name, row.app, row.submitted_at, row.submitted)


def entry(key, choice=None):
    return dict(key=key, votes=0, n=0, total=0, choice=choice)


def score(row, val):
    row["n"] += 1
    row["total"] += val


def finish(items, minimum):
    rows = list(items)
    for row in rows:
        n = row["n"]
        row.update(avg=round(row["total"] / n, 4) if n else None, eligible=n >= minimum)
    return sorted(rows, key=lambda r: (-r["votes"], -(r["avg"] or 0), -r["n"], str(r["key"])))


def ratings(rr, staff=False):
    parts = {}
    for a in rr.catalog["apps"]:
        if not rr.shortlist or str(a["id"]) in rr.shortlist:
            parts[a["id"]] = {"count": 0, "combos": {}, "notes": [], **{f: {} for f in FIELDS}}
    hist = {f: [0] * 5 for f in FIELDS}
    participants = Counter()
    style_scores = defaultdict(lambda: defaultdict(list))
    styles = {s: entry(s) for s, v in rr.catalog["styles"].items() if v["enabled"]}
    notes = total = 0
    angles = defaultdict(list)
    for uid, name, app, at, vote in responses(rr):
        if rr.angle_policy and "viewVote" in vote:
            angles[app].append(vote)
        part = parts[app]
        part["count"] += 1
        participants[uid] += 1
        total += 1
        c = vote["choice"]
        chosen = tags(c)
        styles[c["style"]]["votes"] += 1
        comp = part["combos"].setdefault(signature(c), entry(str(len(part["combos"])), c))
        comp["votes"] += 1
        grades = selected(vote)
        if all(grades.values()):
            score(comp, mean(grades.values()))
        for f in FIELDS:
            if chosen[f] is not None:
                rec = part[f].setdefault(chosen[f], entry(chosen[f]))
                rec["votes"] += 1
                if not rec["choice"]:
                    rec["choice"] = c
            for key, stars in vote["ratings"][f].items():
                rec = part[f].setdefault(key, entry(key))
                if not rec["choice"] and f == "icon":
                    rec["choice"] = vote.get("samples", {}).get(key)
                score(rec, stars)
                hist[f][stars - 1] += 1
                if f == "style":
                    style_scores[key][uid].append(stars)
        if vote["note"]:
            notes += 1
            if staff:
                part["notes"].append({"name": name, "note": vote["note"], "at": at})
    for s, by_user in style_scores.items():
        for values in by_user.values():
            score(styles[s], mean(values))
    approvals = {a.app: a.choice for a in rr.approvals.all()}
    decisions = {}
    if rr.angle_policy:
        from .angles import directions
        decisions = {d.app: d.view for d in rr.decisions.order_by("app", "-pk").distinct("app")}
    for app, part in parts.items():
        if rr.angle_policy:
            part.update(directions=directions(rr, angles[app], staff), approvedView=decisions.get(app))
        for f in (*FIELDS, "combos"):
            part[f] = finish(part[f].values(), rr.minimum)
        part["approved"] = approvals.get(app)
    return dict(
        apps=parts,
        styles=finish(styles.values(), rr.minimum),
        hist=hist,
        eligibleApps=sum(any(row["eligible"] for row in part["combos"]) for part in parts.values()),
        users=len(participants),
        complete=sum(x == len(parts) for x in participants.values()),
        count=total,
        notes=notes,
        minimum=rr.minimum,
    )


def runoff(rr, size, order="votes"):
    shortlist = {}
    for app, part in ratings(rr)["apps"].items():
        rows = part["combos"]
        if order == "avg":
            rows = sorted((r for r in rows if r["eligible"]), key=lambda r: (-r["avg"], -r["n"]))
        if rows:
            # Include every exact tie on the boundary. Never eliminate a tie by id.
            cutoff = rows[min(size, len(rows)) - 1][order]
            shortlist[str(app)] = [r["choice"] for r in rows if r[order] >= cutoff]
    return shortlist
