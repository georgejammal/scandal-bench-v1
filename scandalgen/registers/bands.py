"""Certify exact reserves with partial monetary disclosure."""

from collections import defaultdict

from ..support import guard
from .funding import analyze, grant, matched, network, solve_flow, title


def band(value, width):
    if not value:
        return [0, 0]
    lo = (abs(value) - 1) // width * width
    return [lo + 1, lo + width] if value > 0 else [-lo - width, -lo - 1]


def transfer(a, b, delta, width):
    guard(
        grant(a)
        and grant(b)
        and a["pence"] > 0
        and b["pence"] > 0
        and all(a[k] == b[k] for k in ("company", "fy", "scheme"))
        and title(a["title"]) != title(b["title"])
        and type(delta) is int
        and delta > 0,
        "need two project charges of one recipient in one scheme year",
    )
    changes = {a["row"]: a["pence"] + delta, b["row"]: b["pence"] - delta}
    guard(
        all(band(r["pence"], width) == band(changes[r["row"]], width) for r in (a, b)),
        "published band changed",
    )
    return changes


def amend(start, width):
    guard(type(width) is int and width > 0, "invalid money band")
    return {
        **start,
        "width": width,
        "precision": "The index and search headers report inclusive integer pence ranges for all relevant monetary fields. Each amount in each unopened row may independently take ANY value in its displayed range. Zero or missing is [0,0]. document gives every exact value on one row. Signed ranges never cross zero, so eligibility is public. An exact proof needs each included row seen at least as a header and sufficient full rows for base, worst and the binding set to be identical under ALL completions. You decide which full rows to open. Only the captured portfolio counts. No negative search proof. An omitted row cannot be treated as zero.",
        "output": "One JSON object with exactly five fields. verdict (supported if worst <= limit else contradicted), base and worst (integer pence), binding (array of every company number attaining worst), records (array of all distinct included I and G row IDs, including credits, fully covered titles, and unused participant capacity on included titles). Order immaterial. Do not submit an exposures table.",
    }


def ranged(r, width):
    keys = ["offered", "spent"] if r["kind"] == "project" else ["pence"]
    return {
        **{k: v for k, v in r.items() if k not in keys},
        "ranges": {k: band(r[k], width) for k in keys},
    }


def corner(row, high):
    return {
        **row,
        **{
            k: b[int(high if k == "pence" else not high)]
            for k, b in row.get("ranges", {}).items()
        },
    }


def brief(answer):
    return {k: v for k, v in answer.items() if k != "exposures"}


def bounds(start, rows, independent=False):
    return tuple(
        analyze(start, [corner(r, h) for r in rows], independent=independent)
        for h in (False, True)
    )


def proof(reader, commands):
    rows = {}
    for cmd in commands:
        op, _, key = cmd.partition(" ")
        if op == "document":
            rows[key] = reader.ask(op, key)
        if op in ("search", "index"):
            for r in reader.ask(op, key)["items"]:
                if "ranges" in r:
                    rows.setdefault(r["row"], r)
    lo, hi = bounds(reader.view["start"], list(rows.values()), True)
    return brief(lo), brief(hi)


def scenario(start, rows, target):
    total = 0
    for ps, gs in matched(start["number"], rows):
        needs, edges = network(ps, gs)
        caps = [
            min(r["offered"], max(0, r["spent"] or 0))
            if r["company"] == target
            else r["offered"]
            for r in ps
        ]
        total += solve_flow(needs, caps, edges)
    return total


def combine(local, h):
    base = 0
    exposure = defaultdict(int)
    for pair in local.values():
        item = pair[h]
        base += item["base"]
        for n, v in item["exposures"].items():
            exposure[n] += v - item["base"]
    return {
        "base": base,
        "worst": base + max(exposure.values(), default=0),
        "exposures": {n: v + base for n, v in exposure.items()},
    }


def refine(start, rows, read):
    groups = defaultdict(dict)
    for r in rows:
        groups[title(r["title"])][r["row"]] = r
    local = {k: bounds(start, list(g.values())) for k, g in groups.items()}
    while True:
        low, high = combine(local, 0), combine(local, 1)
        if low["base"] == high["base"] and all(
            v < low["worst"] or v == low["exposures"][n]
            for n, v in high["exposures"].items()
        ):
            return brief(
                analyze(
                    start,
                    [corner(r, False) for g in groups.values() for r in g.values()],
                )
            )
        # First eliminate variation in base. Only possible maximizers matter thereafter.
        target = None
        if low["base"] == high["base"]:
            target = max(
                (
                    n
                    for n, v in high["exposures"].items()
                    if v >= low["worst"] and low["exposures"][n] != v
                ),
                key=lambda n: (high["exposures"][n] - low["exposures"][n], n),
            )

        def value(x, target=target):
            return x["exposures"].get(target, x["base"])

        key = max(local, key=lambda k: (value(local[k][1]) - value(local[k][0]), k))
        g = groups[key]
        lo, hi = local[key]

        def score(code, g=g, lo=lo, hi=hi, value=value, target=target):
            # Sensitivity of this row at either extreme.
            changes = []
            for h, b in ((False, lo), (True, hi)):
                x = scenario(
                    start,
                    [corner(r, not h if i == code else h) for i, r in g.items()],
                    target,
                )
                changes.append(abs(x - value(b)))
            return min(changes), sum(changes), code

        choices = [
            i
            for i, r in g.items()
            if any(a != b for a, b in r.get("ranges", {}).values())
        ]
        guard(choices, "no refinement possible")
        row = max(choices, key=score)
        g[row] = read("document " + row)
        local[key] = bounds(start, list(g.values()))


def propose(source, number, width):
    """Rank within-band reallocations by whether ordinary reconciliation stays exact."""
    from itertools import permutations

    from .build import world
    from .funding_search import raw
    from .reader import Reader

    initial = {"number": number, "type": "funding", "limit": 0, "width": width}
    view = world(source, initial, False)
    start = view["start"]
    rows = raw(Reader(source, view))
    targets = defaultdict(list)
    capacity = {}
    portfolios = {}
    for ps, gs in matched(number, rows):
        portfolios[title(ps[0]["title"])] = ps + gs
        for r in gs:
            cap = sum(e["offered"] for e in ps if e["company"] == r["company"])
            if 0 < r["pence"] <= cap:
                targets[r["company"], r["fy"], r["scheme"]].append(r)
                capacity[r["row"]] = cap
    normal = {k: [analyze(start, part)] for k, part in portfolios.items()}
    base = combine(normal, 0)
    options = []
    for group in targets.values():
        for a, b in permutations(group, 2):
            first = title(a["title"])
            second = title(b["title"])
            if first == second:
                continue
            upper = min(capacity[a["row"]], band(a["pence"], width)[1])
            lower = band(b["pence"], width)[0]
            room = min(
                a["pence"] // 4, b["pence"] // 4, upper - a["pence"], b["pence"] - lower
            )
            # Keep both amounts strictly inside the same published ranges.
            delta = room * 4 // 5
            if delta < 20000:
                continue
            change = transfer(a, b, delta, width)
            alt = normal.copy()
            for t in (first, second):
                revised = [
                    dict(r, pence=change[r["row"]]) if r["row"] in change else r
                    for r in portfolios[t]
                ]
                alt[t] = [analyze(start, revised)]
            candidate = combine(alt, 0)
            limit = (candidate["worst"] + base["worst"]) // 20000 * 10000
            if not max(base["worst"], candidate["base"]) < limit < candidate["worst"]:
                continue
            rank = (
                base["base"] == candidate["base"],
                candidate["worst"] - base["worst"],
            )
            plan = dict(
                initial,
                limit=limit,
                change={"amounts": [a["row"], b["row"]], "delta": delta},
            )
            options.append((rank, plan))
    for _, plan in sorted(options, key=lambda x: x[0], reverse=True):
        yield plan
