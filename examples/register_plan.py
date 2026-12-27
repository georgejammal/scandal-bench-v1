"""Find an auditable counterfactual on an eligible registered group, offline."""

import argparse
from contextlib import closing
from datetime import date, timedelta
from functools import cache
from itertools import combinations
from pathlib import Path
from random import Random

from scandalgen.graph import Graph
from scandalgen.investigation.pack import write
from scandalgen.investigation.resolve import birth
from scandalgen.registers.build import certify, independent, world
from scandalgen.registers.reader import Reader, Source
from scandalgen.registers.rules import CODES, START, observed, qualifies
from scandalgen.registers.solve import walk
from scandalgen.support import Infeasible, guard


def options(source, number, kind, seed):
    plan = {"type": kind, "number": number, "limit": 0}
    base = Reader(source, world(source, plan, False))
    answer = independent(base)
    plan["limit"] = answer["minimum"]

    @cache
    def read(q):
        return base.ask(*q.split(" ", 1))

    periods, _ = walk(read, number)
    rng = Random(seed)
    if kind in ("partner", "lead"):
        pool = []
        for co in periods:
            for row in base.ledger(co):
                if row["kind"] != "project" or not observed(row):
                    continue
                if kind == "lead" and row["lead"] != "Yes":
                    continue
                if any(a <= row["start"] < b for a, b in periods[co]):
                    pool.append(row)
        rng.shuffle(pool)
        for x, y in combinations(pool, 2):
            if x["company"] == y["company"] or x["status"] != y["status"]:
                continue
            if all(
                any(a <= r["start"] < b for a, b in periods[t["company"]])
                for r, t in [(x, y), (y, x)]
            ):
                yield {**plan, "change": {"swap": [x["row"], y["row"]]}}
        return

    # A changed control date can affect a descendant several links further down.
    links = [
        e
        for co in periods
        for e in base.edges(co)
        if e["since"] and e["since"] > START and qualifies(e["rights"])
    ]
    rng.shuffle(links)
    for e in links:
        parent = e["parent"]
        child = e["child"]
        before = max(
            START,
            birth(source.firm(parent)),
            birth(source.firm(child)),
            str(date.fromisoformat(e["since"]) - timedelta(days=550)),
        )
        if before >= e["since"]:
            continue
        seen = set()
        stack = [child]
        dates = set()
        while stack:
            no = stack.pop()
            if no in seen:
                continue
            seen.add(no)
            for row in base.ledger(no):
                if row["kind"] not in (
                    {"grant"} if kind == "grant" else {"bid", "award"}
                ):
                    continue
                d = observed(row)
                if d and before <= d < e["since"]:
                    dates.add(d)
            stack.extend(x["child"] for x in base.edges(no) if qualifies(x["rights"]))
        for d in sorted(dates, reverse=True):
            cut = max(before, str(date.fromisoformat(d) - timedelta(days=7)))
            yield {**plan, "change": {"edge": e, "since": cut}}


def propose(source, number, kind, seed=1, page_size=8):
    guard(kind in CODES, "unknown screen")
    for plan in options(source, number, kind, seed):
        if page_size:
            plan["page_size"] = page_size
        try:
            view = world(source, plan, True)
            if independent(Reader(source, view))["verdict"] != "contradicted":
                continue
            certify(source, plan)
        except Infeasible:
            continue
        return plan
    raise Infeasible(
        "no suitable verified change for this company, mechanism and budget"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--records", default="private/registers.sqlite")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--page-size", type=int, default=8)
    p.add_argument("number")
    p.add_argument("kind", choices=CODES)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with closing(Source(Graph(a.db), a.records)) as s:
        write(a.out, [propose(s, a.number, a.kind, a.seed, a.page_size)])
