"""Optional independent price audit. Enumerate every bundle set at or below the claimed optimum.

This can be expensive on large catalogues. Each rejected set has a concrete pair of feasible
worlds with equal surviving replies and distinct targets. Counterexamples are reusable.
"""

import argparse
import json
from collections import Counter
from itertools import product

from scandalgen import Graph
from scandalgen.investigation import certify
from scandalgen.investigation.audit import alternative, inspect
from scandalgen.investigation.pack import replay
from scandalgen.support import guard


def under_price(menu, limit):
    rows = menu["rows"]

    def extend(start, total, opened, mask):
        yield total, mask
        for i in range(start, len(rows)):
            archive = rows[i]["archive"]
            cost = total + rows[i]["fee"]
            if archive not in opened:
                cost += menu["opening_fee"][archive]
            if cost <= limit:
                yield from extend(i + 1, cost, opened | {archive}, mask | (1 << i))

    return extend(0, 0, set(), 0)


def observations(case):
    flags = inspect(case)
    docs = case.docs
    cert = docs["certificate"]
    groups = [sorted(alternative(docs, k)) for k in docs["terms"]["books"]]
    bills = [
        (run, r["id"], r["gbp"])
        for run in docs["terms"]["runs"]
        for r in docs["sales/" + run]["rows"]
        if r["id"] in cert["invoices"]
    ]
    rows = docs["archives"]["rows"]
    # Compress each possible archive answer to an integer, independently by bundle.
    codes = [{} for _ in rows]
    for parts in product(*groups):
        buyers = dict(pair for part in parts for pair in part)
        good = Counter()
        status = []
        for run, ref, value in bills:
            buyer = buyers[ref]
            reasons = tuple(sorted(flags[run, buyer]))
            if not reasons:
                good[buyer] += value
            status.append(reasons)
        loss = cert["gbp"] - sum(min(cert["per_buyer_cap"], v) for v in good.values())
        reply = tuple(
            table.setdefault(tuple(buyers[k] for k in row["invoices"]), len(table))
            for table, row in zip(codes, rows)
        )
        yield reply, (loss, tuple(status))


def check(case, plan):
    menu = case.docs["archives"]
    rows = menu["rows"]
    worlds = list(observations(case))
    outages = [
        sum(1 << i for i, row in enumerate(rows) if row["archive"] != lost)
        for lost in sorted(menu["opening_fee"])
    ]
    separators = set()

    def sufficient(mask):
        if any(not mask & required for required in separators):
            return False
        for survivors in outages:
            indices = [i for i in range(len(rows)) if mask & survivors & (1 << i)]
            observed = {}
            for full, target in worlds:
                token = tuple(full[i] for i in indices)
                prev, answer = observed.setdefault(token, (full, target))
                if answer != target:
                    different = sum(
                        1 << i for i, (a, b) in enumerate(zip(prev, full)) if a != b
                    )
                    # Any future set missing all of these surviving distinctions fails
                    # under this same outage on this same pair of worlds.
                    separators.add(different & survivors)
                    return False
        return True

    proposed = sum(1 << i for i, row in enumerate(rows) if row["id"] in plan["bundles"])
    guard(proposed.bit_count() == len(plan["bundles"]), "invalid bundle IDs")
    visited = cheaper = ties = 0
    found = False
    for fee, mask in under_price(menu, plan["gbp"]):
        visited += 1
        cheaper += fee < plan["gbp"]
        if sufficient(mask):
            guard(fee == plan["gbp"], "cheaper valid plan exists")
            ties += 1
            found |= mask == proposed
    guard(found, "published minimum has no valid witness")
    return {
        "worlds": len(worlds),
        "sets_checked": visited,
        "cheaper_sets_rejected": cheaper,
        "optimal_sets": ties,
        "counterexamples": len(separators),
        "minimum_gbp": plan["gbp"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db")
    parser.add_argument("directory")
    args = parser.parse_args()
    case = replay(Graph(args.db), args.directory)
    key, _ = certify(case)
    guard("recovery" in key, "a recovery case is required")
    print(json.dumps(check(case, key["recovery"])))
