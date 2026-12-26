"""Read-only local service. Only point reads, no listing, templates, grading or export."""

import json
import os
import re
import socketserver
import subprocess
from pathlib import Path
from threading import Lock

from ..graph import NOTICE, Graph
from ..investigation.resolve import Registry
from ..support import encode, guard

READ = re.compile(r"read (D:[0-9a-f]{20})")
COMPANY = re.compile(r"company ([A-Z0-9]{8})")


def compile_client(directory):
    destination = Path(directory) / "docket"
    guard(not destination.exists(), "destination exists")
    subprocess.run(
        [
            "cc",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O2",
            str(Path(__file__).with_name("docket.c")),
            "-o",
            str(destination),
        ],
        check=True,
    )
    return destination


class Desk:
    def __init__(self, graph, view):
        self.view = view
        self.reg = Registry(graph, view["start"]["close"])

    def query(self, line):
        if line == "start":
            return self.view["start"]
        hit = READ.fullmatch(line)
        if hit:
            return self.view["records"][hit[1]]
        hit = COMPANY.fullmatch(line)
        if hit:
            return self.reg.page(hit[1])
        raise ValueError("expected a point lookup")

    def response(self, line):
        try:
            return {"notice": NOTICE, "result": self.query(line)}
        except (LookupError, TypeError, ValueError):
            return {"notice": NOTICE, "error": "unknown exact reference or command"}

    def ask(self, op, key=None):
        msg = self.response(op if key is None else op + " " + key)
        guard("result" in msg, "unreachable evidence")
        return json.loads(encode(msg["result"]))


def service(graph, view, channel, log):
    desk = Desk(graph, view)
    lock = Lock()

    class Handle(socketserver.StreamRequestHandler):
        def handle(self):
            for data in self.rfile:
                line = (
                    data.removesuffix(b"\n").decode("ascii", "replace")
                    if len(data) <= 129
                    else ""
                )
                with lock:
                    response = desk.response(line)
                    ok = "result" in response
                    log.write(encode({"query": line if ok else None, "ok": ok}) + "\n")
                    log.flush()
                self.wfile.write((encode(response) + "\n").encode())

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    server = Server(str(channel), Handle)
    os.chmod(channel, 0o600)
    return server


def serve(db, path, folder, log):
    view = json.loads((path / "reader.json").read_text(encoding="utf-8"))
    channel = folder / "desk.sock"
    with (
        log.open("x", encoding="utf-8") as audit,
        service(Graph(db), view, channel, audit) as server,
    ):
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            channel.unlink(missing_ok=True)
