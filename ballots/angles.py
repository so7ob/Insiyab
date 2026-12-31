"""Direction ballots never enter design tags, samples, dimension scores or runoffs."""
from collections import Counter, defaultdict
from math import acos, sin, cos, degrees, radians

from django.conf import settings
from django.core.cache import cache

from .domain import require
from .naht import normalize, scene, fingerprint


def policy():
    return {"rule": "spherical-cap/1", "threshold": 10}


def validate(rr, choice, raw, *, stored=False):
    require(rr.angle_policy == policy() and (stored or settings.INS_ANGLE_VOTING))
    require(type(raw) is dict and set(raw) <= {"schema", "artworkId", "confirmed", "view", "stars", "source"}
            and raw["schema"] == "insiyab.view-vote/1" and raw["confirmed"] is True)
    stars = raw.get("stars")
    require(stars is None or type(stars) is int and 1 <= stars <= 5)
    source, _, _ = scene(choice, election=rr, read=not stored)
    require(raw["artworkId"] == source["artworkId"] and raw.get("source", source) == source)
    return {**raw, "view": normalize(raw["view"]), "stars": stars, "source": source}


def unit(point):
    az, el = map(radians, point)
    return cos(el)*cos(az), cos(el)*sin(az), sin(el)



def cluster(points, threshold):
    """Weighted greedy caps. Retain linear state even when all directions are neighbors."""
    counts = Counter(points)
    vectors = {p: unit(p) for p in sorted(counts)}
    limit = cos(radians(threshold+1e-8))
    def neighbors(p):
        x, y, z = vectors[p]
        for q, (a,b,c) in vectors.items():
            dot = x*a+y*b+z*c
            if dot >= limit:
                yield q, (0 if p == q else degrees(acos(max(-1, min(1, dot))))) * counts[q]

    ranks = {}
    for p in vectors:
        neighbors_p = list(neighbors(p))
        ranks[p] = [sum(counts[q] for q, _ in neighbors_p), sum(d for _, d in neighbors_p)]
    result = []
    while vectors:
        center = min(vectors, key=lambda p: (-ranks[p][0], round(ranks[p][1], 8), p))
        members = [q for q, _ in neighbors(center)]
        result.append((center, members))
        for p in members:
            for q, d in neighbors(p):
                ranks[q][0] -= counts[p]
                ranks[q][1] -= d * counts[p] / counts[q]
            del vectors[p]
    return result


def point(view):
    return view["azimuthDeg"], view["elevationDeg"]


def directions(rr, ballots, staff):
    by_scene = defaultdict(list)
    for vote in ballots:
        try:
            v = validate(rr, vote["choice"], vote["viewVote"], stored=True)
        except (ValueError, KeyError, TypeError, OSError):
            continue
        by_scene[fingerprint(v["source"])].append((vote["choice"], v))
    result = []
    for key, rows in sorted(by_scene.items()):
        points = [point(v["view"]) for _, v in rows]
        cache_key = "direction-1-"+fingerprint([rr.pk, key, rr.angle_policy, sorted(points)])
        groups = cache.get_or_set(cache_key, lambda: cluster(points, rr.angle_policy["threshold"]), 600)
        buckets = defaultdict(list)
        for c, v in rows:
            buckets[point(v["view"])].append((c, v))
        stats = []
        for center, members in groups:
            votes = [v for p in members for _, v in buckets[p]]
            grades = [v["stars"] for v in votes if v["stars"] is not None]
            sample, representative = min(buckets[center], key=lambda row: fingerprint(row))
            stats.append(dict(key=fingerprint([key, center]), source=representative["source"],
                              view=representative["view"], choice=sample, votes=len(votes),
                              n=len(grades), avg=sum(grades)/len(grades) if grades else None,
                              eligible=len(grades) >= rr.minimum))
            if staff:
                stats[-1]["members"] = [v["view"] for v in votes]
        best = max((g["avg"] for g in stats if g["eligible"]), default=None)
        for group in stats:
            group["popular"] = group["votes"] == stats[0]["votes"]
            group["highest"] = group["eligible"] and group["avg"] == best
        result.extend(stats)
    return result
