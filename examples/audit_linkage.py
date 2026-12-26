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
from scandalgen.linkage.clearance import worlds
from scandalgen.linkage.desk import Meter
from scandalgen.linkage.harness import verify_view
from scandalgen.support import encode, guard


def audit(graph, folder, *, uncertain=False, attested=False):
    if attested:
        from scandalgen.attestation.harness import verify_view as verify_signed

        view = verify_signed(graph, folder)
    elif uncertain:
        from scandalgen.uncertainty.harness import verify_view as verify_uncertain

        view = verify_uncertain(graph, folder)
    else:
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
    confirmations = {}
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
            if op == "confirm":
                confirmations[line.split()[1]] = receipt["result"]
            if op == "tray":
                logs.update(log["citation"] for log in receipt["result"])
    all_logs = {log["citation"] for page in view["tray"].values() for log in page}
    resolved = 0
    for week, manifest in view["manifest"].items():
        if "manifest " + week not in hits.get("manifest", ()):
            continue
        known = {
            p["code"]: confirmations[p["code"]]
            for lot in manifest["lots"]
            for p in lot
            if p["code"] in confirmations
        }
        feasible = [
            row
            for row in worlds(manifest)
            if all((code in row) == accepted for code, accepted in known.items())
        ]
        guard(feasible, "conflicting bank confirmations")
        resolved += int(len(feasible) == 1)
    accepted = {code for code, valid in view["confirm"].items() if valid}
    opened = {line.split()[1] for line in hits.get("filing", ())}
    return {
        "weeks_resolved": resolved,
        "weeks_total": len(view["manifest"]),
        "files_required": len(accepted),
        "accepted_opened": len(accepted & opened),
        "superseded_opened": len(opened - accepted),
        "confirmation_cap": view["start"]["confirmation_budget"],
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
    protocol = parser.add_mutually_exclusive_group()
    protocol.add_argument("--uncertain", action="store_true")
    protocol.add_argument("--attested", action="store_true")
    args = parser.parse_args()
    result = audit(
        Graph(args.db), args.folder, uncertain=args.uncertain, attested=args.attested
    )
    if args.save:
        write(args.save, result)
    print(encode(result))
