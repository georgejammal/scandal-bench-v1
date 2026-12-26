"""Plan 52 tray calls from a JSON mapping of boxes to posting IDs.

Use python3 -I -S examples/procurement_portable.py manifest.json, or send the mapping on stdin.
Prints a JSON list of boxes on success. A timeout means feasibility is unknown.
The planner has no access to the generator, hidden case data or desk.
"""

import argparse
import json
import random
import sys
import time
from collections import defaultdict


def partition(choices, size, deadline):
    """Algorithm X on the *dual* problem: partition boxes, not postings.

    A posting with four copies forces us to visit at least one of four boxes.
    Find 52 such disjoint postings. They prove a lower bound and force exactly
    one choice per group. Most of the 320 postings still need to be covered.
    """
    incident = [[] for _ in range(size)]
    for refs in choices:
        if len(refs) == 4:
            mask = sum(1 << r for r in refs)
            for r in refs:
                incident[r].append(mask)
    order = sorted(range(size), key=lambda i: len(incident[i]))

    def visit(remaining):
        if not remaining:
            return []
        if time.monotonic() > deadline:
            raise TimeoutError("partition search timed out")
        # Branch on the box belonging to the fewest still-usable groups.
        best = None
        for i in order:
            if remaining >> i & 1:
                branches = [m for m in incident[i] if m & remaining == m]
                if not branches:
                    return None
                if best is None or len(branches) < len(best):
                    best = branches
                    if len(best) == 1:
                        break
        for mask in best:
            path = visit(remaining ^ mask)
            if path is not None:
                return path + [[i for i in range(size) if mask >> i & 1]]
        return None

    groups = visit((1 << size) - 1)
    if not groups:
        raise ValueError("no four-way partition found; planner is inapplicable")
    return groups


def plan(index, seconds=100, seed=0):
    """Find and verify a plan. All randomness is local to search."""
    deadline = time.monotonic() + seconds
    boxes = sorted(index)
    if len(boxes) != 208:
        raise ValueError("need a complete archive index of 208 boxes")
    by_line = defaultdict(list)
    for i, key in enumerate(boxes):
        for ref in set(index[key]):
            by_line[ref].append(i)
    if len(by_line) != 320:
        raise ValueError("need 320 distinct posting IDs")
    choices = [by_line[r] for r in sorted(by_line)]
    groups = partition(choices, len(boxes), deadline)
    group_of = {b: i for i, g in enumerate(groups) for b in g}

    # Precompute how a swap changes posting counts. Overlapping references
    # within the two boxes contribute nothing to the change.
    contents = [set() for _ in boxes]
    for ref, options in enumerate(choices):
        for b in options:
            contents[b].add(ref)
    diff = {(a, b): contents[a] - contents[b] for g in groups for a in g for b in g}

    rng = random.Random(seed)
    for restart in range(10000):
        selected = [rng.choice(g) for g in groups]
        count = [0] * len(choices)
        for b in selected:
            for ref in contents[b]:
                count[ref] += 1
        missing = {ref for ref, n in enumerate(count) if not n}
        bias = (2.5, 3.5, 4.5)[restart % 3]

        for step in range(40000):
            if not missing:
                result = sorted(boxes[j] for j in selected)
                covered = {r for key in result for r in index[key]}
                if len(set(result)) != 52 or covered != by_line.keys():
                    raise AssertionError("independent coverage check failed")
                return result
            if step % 1024 == 0 and time.monotonic() > deadline:
                raise TimeoutError("search timed out; feasibility unknown")

            # Repair a randomly selected uncovered posting. Prefer swaps
            # that reduce the deficit, but allow backtracking out of local minima.
            options = choices[rng.choice(sorted(missing))]
            weights = []
            for b in options:
                old = selected[group_of[b]]
                lost = sum(count[r] == 1 for r in diff[old, b])
                gained = sum(count[r] == 0 for r in diff[b, old])
                weights.append(bias ** (gained - lost))
            b = rng.choices(options, weights)[0]
            group = group_of[b]
            old = selected[group]
            selected[group] = b
            for r in diff[old, b]:
                count[r] -= 1
                if not count[r]:
                    missing.add(r)
            for r in diff[b, old]:
                count[r] += 1
                missing.discard(r)

    raise TimeoutError("restart limit reached; feasibility unknown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "index", nargs="?", type=argparse.FileType("r"), default=sys.stdin
    )
    parser.add_argument("--seconds", type=float, default=100)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    try:
        print(json.dumps(plan(json.load(args.index), args.seconds, args.seed)))
    except (TimeoutError, ValueError) as exc:
        parser.error(str(exc))
