"""Matched development controls. No screening, no model and no trial keys."""

import argparse
from collections import Counter
from itertools import product

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES
from scandalgen.support import encode, guard
from scandalgen.uncertainty.harness import candidate, check_reconstruction
from scandalgen.uncertainty.score import answer, grade


def sweep(graph, company, seeds):
    outcomes = {mode: {arm: Counter() for arm in ARMS} for mode in ("stable", "live")}
    graphs = 0
    calls = 0
    count = 0
    for seed, family in product(seeds, FAMILIES):
        protocol = set()
        for mode, variant in product(outcomes, ARMS):
            plan = {
                "company": company,
                "family": family,
                "mode": mode,
                "variant": variant,
                "seed": seed,
                "span": 3,
                "width": 4,
                "lower": 6,
                "upper": 16,
            }
            view, study, stats = candidate(graph, plan)
            check_reconstruction(graph, view, study)
            key = answer(study)
            guard(grade(study, key, key.answer)["passed"], "invalid reference")
            verdict = key.answer["verdict"]
            if mode == "stable":
                guard(verdict == variant, "stable control changed its outcome")
                guard(
                    all(len(set(key.prices[i::2])) == 1 for i in range(2)),
                    "stable control changed its correction",
                )
            # The source graph always remains possible. Uncertainty can
            # weaken a definite conclusion, never reverse it.
            guard(verdict in (variant, "insufficient"), "lost source graph")
            protocol.add(
                (
                    stats["budget"],
                    stats["worst_confirmations"],
                    stats["calls"],
                    stats["worlds"],
                )
            )
            outcomes[mode][variant][verdict] += 1
            graphs += stats["worlds"]
            calls += stats["calls"]
            count += 1
        guard(len(protocol) == 1, "unequal budgets, calls or graph counts")
    return {
        "cases": count,
        "graphs": graphs,
        "native_calls": calls,
        "outcomes": outcomes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("company")
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 12, 33])
    args = parser.parse_args()
    print(encode(sweep(Graph(args.db), args.company, args.seeds)))
