"""Verify committed desk calls against a trusted case and count returned evidence.

This checks consistency, not authorship. The operator must retain the log.
The meter stores unkeyed receipt digests, and does not log requests refused
after exhaustion. A valid prefix alone cannot prove that no tail was removed.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from ..graph import NOTICE
from ..investigation.resolve import digest
from ..linkage.desk import Reader
from ..support import Infeasible, encode, guard


def _entries(log, fingerprint, budget):
    """Read one consistent snapshot without running the meter's initializers."""
    try:
        uri = Path(log).absolute().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            guard(
                db.execute(
                    "SELECT name FROM sqlite_schema WHERE type='table' "
                    "AND name IN ('binding','calls') ORDER BY name"
                ).fetchall()
                == [("binding",), ("calls",)],
                "invalid transcript tables",
            )
            guard(
                db.execute("SELECT id, fingerprint FROM binding").fetchmany(2)
                == [(1, fingerprint)],
                "wrong transcript binding",
            )
            rows = db.execute(
                "SELECT seq, command, ok, reply FROM calls ORDER BY seq"
            ).fetchmany(budget + 1)
            guard(len(rows) <= budget, "transcript exceeds budget")
            return rows
    except (sqlite3.Error, OSError) as exc:
        raise Infeasible("unreadable transcript") from exc


def audit(
    graph, view, log: Path, *, include_replies=False, include_commands=False, reader=None
) -> dict:
    """Replay the native receipt rules without issuing or charging any calls."""
    start = view["start"]
    budget, confirms = start["budget"], start["confirmation_budget"]
    guard(
        all(type(x) is int and x >= 0 for x in (budget, confirms)),
        "invalid transcript limits",
    )
    rows = _entries(log, digest([graph.id, view]), budget)
    if reader is None:
        reader = Reader(graph, view)
    required = {item["id"] for tray in view.get("tray", {}).values() for item in tray}
    lines, filings = set(), set()
    replies = {}
    commands = []
    errors = size = 0
    for position, (seq, command, ok, reply) in enumerate(rows, 1):
        guard(type(seq) is int and seq == position, "invalid transcript order")
        # The server substitutes an empty command for an oversized line and
        # decodes invalid ASCII bytes individually as replacement characters.
        guard(
            type(command) is str
            and len(command) <= 128
            and "\n" not in command
            and command.replace("\ufffd", "?").isascii(),
            "invalid transcript command",
        )
        op, sep, key = command.partition(" ")
        if op == "confirm":
            confirms -= 1
        receipt = {
            "notice": NOTICE,
            "remaining": budget - seq,
            "confirmations_left": max(0, confirms),
        }
        try:
            if op == "confirm" and confirms < 0:
                raise ValueError("confirmation limit")
            result = reader.ask(op, key if sep else None)
        except (TypeError, ValueError, LookupError):
            receipt["error"] = "unknown exact reference or command"
            errors += 1
        else:
            commands.append(command)
            receipt["result"] = result
            if op == "tray":
                lines.update(item["id"] for item in result)
            elif op == "confirm":
                replies[key] = result
            elif op == "filing":
                filings.add(key)
        guard(
            type(ok) is int
            and ok == int("result" in receipt)
            and reply == digest(receipt),
            "invalid transcript receipt",
        )
        size += len(encode(receipt).encode("utf-8")) + 1
    return {
        **({"commands": commands} if include_commands else {}),
        **({"confirmed": replies} if include_replies else {}),
        "calls": len(rows),
        "errors": errors,
        "bytes": size,
        "lines": len(lines),
        "filings": len(filings),
        "complete": lines == required and filings == view.get("filing", {}).keys(),
    }
