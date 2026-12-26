"""Reference investigator. Receives a callable with precisely the public vocabulary."""

import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache

from ..graph import MAJORITY, NOTICE
from ..investigation.reconcile import shared_path
from ..support import guard
from .clearance import journals
from .contract import BRIEF, TERMS

ROLES = ("dispatch", "inspection", "schedule")


def gross(row):
    return 100 * sum(amount for _, amount in row["invoices"])


def candidates(book, advices, company):
    def name(s):
        return re.sub("[^A-Z0-9]", "", s.upper())[:8]

    result = {}
    for row in book:
        buyer = name(company(row["account"])["name"])
        amount = gross(row)
        start = date.fromisoformat(row["service"])
        result[row["packet"]] = {
            a["slip"]
            for a in advices
            if name(a["payer"]) == buyer
            and 0 <= (date.fromisoformat(a["posted"]) - start).days <= 2
            and 92 * amount <= 100 * a["net_pence"] <= 100 * amount
        }
    return result


def unique(domains):
    """A unique perfect matching on a balanced bipartite graph has a forced row.
    With no singleton, following alternate edges would give an alternating cycle.
    """
    pending = {k: set(v) for k, v in domains.items()}
    result = {}
    while pending:
        forced = {k: next(iter(v)) for k, v in pending.items() if len(v) == 1}
        taken = set(forced.values())
        guard(forced and len(taken) == len(forced), "missing or ambiguous advice")
        result.update(forced)
        pending = {k: v - taken for k, v in pending.items() if k not in forced}
    return result


def cover(routes):
    """Minimum number of shared units, by branching on the ends of an uncovered edge."""

    @lru_cache(None)
    def visit(edges):
        if not edges:
            return ()
        degree = Counter(u for e in edges for u in e)
        edge = max(edges, key=lambda e: sum(degree[u] for u in e))
        return min(
            ((u,) + visit(tuple(e for e in edges if u not in e)) for u in edge),
            key=lambda x: (len(x), x),
        )

    return visit(tuple(sorted({tuple(sorted(e)) for e in routes})))


def heuristic_cost(routes, *, dynamic=False, distinct=False):
    """Full retrieval cost when preferring busy units. Break equal counts by unit."""
    remaining = [tuple(sorted(edge)) for edge in routes]
    if distinct:
        remaining = sorted(set(remaining))
    counts = Counter(u for pair in remaining for u in pair)
    chosen = 0
    while remaining:
        if dynamic:
            counts = Counter(u for edge in remaining for u in edge)
        unit = min(counts, key=lambda u: (-counts[u], u))
        chosen += 1
        del counts[unit]
        remaining = [e for e in remaining if unit not in e]
    return chosen


def locate(log, qualified):
    serial = re.sub("[^a-z0-9]", "", log["card"].lower())
    journals = {datetime.fromisoformat(j["utc"]): j for j in log["journals"]}
    guard(
        len(log["journals"]) == len(journals) == len(log["handovers"]), "journal count"
    )
    flips = [0, 0]
    for h in log["handovers"]:
        journal = journals.pop(datetime.fromisoformat(h["signed"]))
        for i, ok in enumerate(qualified(journal)):
            flips[i] ^= int(h["amendment" if ok else "standing"] == "exchange")
    return [(serial, f) for f in flips]


def investigate(ask):
    start = ask("start")
    guard(start["mandate"] == BRIEF and start["notice"] == NOTICE, "mandate mismatch")
    for name, terms in TERMS.items():
        guard(ask("terms", name) == terms, "unexpected terms")
    pages = {}
    seller, close = start["seller"], start["close"]

    def company(number):
        if number not in pages:
            page = ask("company", number)
            guard(page["number"] == number, "wrong company")
            pages[number] = page
            for e in page["controls"]:
                if (
                    e["since"] <= close
                    and (not e["ended"] or close < e["ended"])
                    and MAJORITY.intersection(e["rights"])
                ):
                    company(e["owner"])
        return pages[number]

    company(seller)

    def qualified(journal):
        v = max(
            (r for r in journal["entries"] if r["recorded"] <= start["evidence_date"]),
            key=lambda r: r["revision"],
        )
        if journal["form"] == "mandate":
            ns = (v["issuer"], v["ratifier"])
            for n in ns:
                company(n)
            return [not shared_path(pages, seller, n, close) for n in ns]
        fields = {
            "release": ("first", "replacement"),
            "acknowledgment": ("site", "central"),
        }
        return [v[k] and v[k] <= close for k in fields[journal["form"]]]

    packets, links = {}, {}
    stats = Counter()
    last = date.fromisoformat(start["last_monday"])
    for i in range(start["week_count"]):
        week = (last - timedelta(weeks=i)).isoformat()
        book = ask("book", week)
        advices = ask("advice", week)
        by_id = {a["slip"]: a for a in advices}
        domains = candidates(book, advices, company)
        match = unique(domains)
        guard(len(book) == len(match) == len(by_id) == len(advices), "unbalanced week")
        stats["multiple_candidates"] += sum(len(v) > 1 for v in domains.values())
        stats["wrong_first"] += sum(
            next(a["slip"] for a in advices if a["slip"] in v) != match[k]
            for k, v in domains.items()
        )
        routes = [
            (p["site"][:2], by_id[match[p["packet"]]]["branch"][-2:]) for p in book
        ]
        selected = cover(routes)
        stats["trays"] += len(selected)
        stats["frequency"] += heuristic_cost(routes)
        stats["greedy_work"] += heuristic_cost(routes, dynamic=True)
        stats["greedy_pairs"] += heuristic_cost(routes, dynamic=True, distinct=True)
        stats["field_only"] += len({u for u, v in routes})
        stats["branch_only"] += len({v for u, v in routes})
        stats["enumerate"] += 18
        greedy = set()
        for a, b in routes:
            if a not in greedy and b not in greedy:
                greedy.add(a)
        stats["first_uncovered"] += len(greedy)
        index = defaultdict(dict)
        for unit in selected:
            for log in ask("tray", week + "/" + unit):
                natural = (
                    datetime.strptime(log["work"], "%d/%m/%Y").date().isoformat(),
                    log["bay"],
                    log["reserve_pence"],
                )
                local = index[natural]
                role = log["role"]
                guard(role not in local or local[role] == log, "conflicting copy")
                local[role] = log

        archived = journals(ask, week, stats)
        for row in book:
            k = row["packet"]
            a = by_id[match[k]]
            key = (
                row["service"],
                int(row["site"].split("/")[1]),
                gross(row) - a["net_pence"],
            )
            logs = []
            for role in ROLES:
                doc = index[key][role]
                code, entries = archived[
                    doc["work"], doc["bay"], doc["reserve_pence"], role
                ]
                logs.append(dict(doc, journals=entries))
            guard(k not in packets, "duplicate packet")
            links[k] = [match[k], *(log["citation"] for log in logs), code]
            packets[k] = {
                "pairs": [log["marked"] for log in logs],
                "tables": [log["rows"] for log in logs],
                "invoices": row["invoices"],
                "keys": list(zip(*(locate(log, qualified) for log in logs))),
            }
    guard(
        sum(gross(p) for p in packets.values()) == 100 * start["outstanding_gbp"],
        "total mismatch",
    )
    stats["packets"] = len(packets)
    stats["pages"] = len(pages)
    stats["basic"] = 6 + 2 * start["week_count"] + len(pages)
    stats["fixed"] = (
        stats["basic"] + start["week_count"] + stats["files"] + stats["confirmations"]
    )
    stats["confirmations"] += 0
    stats["calls"] = stats["fixed"] + stats["trays"]
    return packets, links, pages, dict(stats)
