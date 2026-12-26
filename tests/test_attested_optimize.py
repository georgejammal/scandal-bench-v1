"""Exhaustive assignment oracles for the binding master optimization."""

import random
import unittest
from importlib.util import find_spec
from itertools import product

from scandalgen import Infeasible
from scandalgen.attestation.optimize import minimize


def cube(n):
    return list(product((0, 1), repeat=n))


def bill(tables, state):
    return sum(
        prices[tuple(state[m] for m in names)] for names, prices in tables.values()
    )


@unittest.skipUnless(find_spec("pysat"), "requires requirements-discovery.lock")
class AttestedOptimum(unittest.TestCase):
    def check(self, tables):
        names = sorted({name for row, _ in tables.values() for name in row})
        expected = min(
            bill(tables, dict(zip(names, bits))) for bits in cube(len(names))
        )
        value, crossed = minimize(tables)
        self.assertEqual(value, expected)
        self.assertEqual(crossed, sorted(set(crossed)))
        self.assertLessEqual(set(crossed), set(names))
        self.assertEqual(bill(tables, {m: int(m in crossed) for m in names}), value)
        return value

    def test_constants_duplicates_and_ties(self):
        self.assertEqual(minimize({}), (0, []))
        table = {bits: 17 for bits in cube(3)}
        self.assertEqual(self.check({"p": ("abc", table)}), 17)
        equal = {
            "p": ("abc", {b: 300 * b[0] for b in cube(3)}),
            "q": ("bca", {b: 300 * (1 - b[2]) for b in cube(3)}),
        }
        self.assertEqual(self.check(equal), 300)
        equal["r"] = equal["p"]
        self.assertEqual(self.check(equal), 300)

    def test_sparse_weighted_clauses(self):
        rng = random.Random(5407)
        rows = cube(3)
        for _ in range(60):
            names = "abcdefg"[: rng.randrange(3, 8)]
            tables = {}
            for i in range(30):
                variables = tuple(rng.sample(names, 3))
                penalty = rng.choice((1, 7, 31, 707, 812, 812, 983))
                bad = rng.choice(rows)
                base = rng.randrange(80)
                tables[i] = (variables, {b: base + penalty * (b == bad) for b in rows})
            self.check(tables)

    def test_unavoidable_multiple_payments_and_no_free_assignment(self):
        tables = {}
        for names in ("abc", "def"):
            for i, bad in enumerate(cube(3)):
                tables[names + str(i)] = (
                    names,
                    {b: (100 + i) * (b == bad) for b in cube(3)},
                )
        self.assertEqual(self.check(tables), 200)
        tables["last"] = ("abc", {b: 1 + (b[0] == b[1]) for b in cube(3)})
        self.assertEqual(self.check(tables), 202)

    def test_dense_mixed_prices_and_unsupported_pairings(self):
        rng = random.Random(39)
        for variables in (
            ["abcdef", "abcdef", "abc"],
            ["abcdef", "abcfed"],
            ["abcdef", "ghidef"],
            ["abc", "bcd", "def", "fad"],
        ):
            for _ in range(5):
                self.check(
                    {
                        i: (
                            names,
                            {
                                b: rng.choice((1, 1, 2, 3, 7, 13))
                                for b in cube(len(names))
                            },
                        )
                        for i, names in enumerate(variables)
                    }
                )

    def test_paired_exact_against_every_orientation(self):
        rng = random.Random(1488)
        for _ in range(14):
            tables = {}
            for i in range(6):
                x = "".join(rng.sample("abcd", 3))
                tables[i] = (x + x.upper(), {b: rng.randrange(25) for b in cube(6)})
            self.check(tables)

    def test_preferred_difference_can_lose(self):
        # The local difference minima favour a==A. They require opposite
        # orientations of a. Paying 3 to differ is cheaper than paying 50.
        tables = {}
        for preferred in range(2):
            tables[preferred] = (
                "abcABC",
                {b: 3 if b[0] != b[3] else 50 * (b[0] != preferred) for b in cube(6)},
            )
        self.assertEqual(self.check(tables), 6)

    def test_invalid_tables(self):
        valid = {b: 1 for b in cube(3)}
        for names, table in (
            ("aab", valid),
            ("ab", valid),
            ("abc", {}),
            ("abc", {**valid, (0, 0, 0): -1}),
            ("abc", {**valid, (1, 1, 1): False}),
        ):
            with self.assertRaises(Infeasible):
                minimize({"p": (names, table)})
