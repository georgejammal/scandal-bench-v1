"""Exercise every permitted pivot over multiple seeds, with independent evidence ablations."""

import json
import sys
from collections import Counter

from scandalgen import F, Graph
from scandalgen.model import encode

TARGETS = {
    "restricted_cash": "11779182",
    "controller_exposure": "03082062",
    "inventory_eligibility": "15218543",
    "receivable_aging": "03082062",
}


def sweep(db, size=20):
    g = Graph(db)
    result = {}
    for recipe, company in TARGETS.items():
        pivots = Counter()
        differences = []
        draws = []
        for seed in range(size):

            def planner(body, seed=seed):
                o = json.loads(body)["options"][0]
                available = o["recipe"]["pivots"]
                pivot = available[seed % len(available)]
                return encode(
                    dict(
                        option=o["key"],
                        pivot=pivot,
                        shift_bps=[25, 50, 75, 100, 125][seed % 5],
                        rounding=o["rounding"][seed % len(o["rounding"])],
                        rationale="Deterministic stress run.",
                    )
                )

            c = F(g, company, recipe, provider=planner, seed=seed, attempts=1)
            pivots[c.payload["plan"]["pivot"]] += 1
            draws.append(c.proof["draws"])
            differences.append(c.proof["signed_error_gbp"])
        result[recipe] = dict(
            triplets=size,
            draws=sum(draws),
            max_draws=max(draws),
            pivots=pivots,
            distinct_errors=len(set(differences)),
        )
    return dict(snapshot=g.id, results=result)


if __name__ == "__main__":
    print(json.dumps(sweep(sys.argv[1], int(sys.argv[2])), indent=2))
