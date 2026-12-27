"""Find an auditable counterfactual on an eligible registered group, offline."""

import argparse
from collections import defaultdict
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


def funding_options(source, number):
    """Conserve recipient, scheme, annual totals and the multiset of annual amounts."""
    from scandalgen.registers.funding import analyze, matched, swap
    from scandalgen.registers.funding_search import raw

    base = {"number": number, "type": "funding", "limit": 0}
    view = world(source, base, False)
    rows = raw(Reader(source, view))
    ref = analyze(view["start"], rows)
    by_scheme = defaultdict(list)
    offered = {}
    for ps, gs in matched(number, rows):
        for r in gs:
            offered[r["row"]] = sum(
                p["offered"] for p in ps if p["company"] == r["company"]
            )
            if r["pence"] > 0:
                by_scheme[r["company"], r["scheme"], r["fy"]].append(r)
    options = []
    for group in by_scheme.values():
        for a, b in combinations(group, 2):
            try:
                t = swap(a, b)
            except Infeasible:
                continue
            if max(t.values()) >= 5 * min(t.values()) or any(
                t[k] > offered[k] for k in t
            ):
                continue
            result = analyze(
                view["start"],
                [dict(r, pence=t[r["row"]]) if r["row"] in t else r for r in rows],
            )
            diff = result["worst"] - ref["worst"]
            drift = result["base"] - ref["base"]
            # A round GBP 100 boundary. Only a joint stress test should cross it.
            limit = (ref["worst"] + result["worst"]) // 20000 * 10000
            if (
                diff < 20000
                or result["base"] >= ref["worst"] + diff / 2
                or limit <= max(ref["worst"], result["base"])
            ):
                continue
            key = (
                drift == 0,
                ref["binding"] != result["binding"],
                abs(drift) * 5 < diff,
                diff,
            )
            options.append(
                (key, dict(base, limit=limit, change={"amounts": sorted(t)}))
            )
    for _, p in sorted(options, key=lambda t: t[0], reverse=True):
        yield p


def propose(source, number, kind, seed=1, page_size=8, open_search=False, width=None):
    if kind == "funding":
        from scandalgen.registers.bands import propose as bands

        candidates = (
            bands(source, number, width)
            if width is not None
            else funding_options(source, number)
        )
        for plan in candidates:
            try:
                certify(source, plan)
            except Infeasible:
                continue
            return plan
        raise Infeasible("no supported exchange for this portfolio")
    guard(kind in CODES, "unknown screen")
    for plan in options(source, number, kind, seed):
        if open_search:
            plan["open_search"] = True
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
    p.add_argument("kind", choices=[*CODES, "funding"])
    p.add_argument("--width", type=int, help="funding header band in integer pence")
    p.add_argument("--open-search", action="store_true")
    p.add_argument("out", type=Path)
    a = p.parse_args()
    with closing(Source(Graph(a.db), a.records)) as s:
        write(
            a.out,
            [propose(s, a.number, a.kind, a.seed, a.page_size, a.open_search, a.width)],
        )
