"""Possible worlds of the lost desk-to-office crosswalk."""

from collections import Counter, defaultdict
from itertools import combinations
from random import Random

from ..investigation.reconcile import shared_path
from ..investigation.resolve import digest
from ..support import guard
from .contract import BRIEF, MIGRATION


def mappings(schedule):
    """Enumerate by team, spending residual system quotas. No hidden choice."""
    teams = defaultdict(list)
    for code, (team, system) in schedule["desks"].items():
        teams[team].append((code, system))
    remaining = schedule["by_system"].copy()
    rows = sorted(teams)
    guard(
        set(rows) == set(schedule["by_team"])
        and {s for entries in teams.values() for _, s in entries} == set(remaining),
        "unknown quota",
    )

    def visit(i, chosen):
        if i == len(rows):
            if not any(remaining.values()):
                yield frozenset(chosen)
            return
        team = rows[i]
        for take in combinations(sorted(teams[team]), schedule["by_team"][team]):
            need = Counter(s for _, s in take)
            if any(remaining[s] < n for s, n in need.items()):
                continue
            for s, n in need.items():
                remaining[s] -= n
            yield from visit(i + 1, chosen + [k for k, _ in take])
            for s, n in need.items():
                remaining[s] += n

    result = list(visit(0, []))
    guard(result, "no admissible mapping")
    return result


def schedule(r, offices, width, lower, upper):
    guard(2 <= width <= 5 and 2 <= lower <= upper <= 5000, "invalid ambiguity limits")
    for _ in range(200):
        desks = {
            "@" + r.randbytes(5).hex(): [f"T{i + 1}", f"S{j + 1}"]
            for i in range(width)
            for j in range(width)
        }
        codes = list(desks)
        planted = frozenset(r.sample(codes, len(codes) // 2))

        def summary(axis, desks=desks, planted=planted):
            totals = dict.fromkeys((d[axis] for d in desks.values()), 0)
            for c in planted:
                totals[desks[c][axis]] += 1
            return totals

        data = {
            "text": MIGRATION,
            "offices": offices,
            "desks": desks,
            "by_team": summary(0),
            "by_system": summary(1),
        }
        possible = mappings(data)
        if (
            lower <= len(possible) <= upper
            and len(
                set.union(*map(set, possible)) - set.intersection(*map(set, possible))
            )
            >= len(codes) * 0.75
        ):
            return data, planted
    raise ValueError("no suitable quota pattern")


def effective(journal, date):
    return max(
        (e for e in journal["entries"] if e["recorded"] <= date),
        key=lambda e: e["revision"],
    )


def redact(view, pages, seed, *, width=5, lower=40, upper=400, mode="live"):
    """Replace both appointment fields on scattered controlling revisions.
    Each journal history is shared across the four candidate attachment layouts
    in the in-memory projection. Redact before serialization and audit every copy.
    """
    guard(mode in ("live", "stable"), "unknown masking mode")
    r = Random(digest(["migration-v1", seed, view["start"]["filing"]]))
    start = view["start"]
    pools = defaultdict(list)
    for code, rows in sorted(view["filing"].items()):
        if not view["confirm"][code]:
            continue
        for log in rows:
            for j in log["journals"]:
                if j["form"] != "mandate":
                    continue
                v = effective(j, start["evidence_date"])
                for field in ("issuer", "ratifier"):
                    pools[v[field], field].append((v, log["work"]))
    numbers = sorted({n for n, _ in pools})
    near = {
        n: bool(shared_path(pages, start["seller"], n, start["close"])) for n in numbers
    }
    need = (width**2 + 1) // 2
    eligible = [
        n
        for n in numbers
        if all(len(pools[n, f]) >= need for f in ("issuer", "ratifier"))
    ]
    pairs = [
        (a, b)
        for a in eligible
        for b in eligible
        if a != b and (near[a] != near[b]) == (mode == "live")
    ]
    guard(pairs, "too few compatible recorded appointments")
    offices = list(r.choice(pairs))
    data, planted = schedule(r, offices, width, lower, upper)
    for options in pools.values():
        r.shuffle(options)
    codes = list(data["desks"])
    r.shuffle(codes)
    for alias in codes:
        n = offices[int(alias not in planted)]
        issue, day = pools[n, "issuer"].pop()
        pool = pools[n, "ratifier"]
        pos = next((i for i, (_, other) in enumerate(pool) if day != other), 0)
        ratify, _ = pool.pop(pos)
        issue["issuer"] = alias
        ratify["ratifier"] = alias
    # A superseded layout must not contain an unmasked duplicate history.
    aliases = Counter(
        v[f]
        for docs in view["filing"].values()
        for row in docs
        for j in row["journals"]
        if j["form"] == "mandate"
        for v in j["entries"]
        for f in ("issuer", "ratifier")
        if v[f].startswith("@")
    )
    guard(aliases == Counter({a: 8 for a in codes}), "unmasked or missing journal copy")
    view["terms"] = dict(view["terms"], migration=data)
    start["mandate"] = BRIEF
    start["budget"] += 1
    return planted
