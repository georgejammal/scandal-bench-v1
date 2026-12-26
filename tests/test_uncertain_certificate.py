"""Tiny independent exercises for the optional offline certificate checker."""

import io
import json
import random
import unittest
from contextlib import redirect_stdout
from importlib.util import find_spec
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from examples import certify_uncertainty as cert
from scandalgen import Infeasible

BITS = list(product((0, 1), repeat=3))


def fixture():
    # Each assignment is forbidden once. A ninth packet duplicates 000 or
    # 100 depending on the appointment and reading. The cheapest single
    # withdrawal changes with that duplication, so both are needed in common.
    rows = [tuple(zip("xyz", bits)) for bits in BITS]
    packets = {
        i: {"invoices": [(f"bill-{i}", {0: 11, 4: 13}.get(i, 40))], "keys": [row, row]}
        for i, row in enumerate([*rows, rows[0]])
    }
    study = SimpleNamespace(
        packets=packets,
        links={},
        worlds=[frozenset(["desk-a"]), frozenset(["desk-b"])],
        scenarios=[dict(enumerate([*rows, rows[i]])) for i in (0, 4, 4, 0)],
    )

    def endpoints(first, second):
        return {
            "low": {"gbp": 11, "first": [first], "withdraw": ["bill-0"], "crossed": []},
            "high": {
                "gbp": 13,
                "first": [second],
                "withdraw": ["bill-4"],
                "crossed": ["x"],
            },
        }

    return study, {
        "links": {},
        "verdict": "misstatement",
        "counts": {"both": 0, "original_only": 0, "revised_only": 0, "neither": 2},
        "original": endpoints("desk-b", "desk-a"),
        "revised": endpoints("desk-a", "desk-b"),
        "protect": {"gbp": 24, "withdraw": ["bill-0", "bill-4"]},
    }


class InterfaceTests(unittest.TestCase):
    def test_stale_fingerprint_stops_before_reading_the_key(self):
        graph = SimpleNamespace(id="snapshot")
        with (
            patch("scandalgen.uncertainty.harness.load_json", side_effect=[{}, {}]),
            patch.object(cert, "Reader") as reader,
            patch.object(cert, "load_json") as private,
        ):
            with self.assertRaisesRegex(Infeasible, "case drift"):
                cert.audit(graph, Path())
            reader.assert_not_called()
            private.assert_not_called()

    def test_cli_reports_json_and_fails_closed(self):
        for valid in (True, False):
            output = io.StringIO()
            with (
                patch.object(cert, "Graph"),
                patch.object(cert, "audit", return_value={"validated": True}) as audit,
                redirect_stdout(output),
            ):
                if not valid:
                    audit.side_effect = Infeasible("sensitive detail")
                code = cert.main(["db", "case"])
            self.assertEqual(json.loads(output.getvalue()), {"validated": valid})
            self.assertEqual(code, 0 if valid else 1)


@unittest.skipUnless(find_spec("pysat"), "requires the uncertainty extra")
class CertificateTests(unittest.TestCase):
    def test_robust_premium_and_aggregate_output(self):
        report = cert.certify(*fixture())
        self.assertEqual(report["robust_gbp"], 24)
        self.assertEqual(report["bounds_gbp"]["original"], {"low": 11, "high": 13})
        self.assertEqual(report["strictly_cheaper_maximal_sets_excluded"], 2)
        self.assertNotIn("bill-", json.dumps(report))
        self.assertNotIn("desk-", json.dumps(report))

    def test_wrong_endpoint_even_with_valid_witness(self):
        study, key = fixture()
        key["revised"]["high"] = key["revised"]["low"]
        with self.assertRaisesRegex(Infeasible, "incorrect endpoint"):
            cert.certify(study, key)

    def test_correct_price_but_wrong_assignment(self):
        study, key = fixture()
        key["original"]["high"]["crossed"] = []
        with self.assertRaisesRegex(Infeasible, "endpoint assignment"):
            cert.certify(study, key)

    def test_unsound_and_nonminimal_fixed_actions(self):
        for price, bill, reason in [(13, 4, "infeasible"), (40, 1, "cheaper")]:
            study, key = fixture()
            key["protect"] = {"gbp": price, "withdraw": [f"bill-{bill}"]}
            with self.assertRaisesRegex(Infeasible, reason):
                cert.certify(study, key)

    def test_pairing_matters(self):
        study, key = fixture()
        for i in (0, 3):
            study.scenarios[i][4] = None
        # Each reading admits one free assignment. They belong to different
        # worlds, so counting a simultaneous free assignment is incorrect.
        key["protect"] = {"gbp": 11, "withdraw": ["bill-0"]}
        key["counts"] = {"both": 1, "original_only": 0, "revised_only": 0, "neither": 1}
        with self.assertRaisesRegex(Infeasible, "joint counts"):
            cert.certify(study, key)
        key["counts"] = {"both": 0, "original_only": 1, "revised_only": 1, "neither": 0}
        with self.assertRaisesRegex(Infeasible, "wrong verdict"):
            cert.certify(study, key)
        key["verdict"] = "insufficient"
        for reading in ("original", "revised"):
            endpoints = key[reading]
            endpoints["high"].update(gbp=0, withdraw=[])
            endpoints["low"], endpoints["high"] = endpoints["high"], endpoints["low"]
        self.assertTrue(cert.certify(study, key)["validated"])

    def test_oracle_against_exhaustive_assignment_unions(self):
        from pysat.solvers import Glucose42

        rng = random.Random(197)
        # Include a forced multiple withdrawal (every row occurs twice), a
        # free solution, and varying row multiplicities and tied prices.
        for size in (7, 16, *range(8, 15)):
            prices = {i: rng.randint(2, 12) for i in range(size)}
            scenarios, options = [], []
            for _ in range(4):
                rows = rng.sample(BITS, min(size, 8))
                if size == 16:
                    rows *= 2
                elif size > 8:
                    rows += rng.choices(BITS, k=size - 8)
                scenarios.append({i: tuple(zip("xyz", b)) for i, b in enumerate(rows)})
                options.append(
                    [{i for i, b in enumerate(rows) if b == target} for target in BITS]
                )

            def cost(items, prices=prices):
                return sum(prices[i] for i in items)

            expected = [min(map(cost, choices)) for choices in options]
            common = min(
                (set.union(*combination) for combination in product(*options)), key=cost
            )
            with Glucose42() as solver:
                oracle = cert.Oracle(solver, prices, scenarios)
                self.assertEqual(
                    [oracle.point(i, cost(common)) for i in range(4)], expected
                )
                oracle.robust([oracle.items.index(i) for i in common], cost(common))
