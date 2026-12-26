"""Optional offline check of a frozen uncertainty case.

Run python -m examples.certify_uncertainty DB CASE with the uncertainty extra.
The reader and graph reconstruction are shared with the benchmark. Prices and
their witnesses are checked independently with Glucose and no optimizer.
Only aggregate results are printed. Multiple withdrawals can require searching
exponentially many affordable subsets, so use this as an operator cross-check
on tractable cases, outside the player environment and normal scoring path.
"""

import argparse
import itertools
from pathlib import Path
from sqlite3 import Error as SQLiteError

from scandalgen import Graph, Infeasible
from scandalgen.investigation.pack import load_json
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode, guard
from scandalgen.uncertainty.harness import verify_view
from scandalgen.uncertainty.investigate import build


class Oracle:
    """Test fixed withdrawals or a price-ordered single withdrawal in one SAT instance."""

    def __init__(self, sat, costs, scenarios):
        from pysat.formula import IDPool

        guard(
            costs and all(type(v) is int and v > 0 for v in costs.values()), "bad costs"
        )
        self.sat = sat
        self.items = sorted(costs, key=lambda k: (costs[k], k))
        self.prices = [costs[k] for k in self.items]
        pool = IDPool()
        prefix = self.prefix = [pool.id() for _ in self.items]
        for a, b in itertools.pairwise(prefix):
            sat.add_clause([a, -b])
        self.fixed_off = [-pool.id() for _ in self.items]
        varying = []
        for i, item in enumerate(self.items):
            choices = {g[item] for g in scenarios}
            switches = {c: pool.id() for c in choices} if len(choices) > 1 else {}
            if switches:
                varying.append((item, switches))
            for row in choices:
                if row is None:
                    continue
                clause = [-pool.id(m) if bit else pool.id(m) for m, bit in row]
                clause.append(-self.fixed_off[i])
                if switches:
                    clause.append(-switches[row])
                # Besides explicit withdrawals, waive a row only at the last
                # true position of a monotone prefix. All false waives none.
                sat.add_clause([*clause, prefix[i]])
                if i + 1 < len(prefix):
                    sat.add_clause([*clause, -prefix[i + 1]])
        self.active = [[s[g[item]] for item, s in varying] for g in scenarios]

    def fixed(self, drops):
        literals = self.fixed_off.copy()
        for i in drops:
            literals[i] = -self.fixed_off[i]
        return [*literals, -self.prefix[0]]

    def possible(self, scenario, assumptions):
        return self.sat.solve(assumptions=assumptions + self.active[scenario])

    def affordable(self, budget, start=0, chosen=()):
        """Enumerate maximal subsets. Adding a withdrawal preserves feasibility."""
        for i in range(start, len(self.items)):
            if self.prices[i] > budget:
                break
            yield from self.affordable(budget - self.prices[i], i + 1, (*chosen, i))
        for i, price in enumerate(self.prices):
            if price > budget:
                break
            if i not in chosen:
                return
        yield chosen

    def point(self, scenario, ceiling):
        """Find the minimum in one scenario, using a known feasible ceiling."""
        if self.possible(scenario, self.fixed(())):
            return 0
        n = len(self.items)
        left, right = 0, n
        while left < right:
            mid = (left + right) // 2
            limit = [] if mid + 1 == n else [-self.prefix[mid + 1]]
            if self.possible(scenario, self.fixed_off + limit):
                right = mid
            else:
                left = mid + 1

        # A single withdrawal can settle the question only when two or more
        # cannot improve its price. Otherwise test all cheaper possibilities.
        lo = sum(self.prices[:2])
        if left < n and self.prices[left] <= lo:
            return self.prices[left]
        hi = min(ceiling, self.prices[left]) if left < n else ceiling

        def feasible(price):
            return any(
                self.possible(scenario, self.fixed(d)) for d in self.affordable(price)
            )

        guard(lo <= hi and feasible(hi), "invalid feasible ceiling")
        while lo < hi:
            mid = (lo + hi) // 2
            if feasible(mid):
                hi = mid
            else:
                lo = mid + 1
        return lo

    def robust(self, paid, price):
        """Prove feasibility for every scenario and exclude every cheaper action."""
        selected = self.fixed(paid)
        order = list(range(len(self.active)))
        guard(
            all(self.possible(w, selected) for w in order),
            "common withdrawal infeasible",
        )
        excluded = 0
        for candidate in self.affordable(price - 1) if price else ():
            assumptions = self.fixed(candidate)
            for i, w in enumerate(order):
                if not self.possible(w, assumptions):
                    # Try this counterexample first for the next candidate.
                    order[0], order[i] = w, order[0]
                    excluded += 1
                    break
            else:
                raise Infeasible("a cheaper common withdrawal exists")
        return excluded


def checked_ids(ids, allowed):
    guard(
        type(ids) is list
        and all(type(x) is str and x in allowed for x in ids)
        and len(set(ids)) == len(ids),
        "invalid witness identifiers",
    )
    return set(ids)


def certify(study, key):
    """Validate the advertised key and return only aggregate quantities."""
    from pysat.solvers import Glucose42

    guard(
        study.worlds and len(study.scenarios) == 2 * len(study.worlds),
        "bad world pairs",
    )
    guard(study.links == key["links"], "evidence links differ")
    packets = study.packets
    costs = {k: min(v for _, v in p["invoices"]) for k, p in packets.items()}
    bills = {ref: (k, v) for k, p in packets.items() for ref, v in p["invoices"]}

    def payment(row):
        refs = checked_ids(row["withdraw"], bills)
        paid = {bills[ref][0] for ref in refs}
        guard(
            len(paid) == len(refs)
            and type(row["gbp"]) is int
            and row["gbp"] == sum(bills[ref][1] for ref in refs),
            "incorrect withdrawal total",
        )
        return paid

    protect = key["protect"]
    paid = payment(protect)
    ceiling = protect["gbp"]
    with Glucose42() as sat:
        oracle = Oracle(sat, costs, study.scenarios)
        indices = [i for i, k in enumerate(oracle.items) if k in paid]
        excluded = oracle.robust(indices, ceiling)
        prices = [oracle.point(i, ceiling) for i in range(len(study.scenarios))]

    counts = dict.fromkeys(("both", "original_only", "revised_only", "neither"), 0)
    for a, b in zip(prices[::2], prices[1::2]):
        if a == b == 0:
            counts["both"] += 1
        elif a == 0:
            counts["original_only"] += 1
        elif b == 0:
            counts["revised_only"] += 1
        else:
            counts["neither"] += 1
    verdict = "insufficient"
    if counts["both"] == len(study.worlds):
        verdict = "consistent"
    if counts["neither"] == len(study.worlds):
        verdict = "misstatement"
    guard(encode(counts) == encode(key["counts"]), "wrong joint counts")
    guard(verdict == key["verdict"], "wrong verdict")

    masters = {m for p in packets.values() for layer in p["keys"] for m, _ in layer}
    desks = set().union(*study.worlds)
    bounds = {}
    for i, reading in enumerate(("original", "revised")):
        values = prices[i::2]
        bounds[reading] = {"low": min(values), "high": max(values)}
        for name, value in bounds[reading].items():
            row = key[reading][name]
            paid = payment(row)
            world = frozenset(checked_ids(row["first"], desks))
            guard(world in study.worlds, "impossible appointment")
            index = study.worlds.index(world)
            guard(value == row["gbp"] == values[index], "incorrect endpoint")
            crossed = checked_ids(row["crossed"], masters)
            scenario = study.scenarios[2 * index + i]
            for k, restriction in scenario.items():
                if k not in paid and restriction is not None:
                    guard(
                        any((m in crossed) != bit for m, bit in restriction),
                        "invalid endpoint assignment",
                    )
    return {
        "validated": True,
        "scenarios": len(prices),
        "bounds_gbp": bounds,
        "counts": counts,
        "verdict": verdict,
        "robust_gbp": ceiling,
        "strictly_cheaper_maximal_sets_excluded": excluded,
    }


def audit(graph, folder):
    view = verify_view(graph, folder)
    study = build(Reader(graph, view).ask)
    return certify(study, load_json(folder / "private.json")["answer"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("case", type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(Graph(args.db), args.case)
    except (ValueError, TypeError, KeyError, IndexError, OSError, SQLiteError):
        print(encode({"validated": False}))
        return 1
    print(encode(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
