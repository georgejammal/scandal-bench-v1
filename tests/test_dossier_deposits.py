"""Confirm only the amounts needed for the economic question."""

import unittest
from copy import deepcopy

from examples.dossier_deposits import run, sensitivity, settle
from scandalgen.dossier.escrow import secure
from scandalgen.dossier.recovery import variants
from scandalgen.support import Infeasible
from tests.test_dossier_escrow import small
from tests.test_dossier_indirect import fixture


class GreedyBalance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, c, p = fixture(52)
        direct = variants(cls.g, c, p)
        cls.files = small(direct["misstatement"][0])
        cls.view = secure(cls.g, direct, cls.files, 52)["misstatement"][0]

    def test_no_hidden_answers(self):
        observed = []

        def confirm(k):
            observed.append(k)
            return 0

        cat = deepcopy(self.files["l0"]["catalogue"])
        self.assertEqual(settle(cat, confirm), (1000, 3))
        self.assertEqual(len(set(observed)), 3)
        with self.assertRaisesRegex(Infeasible, "bad confirmation"):
            settle(cat, lambda _k: False)
        cat["tests"] = {}
        with self.assertRaisesRegex(Infeasible, "ambiguous"):
            settle(cat, confirm)

    def test_only_names_change(self):
        original = deepcopy(self.view)
        self.assertEqual(
            sensitivity(self.view, 4), {"trials": 4, "within_cap": 4, "costs": {9: 4}}
        )
        self.assertEqual(self.view, original)
        with self.assertRaises(Infeasible):
            sensitivity(self.view, 0)

    def test_replay_and_enforce_budgets(self):
        report = run(self.g, self.view)
        self.assertTrue(report["passed"])
        self.assertEqual(report["confirmations_by_cost"], [3, 3, 3])
        self.assertEqual(report["trace"]["calls"], 27)
        for field in ("budget", "confirmation_budget"):
            modified = deepcopy(self.view)
            modified["start"][field] = 8
            self.assertFalse(run(self.g, modified)["passed"])
