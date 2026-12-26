"""Run a register-based simulated resale review using the existing compiled docket."""

import argparse
from pathlib import Path

from ..graph import Graph
from ..investigation.pack import load_json, write
from ..linkage.desk import Meter, compile_client, server
from ..support import encode, guard
from .context import build, stats
from .harness import judge, seal, verify_view


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="private/uk.sqlite")
    commands = parser.add_subparsers(dest="action", required=True)
    for command in ("inspect", "build"):
        p = commands.add_parser(command)
        p.add_argument("folder", type=Path)
        p.add_argument("plan", type=Path)
        if command == "build":
            p.add_argument("out", type=Path)
            p.add_argument(
                "--attempts",
                type=int,
                default=1,
                help="Try up to N consecutive seeds on the same companies and source records.",
            )
    commands.add_parser("client").add_argument("work", type=Path)
    serve = commands.add_parser("serve")
    serve.add_argument("case", type=Path)
    serve.add_argument("work", type=Path)
    grade = commands.add_parser("grade")
    grade.add_argument("case", type=Path)
    grade.add_argument("answer", type=Path)
    grade.add_argument("--save", type=Path)
    a = parser.parse_args(argv)
    if a.action == "client":
        print(compile_client(a.work))
        return 0
    g = Graph(a.db)
    if a.action in {"inspect", "build"}:
        plan = load_json(a.plan)
        context = build(g, a.folder, plan["close"])
        report = (
            stats(context)
            if a.action == "inspect"
            else seal(g, context, plan, a.out, attempts=a.attempts)
        )
        print(encode(report))
        return 0
    v = verify_view(g, a.case)
    log = a.case / "receipts.sqlite"
    if a.action == "grade":
        report = judge(g, v, log, load_json(a.answer))
        if a.save:
            write(a.save, report)
        print(encode(report))
        return int(not report["passed"])
    work = a.work.resolve()
    private = a.case.resolve().parent
    guard(
        not private.is_relative_to(work) and not work.is_relative_to(private),
        "isolate private sessions",
    )
    channel = work / "desk.sock"
    with server(Meter(g, v, log), channel) as host:
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            channel.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
