"""Operator commands. Only the reader protocol goes to an investigator."""

import argparse
import os
import sys
from pathlib import Path

from .. import Graph
from ..support import encode
from .audit import grade
from .build import VARIANTS
from .pack import load_json, replay, seal, write
from .reader import serve
from .resolve import eligible


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m scandalgen.investigation")
    parser.add_argument("--db", default="private/uk.sqlite")
    cmd = parser.add_subparsers(dest="cmd", required=True)
    for name in ("list", "build"):
        p = cmd.add_parser(name)
        p.add_argument("--depth", type=int, default=1)
        p.add_argument("--books", type=int, choices=(1, 2, 3), default=2)
        p.add_argument("--sector", action="append", default=[])
        if name == "list":
            p.add_argument("--limit", type=int, default=3)
            p.add_argument("--seed", type=int, default=1)
        else:
            p.add_argument("company")
            p.add_argument("directory", type=Path)
            p.add_argument("--seed", type=int)
            p.add_argument("--variant", choices=VARIANTS)
            p.add_argument("--policy", default="facility")
            p.add_argument(
                "--recovery",
                action="store_true",
                help="require a minimum-cost plan for follow-up evidence",
            )
    p = cmd.add_parser("serve")
    p.add_argument("reader", type=Path)
    p.add_argument("--socket", type=Path)
    p.add_argument("--log", type=Path)
    p = cmd.add_parser("grade")
    p.add_argument("directory", type=Path)
    p.add_argument("answer", type=Path)
    p.add_argument("--save", type=Path)
    a = parser.parse_args(argv)
    if a.cmd == "serve":
        if a.log:
            with os.fdopen(
                os.open(a.log, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                "w",
                encoding="utf-8",
            ) as log:
                serve(a.db, a.reader, a.socket, log)
        else:
            serve(a.db, a.reader, a.socket)
        return
    g = Graph(a.db)
    if a.cmd == "list":
        for row in eligible(g, a.seed, a.books * 3, a.depth, a.limit, a.sector):
            print(encode(row), flush=True)
    if a.cmd == "build":
        policy = a.policy.split(",") if "," in a.policy else a.policy
        print(
            encode(
                {
                    "digest": seal(
                        g,
                        a.directory,
                        a.company,
                        policy,
                        seed=a.seed,
                        variant=a.variant,
                        books=a.books,
                        depth=a.depth,
                        sectors=a.sector,
                        recovery=a.recovery,
                    )
                }
            )
        )
    if a.cmd == "grade":
        result = grade(replay(g, a.directory), load_json(a.answer))
        if a.save:
            write(a.save, result)
        print(encode(result))
        return 0 if result["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, RecursionError) as exc:
        print(encode({"error": str(exc)}), file=sys.stderr)
        raise SystemExit(2)
