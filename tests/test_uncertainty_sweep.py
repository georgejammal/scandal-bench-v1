"""Regressions for the matched controls, separate from model evaluations."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from examples import uncertainty_sweep as controls
from scandalgen import Infeasible


class Matched(unittest.TestCase):
    def run_pair(self, issue=None):
        def read(graph, plan):
            stable = plan["mode"] == "stable"
            outcome = plan["variant"] if stable else "insufficient"
            stats = {"calls": 7, "budget": 8, "worlds": 2, "worst_confirmations": 1}
            prices = [0, 0, 0, 0]
            if issue == "budget" and not stable:
                stats["budget"] += 1
            if issue == "outcome" and not stable:
                outcome = "consistent"
            if issue == "price" and stable:
                prices[-1] = 1
            if issue == "stable" and stable:
                outcome = "insufficient"
            return (
                {},
                SimpleNamespace(answer={"verdict": outcome}, prices=prices),
                stats,
            )

        with (
            patch.object(controls, "candidate", side_effect=read),
            patch.object(controls, "answer", side_effect=lambda study: study),
            patch.object(controls, "check_reconstruction"),
            patch.object(controls, "grade", return_value={"passed": issue != "score"}),
        ):
            return controls.sweep(None, None, [7])

    def test_all_controls_included(self):
        result = self.run_pair()
        self.assertEqual(result["cases"], 18)
        self.assertEqual(result["native_calls"], 126)
        self.assertEqual(result["graphs"], 36)
        self.assertEqual(result["outcomes"]["live"]["consistent"]["insufficient"], 3)

    def test_drift_causes_rejection(self):
        for fault in ("outcome", "stable", "price", "budget", "score"):
            with self.subTest(fault=fault), self.assertRaises(Infeasible):
                self.run_pair(fault)
