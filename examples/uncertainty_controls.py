"""Release three verdicts with the same missing edges and the same access costs.

This is a verdict control. Serve only one sibling per fresh context. Do not
combine these cases with the deliberately selected optimization stress tests.
"""

import argparse
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES
from scandalgen.investigation.pack import load_json, write
from scandalgen.investigation.resolve import digest
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode, guard
from scandalgen.uncertainty.harness import seal, verify_view
from scandalgen.uncertainty.investigate import build

from .certify_uncertainty import certify


def signature(view, study):
    varying = []
    for i in (0, 1):
        graphs = study.scenarios[i::2]
        varying.append(
            sorted(k for k in study.costs if any(g[k] != graphs[0][k] for g in graphs))
        )
    guard(all(varying), "no consequential edge variation under one or both readings")
    return digest(
        [
            {k: v for k, v in view.items() if k != "filing"},
            study.links,
            study.stats,
            study.masks,
            varying,
        ]
    )


def controls(
    graph, path, company, *, family, seed, span=3, width=2, depth=2, sectors=()
):
    path = Path(path)
    guard(not path.exists(), "use a new control directory")
    path.parent.mkdir(parents=True, exist_ok=True)
    names = {}
    signatures = set()
    calls = count = 0
    with TemporaryDirectory(dir=path.parent) as staging:
        group = Path(staging) / "group"
        # Candidate generation, executable replay and certificate checking
        # all finish before any member of the triplet is available to serve.
        for variant in ARMS:
            code = secrets.token_hex(8)
            dest = group / code
            seal(
                graph,
                dest,
                company,
                family=family,
                seed=seed,
                variant=variant,
                span=span,
                mode="live",
                depth=depth,
                sectors=sectors,
                width=width,
                lower=2,
                upper=5000,
            )
            view = verify_view(graph, dest)
            study = build(Reader(graph, view).ask)
            proof = certify(study, load_json(dest / "private.json")["answer"])
            guard(
                proof["verdict"] == variant, "unbalanced outcomes, discard the triplet"
            )
            signatures.add(signature(view, study))
            guard(len(signatures) == 1, "unmatched evidence or access costs")
            calls += study.stats["calls"]
            count += len(study.worlds)
            names[code] = variant
        report = {"cases": len(names), "graphs": count, "native_calls": calls}
        write(group / "operator.json", {"labels": names, "totals": report})
        group.rename(path)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("company")
    parser.add_argument("path", type=Path)
    parser.add_argument("--family", required=True, choices=FAMILIES)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--width", type=int, default=2)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--sector", action="append", default=[])
    parser.add_argument("--span", type=int, default=3)
    args = parser.parse_args()
    print(
        encode(
            controls(
                Graph(args.db),
                args.path,
                args.company,
                family=args.family,
                seed=args.seed,
                span=args.span,
                width=args.width,
                depth=args.depth,
                sectors=args.sector,
            )
        )
    )
