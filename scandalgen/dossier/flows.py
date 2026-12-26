"""Tight correction bounds with overlapping title, timing and funding defects."""

from collections import defaultdict, deque
from datetime import date, timedelta

from ..support import guard


def _positive(v):
    return type(v) is int and v > 0


def buckets(sales, transfers):
    """Each penny of funding is applied once. A disallowed penny stays disallowed."""
    for gross, denied in sales.values():
        guard(
            _positive(gross) and type(denied) is int and 0 <= denied <= gross,
            "invalid claim",
        )
    for t in transfers:
        guard(
            _positive(t["amount"])
            and t["destinations"]
            and all(
                code in sales and _positive(cap)
                for code, cap in t["destinations"].items()
            ),
            "invalid transfer",
        )
    return sum(t["amount"] for t in transfers), sum(d for _, d in sales.values())


def _maximum(transfers, limits):
    """Integral augmenting paths. Intermediate nodes allow previous allocations to move."""
    cap = defaultdict(dict)

    def add(i, j, w):
        cap[i][j] = w
        cap[j][i] = 0

    for i, t in enumerate(transfers):
        add("source", i, t["amount"])
        for code, ceiling in t["destinations"].items():
            add(i, ("sale", code), ceiling)
    for code, v in limits.items():
        add(("sale", code), "sink", v)
    total = 0
    while True:
        prev = {"source": None}
        q = deque(["source"])
        while q and "sink" not in prev:
            u = q.popleft()
            for v, w in cap[u].items():
                if w and v not in prev:
                    q.append(v)
                    prev[v] = u
        if "sink" not in prev:
            return total
        path = []
        v = "sink"
        while v != "source":
            path.append((prev[v], v))
            v = prev[v]
        w = min(cap[u][v] for u, v in path)
        for u, v in path:
            cap[u][v] -= w
            cap[v][u] += w
        total += w


def bounds(sales, transfers):
    """Maximize overlap then extend to full capacity, or maximize fresh correction."""
    amount, base = buckets(sales, transfers)
    guard(
        _maximum(transfers, {i: g for i, (g, _) in sales.items()}) == amount,
        "impossible routing",
    )
    overlap = _maximum(transfers, {i: d for i, (_, d) in sales.items()})
    fresh = _maximum(transfers, {i: g - d for i, (g, d) in sales.items()})
    return base + amount - overlap, base + fresh


def independent(sales, transfers):
    """Independent all-funds-at-once linear program with explicit penny buckets."""
    from z3 import Optimize, Real, Sum, sat

    _, base = buckets(sales, transfers)
    incoming = defaultdict(list)
    eq = []
    for i, t in enumerate(transfers):
        terms = []
        for j, (code, lim) in enumerate(t["destinations"].items()):
            x = Real(f"route_{i}_{j}")
            eq.extend([x >= 0, x <= lim])
            terms.append(x)
            incoming[code].append(x)
        eq.append(Sum(terms) == t["amount"])
    fresh = []
    for i, (code, (gross, denied)) in enumerate(sales.items()):
        x, y = Real(f"overlap_{i}"), Real(f"additional_{i}")
        eq.extend(
            [
                x >= 0,
                x <= denied,
                y >= 0,
                y <= gross - denied,
                x + y == Sum(incoming[code]),
            ]
        )
        fresh.append(y)
    total = base + Sum(fresh)

    def solve(maximum):
        optimizer = Optimize()
        optimizer.add(*eq)
        if maximum:
            optimizer.maximize(total)
        else:
            optimizer.minimize(total)
        guard(optimizer.check() == sat, "infeasible independent routing")
        result = optimizer.model().eval(total)
        guard(result.denominator_as_long() == 1, "fractional optimum")
        return result.numerator_as_long()

    return solve(False), solve(True)


def plus(day, offset):
    return (date.fromisoformat(day) + timedelta(days=offset)).isoformat()


def position(line, delivery, paid, signed, permit, close):
    """Hypothetical mandate only. Public dates are index terms, never proof of delivery."""
    gross = line["gross"]
    fee = line["commission"]
    guard(_positive(gross) and _positive(fee) and fee < gross, "bad economics")
    shipped = plus(paid, line["dispatch_offset"])
    guard(shipped <= line["bank_date"] <= close, "sale outside window")
    if not delivery["accepted"] or (line["return_right"] and not delivery["sold_on"]):
        return gross, gross
    start = max(plus(signed, 540), permit["effective"])
    title = shipped >= start and line["mandate"] == "own_account"
    return gross, 0 if title else gross - fee


def classify(low, high, reserve):
    guard(0 <= low <= high and type(reserve) is int and reserve >= 0, "invalid range")
    if low > reserve:
        return "misstatement"
    return "consistent" if high <= reserve else "insufficient"
