"""Ambiguous desk assignments and amendments, with exact-reference access."""

import unittest
from copy import deepcopy
from random import Random
from unittest.mock import patch

from examples.dossier_search import baseline
from examples.dossier_shortcuts import compare
from scandalgen.dossier.context import ref
from scandalgen.dossier.harness import verify
from scandalgen.dossier.mandate import _chain, _variation, candidates
from scandalgen.dossier.overlay import InvestigationGraph, delta
from scandalgen.dossier.recovery import _read, solve, variants
from scandalgen.investigation.resolve import Registry
from scandalgen.support import Infeasible
from tests.test_dossier import setup


def fixture(seed):
    g, c, p = setup(seed)
    p["mode"] = "indirect"
    for i, site in enumerate(p["sites"]):
        observed = ref("site_entry", site)
        for k, val in [("authority", str(i // 2)), ("site_type", str(i))]:
            t = ref(k, val)
            c["nodes"][t] = {"kind": k, "label": val}
            c["links"].append((observed, k, t))
    return g, c, p


class Indirect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.c, cls.p = fixture(52)
        cls.cases = variants(cls.g, cls.c, cls.p)

    def test_baselines(self):
        v, ans, required = self.cases["misstatement"]
        summary = baseline(self.g, v, 10)
        self.assertEqual(summary["needed"], len(required))
        checks = compare(self.g, v)
        self.assertEqual(checks["full"], ans)
        self.assertIn("retroactive", checks)

    def test_nested_extrema(self):
        clean, ambiguous, adverse = (
            self.cases[k] for k in ("consistent", "insufficient", "misstatement")
        )
        for v, ans, reads in (clean, ambiguous, adverse):
            self.assertEqual(len(reads), 53)
            self.assertLess(ans["min_denied_pence"], ans["max_denied_pence"])
            self.assertEqual(v["start"], clean[0]["start"])
            for key in ("advice", "filing", "book", "manifest"):
                self.assertEqual(v[key], clean[0][key])
            self.assertFalse(
                any("recourse" in t for batch in v["advice"].values() for t in batch)
            )
            self.assertFalse(
                any("benchmark" in l for b in v["book"].values() for l in b["claims"])
            )
        for _, ans, _ in (clean, ambiguous, adverse):
            self.assertEqual(ans["min_denied_pence"], 22531095)
            self.assertEqual(ans["max_denied_pence"], 22793452)
        self.assertEqual(adverse[1]["min_pence"], 33476439)
        self.assertEqual(clean[1]["max_pence"], 31511400)
        self.assertTrue(verify(self.g, adverse[0], adverse[1])["passed"])

    def test_possible_edges_only(self):
        v, _ans, _required = self.cases["misstatement"]
        change = delta(v)
        kinds = [e["kind"] for e in change["edges"]]
        self.assertEqual(kinds.count("possible_index"), 8)
        self.assertEqual(kinds.count("governed_by"), 40)
        self.assertEqual(kinds.count("assigned_to"), 120)
        self.assertNotIn("indexed_by", kinds)
        joint = InvestigationGraph(self.g, self.c, change)
        self.assertTrue(
            all(joint.node(k)["data"]["simulation"] for k in change["nodes"])
        )

    def test_malformed_schedule(self):
        v = deepcopy(self.cases["misstatement"][0])
        first = v["terms"][v["start"]["amendments"]]
        ask = _read(v, Registry(self.g, self.p["close"]))
        first["entries"][0]["tail"] = "corrupt"
        with self.assertRaisesRegex(Infeasible, "unmatched"):
            solve(ask)
        first["next"] = v["start"]["amendments"]
        with self.assertRaisesRegex(Infeasible, "cycle"):
            solve(ask)
        first["series"] = "directory"
        with self.assertRaisesRegex(Infeasible, "crossed"):
            solve(ask)

    def test_each_group_is_a_bijection(self):
        v = deepcopy(self.cases["consistent"][0])
        ask = _read(v, Registry(self.g, self.p["close"]))
        rows = _chain(ask, v["start"], "directory")
        worlds = candidates(v["start"], rows)
        self.assertEqual(len(worlds), 4)
        with self.assertRaises(Infeasible):
            candidates(v["start"], rows[:-1])
        v["start"]["families"][0] = v["start"]["families"][1]
        with self.assertRaises(Infeasible):
            candidates(v["start"], rows)

    def test_amendment_boundary(self):
        for rec in ("sales_only", "full"):
            t = {
                "amount": 3500,
                "transfer": "f13a827c",
                "recourse": rec,
                "date": "2024-01-01",
            }
            for day in (-5, 0, 9):
                rng = Random(1)
                with patch.object(rng, "choice", return_value=day):
                    row = _variation(dict(t), rng)
                used = "shortfall_before" if day > 0 else "shortfall_after"
                self.assertEqual(row[used] == "expires", rec == "sales_only")

    def test_reject_bad_seed(self):
        g, c, p = fixture(3)
        with self.assertRaisesRegex(Infeasible, "cannot separate"):
            variants(g, c, p)
        with self.assertRaisesRegex(Infeasible, "unsupported"):
            variants(g, c, {**p, "mode": "guess"})
