"""Compare the public reconciler with direct enumeration of small ledgers."""

import unittest
from collections import defaultdict
from itertools import combinations, product
from random import Random

from scandalgen.procurement.reconcile import solve
from scandalgen.support import Infeasible


def _ledger(shape, seed, spread=3, width=25, fixed=None, prefix=""):
    """Generate a shuffled ring around a known feasible pledge selection."""
    rng = Random(seed)
    batches = [f"{prefix}B{j}" for j in range(len(shape))]
    rng.shuffle(batches)
    totals = dict.fromkeys(batches, 0)
    rows = []
    for i, count in enumerate(shape):
        for p in range(count):
            panel = f"{prefix}panel{i}-{p}"
            chosen = rng.sample(range(4), 2)
            for k in range(4):
                lot = f"{panel}/{k}"
                for b in (batches[i - 1], batches[i]):
                    free = fixed or rng.randint(2000, 12000)
                    pledged = free + 25 * rng.randint(-spread, spread)
                    rows.append(
                        {
                            "batch": b,
                            "panel": panel,
                            "lot": lot,
                            "id": f"{lot}@{b}",
                            "free": free,
                            "pledged": pledged,
                        }
                    )
                    totals[b] += pledged if k in chosen else free
    rng.shuffle(rows)
    limits = {
        b: [v - rng.randint(0, width), v + rng.randint(0, width)]
        for b, v in totals.items()
    }
    return rows, limits


def _enumerate(rows, limits):
    groups = defaultdict(set)
    for row in rows:
        groups[row["panel"]].add(row["lot"])
    worlds = {}
    for selections in product(*(combinations(panel, 2) for panel in groups.values())):
        lots = frozenset(lot for pair in selections for lot in pair)
        cash = dict.fromkeys(limits, 0)
        exposure = 0
        for row in rows:
            if row["lot"] in lots:
                cash[row["batch"]] += row["pledged"]
                exposure += row["pledged"]
            else:
                cash[row["batch"]] += row["free"]
        if all(lo <= cash[b] <= hi for b, (lo, hi) in limits.items()):
            worlds[lots] = exposure
    return worlds


class TestReconcile(unittest.TestCase):
    def test_differential(self):
        for seed in range(16):
            shape = [(1, 1, 1), (1, 1, 1, 1), (1, 2, 1), (1, 1, 1, 1, 1)][seed % 4]
            rows, limits = _ledger(
                shape, seed, spread=seed % 5, width=[0, 26, 80, 1000, 51][seed % 5]
            )
            with self.subTest(seed=seed):
                expected = _enumerate(rows, limits)
                actual = solve(rows, limits)
                self.assertEqual(set(actual), {"worlds", "support", "low", "high"})
                self.assertEqual(actual["worlds"], len(expected))
                self.assertEqual(
                    actual["support"],
                    {
                        r["lot"]: sum(r["lot"] in selected for selected in expected)
                        for r in rows
                    },
                )
                for key, opt in (("low", min), ("high", max)):
                    value = actual[key]
                    selection = frozenset(value["lots"])
                    self.assertEqual(value["lots"], sorted(selection))
                    self.assertEqual(value["pence"], expected[selection])
                    self.assertEqual(value["pence"], opt(expected.values()))
                self.assertEqual(
                    actual, solve(rows[::-1], dict(reversed(limits.items())))
                )

    def test_full_ring_with_all_equal_amounts(self):
        price = 10**23 + 3
        rows, limits = _ledger((4,) * 10, 97, spread=0, width=0, fixed=price)
        actual = solve(rows, limits)
        self.assertEqual(actual["worlds"], 6**40)
        self.assertEqual(actual["support"], {r["lot"]: 6**40 // 2 for r in rows})
        for key in ("low", "high"):
            self.assertEqual(actual[key]["pence"], price * 160)
            self.assertEqual(len(set(actual[key]["lots"])), 80)

    def test_infeasible(self):
        rows, limits = _ledger((1, 1, 1), 33)
        limits["B2"] = [0, 0]
        with self.assertRaises(Infeasible):
            solve(rows, limits)

    def test_local_feasibility_does_not_imply_cycle_closure(self):
        # Each batch wants exactly one marked lot in its two incident panels.
        # Alternating the marks is impossible around an odd cycle.
        rows, limits = _ledger((1, 1, 1), 27, spread=0, fixed=100)
        for row in rows:
            if row["lot"].endswith("/0"):
                row["pledged"] += 1
        limits = {b: [801, 801] for b in limits}
        with self.assertRaises(Infeasible):
            solve(rows, limits)

        # Admitting either boundary at one batch permits two alternating paths.
        # Each mark choice leaves three ways to finish each of three panels.
        limits["B1"] = [800, 802]
        result = solve(rows, limits)
        self.assertEqual(result["worlds"], 2 * 3**3)
        self.assertEqual(result["low"]["pence"], 1202)
        self.assertEqual(result["high"]["pence"], 1204)
        self.assertEqual(set(result["support"].values()), {27})

    def test_invalid(self):
        rows, limits = _ledger((1, 1, 1), 32)
        first, *rest = rows
        for change in (
            {"id": rest[0]["id"]},
            {"id": ""},
            {"free": True},
            {"pledged": 0},
            {"lot": None},
            {"batch": "missing"},
            {"panel": "other"},
            {"lot": "other"},
            {"extra": 1},
            {"free": 1.0},
        ):
            with self.subTest(change=change), self.assertRaises(Infeasible):
                solve([first | change, *rest], limits)
        for value in ([1, 0], [2], [True, 2], (0, 1), [0.0, 1], None):
            with self.subTest(value=value), self.assertRaises(Infeasible):
                solve(rows, limits | {"B1": value})
        for lines, bounds in (
            (rows[:-1], limits),
            (None, limits),
            (rows, None),
            (rows, limits | {"B4": [1, 2]}),
            _ledger((1, 1, 5), 23),
        ):
            with self.assertRaises(Infeasible):
                solve(lines, bounds)

    def test_disconnected_cycles(self):
        rows, limits = _ledger((1, 1, 1), 55)
        other, more = _ledger((1, 1, 1), 56, prefix="second")
        with self.assertRaises(Infeasible):
            solve(rows + other, limits | more)
