"""Literal and exhaustive replay of the binding physical schedule."""

import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from importlib.util import find_spec
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from examples.attestation_baseline import compare
from examples.audit_linkage import audit
from scandalgen import Infeasible
from scandalgen.attestation import allocation, harness, score
from scandalgen.attestation.__main__ import main
from scandalgen.demo import create
from scandalgen.discovery.matching import match, triples
from scandalgen.investigation.pack import load_json, write
from scandalgen.linkage.desk import Meter, Reader
from scandalgen.uncertainty import harness as base
from scandalgen.uncertainty.score import answer

DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"


def tiny():
    packet = {
        "keys": [[("a", 0), ("b", 0), ("c", 0)]] * 2,
        "invoices": [("one", 11), ("two", 13)],
        "pairs": [[0, 1]] * 3,
        "tables": [[[0], [1]], [[0, 1], [0, 1]], [[0, 1], [0, 1]]],
    }
    return SimpleNamespace(
        packets={"p": packet},
        masks={"p": [[("desk",), (), ()]] * 2},
        worlds=[frozenset(), frozenset({"desk"})],
    )


class Binding(unittest.TestCase):
    def test_assignment_may_move_without_a_signed_schedule(self):
        s = tiny()
        for flip in (0, 1):
            self.assertIsNotNone(match(triples(s.packets["p"], flip, 0, 0)))
        self.assertEqual(set(allocation.compile_tables(s)["p"][1].values()), {24})
        plan = allocation.schedule(s, set())
        self.assertEqual(
            plan, {"gbp": 24, "withdraw": ["one", "two"], "original": [], "revised": []}
        )
        self.assertTrue(score.evidence(s, plan))
        for edit in (
            {"gbp": 11, "withdraw": ["one"]},
            {"gbp": True},
            {"withdraw": ["one", "one"]},
            {"original": ["missing"]},
            {"revised": ["b", "b"]},
            {"extra": 1},
        ):
            self.assertFalse(score.evidence(s, dict(plan, **edit)))
        self.assertFalse(score.evidence(s, None))

    def test_interpretations_can_use_different_master_lists(self):
        s = tiny()
        s.masks = {}
        s.packets["p"]["keys"][1] = [("a", 1), ("b", 0), ("c", 0)]
        self.assertEqual(allocation.schedule(s, set())["gbp"], 24)
        plan = allocation.schedule(s, {"1a"})
        self.assertEqual(plan["gbp"], 0)
        self.assertTrue(score.evidence(s, plan))
        s.packets["p"]["keys"][1][1] = ("other", 1)
        with self.assertRaises(Infeasible):
            allocation.choices(s, "p")

    def test_cell_costs_against_literal_withdrawal_subsets(self):
        rng = random.Random(107)
        for _ in range(15):
            s = tiny()
            p = s.packets["p"]
            p["tables"] = [
                [[a for a in range(3) if rng.randrange(3)] for j in range(3)]
                for i in range(3)
            ]
            p["invoices"].append(("three", 7))
            p["keys"] = [[(m, rng.randrange(2)) for m in "abc"] for _ in range(2)]
            s.masks["p"] = [
                [("desk",) * rng.randrange(3) for j in range(3)] for i in range(2)
            ]
            _, prices = allocation.compile_tables(s)["p"]
            self.assertEqual(len(prices), 64)
            for bits, price in prices.items():
                crossed = [
                    {m for m, b in zip("abc", bits[i : i + 3]) if b} for i in (0, 3)
                ]
                expected = min(
                    sum(cost for ref, cost in drops)
                    for n in range(4)
                    for drops in combinations(p["invoices"], n)
                    if score.possible(
                        p, s.masks["p"], s.worlds, crossed, {ref for ref, cost in drops}
                    )
                )
                self.assertEqual(price, expected)

    def test_baseline_does_not_allow_a_different_setting_per_packet(self):
        t = {
            "p": (("0a", "1a"), {(0, 0): 0, (0, 1): 15, (1, 0): 14, (1, 1): 13}),
            "q": (("0a", "1a"), {(0, 0): 11, (0, 1): 9, (1, 0): 10, (1, 1): 0}),
        }
        report = compare(t, starts=10)
        self.assertEqual(report["independent_packets"], 0)
        self.assertEqual(report["descent_best"], 11)
        self.assertEqual(report["paired_best"], 11)
        with self.assertRaises(Infeasible):
            compare(t, starts=0)

    def test_public_schema(self):
        self.assertIn("replace the example key", harness.SIGNED)
        example = harness.SIGNED.split("\n{", 1)[1].split("\n\n", 1)[0]
        self.assertEqual(
            set(json.loads("{" + example)["protect"]),
            {"original", "revised", "withdraw", "gbp"},
        )
        self.assertNotIn("allocations may be chosen separately", harness.SIGNED)


@unittest.skipUnless(find_spec("pysat"), "requires uncertainty extra")
class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cls.folder = root / "signed"
        cls.db = root / "base.sqlite"
        cls.graph = create(cls.db, DATA)
        src = root / "source"
        base.seal(cls.graph, src, "01069525", seed=7, span=3, lower=6, upper=16)
        cls.before = load_json(src / "reader.json")
        with redirect_stdout(io.StringIO()):
            main(["--db", str(cls.db), "build", str(src), str(cls.folder)])
        cls.view = harness.verify_view(cls.graph, cls.folder)
        cls.study = harness.read(Reader(cls.graph, cls.view).ask)
        cls.standard = answer(cls.study)
        cls.result = load_json(cls.folder / "private.json")["answer"]
        (cls.folder / "private.json").unlink()

    def test_identical_evidence_except_brief(self):
        copy = deepcopy(self.view)
        copy["start"]["mandate"] = self.before["start"]["mandate"]
        self.assertEqual(copy, self.before)
        self.assertGreater(
            self.result["protect"]["gbp"], self.standard.answer["protect"]["gbp"]
        )
        with self.assertRaises(Infeasible):
            harness.read(Reader(self.graph, self.before).ask)

    def test_reject_mutations_and_more_expensive_feasible_sets(self):
        def grade(sub):
            return score.grade(self.study, self.standard, sub)

        self.assertFalse(grade({})["passed"])
        self.assertFalse(grade(None)["passed"])
        self.assertFalse(grade(self.standard.answer)["passed"])
        a = deepcopy(self.result)
        a["protect"]["original"].reverse()
        self.assertTrue(grade(a)["passed"])
        a["counts"]["both"] += 1
        self.assertFalse(grade(a)["passed"])
        a = deepcopy(self.result)
        row = a["protect"]
        ref, amount = next(
            item
            for p in self.study.packets.values()
            for item in p["invoices"]
            if item[0] not in row["withdraw"]
        )
        row["withdraw"].append(ref)
        row["gbp"] += amount
        result = grade(a)
        self.assertTrue(result["checks"]["protect_all"])
        self.assertFalse(result["checks"]["protect_amount"])

    def test_private_key_free_cli_and_audit(self):
        def call(*args):
            with redirect_stdout(io.StringIO()):
                return main(["--db", str(self.db), *map(str, args)])

        root = self.folder.parent
        work = root / "desk"
        work.mkdir()
        self.assertEqual(call("client", work), 0)
        with patch(
            "socketserver.BaseServer.serve_forever", side_effect=KeyboardInterrupt
        ):
            self.assertEqual(call("serve", self.folder, work), 0)
        meter = Meter(self.graph, self.view, self.folder / "receipts.sqlite")
        meter.response("start")
        self.assertEqual(audit(self.graph, self.folder, attested=True)["charged"], 1)
        write(work / "answer.json", self.result)
        self.assertEqual(
            call(
                "grade",
                self.folder,
                work / "answer.json",
                "--save",
                root / "result.json",
            ),
            0,
        )
        self.assertTrue(load_json(root / "result.json")["passed"])
        with self.assertRaises(Infeasible):
            call("serve", self.folder, root)
