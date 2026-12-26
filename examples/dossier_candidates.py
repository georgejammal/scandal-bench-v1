"""Propose a private resale plan from a local graph. No company or evidence creation."""

import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from random import Random

from scandalgen import Graph
from scandalgen.bulk import key
from scandalgen.dossier.context import build, release_day
from scandalgen.dossier.flows import plus
from scandalgen.dossier.mandate import _market_index
from scandalgen.dossier.recovery import cast, controlled
from scandalgen.investigation.pack import write
from scandalgen.investigation.resolve import Registry
from scandalgen.support import Infeasible, guard


def group(context, seller):
    """An unambiguous contract reference must exist before permitting a role."""
    nodes = context["nodes"]
    edges = defaultdict(set)
    for a, k, b in context["links"]:
        if k in ("supplier_registration", "cites_notice") or (
            k == "includes" and b.startswith("contract-")
        ):
            edges[a, k].add(b)
    cohorts = defaultdict(list)
    for (a, k), targets in list(edges.items()):
        if k != "supplier_registration" or targets != {"C:" + seller}:
            continue
        row = nodes[a]
        notice = edges[a, "cites_notice"]
        if (
            len(notice) != 1
            or plus(row["paid"], 88) > context["close"]
            or row["pence"] <= 0
        ):
            continue
        release = next(iter(notice))
        agreements = edges[release, "includes"]
        if len(agreements) != 1:
            continue
        signed = nodes[next(iter(agreements))].get("dateSigned")
        if (
            signed
            and signed[:10] <= row["paid"]
            and release_day(nodes[release]["date"]) <= row["published"]
        ):
            cohorts[(row["ocid"], row["buyer"], row["contract"])].append(row)
    matches = [
        sorted(rows, key=lambda r: (r["paid"], r["id"]))
        for rows in cohorts.values()
        if len(rows) >= 10
    ]
    guard(matches, "no qualifying ten-payment contract")
    selected = min(matches, key=lambda r: (-len(r), r[0]["id"]))
    return [selected[i * (len(selected) - 1) // 9] for i in range(10)]


def indices(context, seller, records):
    """Use a benchmark in force at the start and a change within the dispatch window."""
    market = _market_index(context, seller)
    sites = {
        row["entry"]: row
        for row in market
        if row.get("authority") and row.get("site_type")
    }
    n = context["nodes"]
    buyer = key(records[0]["buyer"])
    dates = [row["paid"] for row in records]

    def best(classes):
        options = []
        pool = [
            c
            for c, r in sites.items()
            if r["site_type"][:3] in classes and n[c]["status"] == "Effective"
        ]
        for a, b in combinations(sorted(pool), 2):
            authorities = {sites[c]["authority"] for c in (a, b)}
            types = {sites[c]["site_type"] for c in (a, b)}
            if {t[:3] for t in types} != classes:
                continue
            if (
                sum(
                    r["authority"] in authorities and r["site_type"] in types
                    for r in sites.values()
                )
                != 2
            ):
                continue
            if len(classes) == 2 and len(authorities) != 1:
                continue
            prior, change = sorted((a, b), key=lambda c: n[c]["effective"])
            first = n[prior]["effective"]
            second = n[change]["effective"]
            # Each family needs a usable opening comparator. A benchmark that
            # first applies after every possible dispatch cannot distinguish sales.
            if not first <= min(dates) < second <= plus(max(dates), 58):
                continue
            local = any(key(label) in buyer for label in authorities)
            options.append((local, first, second, change, prior))
        guard(options, "no useful unambiguous benchmark pair")
        return [n[c]["registration"] for c in max(options)[-2:]]

    return best({"A11"}) + best({"A15", "A16"})


def propose(g, context, seller, seed, *, reseller=None, mode="indirect"):
    guard(mode in {"direct", "indirect", "escrow"}, "unknown mandate")
    registry = Registry(g, context["close"])
    firm = registry.page(seller)
    guard(
        firm["status"] == "Active" and "38110" in firm["industry"],
        "requires an active collection business",
    )
    records = group(context, seller)
    first = records[0]["paid"]
    affiliates = []
    for edge in g.edges("C:" + seller):
        if edge["from"] != "C:" + seller or edge["kind"] != "corporate_psc":
            continue
        candidate = registry.page(edge["to"][2:])
        if (
            candidate["status"] == "Active"
            and "38320" in candidate["industry"]
            and candidate["incorporated"] <= first
            and controlled(candidate, seller, first)
            and controlled(candidate, seller, context["close"])
        ):
            affiliates.append(candidate["number"])
    guard(affiliates, "no established recovery affiliate")
    affiliate = min(affiliates)
    if reseller is None:
        with g.connect() as db:
            pool = [
                r[0]
                for r in db.execute(
                    "SELECT number FROM company WHERE status='Active' AND industry LIKE '46770%' AND category='FULL' ORDER BY number"
                )
            ]
        Random(seed).shuffle(pool)
        for number in pool:
            if number in (seller, affiliate):
                continue
            try:
                party = registry.page(number)
            except Infeasible:
                continue
            if party["incorporated"] <= first and not any(
                controlled(party, seller, d) for d in (first, context["close"])
            ):
                reseller = number
                break
    guard(reseller, "no qualified reseller candidate")
    plan = {
        "mode": mode,
        "close": context["close"],
        "seed": seed,
        "affiliate": affiliate,
        "reseller": reseller,
        "ids": [r["id"] for r in records],
        "sites": indices(context, seller, records),
    }
    cast(g, context, plan)
    return plan


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("capture", type=Path)
    p.add_argument("seller")
    p.add_argument("close")
    p.add_argument("seed", type=int)
    p.add_argument("destination", type=Path)
    p.add_argument("--reseller")
    p.add_argument(
        "--mode", choices=["direct", "indirect", "escrow"], default="indirect"
    )
    a = p.parse_args()
    g = Graph(a.db)
    context = build(g, a.capture, a.close)
    write(
        a.destination,
        propose(g, context, a.seller, a.seed, reseller=a.reseller, mode=a.mode),
    )
    print("Private candidate saved. Run the dossier build to test feasibility.")


if __name__ == "__main__":
    main()
