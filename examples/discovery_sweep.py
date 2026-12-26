"""Development sweeps over a prespecified grid. Publish aggregates only."""

import argparse
from collections import Counter
from itertools import product
from pathlib import Path

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES, generate
from scandalgen.discovery.harness import certify, fingerprint
from scandalgen.investigation.pack import write
from scandalgen.investigation.resolve import Registry, source
from scandalgen.support import encode, guard


def sweep(graph, targets, seeds, span, folder, exclude=()):
    """Keep all attempted development cells. Never search for a preferred outcome."""

    def root(number):
        company, _, close, _ = source(graph, number)
        return Registry(graph, close).chain(company)[-1]

    owners = {root(t[0]) for t in targets}
    guard(
        owners.isdisjoint({root(t) for t in exclude}),
        "held-out controlling group in sweep",
    )
    guard(len(owners) == len(targets), "overlapping controlling groups")
    guard(
        seeds and targets and len(set(seeds)) == len(seeds), "empty or repeated cells"
    )
    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    write(
        folder / "grid.json",
        {
            "targets": targets,
            "seeds": seeds,
            "span": span,
            "families": FAMILIES,
            "code": fingerprint(),
            "base": graph.id,
        },
    )
    trials = []
    for (company, sector), kind, seed in product(targets, FAMILIES, seeds):
        worlds = generate(
            graph, company, kind, seed=seed, span=span, sectors=[sector], depth=2
        )
        answers, stats = certify(worlds)
        verdicts = [answers[k]["verdict"] for k in ARMS]
        guard(verdicts == list(ARMS), "disagreement")
        item = {
            "company": company,
            "family": kind,
            "seed": seed,
            "stats": stats,
            "verdicts": verdicts,
        }
        write(folder / f"cell-{len(trials):04d}.json", item)
        trials.append(item)
    metrics = [row["stats"] for row in trials]
    sizes = [size for r in metrics for size in r["conflict_sizes"]]
    result = {
        "groups": len(owners),
        "families": len(FAMILIES),
        "triplets": len(metrics),
        "controls": dict(Counter(v for r in trials for v in r["verdicts"])),
        "records_one_per_triplet": sum(r["records"] for r in metrics),
        "native_requests": sum(r["client_requests"] for r in metrics),
        "proof_size_range": [min(sizes), max(sizes)],
        "cheapest_wrong_both": sum(
            min(r["minima"]) > r["minimum_invoice"] for r in metrics
        ),
        "invalidated_both": {
            k: sum(all(r["ablated_proof_now_feasible"][k]) for r in metrics)
            for k in (*FAMILIES, "late")
        },
        "all_locally_feasible": all(
            r["locally_feasible"] == r["packets"] for r in metrics
        ),
    }
    write(folder / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--seller",
        nargs=2,
        action="append",
        metavar=("COMPANY", "SECTOR"),
        required=True,
    )
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--seeds", type=int, nargs="+", default=[12, 33, 71])
    parser.add_argument("--span", type=int, default=4)
    a = parser.parse_args()
    print(encode(sweep(Graph(a.db), a.seller, a.seeds, a.span, a.folder, a.exclude)))
