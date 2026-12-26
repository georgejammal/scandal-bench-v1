"""Credit support is a disputed input to the same economic calculation."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.dossier_search import baseline
from examples.dossier_shortcuts import compare
from scandalgen.dossier.escrow import bundle, create_panels, infer, offset, secure
from scandalgen.dossier.harness import judge, seal, verify_view
from scandalgen.dossier.overlay import InvestigationGraph, delta
from scandalgen.dossier.recovery import solve, variants
from scandalgen.linkage.desk import Meter
from scandalgen.support import Infeasible
from tests.test_dossier_indirect import fixture


def small(v):
    files = {}
    for i in range(3):
        keys = v["start"]["books"][i::3]
        code = f"l{i}"
        options = {
            f"{code}v{j}": {keys[0]: 500 * (j // 2 + 1) + j % 2, keys[1]: 500 - j % 2}
            for j in range(4)
        }
        tests = {
            f"{code}t{j}": {
                "from": [f"{code}s{j}"],
                "signs": {name: str(k // 2) for k, name in enumerate(options)},
            }
            for j in range(5)
        }
        files[code] = {
            "books": keys,
            "catalogue": {"balance_only": True, "options": options, "tests": tests},
            "replies": {k: 0 for k in tests},
        }
    return files


class Escrow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.c, cls.p = fixture(52)
        cls.direct = variants(cls.g, cls.c, cls.p)
        cls.files = small(cls.direct["consistent"][0])
        cls.cases = secure(cls.g, cls.direct, cls.files, 52)

    def test_order_and_tie(self):
        ts = [
            {"date": d, "transfer": t, "account": k, "amount": 10}
            for d, t, k in [(2, "z", "a"), (2, "a", "a"), (1, "q", "a"), (1, "b", "b")]
        ]
        rows = offset(ts, {"a": 17, "b": 4})
        self.assertEqual(
            [(r["transfer"], r["amount"]) for r in rows],
            [("b", 6), ("a", 3), ("z", 10)],
        )
        self.assertTrue(all(t["amount"] == 10 for t in ts))
        with self.assertRaises(Infeasible):
            offset(ts, {"a": 31, "b": 0})

    def test_incomplete_file(self):
        v, a, reads = self.cases["misstatement"]
        self.assertEqual(len(reads), 18)
        self.assertEqual(len(infer(v, {})["l0"]), 2)
        self.assertEqual(infer(v, v["confirm"])["l0"], {1000})
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "receipts.sqlite"
            m = Meter(self.g, v, log)
            for cmd in reads:
                m.response(cmd)
            self.assertFalse(judge(self.g, v, log, a)["passed"])

            def ask(cmd):
                return m.response(cmd)["result"]

            actual, _commands = solve(ask)
            self.assertEqual(actual, a)
            self.assertTrue(judge(self.g, v, log, actual)["passed"])
            broken = deepcopy(a)
            broken["deposits"]["l0"] = 1000.0
            self.assertFalse(judge(self.g, v, log, broken)["passed"])

    def test_overlay(self):
        v, a, _reads = self.cases["consistent"]
        patch = delta(v)
        combined = InvestigationGraph(self.g, self.c, patch)
        self.assertEqual(combined.node("account:l1")["data"]["kind"], "cash_collateral")
        self.assertEqual(
            len([e for e in patch["edges"] if e["kind"] == "predicts"]), 60
        )
        self.assertLess(a["min_pence"], self.direct["consistent"][1]["min_pence"])

    def test_ambiguous_full_reply(self):
        f = deepcopy(self.files)
        f["l1"]["replies"] = dict.fromkeys(f["l1"]["replies"], 1)
        f["l1"]["catalogue"]["tests"] = dict(
            list(f["l1"]["catalogue"]["tests"].items())[:1]
        )
        f["l1"]["replies"] = dict(list(f["l1"]["replies"].items())[:1])
        with self.assertRaisesRegex(Infeasible, "ambiguous full"):
            secure(self.g, self.direct, f, 52)

    def test_canonical_after_archive_round_trip(self):
        before = deepcopy(self.files)
        after = {}
        for k, f in reversed(list(before.items())):
            cat = f["catalogue"]
            inverted = {
                t: {**q, "signs": dict(reversed(list(q["signs"].items())))}
                for t, q in reversed(list(cat["tests"].items()))
            }
            after[k] = {
                **f,
                "catalogue": {
                    **cat,
                    "tests": inverted,
                    "options": dict(reversed(list(cat["options"].items()))),
                },
            }
        view = self.direct["misstatement"][0]
        self.assertEqual(delta(bundle(view, before)), delta(bundle(view, after)))

    def test_baselines(self):
        v, a, r = self.cases["misstatement"]
        self.assertEqual(compare(self.g, v)["full"], a)
        self.assertEqual(baseline(self.g, v, 3)["required_documents"], len(r))

    def test_bad_partition(self):
        f = deepcopy(self.files)
        f["l1"]["books"] = f["l2"]["books"]
        with self.assertRaisesRegex(Infeasible, "partition"):
            secure(self.g, self.direct, f, 52)

    def test_colliding_queries(self):
        f = deepcopy(self.files)
        f["l1"]["replies"] = f["l2"]["replies"]
        with self.assertRaisesRegex(Infeasible, "collision"):
            bundle(self.direct["consistent"][0], f)

    def test_certification_flow(self):
        with (
            patch(
                "scandalgen.dossier.escrow.catalogue",
                side_effect=[None, *[self.files[k]["catalogue"] for k in self.files]],
            ),
            patch(
                "scandalgen.dossier.escrow._hard_replies",
                return_value=[({}, {}, [])] * 4,
            ),
        ):
            panels = create_panels(self.direct["misstatement"][0], 34)
            self.assertEqual(len(panels), 3)
        with (
            patch("scandalgen.dossier.escrow.catalogue", return_value=None),
            self.assertRaisesRegex(ValueError, "certify"),
        ):
            create_panels(self.direct["consistent"][0], 441)

    def test_sealed_replay(self):
        with (
            TemporaryDirectory() as tmp,
            patch("scandalgen.dossier.harness.create_panels", return_value=self.files),
        ):
            d = Path(tmp) / "private"
            reports = seal(self.g, self.c, {**self.p, "mode": "escrow"}, d)
            self.assertEqual(set(reports), set(self.cases))
            self.assertTrue(all(v["passed"] for v in reports.values()))
            v = verify_view(self.g, d / "consistent")
            self.assertEqual(v["start"]["confirmation_budget"], 39)
