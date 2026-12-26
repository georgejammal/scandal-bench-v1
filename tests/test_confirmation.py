"""Exhaustive small-world checks plus all-branch validation of production ledgers."""

import io
from contextlib import redirect_stdout
from copy import deepcopy
from itertools import combinations, product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scandalgen.confirmation import __main__ as cli
from scandalgen.confirmation import build, harness
from scandalgen.confirmation.check import posterior, verify
from scandalgen.confirmation.strategy import synthesize
from scandalgen.investigation.pack import load_json, write
from scandalgen.linkage.desk import Meter
from scandalgen.support import Infeasible


def tiny(n=6):
    return {
        "options": {"A": 1, "B": 2},
        "tests": {
            str(j): {"from": [j], "signs": {"A": "0", "B": "1"}} for j in range(n)
        },
    }


def exhaustive(c, replies):
    files = {s for q in c["tests"].values() for s in q["from"]}
    return {
        v
        for v in c["options"]
        if any(
            all(
                c["tests"][q]["signs"][v] in ("?", str(b))
                or set(bad).intersection(c["tests"][q]["from"])
                for q, b in replies.items()
            )
            for bad in combinations(files, 2)
        )
    }


class Reasoning(TestCase):
    def test_exhaustive(self):
        rng = Random(90)
        for _ in range(15):
            c = tiny()
            for q in c["tests"].values():
                if rng.random() < 0.7:
                    q["from"].append(rng.randrange(6))
                q["signs"]["C"] = rng.choice(["0", "1", "?"])
            c["options"]["C"] = 3
            for values in product([0, 1], repeat=6):
                obs = dict(zip(c["tests"], values))
                self.assertEqual(set(posterior(c, obs)), exhaustive(c, obs))
            # With enough calls to read everything the best policy exists
            # iff no complete reply is possible for two different schedules.
            possible = all(
                len(exhaustive(c, dict(zip(c["tests"], v)))) <= 1
                for v in product([0, 1], repeat=6)
            )
            tree, _ = synthesize(c, 6)
            self.assertEqual(bool(tree), possible)
            if possible:
                self.assertTrue(verify(c, tree, 6)["valid"])

    def test_positive_three_options_with_distinct_proofs(self):
        options = {"A": "00000000", "B": "11111000", "C": "11000111"}
        catalog = {
            "options": options,
            "tests": {
                str(i): {"from": [i], "signs": {k: v[i] for k, v in options.items()}}
                for i in range(8)
            },
        }
        catalog["tests"]["extra"] = {
            "from": [1, 2],
            "signs": {"A": "?", "B": "0", "C": "1"},
        }
        tree, _ = synthesize(catalog, 8)
        self.assertTrue(verify(catalog, tree, 8)["valid"])
        for replies in product((0, 1), repeat=8):
            obs = dict(zip(list(catalog["tests"])[:8], replies))
            self.assertLessEqual(len(exhaustive(catalog, obs)), 1)
            self.assertEqual(exhaustive(catalog, obs), set(posterior(catalog, obs)))

    def test_more_mismatches_than_stale_sources(self):
        c = tiny(8)
        for j in range(4):
            c["tests"][str(j)]["from"].append("origin")
        replies = {q: int(int(q) < 4) for q in c["tests"]}
        self.assertEqual(set(posterior(c, replies)), {"A"})
        for j in range(4):
            c["tests"][str(j)]["from"].remove("origin")
        self.assertFalse(posterior(c, replies))

    def test_counterexample(self):
        c = tiny()
        self.assertFalse(synthesize(c, 4)[0])
        self.assertFalse(synthesize(c, 0)[0])
        tree, _ = synthesize(c, 5)
        self.assertTrue(verify(c, tree, 5)["valid"])
        self.assertFalse(verify(c, tree, 4)["valid"])
        with self.assertRaises(TimeoutError):
            synthesize(c, allowance=0)
        with self.assertRaises(Infeasible):
            synthesize(tiny(2))
        for bad in (["missing", "A", "B"], "A", [], ["1", ["1", "A", "B"], None], None):
            counter = verify(c, bad)
            self.assertFalse(counter["valid"])
            self.assertEqual(
                sorted(exhaustive(c, dict(counter["history"]))), counter["survivors"]
            )
        # At this prefix no B can survive, so keep taking zeros until a branch is impossible.
        q = deepcopy(tree)
        q[1][1][1] = ["3", ["4", "A", "A"], ["4", "A", "A"]]
        self.assertTrue(verify(c, q)["valid"])

    def test_impossible_branch(self):
        c = tiny(8)

        def unroll(depth, history):
            if depth == 6:
                possible = exhaustive(c, history)
                return next(iter(possible), None)
            code = str(depth)
            return [code] + [unroll(depth + 1, {**history, code: v}) for v in (0, 1)]

        self.assertTrue(verify(c, unroll(0, {}))["valid"])


class Lifecycle(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.dest = cls.root / "demo"
        cls.g = SimpleNamespace(
            id="base", date="2030-01-01", resolve=lambda company: {"number": company}
        )
        cls.records = [
            {"id": str(j), "pence": 2000000 + 300 * j, "supplier_number": "01234567"}
            for j in range(10)
        ]
        p = {
            "close": "2030-01-01",
            "ids": [r["id"] for r in cls.records],
            "seed": 1476,
            "target": "consistent",
        }
        write(cls.root / "config.json", p)
        with (
            patch.object(harness, "cohort", return_value=cls.records),
            patch.object(harness, "snapshot", return_value={}),
            patch.object(cli, "Graph", return_value=cls.g),
            redirect_stdout(io.StringIO()),
        ):
            cli.main(
                ["build", str(cls.root), str(cls.root / "config.json"), str(cls.dest)]
            )
        cls.view = harness.verify_view(cls.g, cls.dest)

    def test_live_projection(self):
        dest = self.root / "live"
        with (
            patch.object(cli, "Graph", return_value=self.g),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(["live", str(self.dest), str(dest)]), 0)
        v = harness.verify_view(self.g, dest)
        self.assertEqual(v["filing"], self.view["filing"])
        self.assertEqual(v["confirm"], self.view["confirm"])
        self.assertEqual(v["start"]["budget"], 64)
        self.assertEqual(v["start"]["confirmation_budget"], 52)
        self.assertNotIn("policies", v["start"]["answer"])
        log = dest / "receipts.sqlite"
        desk = Meter(self.g, v, log)
        answer = deepcopy(load_json(dest / "private.json")["answer"])
        answer = {k: answer[k] for k in ("selected", "exposure_pence", "verdict")}
        self.assertFalse(harness.judge(self.g, v, log, answer)["passed"])
        ref = harness.investigate(lambda cmd: desk.response(cmd)["result"])
        self.assertTrue(harness.judge(self.g, v, log, answer)["passed"])
        self.assertFalse(harness.judge(self.g, v, log, ref)["checks"]["fields"])
        with self.assertRaises(Infeasible):
            harness.live(self.g, dest, self.root / "again")

    def test_sealed_reference(self):
        v = self.view
        log = self.dest / "receipts.sqlite"
        desk = Meter(self.g, v, log)
        reference = harness.investigate(lambda cmd: desk.response(cmd)["result"])
        self.assertEqual(reference["verdict"], "consistent")
        self.assertIn("error", desk.response("confirm " + next(iter(v["confirm"]))))
        write(self.root / "answer.json", reference)
        with (
            patch.object(cli, "Graph", return_value=self.g),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                cli.main(
                    [
                        "grade",
                        str(self.dest),
                        str(self.root / "answer.json"),
                        "--save",
                        str(self.root / "score.json"),
                    ]
                ),
                0,
            )
        result = load_json(self.root / "score.json")
        self.assertEqual(result["trace"]["unique_confirmations"], 52)
        self.assertEqual(result["trace"]["errors"], 1)
        with self.assertRaises(Infeasible):
            harness.verify_view(SimpleNamespace(id="other"), self.dest)
        log2 = self.root / "none.sqlite"
        empty = Meter(self.g, v, log2)
        for k in v["filing"]:
            empty.response("filing " + k)
        sub = deepcopy(reference)
        sub["policies"][next(iter(v["filing"]))] = None
        sub["exposure_pence"] = True
        diagnostics = harness.judge(self.g, v, log2, sub)
        self.assertTrue(diagnostics["checks"]["selected"])
        self.assertFalse(diagnostics["checks"]["plans"])
        self.assertFalse(diagnostics["checks"]["exposure"])
        self.assertFalse(diagnostics["checks"]["live_evidence"])
        self.assertFalse(harness.judge(self.g, v, log2, [])["passed"])

    def test_paired_verdict(self):
        v, key = build.generate(
            self.records,
            self.g.resolve("01234567"),
            "2030-01-01",
            1476,
            target="misstatement",
        )
        self.assertEqual(v["start"], self.view["start"])
        self.assertEqual(v["filing"], self.view["filing"])
        self.assertNotEqual(v["confirm"], self.view["confirm"])
        self.assertGreater(key["exposure_pence"], v["start"]["reserve_pence"])
        for r in self.records:
            self.assertLessEqual(
                sum(
                    max(x[r["id"]] for x in f["options"].values())
                    for f in v["filing"].values()
                ),
                r["pence"],
            )
        for name, cat in v["filing"].items():
            self.assertEqual(
                set(posterior(cat, {k: v["confirm"][k] for k in cat["tests"]})),
                {key["selected"][name]},
            )
        with self.assertRaises(Infeasible):
            build.generate(self.records, {}, "", 1, target="unknown")

    def test_cli(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(cli, "Graph", return_value=self.g),
            patch.object(cli, "Meter"),
            patch.object(cli, "server") as start,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(["client", tmp]), 0)
            start.return_value.__enter__.return_value.serve_forever.side_effect = (
                KeyboardInterrupt
            )
            self.assertEqual(cli.main(["serve", str(self.dest), tmp]), 0)
            with self.assertRaises(Infeasible):
                cli.serve(self.g, self.dest, self.dest)
