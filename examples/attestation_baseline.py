"""Operator-only comparison of local decisions on an already frozen case."""

import argparse
import random
from collections import defaultdict
from pathlib import Path

from scandalgen import Graph
from scandalgen.attestation.allocation import compile_tables
from scandalgen.attestation.harness import read, verify_view
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode, guard


def compare(tables, starts=100, seed=7226):
    """Independent packet floor, all-straight policy and single and paired descent."""
    guard(starts > 0, "at least one start required")
    rows = list(tables.values())
    incident = defaultdict(list)
    for i, (names, _) in enumerate(rows):
        for name in names:
            incident[name].append(i)
    ids = sorted(incident)
    rng = random.Random(seed)

    def cost(bits, indices):
        return sum(
            rows[i][1][tuple(int(m in bits) for m in rows[i][0])] for i in indices
        )

    def descend(paired=False):
        chosen = {m for m in ids if rng.getrandbits(1)}
        order = [m for m in ids if not paired or m.startswith("0")]
        while True:
            changed = False
            rng.shuffle(order)
            for m in order:
                before = cost(chosen, incident[m])
                alternatives = [{m}]
                if paired:
                    other = "1" + m[1:]
                    guard(incident[m] == incident[other], "unpaired master")
                    alternatives.extend([{other}, {m, other}])
                trial = min(
                    alternatives, key=lambda move: cost(chosen ^ move, incident[m])
                )
                if cost(chosen ^ trial, incident[m]) < before:
                    chosen.symmetric_difference_update(trial)
                    changed = True
            if not changed:
                return cost(chosen, range(len(rows)))

    simple = min(descend() for _ in range(starts))
    rng.seed(seed)
    return {
        "independent_packets": sum(min(d.values()) for _, d in rows),
        "all_straight": cost(set(), range(len(rows))),
        "descent_best": simple,
        "paired_best": min(descend(True) for _ in range(starts)),
        "starts": starts,
        "seed": seed,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("case", type=Path)
    parser.add_argument("--starts", type=int, default=100)
    parser.add_argument("--seed", type=int, default=7226)
    args = parser.parse_args()
    graph = Graph(args.db)
    case = read(Reader(graph, verify_view(graph, args.case)).ask)
    print(encode(compare(compile_tables(case), args.starts, args.seed)))
