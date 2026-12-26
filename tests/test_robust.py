"""Brute-force cross-checks for a withdrawal chosen before graph resolution."""

import itertools
import random
import unittest
from importlib.util import find_spec

from scandalgen.support import Infeasible
from scandalgen.uncertainty.robust import feasible, solve

TRIPLES = tuple(tuple(zip("abc", bits)) for bits in itertools.product((0, 1), repeat=3))


def losses(world):
    """Enumerate every orientation and its exact set of unsupported packets."""
    names = sorted({m for row in world.values() if row for m, _ in row})
    for values in itertools.product((0, 1), repeat=len(names)):
        setting = dict(zip(names, values))
        yield {
            k
            for k, row in world.items()
            if row is not None and all(setting[m] == bit for m, bit in row)
        }


def brute(costs, worlds):
    blocked = [list(losses(world)) for world in worlds]
    return min(
        sum(costs[k] for k in dropped)
        for choice in itertools.product((False, True), repeat=len(costs))
        for dropped in [set(itertools.compress(costs, choice))]
        if all(
            any(needed <= dropped for needed in alternatives)
            for alternatives in blocked
        )
    )


@unittest.skipUnless(find_spec("pysat"), "requires the operator SAT dependency")
class CommonRepair(unittest.TestCase):
    def test_no_claims_no_worlds_or_no_restrictions(self):
        self.assertEqual(solve({}, [{}]), (0, []))
        self.assertEqual(solve({"A": 2}, []), (0, []))
        self.assertEqual(solve({"A": 2}, [{"A": None}]), (0, []))
        self.assertTrue(feasible({"A": None}, []))
        for price in (True, 2.5, 0, -5):
            with self.assertRaises(Infeasible):
                solve({"A": price}, [{"A": TRIPLES[0]}])
        with self.assertRaises(Infeasible):
            solve({}, [{"A": TRIPLES[0]}])

    def test_orientations_may_adapt(self):
        # Each scenario rules out every setting except one. No setting works
        # in both, but both can be supported without withdrawing anything.
        keys = list("ABCDEFG")
        first = dict(zip(keys, TRIPLES[1:]))
        second = dict(zip(keys, TRIPLES[:-1]))
        self.assertEqual(solve(dict.fromkeys(keys, 100), [first, second]), (0, []))

    def test_common_repair_can_cost_more_than_worst_scenario(self):
        first = dict(zip("ABCDEFGH", TRIPLES))
        second = dict(zip("IJKLMNOP", TRIPLES))
        costs = dict.fromkeys(first | second, 9)
        costs.update(B=4, M=5)
        self.assertEqual(solve(costs, [first]), (4, ["B"]))
        self.assertEqual(solve(costs, [second]), (5, ["M"]))
        self.assertEqual(solve(costs, [second, first, second]), (9, ["B", "M"]))
        self.assertFalse(feasible(first, ["M"]))
        self.assertTrue(feasible(first, ["B"]))

    def test_price_can_favour_either_shared_or_distinct_repairs(self):
        first = dict(zip("ABCDEFGH", TRIPLES))
        second = dict(zip("AIJKLMNO", TRIPLES))
        costs = dict.fromkeys(first | second, 12)
        costs.update(A=6, C=3, N=4)
        self.assertEqual(solve(costs, [first, second]), (6, ["A"]))
        costs["A"] = 8
        self.assertEqual(solve(costs, [first, second]), (7, ["C", "N"]))
        costs["A"] = 7
        cost, paid = solve(costs, [first, second])
        self.assertEqual(cost, 7)
        self.assertIn(paid, (["A"], ["C", "N"]))

    def test_duplicate_row_does_not_double_count_a_removal(self):
        world = dict(zip("ABCDEFGH", TRIPLES))
        world["I"] = world["A"]
        costs = dict.fromkeys(world, 20)
        costs.update(A=1, I=2)
        self.assertFalse(feasible(world, ["A"]))
        self.assertEqual(solve(costs, [world]), (3, ["A", "I"]))
        costs["E"] = 2
        self.assertEqual(solve(costs, [world]), (2, ["E"]))

    def test_multiple_disjoint_repairs_and_unbalanced_prices(self):
        worlds = [{f"{n}-{j}": row for j, row in enumerate(TRIPLES)} for n in range(4)]
        costs = {k: 10_000 for s in worlds for k in s}
        costs.update({f"{n}-3": 10**n for n in range(4)})
        self.assertEqual(solve(costs, worlds), (1111, [f"{n}-3" for n in range(4)]))

    def test_overlapping_masters_against_cross_product_of_orientations(self):
        # Both worlds involve more masters than a single clause can constrain.
        # For each pair of orientations the cheapest feasible fixed action is
        # precisely the union of their unsupported packets.
        r = random.Random(94)
        for _ in range(35):
            prices = {str(j): r.randint(1, 11) for j in range(32)}
            graphs = [
                {
                    key: tuple(zip(r.sample("abcde", 3), r.choices((0, 1), k=3)))
                    for key in prices
                }
                for _ in range(2)
            ]
            exact = min(
                sum(prices[p] for p in a | b)
                for a, b in itertools.product(*map(losses, graphs))
            )
            cost, paid = solve(prices, graphs)
            self.assertEqual(cost, exact)
            self.assertTrue(all(feasible(world, paid) for world in graphs))

    def test_random_overlaps_against_all_assignments_and_deletions(self):
        r = random.Random(28577)
        for i in range(55):
            keys = [str(j) for j in range(r.randint(8, 11))]
            costs = {k: r.randint(1, 16) for k in keys}
            worlds = []
            for _ in range(r.randint(1, 6)):
                rows = list(TRIPLES)
                rows.extend(r.choice((*TRIPLES, None)) for _ in range(len(keys) - 8))
                r.shuffle(rows)
                world = dict(zip(keys, rows))
                if i % 3 == 0:
                    world[r.choice(keys)] = tuple(zip("bcd", r.choices((0, 1), k=3)))
                worlds.append(world)
            price, removed = solve(costs, worlds)
            self.assertEqual(price, brute(costs, worlds))
            self.assertEqual(removed, sorted(set(removed)))
            self.assertEqual(price, sum(costs[k] for k in removed))
            for world in worlds:
                self.assertTrue(feasible(world, removed))
                self.assertTrue(any(need <= set(removed) for need in losses(world)))
