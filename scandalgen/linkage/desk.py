"""Budget is a durable count at the evidence boundary, independent of client lifetime."""

import json
import os
import re
import socketserver
import sqlite3
import subprocess
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Thread

from ..graph import NOTICE
from ..investigation.resolve import Registry, digest
from ..support import encode, guard


def compile_client(folder, *, open_world=False):
    dest = Path(folder) / "docket"
    guard(not dest.exists(), "client already exists")
    subprocess.run(
        [
            "cc",
            "-std=c11",
            *(["-DOPEN_WORLD"] if open_world else []),
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O2",
            str(Path(__file__).with_name("docket.c")),
            "-o",
            str(dest),
        ],
        check=True,
    )
    return dest


class Reader:
    def __init__(self, graph, view):
        self.view = view
        self.registry = Registry(graph, view["start"]["close"])

    def ask(self, op, key=None):
        if op == "start" and key is None:
            return self.view["start"]
        if op == "company" and key and re.fullmatch("[A-Z0-9]{8}", key):
            return self.registry.page(key)
        if op in ("book", "advice", "tray", "terms", "manifest", "filing", "confirm"):
            return self.view[op][key]
        raise ValueError("invalid operation")


class Meter:
    def __init__(self, graph, view, path, *, reader=None):
        self.path = path
        self.limit = view["start"]["budget"]
        self.confirm_limit = view["start"]["confirmation_budget"]
        self.reader = reader if reader is not None else Reader(graph, view)
        identity = digest([graph.id, view])
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS binding(id INTEGER PRIMARY KEY, fingerprint TEXT)"
            )
            db.execute("INSERT OR IGNORE INTO binding VALUES(1, ?)", (identity,))
            guard(
                db.execute("SELECT fingerprint FROM binding WHERE id=1").fetchone()
                == (identity,),
                "wrong session",
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS calls(seq INTEGER PRIMARY KEY, command TEXT, ok INT, reply TEXT)"
            )

    def response(self, line):
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            used = db.execute("SELECT COUNT(*) FROM calls").fetchone()[0]
            receipt = {"notice": NOTICE, "remaining": max(0, self.limit - used - 1)}
            left = (
                self.confirm_limit
                - db.execute(
                    "SELECT count(*) FROM calls WHERE command='confirm' OR substr(command,1,8)='confirm '"
                ).fetchone()[0]
            )
            receipt["confirmations_left"] = max(0, left)
            if used >= self.limit:
                return {**receipt, "error": "budget exhausted"}
            try:
                op, sep, key = line.partition(" ")
                if op == "confirm":
                    receipt["confirmations_left"] = max(0, left - 1)
                    guard(left > 0, "confirmation limit")
                result = self.reader.ask(op, key if sep else None)
                receipt["result"] = result
            except (TypeError, ValueError, LookupError):
                receipt["error"] = "unknown exact reference or command"
            db.execute(
                "INSERT INTO calls VALUES(?,?,?,?)",
                (used + 1, line, "result" in receipt, digest(receipt)),
            )
            return receipt


def server(meter, channel):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            while data := self.rfile.readline(130):
                too_long = len(data) > 129
                while data and not data.endswith(b"\n"):
                    data = self.rfile.readline(130)
                    too_long = True
                line = "" if too_long else data[:-1].decode("ascii", "replace")
                response = meter.response(line)
                try:
                    self.wfile.write((encode(response) + "\n").encode())
                except OSError:
                    return

    class Host(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    host = Host(str(channel), Handler)
    os.chmod(channel, 0o600)
    return host


@contextmanager
def client(graph, view, folder, log, *, reader=None):
    program = compile_client(folder, open_world=reader is not None)
    meter = Meter(graph, view, log, reader=reader)
    with server(meter, folder / "desk.sock") as host:
        thread = Thread(target=host.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        try:
            with subprocess.Popen(
                [str(program), "stream"],
                cwd=folder,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            ) as p:

                def request(command):
                    p.stdin.write(command + "\n")
                    p.stdin.flush()
                    return json.loads(p.stdout.readline())

                try:
                    yield request
                finally:
                    p.stdin.close()
        finally:
            host.shutdown()
            thread.join()
            (folder / "desk.sock").unlink(missing_ok=True)
