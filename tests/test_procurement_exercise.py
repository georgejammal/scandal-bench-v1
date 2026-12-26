"""Evidence controls and decision semantics on synthetic payment records."""

import unittest
from collections import Counter
from copy import deepcopy
from random import Random
from unittest.mock import patch

from scandalgen.procurement import exercise
from scandalgen.support import Infeasible


def _records():
    # Five pairs of equal amounts and distinct identities.
    return [
        {
            "id": f"payment-{i}",
            "pence": 2_300_043 + (i // 2) * 37_741,
            "published": "2030-01-19",
            "value_pence": 987_654_321,
            "paid": "2030-01-02",
        }
        for i in range(10)
    ]


def _archive(ids, seed):
    """A small duplicate archive, independent of optional set-cover tooling."""
    refs = sorted(ids)
    Random(seed).shuffle(refs)
    return {"a": refs[:170], "b": refs[150:]}


def _bounds(lo, hi, worlds):
    return {"low": {"pence": lo}, "high": {"pence": hi}, "worlds": worlds}


class ExerciseTests(unittest.TestCase):
    def test_paired_sources_with_exact_solves(self):
        records = _records()
        original = deepcopy(records)
        payments = {r["id"]: r for r in records}
        answers = {}
        solver = exercise.solve

        def memo(rows, limits):
            # Reuse an answer only after comparing the actual full ledger and limits.
            key = (
                tuple(sorted(tuple(sorted(r.items())) for r in rows)),
                tuple((b, *bounds) for b, bounds in sorted(limits.items())),
            )
            if key not in answers:
                answers[key] = solver(rows, limits)
            return answers[key]

        reserves = set()
        with (
            patch.object(exercise, "layout", side_effect=_archive),
            patch.object(exercise, "solve", side_effect=memo),
        ):
            for target, stable in (
                ("misstatement", False),
                ("consistent", False),
                ("insufficient", False),
                ("consistent", True),
                ("misstatement", True),
            ):
                with self.subTest(target=target):
                    views = exercise.paired(
                        records,
                        "test-identifier",
                        "2030-02-01",
                        123,
                        target,
                        stable=stable,
                    )
                    rows = self._rows(views)
                    limits = self._source_limits(views, payments)
                    broad = solver(rows, limits["internal"])
                    exact = solver(rows, limits["register"])
                    self.assertEqual(
                        broad["worlds"], next(iter(answers.values()))["worlds"]
                    )
                    self.assertEqual(
                        exact["support"], list(answers.values())[1]["support"]
                    )
                    reserve = views["internal"]["start"]["reserve_pence"]
                    reserves.add(reserve)
                    self.assertEqual(
                        exercise.verdict(broad, reserve),
                        target if stable else "insufficient",
                    )
                    self.assertEqual(exercise.verdict(exact, reserve), target)

        self.assertEqual(len(reserves), 1)
        self.assertEqual(records, original)
        self.assertEqual(len(answers), 2)
        self.assertGreater(broad["worlds"], exact["worlds"])
        self.assertGreater(exact["worlds"], 1)
        self.assertEqual(len(exact["support"]), 160)
        self.assertTrue(
            all(0 <= n <= broad["support"][lot] for lot, n in exact["support"].items())
        )
        self.assertLess(broad["low"]["pence"], exact["low"]["pence"])
        self.assertGreater(broad["high"]["pence"], exact["high"]["pence"])

    def _rows(self, views):
        self.assertEqual(set(views), {"internal", "copy", "register"})
        base = views["internal"]
        start = base["start"]
        self.assertEqual(start["budget"], 64)
        self.assertEqual(start["confirmation_budget"], 0)
        self.assertEqual(start["company"], "test-identifier")
        self.assertEqual(start["close"], "2030-02-01")
        self.assertEqual(start["batches"], sorted(base["filing"]))
        self.assertEqual(len(start["batches"]), 10)
        self.assertNotIn("verdict", start)
        by_id = {}
        index = base["manifest"][start["directory"]]
        for box, group in base["tray"].items():
            self.assertEqual([r["id"] for r in group], index[box])
            for row in group:
                self.assertEqual(by_id.setdefault(row["id"], row), row)
        self.assertEqual(len(by_id), 320)
        rows = list(by_id.values())
        self.assertEqual(
            Counter(r["batch"] for r in rows),
            dict.fromkeys(start["batches"], 32),
        )
        self.assertTrue(all(min(r["pledged"], r["free"]) > 0 for r in rows))

        return rows

    def _source_limits(self, views, payments):
        base = views["internal"]
        start = base["start"]
        limits = {}
        for arm, view in views.items():
            self.assertEqual(view | {"filing": None}, base | {"filing": None})
            self.assertEqual(sorted(view["filing"]), start["batches"])
            limits[arm] = exercise.limits(view["filing"])
        self.assertEqual(limits["copy"], limits["internal"])
        self.assertCountEqual(
            (f["payment"]["id"] for f in base["filing"].values()),
            payments.keys(),
        )
        for batch, f in base["filing"].items():
            payment = payments[f["payment"]["id"]]
            cash = payment["pence"]
            floor = cash // 100 * 100
            self.assertEqual(limits["internal"][batch], [floor, floor + 99])
            self.assertEqual(limits["register"][batch], [cash, cash])
            for arm in views:
                self.assertEqual(
                    views[arm]["filing"][batch]["payment"],
                    {"id": payment["id"], "paid": payment["paid"]},
                )
        return limits

    def test_source_disclosure_and_rounding(self):
        for pence in (100_000, 100_001, 100_099):
            record = _records()[0] | {"pence": pence}
            original = {"origin": "internal", "interval": [100_000, 100_099]}
            internal, copy, register = [
                exercise._filing(record, k) for k in ("internal", "copy", "register")
            ]
            self.assertEqual(internal["cash"], [original])
            self.assertEqual(
                copy["cash"],
                [
                    original,
                    original
                    | {
                        "origin": "Internal remittance schedule copy",
                        "published": record["published"],
                    },
                ],
            )
            self.assertEqual(
                register["cash"],
                [
                    original,
                    {
                        "origin": "UK Payments Transparency Register",
                        "interval": [pence, pence],
                        "published": record["published"],
                    },
                ],
            )
            copy["cash"][1]["interval"][0] += 1
            self.assertEqual(copy["cash"][0], original)
            self.assertEqual(
                exercise.limits({"batch": copy}), {"batch": [100_001, 100_099]}
            )

    def test_decision_boundaries_and_reserve_sampling(self):
        fixed = _bounds(70, 70, 1)
        self.assertEqual(exercise.verdict(fixed, 69), "misstatement")
        self.assertEqual(exercise.verdict(fixed, 70), "consistent")
        self.assertEqual(exercise.verdict(_bounds(70, 71, 2), 70), "insufficient")
        for a, b, c, d, expected in (
            (101, 111, 121, 131, None),
            (101, 201, 301, 401, (200, 300, 400)),
        ):
            broad, narrow = _bounds(a, d, 12), _bounds(b, c, 4)
            for i, (lo, hi, target) in enumerate(
                ((a, b, "misstatement"), (b, c, "insufficient"), (c, d, "consistent"))
            ):
                amount = exercise._reserve(broad, narrow, target, Random(i))
                self.assertTrue(lo <= amount < hi)
                if expected:
                    self.assertEqual(amount, expected[i])
                self.assertEqual(exercise.verdict(narrow, amount), target)
                self.assertEqual(exercise.verdict(broad, amount), "insufficient")

    def test_reject_no_source_effect(self):
        for narrow in (
            _bounds(100, 300, 2),
            _bounds(200, 400, 2),
            _bounds(200, 200, 2),
            _bounds(200, 300, 3),
        ):
            with self.subTest(narrow=narrow), self.assertRaises(Infeasible):
                exercise._reserve(_bounds(100, 400, 3), narrow, "consistent", Random(5))

    def test_invalid_generation_inputs(self):
        records = _records()
        with self.assertRaises(Infeasible):
            exercise.paired(records, "test-identifier", "2030-02-01", 123, "unknown")
        for invalid in (
            records[:-1],
            records + [records[0]],
            [records[0] | {"pence": 32 * 700 - 1}, *records[1:]],
        ):
            with self.assertRaises(Infeasible):
                exercise.ledger(invalid, Random(5))
