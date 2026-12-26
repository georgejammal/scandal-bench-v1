"""Replay a closed evidence session and report retrieval separately from solution quality."""

import argparse
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from scandalgen import Graph
from scandalgen.investigation.pack import write
from scandalgen.investigation.resolve import digest
from scandalgen.linkage.desk import Meter
from scandalgen.linkage.harness import verify_view
from scandalgen.support import encode, guard


def audit(graph, folder):
    view = verify_view(graph, folder)
    path = (folder / "receipts.sqlite").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        binding = db.execute("SELECT fingerprint FROM binding WHERE id=1").fetchone()
        guard(binding == (digest([graph.id, view]),), "different session")
        rows = db.execute(
            "SELECT seq,command,ok,reply FROM calls ORDER BY seq"
        ).fetchall()
    limit = view["start"]["budget"]
    guard(len(rows) <= limit, "overspent")
    calls = Counter()
    hits = defaultdict(set)
    logs = set()
    size = 0
    with TemporaryDirectory() as tmp:
        meter = Meter(graph, view, Path(tmp) / "audit.sqlite")
        for i, (seq, line, ok, expected) in enumerate(rows, 1):
            receipt = meter.response(line)
            guard(
                i == seq
                and ok == int("result" in receipt)
                and expected == digest(receipt),
                "receipt mismatch",
            )
            size += len(encode(receipt).encode("utf8")) + 1
            op = line.partition(" ")[0] if ok else "miss"
            calls[op] += 1
            if ok:
                hits[op].add(line)
            if op == "tray":
                logs.update(log["citation"] for log in receipt["result"])
    all_logs = {log["citation"] for page in view["tray"].values() for log in page}
    return {
        "charged": len(rows),
        "remaining": limit - len(rows),
        "budget": limit,
        "calls": dict(calls),
        "distinct_hits": {op: len(lines) for op, lines in hits.items()},
        "logs_seen": len(logs),
        "logs_total": len(all_logs),
        "receipt_bytes": size,
        "transcript_fingerprint": digest(rows),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    result = audit(Graph(args.db), args.folder)
    if args.save:
        write(args.save, result)
    print(encode(result))
