"""Operator commands. Only the compiled client is distributed to the investigator."""

import argparse
import sys
from pathlib import Path

from ..graph import Graph
from ..investigation.pack import load_json, write
from ..support import encode
from .audit import score
from .build import ARMS, FAMILIES
from .desk import compile_client, serve
from .harness import replay, seal


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="private/uk.sqlite")
    cmd = ap.add_subparsers(dest="action", required=True)
    b = cmd.add_parser("build")
    b.add_argument("company")
    b.add_argument("path", type=Path)
    b.add_argument("--variant", choices=ARMS)
    b.add_argument("--family", choices=FAMILIES, default="mandate")
    b.add_argument("--sector", action="append", default=[])
    b.add_argument("--span", type=int, default=4)
    b.add_argument("--depth", type=int, default=2)
    b.add_argument("--seed", type=int)
    c = cmd.add_parser("client")
    c.add_argument("work", type=Path)
    s = cmd.add_parser("serve")
    s.add_argument("path", type=Path)
    s.add_argument("work", type=Path)
    s.add_argument("log", type=Path)
    g = cmd.add_parser("grade")
    g.add_argument("path", type=Path)
    g.add_argument("answer", type=Path)
    g.add_argument("--save", type=Path)
    args = ap.parse_args(argv)
    if args.action == "client":
        print(compile_client(args.work))
    elif args.action == "serve":
        serve(args.db, args.path, args.work, args.log)
    elif args.action == "build":
        print(
            seal(
                Graph(args.db),
                args.path,
                args.company,
                family=args.family,
                seed=args.seed,
                span=args.span,
                depth=args.depth,
                sectors=args.sector,
                variant=args.variant,
            )
        )
    else:
        result = score(*replay(Graph(args.db), args.path), load_json(args.answer))
        if args.save:
            write(args.save, result)
        print(encode(result))
        return 0 if result["passed"] else 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)
