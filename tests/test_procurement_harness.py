"""End-to-end test on a fixture with no access to the operator's OSINT."""

import io
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scandalgen.investigation.pack import load_json, write
from scandalgen.linkage.desk import Meter
from scandalgen.procurement import __main__ as cli
from scandalgen.procurement import harness
from scandalgen.support import Infeasible


class Harness(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.graph = SimpleNamespace(
            id="base", date="2026-01-01", resolve=lambda number: {"number": number}
        )
        cls.records = [
            {
                "pence": 100000 + 78 * i,
                "supplier_number": "01234567",
                "id": str(i),
                "published": "2026-01-01",
            }
            for i in range(10)
        ]
        plan = {
            "ids": [r["id"] for r in cls.records],
            "target": "misstatement",
            "seed": 123,
            "close": "2026-02-01",
        }
        write(cls.root / "plan.json", plan)
        cls.base = cls.root / "case"
        with (
            patch.object(cli, "Graph", return_value=cls.graph),
            patch.object(harness, "snapshot", return_value={}),
            patch.object(harness, "cohort", return_value=cls.records),
            redirect_stdout(io.StringIO()),
        ):
            cli.main(
                ["build", str(cls.root), str(cls.root / "plan.json"), str(cls.base)]
            )
        cls.dest = cls.base / "register"
        cls.view = harness.verify_view(cls.graph, cls.dest)
        cls.key = load_json(cls.dest / "private.json")["answer"]

    def test_public_replay_and_proof(self):
        meter = Meter(self.graph, self.view, self.dest / "receipts.sqlite")
        self.assertFalse(harness.replay(self.graph, self.dest, self.key)["passed"])
        actual = harness.investigate(lambda command: meter.response(command)["result"])
        self.assertEqual(actual, self.key)
        self.assertIn("error", meter.response("start"))
        for k in ["low", "high"]:
            actual[k]["lots"].reverse()
        write(self.root / "answer.json", actual)
        with (
            patch.object(cli, "Graph", return_value=self.graph),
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
        grade = load_json(self.root / "score.json")
        self.assertTrue(grade["passed"])
        self.assertEqual(grade["trace"]["calls"], 64)

    def test_view_and_traces(self):
        for arm in ("copy", "internal", "register"):
            p = self.base / arm
            self.assertEqual(load_json(p / "verification.json")["trace"]["lines"], 320)
            self.assertEqual(
                harness.verify_view(self.graph, p)["tray"], self.view["tray"]
            )
        with self.assertRaises(Infeasible):
            harness.verify_view(SimpleNamespace(id="different"), self.dest)
        v = deepcopy(self.view)
        next(iter(v["tray"].values()))[0]["pledged"] += 1
        with self.assertRaises(Infeasible):
            harness.inspect(v)

    def test_separate_diagnostics(self):
        def score(sub):
            return harness.score(self.view, self.key, sub)

        self.assertTrue(all(score(self.key).values()))
        self.assertFalse(any(score([]).values()))
        for k in self.key:
            result = score({**self.key, k: True})
            self.assertEqual([name for name, v in result.items() if not v], [k])
        self.assertFalse(score({**self.key, "extra": True})["fields"])
        sub = deepcopy(self.key)
        sub["high"]["lots"][0] = sub["high"]["lots"][1]
        self.assertFalse(score(sub)["high"])
        with self.assertRaises(Infeasible):
            harness._check(self.view, sub)

    def test_cli_server(self):
        with (
            TemporaryDirectory() as tmp,
            patch.object(cli, "Graph", return_value=self.graph),
            patch.object(cli, "Meter"),
            patch.object(cli, "server") as server,
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.main(["client", tmp]), 0)
            server.return_value.__enter__.return_value.serve_forever.side_effect = (
                KeyboardInterrupt
            )
            self.assertEqual(cli.main(["serve", str(self.dest), tmp]), 0)
            with self.assertRaises(Infeasible):
                cli.serve(self.graph, self.dest, self.dest)
