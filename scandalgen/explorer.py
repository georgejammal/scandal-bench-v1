"""Bounded JSON-lines interface. The runner provides only one view and the read-only DB."""

import json
from itertools import islice

from .graph import NOTICE
from .support import encode, guard


def serve(graph, incoming, outgoing, budget=80):
    def send(obj):
        outgoing.write(encode(obj) + "\n")
        outgoing.flush()

    send(dict(notice=NOTICE, root=graph.view["root"], snapshot=graph.date, remaining=budget))
    for i, line in enumerate(islice(incoming, budget), 1):
        try:
            guard(len(line) <= 4096, "oversized")
            q = json.loads(line)
            guard(isinstance(q, dict) and set(q) <= {"op", "id", "offset"}, "request")
            op = q["op"]
            key = q["id"]
            guard(isinstance(key, str) and len(key) <= 200, "id")
            if op == "resolve":
                data = "C:" + graph.resolve(key)["number"]
            elif op == "node":
                data = graph.node(key)
            elif op == "edges":
                start = q.get("offset", 0)
                guard(type(start) is int and 0 <= start <= 100000, "offset")
                data = list(islice(graph.edges(key), start, start + 50))
            else:
                raise ValueError("op")
            send(dict(result=data, remaining=budget - i))
        except (KeyError, ValueError, TypeError, RecursionError):
            send(dict(error="unsupported request or unavailable identifier", remaining=budget - i))


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from .cli import use_utf8
    from .graph import Graph

    use_utf8()
    db, view = sys.argv[1:]
    serve(Graph(db, json.loads(Path(view).read_text(encoding="utf-8"))), sys.stdin, sys.stdout)
