"""Small appointment worlds checked by exhaustive office, visit and withdrawal enumeration."""

import unittest
from copy import deepcopy
from importlib.util import find_spec
from itertools import combinations, permutations, product
from unittest.mock import patch

from scandalgen.uncertainty.graph import mappings
from scandalgen.uncertainty.investigate import build
from scandalgen.uncertainty.score import answer, grade

SCHEDULE = {
    "desks": {"@a": ["X", "1"], "@b": ["X", "2"], "@c": ["Y", "1"], "@d": ["Y", "2"]},
    "by_team": {"X": 1, "Y": 1},
    "by_system": {"1": 1, "2": 1},
}
BITS = list(product((0, 1), repeat=3))
# Three invoices, three visits and three clearances. Only the straight/straight/
# straight ordering fails, and removing any one invoice suffices in that ordering.
TABLES = [
    [[2, 0], [2, 0], [1, 2]],
    [[1, 2], [0, 2], [1, 2]],
    [[1, 0], [2, 0], [1, 2]],
]
PAIRS = [[2, 1], [1, 0], [0, 2]]


def subsets(values):
    for k in range(len(values) + 1):
        yield from map(frozenset, combinations(values, k))


def admissible(schedule):
    return {
        chosen
        for chosen in subsets(schedule["desks"])
        if all(
            sum(schedule["desks"][code][i] == label for code in chosen) == quota
            for i, group in enumerate(("by_team", "by_system"))
            for label, quota in schedule[group].items()
        )
    }


def allocation_exists(bits, omitted=None):
    tables = deepcopy(TABLES)
    for table, (i, j), swap in zip(tables, PAIRS, bits):
        if swap:
            table[i], table[j] = table[j], table[i]
    dispatch, inspection, schedule = tables
    return any(
        all(
            j == omitted
            or (v in dispatch[j] and c in inspection[v] and c in schedule[j])
            for j, (v, c) in enumerate(zip(visits, clearances))
        )
        for visits in permutations(range(3))
        for clearances in permutations(range(3))
    )


def fixture(extra):
    packets = {}
    masks = {}
    # One desk changes one log. In the second reading the issuer and ratifier
    # are opposite offices. With eight packets the switch can release an
    # orientation. With nine it changes which orientation is blocked twice.
    for i, bits in enumerate(BITS + ([(0, 0, 0)] if extra else [])):
        name = str(i)
        price = {0: 11, 4: 13}.get(i, 40)
        packets[name] = {
            "pairs": PAIRS,
            "tables": TABLES,
            "invoices": [(f"{name}-{j}", price + j) for j in range(3)],
            "keys": [tuple(zip("xyz", bits))] * 2,
        }
        if i == (8 if extra else 0):
            masks[name] = [[("@a",), (), ()], [("@b",), (), ()]]
        else:
            masks[name] = [[(), (), ()], [(), (), ()]]
    with patch(
        "scandalgen.uncertainty.investigate.read",
        return_value=(packets, {}, SCHEDULE, masks, {}),
    ):
        return build(None)


def brute(case):
    # Check all subsets of packets. Every omitted packet can be repaired by
    # deleting its cheapest invoice, as verified separately by row permutations.
    blocked = {bits for bits in BITS if not allocation_exists(bits)}
    prices = {}
    common = set(subsets(case.packets))
    for first in admissible(SCHEDULE):
        for edition in range(2):
            mandatory = []
            for state in BITS:
                failed = set()
                for k, packet in case.packets.items():
                    sides = []
                    for j, (_, base) in enumerate(packet["keys"][edition]):
                        flips = sum(c in first for c in case.masks[k][edition][j])
                        sides.append((state[j] + base + flips) % 2)
                    if tuple(sides) in blocked:
                        failed.add(k)
                mandatory.append(failed)
            valid = {
                drop
                for drop in subsets(case.packets)
                if any(needed <= drop for needed in mandatory)
            }
            common.intersection_update(valid)
            prices[first, edition] = min(sum(case.costs[k] for k in d) for d in valid)
    return prices, min(sum(case.costs[k] for k in d) for d in common)


class Crosswalk(unittest.TestCase):
    def test_team_and_system_totals_together(self):
        self.assertEqual(
            admissible(SCHEDULE), {frozenset(("@a", "@d")), frozenset(("@b", "@c"))}
        )
        self.assertCountEqual(mappings(SCHEDULE), admissible(SCHEDULE))
        for totals in ((1, 2, 0), (1, 1, 1), (2, 2, 2)):
            schedule = {
                "desks": {f"{x}{y}": [x, y] for x, y in product(range(3), repeat=2)},
                "by_team": dict(enumerate(totals)),
                "by_system": dict(enumerate(reversed(totals))),
            }
            self.assertCountEqual(mappings(schedule), admissible(schedule))

    def test_packet_truth_table_by_permutations(self):
        self.assertEqual([s for s in BITS if not allocation_exists(s)], [(0, 0, 0)])
        self.assertTrue(all(allocation_exists((0, 0, 0), i) for i in range(3)))


@unittest.skipUnless(find_spec("pysat"), "requires requirements-discovery.lock")
class Counterfactuals(unittest.TestCase):
    def checked(self, extra):
        case = fixture(extra)
        prices, common = brute(case)
        key = answer(case)
        self.assertEqual(
            key.prices, [prices[w, i] for w in case.worlds for i in range(2)]
        )
        self.assertEqual(key.answer["protect"]["gbp"], common)
        for i, reading in enumerate(("original", "revised")):
            values = [prices[w, i] for w in case.worlds]
            for name, optimum in (("low", min(values)), ("high", max(values))):
                row = key.answer[reading][name]
                self.assertEqual(row["gbp"], optimum)
                self.assertEqual(prices[frozenset(row["first"]), i], optimum)
        self.assertTrue(grade(case, key, key.answer)["passed"])
        return case, key

    def test_incompatible_mappings_cannot_be_combined(self):
        case, key = self.checked(False)
        self.assertEqual(key.answer["verdict"], "insufficient")
        self.assertEqual(
            key.answer["counts"],
            {"both": 0, "original_only": 1, "revised_only": 1, "neither": 0},
        )
        bad = deepcopy(key.answer)
        bad["counts"] = {"both": 1, "original_only": 0, "revised_only": 0, "neither": 1}
        self.assertFalse(grade(case, key, bad)["checks"]["counts"])
        bad = deepcopy(key.answer)
        bad["original"]["low"]["first"] = bad["revised"]["low"]["first"]
        self.assertFalse(grade(case, key, bad)["checks"]["original_low"])
        bad = deepcopy(key.answer)
        bad["original"]["high"]["first"] = ["@a", "@c"]
        self.assertFalse(grade(case, key, bad)["checks"]["original_high"])

    def test_common_action_exceeds_every_graph_minimum(self):
        case, key = self.checked(True)
        self.assertEqual(key.answer["verdict"], "misstatement")
        self.assertEqual(key.answer["counts"]["neither"], 2)
        self.assertEqual(set(key.prices), {11, 13})
        self.assertEqual(key.answer["protect"]["gbp"], 24)
        self.assertEqual(set(key.answer["protect"]["withdraw"]), {"0-0", "4-0"})
        # A high-end action covers one scenario but fails after reassignment.
        bad = deepcopy(key.answer)
        bad["protect"] = {"gbp": 13, "withdraw": ["4-0"]}
        self.assertFalse(grade(case, key, bad)["passed"])
