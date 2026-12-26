"""Benchmark a one-step cash-balance heuristic through the compiled client.

Each test is selected by the number of distinct monetary outcomes surviving
its worst reply. Reuse the reference routing calculation once cash is known.
"""

import argparse
from collections import Counter
from functools import cache
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from scandalgen import Graph
from scandalgen.confirmation.check import posterior, results
from scandalgen.confirmation.greedy import _after, _prepare, _size
from scandalgen.dossier.escrow import investigate
from scandalgen.dossier.harness import judge, verify_view
from scandalgen.linkage.desk import client
from scandalgen.support import Infeasible, encode, guard


def settle(catalogue, confirm):
    state, tests = _prepare(catalogue)
    observed = {}

    def rank(code):
        branches = [_after(state, mask) for mask in tests[code]]
        widths = [len(results(catalogue, b)) for b in branches]
        return max(widths), sum(widths), max(_size(b) for b in branches), code

    while len(results(catalogue, state)) > 1:
        guard(tests, "ambiguous balance")
        code = min(tests, key=rank)
        value = confirm(code)
        guard(type(value) is int and value in (0, 1), "bad confirmation")
        observed[code] = value
        state = _after(state, tests.pop(code)[value])
        guard(state, "inconsistent reply")
    # Verify the same answer with the independent stale-file enumerator.
    amounts = results(catalogue, posterior(catalogue, observed))
    guard(
        len(amounts) == 1 and amounts == results(catalogue, state), "balance mismatch"
    )
    return amounts.pop(), len(observed)


def sensitivity(view, trials):
    """Relabel exact test IDs only. Measure uncapped confirmations with fixed replies."""
    guard(type(trials) is int and trials > 0, "positive trial count required")
    counts = Counter()
    for seed in range(trials):
        rng = Random(seed)
        calls = 0
        for ledger in sorted(view["start"]["ledgers"]):
            cat = view["filing"][ledger]
            names = sorted(cat["tests"])
            old = names.copy()
            rng.shuffle(old)
            mapping = dict(zip(names, old, strict=True))
            renamed = {**cat, "tests": {k: cat["tests"][v] for k, v in mapping.items()}}
            _, cost = settle(renamed, lambda k, m=mapping: view["confirm"][m[k]])
            calls += cost
        counts[calls] += 1
    cap = view["start"]["confirmation_budget"]
    return {
        "trials": trials,
        "within_cap": sum(n for cost, n in counts.items() if cost <= cap),
        "costs": dict(counts),
    }


def solve(send):
    """Only the response stream is available to this investigator."""

    @cache
    def read(command):
        reply = send(command)
        if "result" not in reply:
            raise Infeasible(reply["error"])
        return reply["result"]

    start = read("start")
    guard("volumes" in start, "a secured case is required")
    left = start["confirmation_budget"]

    def confirm(code):
        nonlocal left
        guard(left > 0, "confirmation budget exhausted")
        left -= 1
        return read("confirm " + code)

    settled, costs = {}, []
    for k in sorted(start["ledgers"]):
        balance, count = settle(read("filing " + k), confirm)
        settled[k] = balance
        costs.append(count)
    return investigate(read, start, settled=settled), sorted(costs)


def run(graph, view):
    """The operator keeps this baseline's meter separate from investigator receipts."""
    with TemporaryDirectory(dir="/tmp") as temp:
        root = Path(temp)
        log = root / "test.sqlite"
        with client(graph, view, root, log) as send:
            try:
                answer, costs = solve(send)
            except Infeasible as exc:
                if str(exc) not in {
                    "budget exhausted",
                    "confirmation budget exhausted",
                }:
                    raise
                return {"passed": False, "error": str(exc)}
        return {**judge(graph, view, log, answer), "confirmations_by_cost": costs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--db", default="private/uk.sqlite")
    parser.add_argument("--permutations", type=int, default=0)
    args = parser.parse_args()
    graph = Graph(args.db)
    view = verify_view(graph, args.case)
    report = run(graph, view)
    if args.permutations:
        report["label_sensitivity"] = sensitivity(view, args.permutations)
    print(encode(report))
