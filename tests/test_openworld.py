"""Level 3 offline tests. The small stub registry substitutes for the private graph."""

import json
import sqlite3
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scandalgen.dossier.context import freeze
from scandalgen.linkage.desk import Meter
from scandalgen.openworld.__main__ import main
from scandalgen.openworld.build import generate
from scandalgen.openworld.evidence import investigate, summarize
from scandalgen.openworld.grade import coverage, grade
from scandalgen.openworld.harness import parity, restore, seal
from scandalgen.openworld.reader import Reader
from scandalgen.support import Infeasible, encode
from tests.test_dossier import setup


def fixture(seed=27):
    g, c, p = setup(seed)
    g.path = Path("/mock/registry.sqlite")
    origin = g.resolve.side_effect

    def resolve(no):
        if no.startswith("YY"):
            return {**origin(p["reseller"]), "number": no}
        return origin(no)

    g.resolve.side_effect = resolve
    for no in [f"YY{i:06d}" for i in range(10)]:
        c["nodes"]["C:" + no] = {"kind": "registry_pointer", "number": no}
    for row in c["nodes"].values():
        if row["kind"] == "payment":
            row["pence"] = 1000000 + int(row["id"])
        if row["kind"] == "contract":
            row["dateSigned"] = "2024-10-31"
        if row["kind"] == "permit":
            row["registration"] = "permit" + row["registration"]
    return g, c, p


def play(reader, **opts):
    commands = []

    def send(line):
        commands.append(line)
        op, _, key = line.partition(" ")
        return {"result": reader.ask(op, key or None)}

    return investigate(send, **opts), commands


class Investigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.c, cls.p = fixture()
        cls.cases = generate(cls.g, cls.c, cls.p, count=8, review=4)
        cls.v, cls.truth = cls.cases["misstatement"]
        cls.reader = Reader(cls.g, cls.v)
        cls.answer, cls.commands = play(cls.reader)

    def test_matched_controls_and_global_consistency(self):
        parity(self.cases)
        for label, (v, key) in self.cases.items():
            reader = Reader(self.g, v)
            answer, seq = play(reader, check=True)
            complete, full = play(reader, all_pools=True)
            self.assertEqual(answer["findings"], key)
            self.assertEqual(answer["verdict"], label)
            self.assertEqual(len(seq), len(set(seq)))
            self.assertLess(len(seq), len(full))
            self.assertEqual(seq, self.commands)
            self.assertEqual(answer["findings"], complete["findings"])
            self.assertTrue(coverage(v, answer["citations"])["complete"])
            self.assertTrue(coverage(v, complete["citations"])["complete"])
        self.assertGreater(self.answer["min_pence"], 0)
        self.assertEqual(
            {x["mechanism"] for x in self.truth.values()},
            {"seller_support", "prior_lien"},
        )
        self.assertEqual(
            sum(min(b[0] for b in x["ranges"].values()) for x in self.truth.values()), 0
        )
        self.assertEqual(
            summarize(self.cases["insufficient"][1], ["west", "east"])["min_pence"], 0
        )

    def test_pivot_is_hidden(self):
        opening = encode(self.reader.ask("start")).lower()
        for word in (
            "receivable",
            "resale",
            "pledge",
            "tranche",
            "lien",
            "seller_support",
            "west",
            "east",
            self.p["affiliate"].lower(),
        ):
            self.assertNotIn(word, opening)
        for cmd in self.commands:
            op, _, k = cmd.partition(" ")
            if op in {"index", "links", "search"}:
                self.assertLessEqual(len(self.reader.ask(op, k)["items"]), 8)
        seller = self.v["start"]["number"]
        self.assertTrue(self.reader.ask("links", "C:" + seller)["next"])
        self.assertTrue(self.reader.ask("index", seller)["next"])
        self.assertEqual(self.reader.ask("search", "zzzzzzzzzzzzzz")["items"], [])
        for op, k in [
            ("book", "all"),
            ("index", "*"),
            ("links", "C:" + seller + "/1"),
            ("company", seller + "/8"),
            ("search", "abc"),
            ("document", "C:" + seller),
            ("start", "other"),
        ]:
            with self.assertRaises((ValueError, KeyError)):
                self.reader.ask(op, k)

    def test_lookup_exact_and_pagination(self):
        seller = self.v["start"]["number"]
        self.assertEqual(
            self.reader.ask("lookup", self.v["start"]["company"])["number"], seller
        )
        for text in ("Unknown", "*", seller, "", "é", "x" * 122):
            with self.assertRaises(Infeasible):
                self.reader.ask("lookup", text)
        g, _, _ = fixture()
        g.edges.return_value = g.edges.return_value * 9
        reader = Reader(g, self.v)
        head = reader.ask("company", self.p["affiliate"])
        self.assertEqual(len(head["controls"]), 8)
        tail = reader.ask("company", head["next"])
        self.assertEqual(len(tail["controls"]), 1)
        self.assertIsNone(tail["next"])

    def test_ledger_screen_and_multiple_proofs(self):
        refs = set(self.answer["citations"])
        docs = self.v["documents"]
        first = next(s for s in refs if docs.get(s.split()[1], {}).get("instrument"))
        deed = docs[first.split()[1]]
        other = next(
            "document " + k
            for k, d in docs.items()
            if k != first.split()[1]
            and d.get("instrument") == deed["instrument"]
            and d["edition"] == deed["edition"]
        )
        self.assertFalse(coverage(self.v, refs - {first})["complete"])
        self.assertTrue(coverage(self.v, (refs - {first}) | {other})["complete"])
        for title in (
            "Migration notice",
            "Annual trading statement",
            "Pledge covenants",
            "Standard facility conditions",
            "Accounting policies",
            "Reporting standard",
            "Annual intake return",
            "Settlement bulletin",
            "Transfer schedule",
            "Segment reconciliation",
        ):
            remove = next(
                s for s in refs if docs.get(s.split()[1], {}).get("title") == title
            )
            self.assertFalse(coverage(self.v, refs - {remove})["complete"], title)
        for kind in ("permit", "payment", "release", "contract"):
            without = {s for s in refs if not s.startswith("document " + kind + "-")}
            self.assertFalse(coverage(self.v, without)["complete"], kind)

    def test_no_blind_guesses_or_transcript_rewriting(self):
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.sqlite"

            def score(answer):
                return grade(self.g, self.v, self.truth, log, answer)

            m = Meter(self.g, self.v, log, reader=self.reader)
            self.assertIn("error", m.response("search *"))
            self.assertFalse(score(self.answer)["passed"])
            answer = investigate(m.response)
            self.assertTrue(score(answer)["passed"])
            self.assertEqual(score(answer)["trace"]["errors"], 1)
            for bad in (
                {"findings": {}},
                {"verdict": "consistent"},
                {"extra": 0},
                {"min_pence": float(answer["min_pence"])},
                {"citations": answer["citations"] * 2},
                {"citations": [{}]},
                {"citations": ["company YY000099"]},
            ):
                self.assertFalse(score({**answer, **bad})["passed"])
            self.assertFalse(score(None)["passed"])
            with sqlite3.connect(log) as db:
                db.execute("UPDATE calls SET reply='corrupt' WHERE seq=1")
            with self.assertRaisesRegex(Infeasible, "receipt"):
                score(answer)

    def test_budget_persists(self):
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "log.sqlite"
            v = {**self.v, "start": {**self.v["start"], "budget": 2}}
            r = Reader(self.g, v)
            meter = Meter(self.g, v, log, reader=r)
            self.assertIn("error", meter.response("search *"))
            self.assertIn("result", meter.response("start"))
            self.assertEqual(
                Meter(self.g, v, log, reader=r).response("start")["error"],
                "budget exhausted",
            )
            with self.assertRaisesRegex(Infeasible, "wrong session"):
                Meter(self.g, self.v, log, reader=self.reader)

    def test_cross_seed_reconstruction(self):
        for seed in range(10):
            g, c, p = fixture(seed)
            before = encode(c)
            cases = generate(g, c, p, count=6, review=4)
            parity(cases)
            for key, (v, truth) in cases.items():
                solved, _ = play(Reader(g, v), all_pools=True)
                self.assertEqual(solved["verdict"], key)
                self.assertEqual(solved["findings"], truth)
            self.assertEqual(encode(c), before)

    def test_reject_unsuitable_sources(self):
        for n, k in [(1, 1), (4, 5), (18, 3)]:
            with self.assertRaises(Infeasible):
                generate(self.g, self.c, self.p, count=n, review=k)
        c = deepcopy(self.c)
        for row in c["nodes"].values():
            if row["kind"] == "payment":
                row["pence"] = 1
        with self.assertRaisesRegex(Infeasible, "window"):
            generate(self.g, c, self.p, count=6, review=4)
        bad = deepcopy(self.cases)
        bad["insufficient"][0]["start"] = {**self.v["start"], "hint": "x"}
        with self.assertRaisesRegex(Infeasible, "catalogue"):
            parity(bad)

    def test_native_cli_replay_and_drift(self):
        with (
            TemporaryDirectory() as temp,
            patch("scandalgen.openworld.__main__.Graph", return_value=self.g),
            redirect_stdout(StringIO()),
        ):
            path = Path(temp)
            context = path / "context.gz"
            freeze(self.c, context)
            plan = path / "input.json"
            plan.write_text(encode(self.p))
            root = path / "operator"
            self.assertEqual(
                main(
                    [
                        "build",
                        str(context),
                        str(plan),
                        str(root),
                        "--pools",
                        "6",
                        "--review",
                        "4",
                    ]
                ),
                0,
            )
            with self.assertRaises(Infeasible):
                seal(self.g, self.c, self.p, root)
            self.assertEqual(main(["client", str(path)]), 0)
            case = root / "misstatement"
            v, _ = restore(self.g, case)
            answer = investigate(
                Meter(
                    self.g, v, case / "receipts.sqlite", reader=Reader(self.g, v)
                ).response
            )
            output = path / "out.json"
            output.write_text(encode(answer))
            self.assertEqual(
                main(
                    [
                        "grade",
                        str(case),
                        str(output),
                        "--save",
                        str(path / "grade.json"),
                    ]
                ),
                0,
            )
            with self.assertRaisesRegex(Infeasible, "separate"):
                main(["serve", str(case), str(root)])
            worker = path / "worker"
            worker.mkdir()
            with patch("scandalgen.openworld.__main__.server") as server:
                server.return_value.__enter__.return_value.serve_forever.side_effect = (
                    KeyboardInterrupt()
                )
                self.assertEqual(main(["serve", str(case), str(worker)]), 0)
            spec = json.loads((root / "plan.json").read_text())
            spec["plan"]["seed"] += 1
            (root / "plan.json").write_text(encode(spec))
            with self.assertRaisesRegex(Infeasible, "drift"):
                restore(self.g, case)
