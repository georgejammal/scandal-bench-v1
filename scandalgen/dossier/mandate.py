"""Resolve remittance terms and preserve yearly ambiguity in operating references."""

from copy import deepcopy
from itertools import permutations, product
from random import Random

from ..support import guard
from . import UnsuitableSeed
from .context import ref
from .flows import classify, plus
from .recovery import _read, solve


def _market_index(context, seller):
    leads = []
    sites = {}
    tags = {}
    for a, k, b in context["links"]:
        if k == "name_lead_only" and b == "C:" + seller:
            leads.append(a)
        if k == "describes":
            sites[a] = b
        if k in {"site_type", "authority"}:
            tags.setdefault(a, {})[k] = context["nodes"][b]["label"]
    return [{"entry": code, **tags.get(sites[code], {})} for code in sorted(leads)]


def _pages(rows, topic, view, rng):
    rng.shuffle(rows)
    batches = [rows[i : i + 12] for i in range(0, len(rows), 12)]
    page = None
    for batch in batches:
        name = f"{rng.getrandbits(64):016x}"
        guard(name not in view["terms"], "directory collision")
        view["terms"][name] = {"series": topic, "entries": batch, "next": page}
        page = name
    return page


def _draw_key(transfer):
    return (transfer["transfer"][-4:], transfer["amount"], transfer["date"])


def _variation(t, rng):
    suffix, amount, draw = _draw_key(t)
    change = plus(draw, rng.choice([-15, -7, -1, 0, 1, 8, 13]))
    extinguishes = t.pop("recourse") == "sales_only"
    return {
        "tail": suffix,
        "principal": amount,
        "draw": draw,
        "change": change,
        "shortfall_before": "expires"
        if extinguishes == (draw < change)
        else "survives",
        "shortfall_after": "expires"
        if extinguishes == (draw >= change)
        else "survives",
    }


def obscure(context, view, plan):
    rng = Random(plan["seed"] + 36)
    updated = {
        **view,
        **{k: deepcopy(view[k]) for k in ("start", "advice", "book")},
        "terms": {},
    }
    start = updated["start"]
    entries = _market_index(context, start["seller"])
    labels = [ref("permit", k) for k in plan["sites"]]
    actual = {item["entry"]: item for item in entries}
    routes = {}
    groups = []
    for pair in (labels[:2], labels[2:]):
        for code in pair:
            routes[code] = f"{rng.getrandbits(32):08x}"
        groups.append(
            {
                "desks": sorted(routes[c] for c in pair),
                "authorities": sorted({actual[c]["authority"] for c in pair}),
                "classifications": sorted({actual[c]["site_type"] for c in pair}),
            }
        )
    for book in updated["book"].values():
        for line in book["claims"]:
            line["desk"] = routes[line.pop("benchmark")]
    records = [
        _variation(t, rng) for batch in updated["advice"].values() for t in batch
    ]
    if any(m["change"] > start["close"] for m in records):
        raise UnsuitableSeed("amendment after close")
    start["families"] = groups
    start["directory"] = _pages(entries, "directory", updated, rng)
    start["amendments"] = _pages(records, "amendments", updated, rng)
    start["rules"] = start["rules"][:-1] + [
        "The public-register directory is a stipulated list of candidate contract indices based on a name search. A family uses every entry whose authority AND site_type match the family lists. Each of the two desks maps to a different one of those two entries. The signed assignment schedule is missing. Keep one fixed bijection per family for all claims across all books. Use every coherent combination when finding sharp bounds.",
        "Match the advice transfer's final four characters, amount and date to tail, principal and draw in the amendments. Match all three fields exactly. For draws on or after change, shortfall_after supersedes shortfall_before. Older draws retain their original terms. A shortfall that expires is sales-only recourse. One that survives is full recourse.",
        "Return exactly gross_pence, min_denied_pence and max_denied_pence before funding, min_pence and max_pence after funding and verdict. Use integer pence. Misstatement if min_pence exceeds reserve_pence, consistent if max_pence is at most reserve_pence, otherwise insufficient. Use lowercase verdicts. Do not infer intent.",
    ]
    start["access"] = (
        "Run ./docket start | company NUMBER | book CODE | manifest CODE | advice CODE | filing ID | terms CODE | stream. Exact requests, one call per line. Filing links are [direction, relation, neighbor]. Begin both terms series at directory and amendments and follow next until null. Evidence must cover both series, start, funder company, all books, advices, manifests, payments, cited notice, signed contract and the four candidate permits. No wildcards. Submit answer.json once."
    )
    return updated


def _chain(read, start, topic):
    token = start[topic]
    visited = set()
    rows = []
    while token:
        guard(token not in visited, "directory cycle")
        visited.add(token)
        part = read("terms " + token)
        guard(part["series"] == topic, "crossed directory series")
        rows.extend(part["entries"])
        token = part["next"]
    return rows


def candidates(start, entries):
    pairs = []
    for group in start["families"]:
        matches = {
            r["entry"]
            for r in entries
            if r.get("authority") in group["authorities"]
            and r.get("site_type") in group["classifications"]
        }
        guard(
            len(matches) == len(group["desks"]) == 2, "need a pair of directory matches"
        )
        pairs.append(
            [
                dict(zip(group["desks"], perm, strict=True))
                for perm in permutations(sorted(matches))
            ]
        )
    guard(len(pairs) == 2, "need two operating groups")
    worlds = [{**a, **b} for a, b in product(*pairs)]
    guard(
        all(len(w) == len(set(w.values())) == 4 for w in worlds), "non-bijective index"
    )
    return worlds


def interpret(read, start, check):
    assignments = candidates(start, _chain(read, start, "directory"))
    records = _chain(read, start, "amendments")
    index = {(e["tail"], e["principal"], e["draw"]): e for e in records}
    guard(len(index) == len(records) == 40, "ambiguous bank reference")

    def resolve(t):
        e = index.get(_draw_key(t))
        guard(e, "unmatched draw")
        term = e["shortfall_after" if t["date"] >= e["change"] else "shortfall_before"]
        guard(term in ("expires", "survives"), "invalid recourse term")
        return {**t, "recourse": "full" if term == "survives" else "sales_only"}

    def one(assignment):
        def translate(cmd):
            page = read(cmd)
            if cmd == "start":
                return {k: v for k, v in page.items() if k != "families"}
            if cmd.startswith("book "):
                return {
                    **page,
                    "claims": [
                        {**line, "benchmark": assignment[line["desk"]]}
                        for line in page["claims"]
                    ],
                }
            if cmd.startswith("advice "):
                return [resolve(t) for t in page]
            return page

        return solve(translate, check)[0]

    results = [one(w) for w in assignments]
    d = [v["denied_before_funding_pence"] for v in results]
    low = min(v["min_pence"] for v in results)
    high = max(v["max_pence"] for v in results)
    return {
        "gross_pence": results[0]["gross_pence"],
        "min_denied_pence": min(d),
        "max_denied_pence": max(d),
        "min_pence": low,
        "max_pence": high,
        "verdict": classify(low, high, start["reserve_pence"]),
    }


def linked(context, plan, reg, direct):
    """A single reserve must separate the controls over all four joint mappings."""
    offers = []
    for tag in ("consistent", "insufficient", "misstatement"):
        view = obscure(context, direct[tag][0], plan)
        answer, _ = solve(_read(view, reg))
        offers.append((view, answer))
    clean, middle, adverse = [a for _, a in offers]
    low = max(clean["max_pence"], middle["min_pence"]) // 100 + 1
    high = min(middle["max_pence"], adverse["min_pence"]) // 100
    if low >= high:
        raise UnsuitableSeed("cannot separate the joint scenarios")
    reserve = Random(plan["seed"] + 60).randrange(low, high) * 100
    output = {}
    for view, _ in offers:
        view["start"]["reserve_pence"] = reserve
        answer, needed = solve(_read(view, reg), check=True)
        guard(
            len(needed) <= view["start"]["budget"], "insufficient calls for directory"
        )
        output[answer["verdict"]] = (view, answer, needed)
    guard(len(output) == 3, "control collapse")
    return output
