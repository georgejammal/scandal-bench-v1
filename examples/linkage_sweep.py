"""Exercise all controls under the same record-linkage plans on a fixed development grid."""

import argparse
from itertools import product
from pathlib import Path

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES, generate
from scandalgen.investigation.pack import write
from scandalgen.linkage.harness import check, fingerprint
from scandalgen.support import encode, guard


def run(graph, folder, sellers, seeds, span):
    guard(
        len(sellers) == len({n for n, _ in sellers}) and len(set(seeds)) == len(seeds),
        "repeated seller or seed",
    )
    folder.mkdir(mode=0o700, parents=True)
    write(
        folder / "plan.json",
        {
            "sellers": sellers,
            "seeds": seeds,
            "span": span,
            "base": graph.id,
            "code": fingerprint(),
            "families": FAMILIES,
            "controls": ARMS,
        },
    )
    cells = []
    for (company, sector), family, seed in product(sellers, FAMILIES, seeds):
        cases = generate(
            graph, company, family, span=span, seed=seed, sectors=[sector], depth=2
        )
        controls = {}
        for arm in ARMS:
            _, key, stats = check(cases, seed, arm)
            guard(key["verdict"] == arm, "incorrect verdict")
            controls[arm] = stats
        guard(all(s == stats for s in controls.values()), "arm-dependent retrieval")
        write(
            folder / f"cell-{len(cells):04d}.json",
            {"company": company, "family": family, "seed": seed, "stats": stats},
        )
        cells.append(stats)
    result = {
        "sellers": len(sellers),
        "triplets": len(cells),
        "verified_cases": len(cells) * len(ARMS),
        "calls": sum(s["calls"] for s in cells) * len(ARMS),
        "packets_per_triplet_total": sum(s["packets"] for s in cells),
        "ambiguous_before_matching": sum(s["multiple_candidates"] for s in cells),
        "first_candidate_wrong": sum(s["wrong_first"] for s in cells),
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
    parser.add_argument("--seeds", type=int, nargs="+", default=[12, 33, 71])
    parser.add_argument("--span", type=int, default=3)
    args = parser.parse_args()
    print(encode(run(Graph(args.db), args.folder, args.seller, args.seeds, args.span)))
