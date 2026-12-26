"""Independent threshold tests using complete enumeration of tiny allocations."""

import random
import unittest
from itertools import product
from unittest.mock import patch

import z3

from scandalgen.attestation.certificate import certify_price
from scandalgen.support import Infeasible


def paid_if(names, want, amount):
    return names, {
        bits: amount if bits[0] == want else 0
        for bits in product((0, 1), repeat=len(names))
    }


def brute(tables):
    masters = sorted({m for names, _ in tables.values() for m in names})
    costs = []
    for values in product((0, 1), repeat=len(masters)):
        assignment = dict(zip(masters, values))
        costs.append(
            sum(
                prices[tuple(assignment[m] for m in names)]
                for names, prices in tables.values()
            )
        )
    return min(costs)


class PriceCertificate(unittest.TestCase):
    def test_empty_flat_and_one_sided(self):
        self.assertTrue(certify_price({}, 0))
        self.assertFalse(certify_price({}, 1))
        tables = {"a": ("abc", dict.fromkeys(product((0, 1), repeat=3), 77))}
        self.assertTrue(certify_price(tables, 76))
        self.assertTrue(certify_price(tables, 77))
        self.assertFalse(certify_price(tables, 78))

    def test_cross_packet_incompatibility_and_tied_cost(self):
        tables = {
            "a": paid_if("abc", 0, 7),
            "b": paid_if("ade", 1, 6),
            "c": paid_if("afg", 1, 1),
        }
        self.assertTrue(certify_price(tables, 7))
        self.assertFalse(certify_price(tables, 8))

    def test_six_master_shared_across_readings(self):
        tables = {
            "a": paid_if("abcdef", 1, 5),
            "b": paid_if("agheij", 0, 11),
            "c": paid_if("ahi", 1, 2),
        }
        self.assertTrue(certify_price(tables, 7))
        self.assertFalse(certify_price(tables, 8))

    def test_relative_orientation_requires_global_dominance(self):
        # A larger opposing penalty in another packet wins. The weak
        # preference alone is insufficient to fix the shared orientation.
        cube = tuple(product((0, 1), repeat=6))
        tables = {
            "A": ("abcdef", {b: 41 * (b[0] ^ b[3]) for b in cube}),
            "B": ("abcdef", {b: 53 * (1 ^ b[0] ^ b[3]) for b in cube}),
            "C": (
                "abcdef",
                {
                    b: 3 * (b[1] ^ b[4]) if b[0] ^ b[3] else 40 * (1 ^ b[1] ^ b[4])
                    for b in cube
                },
            ),
        }
        exact = brute(tables)
        self.assertTrue(certify_price(tables, exact))
        self.assertFalse(certify_price(tables, exact + 1))

    def test_no_parity_assumption_for_overlapping_roles(self):
        tables = {"a": paid_if("abcdef", 1, 3), "b": paid_if("dgejkl", 0, 2)}
        self.assertFalse(certify_price(tables, 1))

    def test_exhaustive_paired_orientation_comparison(self):
        rng = random.Random(281)
        for _ in range(10):
            tables = {}
            for i in range(4):
                names = tuple(rng.sample(range(4), 3))
                weights = tuple(rng.choice((-10, 1, 2)) for _ in names)
                costs = {
                    b: 50
                    + rng.randrange(3)
                    + sum(weights[j] * (b[j] ^ b[j + 3]) for j in range(3))
                    for b in product((0, 1), repeat=6)
                }
                tables[i] = names + tuple(x + 4 for x in names), costs
            expected = brute(tables)
            self.assertTrue(certify_price(tables, expected))
            self.assertFalse(certify_price(tables, expected + 1))

    def test_large_pound_amounts_remain_exact(self):
        large = 2**88
        tables = {
            "a": paid_if("abc", 0, large),
            "b": paid_if("abc", 1, large - 1),
            "c": paid_if("abc", 1, 4),
        }
        self.assertTrue(certify_price(tables, large))
        self.assertFalse(certify_price(tables, large + 1))
        tables["a"] = paid_if("abc", 0, 1)
        tables["b"] = paid_if("abc", 1, large)
        self.assertFalse(certify_price(tables, large))

    def test_compare_random_tables_with_every_assignment(self):
        r = random.Random(52202)
        for n in (3, 6):
            for _ in range(12):
                tables = {}
                for k in range(5):
                    names = tuple(r.sample(range(n + 2), n))
                    floor = r.randint(0, 100)
                    table = {
                        bits: floor + r.choice((0, 1, 1, 6, 11, 30))
                        for bits in product((0, 1), repeat=n)
                    }
                    tables[str(k)] = names, table
                exact = brute(tables)
                self.assertTrue(certify_price(tables, exact))
                self.assertFalse(certify_price(tables, exact + 1))

    def test_reject_bad_schema_and_inconclusive_check(self):
        valid = paid_if("abc", 0, 13)
        for invalid in (
            ("aaa", valid[1]),
            ("ab", valid[1]),
            ("abc", {}),
            paid_if("abc", 0, -1),
            paid_if("abc", 0, True),
        ):
            with self.assertRaises(Infeasible):
                certify_price({"bad": invalid}, 0)
        for amount in (False, 1.0, -1):
            with self.assertRaises(Infeasible):
                certify_price({}, amount)
        with patch("z3.SolverFor") as solver:
            solver.return_value.check.return_value = z3.unknown
            with self.assertRaises(Infeasible):
                certify_price({"test": valid}, 1)
