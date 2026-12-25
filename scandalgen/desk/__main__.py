"""Command line for the desk. It contacts no network. Only a model you name yourself could."""

import argparse
import sys

from ..api import VARIANTS
from ..cli import provider_at
from ..dummy import STRATEGIES, Dummy
from ..graph import Graph
from ..model import encode
from .cases import QUESTIONS, eligible, generate
from .families import BUILDERS
from .report import evaluate, table
from .session import serve


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m scandalgen.desk")
    parser.add_argument("--db", default="private/uk.sqlite")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the five use cases and the companies that can host them")
    p = sub.add_parser("play", help="one case as JSON lines. The result goes to stderr")
    p.add_argument("company")
    p.add_argument("use_case", choices=BUILDERS)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--version", choices=VARIANTS, default="misstatement")
    p = sub.add_parser("evaluate", help="run a model over many cases and report the rates")
    p.add_argument(
        "--agent",
        default="careful",
        help=f"dummy strategy ({', '.join(STRATEGIES)}) or trusted package.module:function",
    )
    p.add_argument("--use-case", choices=BUILDERS)
    p.add_argument("--companies", type=int, default=3, help="at most this many per use case")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--json", action="store_true", help="print every result, for the operator only")
    a = parser.parse_args(argv)
    graph = Graph(a.db)
    if a.cmd == "list":
        for i, (use_case, question) in enumerate(QUESTIONS.items(), 1):
            where = "measured across the other four"
            if use_case in BUILDERS:
                where = f"{use_case}, companies in this database: {len(eligible(graph, use_case))}"
            print(f"{i}. {question:<48} {where}")
        return 0
    if a.cmd == "play":
        case = generate(graph, a.company, a.use_case, seed=a.seed).cases[a.version]
        print(encode(serve(case, sys.stdin, sys.stdout)), file=sys.stderr)
        return 0
    model = provider_at(a.agent) if ":" in a.agent else Dummy(a.agent)
    report = evaluate(
        [
            generate(graph, company, use_case, seed=seed)
            for use_case in ([a.use_case] if a.use_case else BUILDERS)
            for company in eligible(graph, use_case, a.companies)
            for seed in range(1, a.seeds + 1)
        ],
        model,
    )
    print(encode(report) if a.json else table(report))
    return 0


def entry():
    sys.stdin.reconfigure(encoding="utf-8-sig")  # also reads files with a byte-order mark
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        return main()
    except (OSError, ValueError, KeyError) as exc:
        print(encode({"error": type(exc).__name__, "reason": str(exc)[:300]}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(entry())
