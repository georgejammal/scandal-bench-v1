"""Answer-free local investigation protocol. No writes to the source or access to the grader."""

import json
import os
import socketserver
from pathlib import Path

from ..graph import NOTICE, Graph
from ..support import encode, guard
from .brief import BRIEF, HELP, RECOVERY_BRIEF
from .resolve import Registry


class Reader:
    def __init__(self, graph, docs, view):
        self.docs = docs
        self.registry = Registry(graph, docs["terms"]["close"])
        self.graph = graph.apply(view)
        roster = [docs["terms"]["seller"], *docs["terms"]["buyers"]]
        pages = self.registry.project(roster)
        self.controls = {r["id"]: r for p in pages.values() for r in p["controls"]}

    def dispatch(self, op, key):
        guard(
            op in HELP and isinstance(key, str) and len(key) <= 500,
            "use an operation from start and a short string key",
        )
        guard(
            bool(key) == (op not in ("start", "list")),
            "check the key for this operation",
        )
        if op == "start":
            return {
                "brief": RECOVERY_BRIEF if "archives" in self.docs else BRIEF,
                "operations": HELP,
                "documents": sorted(self.docs),
            }
        if op == "list":
            return sorted(self.docs)
        if op == "open":
            return self.docs[key]
        if op == "search":
            with self.graph.connect() as db:
                return [
                    x[0]
                    for x in db.execute(
                        "SELECT number FROM company WHERE name=? COLLATE NOCASE ORDER BY number LIMIT 50",
                        (key.upper(),),
                    )
                ]
        if op == "company":
            page = self.registry.page(key)
            self.controls.update({x["id"]: x for x in page["controls"]})
            return page
        if op == "node":
            return self.controls[key] if key.startswith("P:") else self.graph.node(key)
        self.graph.node(key)
        return list(self.graph.edges(key))

    def query(self, arg):
        try:
            guard(
                isinstance(arg, dict) and set(arg) in ({"op"}, {"op", "key"}),
                "invalid request",
            )
            return {
                "notice": NOTICE,
                "result": self.dispatch(arg["op"], arg.get("key", "")),
            }
        except (ValueError, LookupError, TypeError, UnicodeError):
            return {"notice": NOTICE, "error": "unknown operation or key, see start"}


def stream(reader, source, sink, log=None):
    for line in source:
        try:
            arg = json.loads(line)
            encode(arg).encode("utf-8")
            answer = reader.query(arg)
        except (ValueError, RecursionError):
            arg, answer = (
                {},
                {"notice": NOTICE, "error": "send one JSON request per line"},
            )
        if log is not None:
            log.write(
                encode(
                    {
                        "request": arg if "result" in answer else None,
                        "ok": "result" in answer,
                    }
                )
                + "\n"
            )
            log.flush()
        sink.write((encode(answer) + "\n").encode())
        sink.flush()


def serve(db, view, channel=None, audit=None):
    graph = Graph(db)
    public = json.loads(Path(view).read_text(encoding="utf-8"))
    reader = Reader(graph, public["docs"], public["view"])
    if not channel:
        import sys

        return stream(reader, sys.stdin.buffer, sys.stdout.buffer, audit)

    class Handle(socketserver.StreamRequestHandler):
        def handle(self):
            stream(reader, self.rfile, self.wfile, audit)

    # Local unix socket, no TCP listener. A single connection processes one batch.
    with socketserver.UnixStreamServer(str(channel), Handle) as server:
        os.chmod(channel, 0o600)
        try:
            server.serve_forever()
        finally:
            Path(channel).unlink(missing_ok=True)


if __name__ == "__main__":
    import sys

    serve(*sys.argv[1:])
