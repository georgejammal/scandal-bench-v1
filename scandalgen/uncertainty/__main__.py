"""Operator entry point. Deploy the compiled docket alone in the investigator workspace."""

import argparse
from pathlib import Path

from ..discovery.build import ARMS, FAMILIES
from ..graph import Graph
from ..investigation.pack import load_json, write
from ..linkage.desk import Meter, compile_client, server
from ..support import encode, guard
from .harness import replay, seal, verify_view


def serve(graph, path, work):
    guard(
        path.resolve() != work.resolve()
        and work.resolve() not in path.resolve().parents,
        "session must be outside investigator workspace",
    )
    meter = Meter(graph, verify_view(graph, path), path / "receipts.sqlite")
    channel = work / "desk.sock"
    with server(meter, channel) as host:
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            channel.unlink(missing_ok=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    commands = p.add_subparsers(dest="action", required=True)
    build = commands.add_parser("build")
    build.add_argument("company")
    build.add_argument("path", type=Path)
    build.add_argument("--variant", choices=ARMS, default="misstatement")
    build.add_argument("--family", choices=FAMILIES, default="mandate")
    build.add_argument("--sector", action="append", default=[])
    build.add_argument("--span", type=int, default=5)
    build.add_argument("--depth", type=int, default=2)
    build.add_argument("--seed", type=int)
    build.add_argument("--width", type=int, default=4)
    build.add_argument("--lower", type=int, default=8)
    build.add_argument("--upper", type=int, default=48)
    build.add_argument("--mode", choices=["live", "stable"], default="live")
    commands.add_parser("client").add_argument("work", type=Path)
    run = commands.add_parser("serve")
    run.add_argument("path", type=Path)
    run.add_argument("work", type=Path)
    score = commands.add_parser("grade")
    score.add_argument("path", type=Path)
    score.add_argument("answer", type=Path)
    score.add_argument("--save", type=Path)
    a = p.parse_args(argv)
    if a.action == "client":
        print(compile_client(a.work))
    elif a.action == "serve":
        serve(Graph(a.db), a.path, a.work)
    elif a.action == "build":
        print(
            seal(
                Graph(a.db),
                a.path,
                a.company,
                family=a.family,
                variant=a.variant,
                span=a.span,
                width=a.width,
                lower=a.lower,
                upper=a.upper,
                mode=a.mode,
                depth=a.depth,
                seed=a.seed,
                sectors=a.sector,
            )
        )
    else:
        result = replay(Graph(a.db), a.path, load_json(a.answer))
        if a.save:
            write(a.save, result)
        print(encode(result))
        return int(not result["passed"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
