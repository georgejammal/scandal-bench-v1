"""Reference investigation. This module has no access to any generator state."""

from functools import cache
from itertools import chain

from ..dossier.flows import bounds, independent, plus
from ..dossier.recovery import controlled
from ..support import guard


def one(items):
    rows = list(items)
    guard(len(rows) == 1, "missing or ambiguous record")
    return rows[0]


def summarize(findings, layouts):
    totals = [
        [sum(x["ranges"][layout][i] for x in findings.values()) for i in (0, 1)]
        for layout in layouts
    ]
    lo = min(v[0] for v in totals)
    hi = max(v[1] for v in totals)
    verdict = "misstatement" if lo > 0 else "insufficient" if hi else "consistent"
    return {"verdict": verdict, "min_pence": lo, "max_pence": hi, "findings": findings}


def investigate(send, *, check=False, all_pools=False):
    """Only observable replies enter the reference answer. Cache every paid read."""
    cited = set()

    @cache
    def read(command):
        response = send(command)
        guard("result" in response, response.get("error", "read failed"))
        if command.startswith(("document ", "company ")):
            cited.add(command)
        return response["result"]

    def crawl(op, k):
        seen = set()
        while k:
            guard(k not in seen, "pagination cycle")
            seen.add(k)
            part = read(op + " " + k)
            yield from part["items"]
            k = part["next"]

    def content(code):
        return read("document " + code)

    def child(code, kind, role):
        return one(
            v
            for side, k, v in crawl("links", code)
            if side == "out" and k == role and v.startswith(kind + "-")
        )

    start = read("start")
    seller = start["number"]
    index = list(crawl("index", seller))

    def headed(headers, title):
        return [d for d in headers if d["title"] == title]

    report = content(one(headed(index, "Annual trading statement"))["id"])
    edition = report["edition"]
    terms = content(
        one(
            headed(crawl("search", report["facility"]), "Standard facility conditions")
        )["id"]
    )
    lender = terms["publisher"]
    payments = {h["id"]: content(h["id"]) for h in index if h["kind"] == "payment"}

    company = read("company " + lender)
    guard(not company["more_controls"], "incomplete control filing")
    facilities = list(crawl("index", lender))
    layouts = content(one(headed(facilities, "Migration notice"))["id"])["layouts"]
    for heads, name in [
        (index, "Accounting policies"),
        (index, "Pledge covenants"),
        (index, "Reporting standard"),
        (facilities, "Standard facility conditions"),
    ]:
        guard(
            content(one(headed(heads, name))["id"])["edition"] == edition,
            "outdated policy",
        )

    def table(headers, title):
        rows = list(
            chain.from_iterable(
                content(d["id"])["entries"] for d in headed(headers, title)
            )
        )
        guard(
            len(rows) == len({row["pool"] for row in rows}) == report["pools"],
            "table incomplete",
        )
        return {row["pool"]: row for row in rows}

    pools = table(index, "Segment reconciliation")
    limits = table(facilities, "Underwriting register")
    guard(
        set(limits) == set(pools)
        and sum(row["gross"] for row in pools.values() if row["book"] == "resale")
        == report["turnover"]
        and sum(row["gross"] for row in pools.values() if row["book"] == "pledge")
        == report["pledged"],
        "unbalanced disclosure",
    )
    findings = {}
    for pool, row in pools.items():
        limit = limits[pool]["ceiling"]
        if not all_pools and row["provisional"] + limit <= row["allowance"]:
            continue
        heads = list(crawl("search", pool))

        def part(title, publisher, heads=heads, pool=pool):
            doc = content(one(headed(heads, title))["id"])
            guard(
                doc["publisher"] == publisher
                and doc["edition"] == edition
                and doc["parcel"] == pool,
                "wrong series",
            )
            return doc

        buyer = row["buyer"]
        pledge = row["book"] == "pledge"
        book = part("Transfer schedule", seller)
        intake = part("Annual intake return", buyer)["receipts"]
        bank = part("Settlement bulletin", lender)
        guard(bank["borrower"] == buyer, "wrong counterparty")
        pid = one(
            k
            for k, d in payments.items()
            if book["event"]
            == {"notice": d["contract"], "month": d["paid"][:7], "amount": d["pence"]}
        )
        payment = content(pid)
        release = child(pid, "release", "cites_notice")
        notice = content(release)
        contract = content(child(release, "contract", "includes"))
        guard(notice["ocid"] == payment["ocid"], "procurement mismatch")
        site = content(
            one(h for h in crawl("search", book["benchmark"]) if h["kind"] == "permit")[
                "id"
            ]
        )
        title = max(plus(contract["dateSigned"][:10], 630), site["effective"])
        sales = {}
        for entry in book["entries"]:
            lot = entry["lot"]
            guard(lot not in sales, "duplicate sale")
            if entry["basis"] == "final":
                sales[lot] = (entry["face"], 0)
            else:
                receipt = intake[lot]
                delivered = receipt["accepted"] and (
                    not receipt["return_right"] or receipt["resold"]
                )
                owned = (
                    entry["role"] == "own"
                    and plus(payment["paid"], entry["lag"]) >= title
                )
                gross = entry["face"]
                earned = (
                    0
                    if not delivered
                    else gross
                    if owned
                    else 0
                    if pledge
                    else entry["fee"]
                )
                sales[lot] = (gross, gross - earned)
        guard(
            sum(x[0] for x in sales.values()) == row["gross"]
            and sum(e["face"] for e in book["entries"] if e["basis"] == "provisional")
            == row["provisional"],
            "bad sale footings",
        )
        advances = []
        for draw in bank["entries"]:
            matches = (
                h
                for h in crawl("search", draw["ref"])
                if h["title"] == "Variation of receivables facility"
                and h["date"] == start["close"]
            )
            deed = content(next(matches)["id"])
            guard(
                deed["edition"] == edition
                and deed["publisher"] in (buyer, lender)
                and deed["instrument"] == draw["ref"],
                "wrong deed",
            )
            term = deed["before" if draw["drawn"] < deed["effective"] else "after"]
            if term == ("survives" if pledge else "expires") and controlled(
                company, seller, draw["drawn"]
            ):
                advances.append(draw)
        guard(sum(t["principal"] for t in advances) <= limit, "underwriting breach")
        intervals = {}
        for layout in layouts:
            flows = [
                {"amount": t["principal"], "destinations": {t[layout]: t["principal"]}}
                for t in advances
            ]
            lo, hi = bounds(sales, flows)
            if check:
                guard((lo, hi) == independent(sales, flows), "solver disagreement")
            intervals[layout] = [max(0, value - row["allowance"]) for value in (lo, hi)]
        if any(hi for lo, hi in intervals.values()):
            findings[pool] = {
                "buyer": buyer,
                "lender": lender,
                "mechanism": "prior_lien" if pledge else "seller_support",
                "restricted": sorted(t["ref"] for t in advances),
                "reversals": {k: d for k, (_, d) in sales.items() if d},
                "ranges": intervals,
            }
    return {**summarize(findings, layouts), "citations": sorted(cited)}
