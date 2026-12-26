"""Receipt replay and evidence coverage, including adverse transcript edits."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scandalgen.linkage.desk import Meter
from scandalgen.procurement.audit import audit
from scandalgen.support import Infeasible, encode


def example():
    a = {"id": "a", "amount": "£50"}
    b = {"id": "b", "label": "Résumé 🧾"}
    c = {"id": "c"}
    return {
        "start": {"budget": 12, "confirmation_budget": 1, "close": "2024-04-01"},
        "tray": {"x": [a, b], "y": [b, c]},
        "filing": {"p": {"k": 1}, "q": {"k": 1}},
        "manifest": {"index": {"x": ["a", "b"], "y": ["b", "c"]}},
        "confirm": {"good": {"ok": True}},
    }


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "a log? #.sqlite"
        self.graph = SimpleNamespace(id="snapshot")
        self.view = example()
        self.meter = Meter(self.graph, self.view, self.path)

    def audit(self):
        before = self.path.read_bytes()
        try:
            with patch.object(Meter, "__init__", side_effect=AssertionError):
                return audit(self.graph, self.view, self.path)
        finally:
            self.assertEqual(self.path.read_bytes(), before)

    def edit(self, sql):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(sql)

    def test_empty_and_partial(self):
        self.assertEqual(
            self.audit(),
            {
                "calls": 0,
                "errors": 0,
                "bytes": 0,
                "lines": 0,
                "filings": 0,
                "complete": False,
            },
        )
        for command in ("manifest index", "filing p", "filing p", "filing q"):
            self.meter.response(command)
        self.assertEqual(self.audit()["lines"], 0)
        self.assertEqual(self.audit()["filings"], 2)
        for _ in range(2):
            self.meter.response("tray x")
        self.assertEqual(self.audit()["lines"], 2)
        self.assertFalse(self.audit()["complete"])
        self.meter.response("tray y")
        self.assertTrue(self.audit()["complete"])

    def test_all_trays_still_need_filings(self):
        for command in ("tray y", "tray x", "filing p", "filing unknown"):
            self.meter.response(command)
        self.assertFalse(self.audit()["complete"])
        self.assertEqual(self.audit()["filings"], 1)
        self.meter.response("filing q")
        self.assertTrue(self.audit()["complete"])

    def test_exact_wire_size_at_budget_and_confirmation_errors(self):
        commands = [
            "start",
            "manifest index",
            "unknown",
            "tray x",
            "tray x",
            "filing q",
            "confirm good",
            "confirm good",
            "",
            "tray y",
            "filing p",
            "\ufffd",
        ]
        replies = [self.meter.response(c) for c in commands]
        size = sum(len((encode(r) + "\n").encode("utf-8")) for r in replies)
        self.assertEqual(self.meter.response("start")["error"], "budget exhausted")
        self.assertEqual(
            self.audit(),
            {
                "calls": 12,
                "errors": 4,
                "bytes": size,
                "lines": 3,
                "filings": 2,
                "complete": True,
            },
        )

    def test_failed_confirmation_consumes_allowance(self):
        for command in ("confirm", "confirm good", "start", "confirm bad"):
            self.meter.response(command)
        self.assertEqual(self.audit()["errors"], 3)

    def test_zero_confirmations_and_unrepresentable_commands(self):
        view = example()
        view["start"]["confirmation_budget"] = 0
        path = self.path.with_name("zero")
        meter = Meter(self.graph, view, path)
        meter.response("confirm good")
        meter.response("start")
        self.assertEqual(audit(self.graph, view, path)["errors"], 1)
        # Meter accepts strings directly, but the native server cannot log
        # such a command. Reject even a matching error receipt.
        for command in ("x" * 129, "tray x\ntray y", "é"):
            with self.subTest(command=command):
                self.edit("DELETE FROM calls")
                self.meter.response(command)
                with self.assertRaisesRegex(Infeasible, "command"):
                    self.audit()

    def test_mismatched_case_or_snapshot(self):
        self.meter.response("start")
        altered = deepcopy(self.view)
        altered["tray"]["x"][0]["amount"] = "£51"
        with self.assertRaises(Infeasible):
            audit(self.graph, altered, self.path)
        with self.assertRaises(Infeasible):
            audit(SimpleNamespace(id="another"), self.view, self.path)

    def test_mutations_fail_closed(self):
        self.meter.response("start")
        self.meter.response("tray y")
        self.meter.response("filing p")
        original = self.path.read_bytes()
        for sql in (
            "UPDATE binding SET fingerprint='bogus'",
            "DELETE FROM binding",
            "INSERT INTO binding SELECT 2,fingerprint FROM binding",
            "DROP TABLE calls",
            "UPDATE calls SET command='tray x' WHERE seq=2",
            "UPDATE calls SET command=NULL WHERE seq=1",
            "UPDATE calls SET ok=0 WHERE seq=2",
            "UPDATE calls SET ok=2 WHERE seq=1",
            "UPDATE calls SET reply=NULL WHERE seq=1",
            "UPDATE calls SET reply=(SELECT reply FROM calls WHERE seq=2) WHERE seq=3",
            "DELETE FROM calls WHERE seq=2",
            "UPDATE calls SET seq=0 WHERE seq=1",
            "UPDATE calls SET seq=4 WHERE seq=1",
            "UPDATE calls SET seq=-seq; UPDATE calls SET seq=4+seq",
        ):
            with self.subTest(sql=sql):
                self.path.write_bytes(original)
                self.edit(sql)
                with self.assertRaises(Infeasible):
                    self.audit()

    def test_overrun(self):
        for _ in range(12):
            self.meter.response("start")
        self.edit(
            "INSERT INTO calls SELECT 13,command,ok,reply FROM calls WHERE seq=12"
        )
        with self.assertRaisesRegex(Infeasible, "budget"):
            self.audit()

    def test_missing_or_invalid_database(self):
        other = self.path.with_name("absent")
        with self.assertRaises(Infeasible):
            audit(self.graph, self.view, other)
        self.assertFalse(other.exists())
        other.write_bytes(b"not a database")
        with self.assertRaises(Infeasible):
            audit(self.graph, self.view, other)
