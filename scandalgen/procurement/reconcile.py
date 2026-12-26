"""Exact forward dynamic programming for a cyclic procurement ledger.

The only fact a batch needs from its predecessor is a cash subtotal. At each
subtotal we retain the path count, each lot's pledge count, and two exposure
witnesses. Joining equal subtotals preserves the multiplicity of distinct
pledge selections. Closing the cycle requires the final subtotal to match
the starting one.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate, combinations, product

from ..support import Infeasible, guard


def _name(value):
    return type(value) is str and bool(value.strip())


def _parse(rows, limits):
    """Subtract the all-free baseline and recover the cycle from lot pairs."""
    guard(type(rows) is list and 24 <= len(rows) <= 320, "invalid line count")
    guard(type(limits) is dict and 3 <= len(limits) <= 10, "invalid batch count")
    for batch, bound in limits.items():
        guard(
            _name(batch)
            and type(bound) is list
            and len(bound) == 2
            and all(type(x) is int for x in bound)
            and bound[0] <= bound[1],
            "invalid batch bounds",
        )
    baseline = dict.fromkeys(limits, 0)
    seen = set()
    occurrences = defaultdict(list)
    keys = {"id", "batch", "panel", "lot"}
    for row in rows:
        guard(
            type(row) is dict
            and row.keys() == keys | {"free", "pledged"}
            and all(_name(row[k]) for k in keys)
            and all(type(row[k]) is int and row[k] > 0 for k in ("free", "pledged")),
            "invalid ledger row",
        )
        guard(
            row["id"] not in seen and row["batch"] in limits,
            "unknown batch or duplicate ID",
        )
        seen.add(row["id"])
        occurrences[row["lot"]].append(row)
        baseline[row["batch"]] += row["free"]
    bounds = {b: (lo - baseline[b], hi - baseline[b]) for b, (lo, hi) in limits.items()}

    panels = defaultdict(list)
    endpoint = {}
    neighbors = {b: set() for b in limits}
    for lot, lines in occurrences.items():
        guard(len(lines) == 2, "lot must occur twice")
        x, y = sorted(lines, key=lambda row: row["batch"])
        a, b = x["batch"], y["batch"]
        panel = x["panel"]
        guard(a != b and panel == y["panel"], "inconsistent lot")
        guard(
            endpoint.setdefault(panel, (a, b)) == (a, b),
            "panel split between batch pairs",
        )
        neighbors[a].add(b)
        neighbors[b].add(a)
        panels[panel].append(
            (
                lot,
                x["pledged"] - x["free"],
                y["pledged"] - y["free"],
                x["pledged"] + y["pledged"],
            )
        )
    bundles = defaultdict(list)
    for panel in sorted(panels):
        guard(len(panels[panel]) == 4, "panel must have four lots")
        bundles[endpoint[panel]].append(sorted(panels[panel]))
    guard(
        all(len(bundle) <= 4 for bundle in bundles.values()),
        "too many panels on one pair",
    )
    guard(all(len(s) == 2 for s in neighbors.values()), "batches must form a cycle")
    start = min(limits)
    order = [start]
    node = min(neighbors[start])
    while node != start:
        (nxt,) = neighbors[node] - {order[-1]}
        order.append(node)
        node = nxt
    guard(len(order) == len(limits), "disconnected cycle")
    return order, bounds, bundles


@dataclass
class _Edge:
    batch: str
    names: list
    choices: list
    totals: list


def _edge(a, b, bundle):
    """Enumerate at most 6**4 combinations, retaining both endpoint deltas."""
    names = [lot for panel in bundle for lot, *_ in panel]
    bits = {name: 1 << i for i, name in enumerate(names)}
    choices = []
    for pairs in product(*(combinations(panel, 2) for panel in bundle)):
        left = right = cost = mask = 0
        for pair in pairs:
            for name, x, y, value in pair:
                left += x
                right += y
                cost += value
                mask |= bits[name]
        if a > b:
            left, right = right, left
        choices.append((left, right, cost, mask))
    return _Edge(a, names, choices, sorted({c[1] for c in choices}))


@dataclass
class _Step:
    width: int
    shift: int
    groups: list


def _step(edge, previous, bounds, slot, bits, offset):
    """Combine choices with identical permitted ranges of incoming cash."""
    lower, upper = bounds[edge.batch]
    rank = {v: i for i, v in enumerate(edge.totals)}
    groups = defaultdict(list)
    for left, right, cost, mask in edge.choices:
        begin = bisect_left(previous, lower - left)
        end = bisect_right(previous, upper - left)
        if begin == end:
            continue
        # Each pledged lot gets one count digit in this step's support vector.
        unit = sum(
            1 << (slot * (i + 1)) for i in range(len(edge.names)) if mask & (1 << i)
        )
        # Disjoint lot bits below the pence serve as a tie breaker and witness.
        score = (cost << bits) | (mask << offset)
        groups[begin, end].append((rank[right], score, unit))
    return _Step(
        len(rank),
        len(edge.names) * slot,
        [(i, j, opts) for (i, j), opts in groups.items()],
    )


def _close(steps, digit_mask, infinity):
    """Count closed paths once each, indexed by their first incoming subtotal."""
    width = steps[-1].width
    result, minimum, maximum = 0, infinity, -1
    for start in range(width):
        counts, low, high = [0] * width, [infinity] * width, [-1] * width
        counts[start] = 1
        low[start] = high[start] = 0
        for step in steps:
            prefix = list(accumulate(counts, initial=0))
            counts = [0] * step.width
            new_low, new_high = [infinity] * step.width, [-1] * step.width
            for i, j, options in step.groups:
                vector = prefix[j] - prefix[i]
                if not vector:
                    continue
                lo, hi = min(low[i:j]), max(high[i:j])
                n = vector & digit_mask
                # Counts are radix digits [worlds, newest supports, older supports].
                # Open space for this edge's lots, preserving all earlier counts.
                base = ((vector - n) << step.shift) + n
                for dest, score, unit in options:
                    counts[dest] += base + n * unit
                    new_low[dest] = min(new_low[dest], lo + score)
                    new_high[dest] = max(new_high[dest], hi + score)
            low, high = new_low, new_high
        result += counts[start]
        minimum = min(minimum, low[start])
        maximum = max(maximum, high[start])
    if not result:
        raise Infeasible("no selection satisfies all batch limits")
    return result, minimum, maximum


def solve(rows, limits) -> dict:
    """Count feasible worlds, pledge supports and attainable exposure extrema.

    All monetary amounts and inclusive bounds are integer pence. Invalid or
    infeasible ledgers raise Infeasible. No input objects are modified.
    """
    order, bounds, bundles = _parse(rows, limits)
    edges = [
        _edge(a, b, bundles[tuple(sorted((a, b)))])
        for a, b in zip(order, order[1:] + order[:1])
    ]
    cut = min(range(len(edges)), key=lambda i: len(edges[i - 1].totals))
    edges = edges[cut:] + edges[:cut]
    names = [name for edge in reversed(edges) for name in edge.names]
    bits = len(names)
    # No intermediate or output count can exceed all independent panel choices.
    # This also bounds each support count, so digits can never carry.
    slot = (6 ** (bits // 4)).bit_length()
    digit_mask = (1 << slot) - 1
    steps = []
    offset = bits
    for i, edge in enumerate(edges):
        offset -= len(edge.names)
        steps.append(_step(edge, edges[i - 1].totals, bounds, slot, bits, offset))
    infinity = (1 + sum(r["pledged"] for r in rows)) << bits
    vector, low, high = _close(steps, digit_mask, infinity)
    support = {
        name: (vector >> (slot * (i + 1))) & digit_mask for i, name in enumerate(names)
    }

    def witness(score):
        return {
            "pence": score >> bits,
            "lots": sorted(name for i, name in enumerate(names) if score & (1 << i)),
        }

    return {
        "worlds": vector & digit_mask,
        "support": support,
        "low": witness(low),
        "high": witness(high),
    }
