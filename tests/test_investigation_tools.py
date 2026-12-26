"""Operator and investigator integration tests using the same transport as play."""

import contextlib
import io
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from scandalgen.demo import create
from scandalgen.investigation import certify, desk
from scandalgen.investigation.__main__ import main
from scandalgen.investigation.pack import load_json, replay, write
from scandalgen.investigation.reader import serve


class OfflineTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.db = cls.path / "base.sqlite"
        cls.g = create(
            cls.db, Path(__file__).resolve().parents[1] / "data/investigation.json"
        )
        cls.args = ["--db", str(cls.db)]
        cls.folder = cls.path / "case"
        with contextlib.redirect_stdout(io.StringIO()):
            main(
                [
                    *cls.args,
                    "build",
                    "01069525",
                    str(cls.folder),
                    "--recovery",
                    "--books",
                    "1",
                    "--seed",
                    "7",
                    "--variant",
                    "misstatement",
                ]
            )
        cls.reader = str(cls.folder / "reader.json")

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ret = main([*self.args, *args])
        return ret, json.loads(out.getvalue())

    def test_list_build_grade(self):
        _, listing = self.run_cli("list", "--limit", "1")
        self.assertEqual(listing["company"], "01069525")
        answer, _ = certify(replay(self.g, self.folder))
        for verdict, expected in (("misstatement", 0), ("consistent", 1)):
            path = self.path / (verdict + ".json")
            result = self.path / (verdict + ".score")
            write(path, dict(answer, verdict=verdict))
            ret, row = self.run_cli(
                "grade", str(self.folder), str(path), "--save", str(result)
            )
            self.assertEqual(ret, expected)
            self.assertEqual(load_json(result), row)
            self.assertEqual(row["passed"], not expected)
            self.assertEqual(len(row["checks"]), 11)

    def test_serving_stream_with_private_log(self):
        log = str(self.path / "actions.jsonl")
        request = b'{"op":"start"}\n{"op":"open","key":"archives"}\n{"op":"grade"}\n'
        input_buffer = io.TextIOWrapper(io.BytesIO(request))
        output_buffer = io.TextIOWrapper(io.BytesIO())
        with (
            patch.object(sys, "stdin", input_buffer),
            patch.object(sys, "stdout", output_buffer),
        ):
            main([*self.args, "serve", self.reader, "--log", log])
        replies = [
            json.loads(row) for row in output_buffer.buffer.getvalue().splitlines()
        ]
        self.assertIn("archives", replies[0]["result"]["documents"])
        self.assertIn("opening_fee", replies[1]["result"])
        self.assertIn("error", replies[2])
        self.assertEqual(
            [json.loads(line)["ok"] for line in Path(log).read_text().splitlines()],
            [True, True, False],
        )
        with self.assertRaises(FileExistsError):
            main([*self.args, "serve", self.reader, "--log", log])

    def test_no_log_or_deadline(self):
        with patch("scandalgen.investigation.__main__.serve") as run:
            main([*self.args, "serve", self.reader])
            run.assert_called_once_with(str(self.db), Path(self.reader), None)

    @unittest.skipUnless(
        hasattr(socket, "AF_UNIX") and os.name == "posix", "Unix socket"
    )
    def test_real_standalone_client(self):
        # Let serve handle two real socket requests and exit without a long-running process.
        ready = threading.Event()

        def two(server):
            server.timeout = 4
            ready.set()
            server.handle_request()
            server.handle_request()

        with tempfile.TemporaryDirectory(dir="/tmp") as work:
            sock = Path(work) / "desk.sock"
            with (
                patch("socketserver.UnixStreamServer.serve_forever", two),
                patch.object(desk, "__file__", str(Path(work) / "desk.py")),
            ):
                thread = threading.Thread(
                    target=serve, args=(self.db, self.reader, sock)
                )
                thread.start()
                self.assertTrue(ready.wait(6))
                self.assertIn("terms", desk.ask("list"))
                with self.assertRaises(ValueError):
                    desk.ask("open", "../private.json")
                thread.join(6)
                self.assertFalse(thread.is_alive())
                self.assertFalse(sock.exists())
