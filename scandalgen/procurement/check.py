"""Independently check a cyclic procurement ledger using integer interval sums.

Each assignment on one neighboring pair is an arc. The possible contributions
from the previous pair that complete its batch form a contiguous interval when
sorted by pence. Prefix sums count paths into each arc. A reverse pass through
the same intervals counts suffixes and hence the support of every assignment.
No ledger-wide assignment enumeration or floating point arithmetic is needed.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate, combinations, product

from ..support import Infeasible, guard

_NAMES = {"id", "batch", "lot", "panel"}
_AMOUNTS = {"pledged", "free"}


@dataclass
class _Ledger:
    order: list
    lines: dict
    panels: dict
    pairs: dict


def _name(x):
    return type(x) is str and bool(x.strip())


def _positive(x):
    return type(x) is int and x > 0


def _ledger(rows, limits):
    guard(type(rows) is list and 24 <= len(rows) <= 320, "invalid lines")
    guard(type(limits) is dict and 3 <= len(limits) <= 10, "invalid batches")
    for batch, bounds in limits.items():
        guard(
            _name(batch)
            and type(bounds) is list
            and len(bounds) == 2
            and all(type(v) is int for v in bounds)
            and bounds[0] <= bounds[1],
            "invalid limits",
        )
    seen = set()
    lines = defaultdict(dict)
    panels = defaultdict(set)
    for row in rows:
        guard(
            type(row) is dict
            and row.keys() == _NAMES | _AMOUNTS
            and all(_name(row[k]) for k in _NAMES)
            and all(_positive(row[k]) for k in _AMOUNTS),
            "invalid line",
        )
        lot, batch = row["lot"], row["batch"]
        guard(
            row["id"] not in seen and batch in limits and batch not in lines[lot],
            "duplicate or unknown line",
        )
        seen.add(row["id"])
        lines[lot][batch] = row
        panels[row["panel"]].add(lot)

    pairs = defaultdict(list)
    neighbors = defaultdict(set)
    for lot_rows in lines.values():
        guard(
            len(lot_rows) == 2 and len({r["panel"] for r in lot_rows.values()}) == 1,
            "inconsistent lot",
        )
    for lots in panels.values():
        edges = {frozenset(lines[lot]) for lot in lots}
        guard(len(lots) == 4 and len(edges) == 1, "inconsistent panel")
        edge = edges.pop()
        pairs[edge].append(lots)
        guard(len(pairs[edge]) <= 4, "too many panels")
        a, b = edge
        neighbors[a].add(b)
        neighbors[b].add(a)
    guard(all(len(neighbors[b]) == 2 for b in limits), "invalid batch degree")
    start = min(limits)
    order = [start, min(neighbors[start])]
    while order[-1] != start:
        order.append((neighbors[order[-1]] - {order[-2]}).pop())
    guard(len(order) == len(limits) + 1, "disconnected batches")
    return _Ledger(order[:-1], dict(lines), dict(panels), dict(pairs))


def _witness(ledger, limits, row):
    if (
        type(row) is not dict
        or row.keys() != {"lots", "pence"}
        or not _positive(row["pence"])
    ):
        return False
    lots = row["lots"]
    if type(lots) is not list or not all(_name(k) and k in ledger.lines for k in lots):
        return False
    chosen = set(lots)
    if len(chosen) != len(lots) or any(
        len(group & chosen) != 2 for group in ledger.panels.values()
    ):
        return False
    totals = dict.fromkeys(limits, 0)
    exposure = 0
    for lot, lines in ledger.lines.items():
        for batch, line in lines.items():
            if lot in chosen:
                totals[batch] += line["pledged"]
                exposure += line["pledged"]
            else:
                totals[batch] += line["free"]
    return exposure == row["pence"] and all(
        lo <= totals[b] <= hi for b, (lo, hi) in limits.items()
    )


def witness(rows, limits, row) -> bool:
    """Check the type, feasibility and exposure of one witness without optimizing."""
    try:
        return _witness(_ledger(rows, limits), limits, row)
    except Infeasible:
        return False


def _options(ledger, a, b):
    """Enumerate only a single pair, preserving even equal-valued assignments."""
    groups = ledger.pairs[frozenset((a, b))]
    lots = set.union(*groups)
    for pairs in product(*(combinations(sorted(group), 2) for group in groups)):
        selected = frozenset(lot for pair in pairs for lot in pair)
        left = right = exposure = 0
        for lot in lots:
            key = "pledged" if lot in selected else "free"
            x, y = ledger.lines[lot][a][key], ledger.lines[lot][b][key]
            left += x
            right += y
            if lot in selected:
                exposure += x + y
        yield left, right, exposure, selected


@dataclass
class _Stage:
    width: int
    arcs: list
    choices: list
    flow: list


def _stages(ledger, limits):
    order = ledger.order
    options = [
        list(_options(ledger, a, b)) for a, b in zip(order, order[1:] + order[:1])
    ]
    totals = [sorted({r for _, r, _, _ in opt}) for opt in options]
    stages = []
    for i, batch in enumerate(order):
        lower, upper = limits[batch]
        previous = totals[i - 1]
        ranks = {v: j for j, v in enumerate(totals[i])}
        arcs, choices = [], []
        for left, right, price, lots in options[i]:
            lo = bisect_left(previous, lower - left)
            hi = bisect_right(previous, upper - left)
            if lo < hi:
                arcs.append((lo, hi, ranks[right], price))
                choices.append(lots)
        stages.append(_Stage(len(ranks), arcs, choices, [0] * len(arcs)))
    # Close the cycle on the side with the fewest distinct incoming sums.
    cut = min(range(len(order)), key=lambda i: stages[i - 1].width)
    return stages[cut:] + stages[:cut]


def _evaluate(ledger, limits):
    stages = _stages(ledger, limits)
    width = stages[-1].width
    infinity = 1 + sum(
        r["pledged"] for rows in ledger.lines.values() for r in rows.values()
    )
    worlds, low, high = 0, infinity, 0
    for root in range(width):
        counts = [0] * width
        counts[root] = 1
        mins, maxs = [infinity] * width, [0] * width
        mins[root] = 0
        prefixes = []
        for stage in stages:
            prefix = list(accumulate(counts, initial=0))
            prefixes.append(prefix)
            counts = [0] * stage.width
            lower, upper = [infinity] * stage.width, [0] * stage.width
            for lo, hi, j, price in stage.arcs:
                n = prefix[hi] - prefix[lo]
                if n:
                    counts[j] += n
                    lower[j] = min(lower[j], price + min(mins[lo:hi]))
                    upper[j] = max(upper[j], price + max(maxs[lo:hi]))
            mins, maxs = lower, upper

        # Only paths returning to their own starting sum describe worlds.
        if not counts[root]:
            continue
        worlds += counts[root]
        low = min(low, mins[root])
        high = max(high, maxs[root])
        suffix = [0] * width
        suffix[root] = 1
        for stage, prefix in zip(reversed(stages), reversed(prefixes)):
            delta = [0] * len(prefix)
            for k, (lo, hi, j, _) in enumerate(stage.arcs):
                n = suffix[j]
                if n:
                    stage.flow[k] += n * (prefix[hi] - prefix[lo])
                    delta[lo] += n
                    delta[hi] -= n
            suffix = list(accumulate(delta[:-1]))

    support = dict.fromkeys(ledger.lines, 0)
    for stage in stages:
        for selected, count in zip(stage.choices, stage.flow):
            for lot in selected:
                support[lot] += count
    return worlds, support, low, high


def validate(rows, limits, result) -> bool:
    """Certify all world counts, lot supports, attained extrema and both witnesses."""
    try:
        ledger = _ledger(rows, limits)
    except Infeasible:
        return False
    if type(result) is not dict or result.keys() != {
        "worlds",
        "support",
        "low",
        "high",
    }:
        return False
    worlds, support = result["worlds"], result["support"]
    if not (
        _positive(worlds)
        and type(support) is dict
        and support.keys() == ledger.lines.keys()
        and all(type(n) is int and 0 <= n <= worlds for n in support.values())
        and _witness(ledger, limits, result["low"])
        and _witness(ledger, limits, result["high"])
    ):
        return False
    return _evaluate(ledger, limits) == (
        worlds,
        support,
        result["low"]["pence"],
        result["high"]["pence"],
    )
