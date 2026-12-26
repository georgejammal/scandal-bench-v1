"""Scripted runner tests. These never invoke a model or run shell commands."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from examples import discovery_sweep
from examples.turns import Limits, counts, run, trim
from scandalgen import Infeasible
from scandalgen.demo import create


class TurnAccounting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "trial"

    def test_thousand_lookups_in_one_turn(self):
        lookups = [
            json.dumps({"query": "read D:" + str(i), "ok": True}) for i in range(1000)
        ]
        stats = counts(
            lookups
            + lookups[:5]
            + [
                json.dumps({"ok": False}),
                json.dumps({"ok": True, "query": "company 01069525"}),
            ]
        )
        self.assertEqual(
            stats, {"requests": 1007, "errors": 1, "documents": 1000, "companies": 1}
        )
        call = Mock(side_effect=["run my program", "SUBMIT"])
        execute = Mock(return_value="done")
        end = run(
            "case", call, execute, lambda: (b"{}", stats), self.path, clock=lambda: 0
        )
        self.assertEqual(
            (end["turns"], end["actions"], end["reason"]), (2, 1, "submitted")
        )
        execute.assert_called_once_with("run my program", 180)
        self.assertEqual(end["checkpoints"]["2"]["access"], stats)

    def test_exact_1000(self):
        model = Mock(return_value="one action")
        out = run(
            "case",
            model,
            lambda cmd, limit: "ok",
            lambda: (None, {}),
            self.path,
            clock=lambda: 0,
        )
        self.assertEqual(model.call_count, 1000)
        self.assertEqual(out["actions"], 1000)
        self.assertEqual(out["reason"], "turn_limit")
        self.assertEqual(set(out["checkpoints"]), {"50", "100", "250", "500", "1000"})
        self.assertIn("1 turns", model.call_args.args[0][-1]["content"])

    def test_deadline(self):
        now = [0]

        def action(cmd, seconds):
            self.assertEqual(seconds, 7)
            now[0] += seconds
            raise TimeoutError

        out = run(
            "case",
            lambda *x: "probe",
            action,
            lambda: (None, {}),
            self.path,
            limits=Limits(seconds=7),
            clock=lambda: now[0],
        )
        self.assertEqual(out["turns"], 1)
        self.assertEqual(out["reason"], "wall_limit")

    def test_failure_not_investigation(self):
        out = run(
            "case",
            Mock(side_effect=TimeoutError),
            None,
            lambda: (None, {}),
            self.path,
            clock=lambda: 0,
        )
        self.assertEqual(out["turns"], 0)
        self.assertEqual(out["reason"], "provider_timeout")

    def test_invalid_response_spends_step(self):
        out = run(
            "case",
            Mock(side_effect=["", "SUBMIT"]),
            None,
            lambda: (None, {}),
            self.path,
            clock=lambda: 0,
        )
        self.assertEqual(out["turns"], 2)
        self.assertEqual(out["actions"], 0)

    def test_output_and_snapshots(self):
        self.assertEqual(trim("x", 1), "x")
        self.assertEqual(trim("abcdefgh", 4), "ab\n[output truncated]\ngh")
        with self.assertRaises(Infeasible):
            Limits(steps=0)
        with self.assertRaises(Infeasible):
            Limits(seconds=True)
        capture = Mock(side_effect=[(b"old", {}), (b"new", {})])
        run(
            "case",
            Mock(side_effect=["one", "SUBMIT"]),
            lambda *args: "ok",
            capture,
            self.path,
            limits=Limits(checkpoints=(1, 2)),
        )
        self.assertEqual((self.path / "answer-0001.json").read_bytes(), b"old")
        self.assertEqual((self.path / "answer-0002.json").read_bytes(), b"new")

    def test_holdout_check_precedes_build(self):
        db = create(
            self.path.parent / "source.sqlite",
            Path(__file__).resolve().parents[1] / "data/investigation.json",
        )
        with (
            patch.object(discovery_sweep, "generate") as build,
            self.assertRaises(Infeasible),
        ):
            discovery_sweep.sweep(
                db, [("01069525", "71")], [1], 3, self.path, exclude=["01069525"]
            )
        build.assert_not_called()
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(Path("/usr/bin/sandbox-exec").is_file(), "local macOS runner")
    def test_live_offline_worker(self):
        from threading import Thread

        from examples.turns import run_macos
        from scandalgen.discovery.desk import compile_client, service

        db = create(
            self.path.parent / "source.sqlite",
            Path(__file__).resolve().parents[1] / "data/investigation.json",
        )
        log = self.path.parent / "actions.jsonl"
        with (
            tempfile.TemporaryDirectory(dir="/tmp") as work,
            log.open("x") as stream,
            service(
                db,
                {"start": {"close": "2026-03-31"}, "records": {}},
                Path(work) / "desk.sock",
                stream,
            ) as server,
        ):
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
            thread.start()
            try:
                compile_client(work)
                script = Mock(
                    side_effect=["./docket start", "printf '{}' >answer.json", "SUBMIT"]
                )
                result = run_macos(script, work, log, self.path)
                self.assertEqual(result["turns"], 3)
                self.assertEqual(result["checkpoints"]["3"]["access"]["requests"], 1)
                self.assertEqual((self.path / "answer-0003.json").read_bytes(), b"{}")
            finally:
                server.shutdown()
                thread.join()
