"""Offline calibration. Run deterministic checks only. No prompts or answer files."""

import argparse
import json
from math import prod

from scandalgen import Graph
from scandalgen.investigation import certify, generate
from scandalgen.investigation.reconcile import invoice_index


def describe(c, verified=None):
    key, groups = verified or certify(c)
    amounts = invoice_index(c.docs)
    findings = key["findings"]
    must = sum(amounts[k][1] for k, f in findings.items() if f["always"])
    may = sum(amounts[k][1] for k in findings)
    stats = {
        "worlds": prod(map(len, groups)),
        "per_book": [len(m) for m in groups],
        "status": key["verdict"],
        "low": key["low"]["gbp"],
        "high": key["high"]["gbp"],
        "sum_certain_lines": must,
        "sum_possible_lines": may,
        "reasons": sorted(set().union(*(f["reasons"] for f in findings.values()))),
        "nominated": len(c.docs["certificate"]["invoices"]),
        "possible_failures": len(findings),
        "always_failing": sum(x["always"] for x in findings.values()),
        "nodes_added": len(c.graph.view["nodes"]),
        "edges_added": len(c.graph.view["edges"]),
        "companies_added": sum(x["kind"] == "company" for x in c.graph.view["nodes"]),
    }

    if "recovery" in key:
        stats.update(
            minimum_fee=key["recovery"]["gbp"],
            selected=len(key["recovery"]["bundles"]),
            bundles=len(c.docs["archives"]["rows"]),
        )
    return stats


def challenging(stats):
    """Pretrial structural test. Both endpoints defeat naive line-by-line sums."""
    return (
        stats["worlds"] >= 10000
        and stats["nominated"] >= 10
        and stats["reasons"] == ["connected", "pledged", "recycled"]
        and stats["sum_certain_lines"]
        < stats["low"]
        < stats["high"]
        < stats["sum_possible_lines"]
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("db")
    p.add_argument("company")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--books", type=int, default=2)
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--sector", action="append", default=[])
    p.add_argument("--recovery", action="store_true")
    args = p.parse_args()
    graph = Graph(args.db)
    for seed in range(args.seed, args.seed + args.count):
        for name, c in generate(
            graph,
            args.company,
            seed=seed,
            books=args.books,
            depth=args.depth,
            sectors=args.sector,
            recovery=args.recovery,
        ).items():
            stats = describe(c)
            if stats["status"] != name or stats["companies_added"]:
                raise AssertionError("invalid variant")
            print(
                json.dumps({"seed": seed, "challenge": challenging(stats), **stats}),
                flush=True,
            )
