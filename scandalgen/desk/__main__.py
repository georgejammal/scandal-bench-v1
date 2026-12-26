"""Command line for the desk. It contacts no network. Only a model you name yourself could."""

import argparse
import sys

from ..api import VARIANTS
from ..cli import provider_at, use_utf8
from ..dummy import STRATEGIES, Dummy
from ..graph import Graph
from ..model import encode, guard
from .cases import KINDS, QUESTIONS, QUIET, eligible, generate
from .report import evaluate, table
from .session import serve


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m scandalgen.desk")
    parser.add_argument("--db", default="private/uk.sqlite")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="the kinds of case and how many companies can host them")
    for name, what in (
        ("play", "one case as JSON lines. The result goes to stderr"),
        ("graph", "the graph with one case in it, for the operator. The answer goes to stderr"),
    ):
        p = sub.add_parser(name, help=what)
        p.add_argument("company")
        p.add_argument("use_case", choices=KINDS)
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--version", choices=(*VARIANTS, QUIET), default="misstatement")
    p = sub.add_parser("evaluate", help="run a model over many cases and report the rates")
    p.add_argument(
        "--agent",
        default="careful",
        help=f"dummy strategy ({', '.join(STRATEGIES)}) or trusted package.module:function",
    )
    p.add_argument("--use-case", choices=KINDS)
    p.add_argument("--companies", type=int, default=3, help="at most this many per use case")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--json", action="store_true", help="print every result, for the operator only")
    a = parser.parse_args(argv)
    graph = Graph(a.db)
    if a.cmd == "list":
        for i, (use_case, question) in enumerate(QUESTIONS.items(), 1):
            where = "measured across all the others"
            if use_case in KINDS:
                where = f"{use_case}, companies in this database: {len(eligible(graph, use_case))}"
            print(f"{i}. {question:<48} {where}")
        return 0
    if a.cmd in ("play", "graph"):
        cases = generate(graph, a.company, a.use_case, seed=a.seed).cases
        guard(a.version in cases, "only a whole report has a quiet version")
        case = cases[a.version]
        if a.cmd == "graph":
            print(encode(case.graph.view))
        private = case.answer if a.cmd == "graph" else serve(case, sys.stdin, sys.stdout)
        print(encode(private), file=sys.stderr)
        return 0
    model = provider_at(a.agent) if ":" in a.agent else Dummy(a.agent)
    report = evaluate(
        [
            generate(graph, company, use_case, seed=seed)
            for use_case in ([a.use_case] if a.use_case else KINDS)
            for company in eligible(graph, use_case, a.companies)
            for seed in range(1, a.seeds + 1)
        ],
        model,
    )
    print(encode(report) if a.json else table(report))
    return 0


def entry():
    use_utf8()
    try:
        return main()
    except (OSError, ValueError, KeyError) as exc:
        print(encode({"error": type(exc).__name__, "reason": str(exc)[:300]}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(entry())
