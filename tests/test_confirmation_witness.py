"""Counterexamples must establish both feasibility and financial materiality."""

from copy import deepcopy
from unittest import TestCase

from examples.confirmation_witness import validate, witness
from scandalgen.support import Infeasible

from .test_confirmation import tiny


class Counterexample(TestCase):
    def setUp(self):
        c = tiny()
        c["options"] = {"A": {"r": 10}, "B": {"r": 20}}
        self.view = {
            "start": {"reserve_pence": 55},
            "filing": {str(i): deepcopy(c) for i in range(4)},
        }
        self.sub = {"policies": {"0": ["0", "A", "B"]}}

    def test_gap(self):
        stats, cert = witness(self.view, self.sub)
        self.assertEqual(stats["0"]["ambiguous"], 2)
        self.assertTrue(validate(self.view, self.sub, cert))
        self.assertLessEqual(cert["exposures"][0], 55)
        self.assertGreater(cert["exposures"][1], 55)
        bad = deepcopy(cert)
        bad["worlds"][1]["0"]["replies"]["0"] ^= 1
        with self.assertRaises(Infeasible):
            validate(self.view, self.sub, bad)
        bad = deepcopy(cert)
        bad["worlds"][1]["0"]["stale"] = [1, 2, 3]
        with self.assertRaises(Infeasible):
            validate(self.view, self.sub, bad)
        bad = deepcopy(cert)
        bad["history"] = []
        with self.assertRaises(Infeasible):
            validate(self.view, self.sub, bad)
        bad = deepcopy(cert)
        bad["worlds"][1]["0"]["stale"] = []
        with self.assertRaises(Infeasible):
            validate(self.view, self.sub, bad)

    def test_no_material_gap(self):
        self.view["start"]["reserve_pence"] = 81
        self.assertIsNone(witness(self.view, self.sub)[1])
        self.assertIsNone(witness(self.view, {})[1])
