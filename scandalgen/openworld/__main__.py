"""Build, serve or score a private Level 3 investigation."""

import argparse
import gzip
import json
from pathlib import Path

from ..dossier.context import build
from ..graph import Graph
from ..investigation.pack import load_json, write
from ..linkage.desk import Meter, compile_client, server
from ..support import encode, guard
from .grade import grade
from .harness import restore, seal
from .reader import Reader


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="private/uk.sqlite")
    sub = parser.add_subparsers(dest="op", required=True)
    make = sub.add_parser("build")
    make.add_argument("context", type=Path)
    make.add_argument("plan", type=Path)
    make.add_argument("out", type=Path)
    make.add_argument("--budget", type=int, default=250)
    make.add_argument("--pools", type=int, default=36)
    make.add_argument("--review", type=int, default=8)
    sub.add_parser("client").add_argument("work", type=Path)
    launch = sub.add_parser("serve")
    launch.add_argument("case", type=Path)
    launch.add_argument("work", type=Path)
    mark = sub.add_parser("grade")
    mark.add_argument("case", type=Path)
    mark.add_argument("answer", type=Path)
    mark.add_argument("--save", type=Path)
    args = parser.parse_args(argv)
    if args.op == "client":
        print(compile_client(args.work, open_world=True))
        return 0
    graph = Graph(args.db)
    if args.op == "build":
        plan = load_json(args.plan)
        if args.context.is_dir():
            context = build(graph, args.context, plan["close"])
        else:
            with gzip.open(args.context) as stream:
                context = json.load(stream)
        reports = seal(
            graph,
            context,
            plan,
            args.out,
            count=args.pools,
            review=args.review,
            budget=args.budget,
        )
        print(encode(reports))
        return 0
    view, truth = restore(graph, args.case)
    log = args.case / "receipts.sqlite"
    if args.op == "grade":
        report = grade(graph, view, truth, log, load_json(args.answer))
        if args.save:
            write(args.save, report)
        print(encode(report))
        return int(not report["passed"])
    work = args.work.resolve()
    root = args.case.parent.resolve()
    guard(
        not work.is_relative_to(root)
        and not root.is_relative_to(work)
        and not graph.path.is_relative_to(work),
        "separate operator and worker",
    )
    channel = work / "desk.sock"
    with server(Meter(graph, view, log, reader=Reader(graph, view)), channel) as host:
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            channel.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
