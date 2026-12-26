"""Recover every admissible allocation. No generator decisions or seed are inputs."""

from collections import defaultdict, deque
from itertools import product
from math import prod

from ..graph import MAJORITY
from ..support import guard

POLICIES = ("connected", "pledged", "recycled")


def chain(pages, num, close):
    result = {}
    while num:
        guard(num not in result, "cycle in dated control graph")
        links = [
            r
            for r in pages[num]["controls"]
            if r["since"] <= close
            and (not r["ended"] or close < r["ended"])
            and set(r["rights"]) & MAJORITY
        ]
        result[num] = min((r["id"] for r in links), default=None)
        num = links[0]["owner"] if links else None
    return result


def shared_path(pages, host, customer, close):
    left, right = (chain(pages, n, close) for n in (host, customer))
    for node in left:
        if node in right:
            return [
                path[k]
                for path in (left, right)
                for k in list(path)[: list(path).index(node)]
            ]
    return []


def flows(statement, seller):
    """FIFO. Each fragment retains its originating advance reference, even after splitting."""
    queues = {k: deque([(v, None)]) for k, v in statement["opening"].items()}
    deposits = {}
    for row in sorted(statement["rows"], key=lambda x: x["seq"]):
        left = row["gbp"]
        a, b = row["from"], row["to"]
        paid = []
        while left:
            guard(queues[a], "overdraft")
            qty, tag = queues[a].popleft()
            take = min(qty, left)
            if qty > take:
                queues[a].appendleft((qty - take, tag))
            left -= take
            part = (take, row["id"] if a == seller else tag)
            queues[b].append(part)
            paid.append(part)
        if b == seller:
            deposits[a] = {
                "gbp": row["gbp"],
                "returned": sum(q for q, tag in paid if tag),
                "advances": sorted({tag for q, tag in paid if tag}),
                "receipt": row["id"],
            }
    return deposits


def effective(notices, close, cutoff):
    """First resolve amendments at the knowledge cutoff, then apply economic time."""
    latest = {}
    for row in sorted(notices, key=lambda r: r["revision"]):
        if row["recorded"] <= cutoff:
            latest[row["notice"]] = row
    state = {}
    for row in sorted(latest.values(), key=lambda r: (r["effective"], r["priority"])):
        if row["effective"] <= close and row["action"] != "withdrawn":
            state[row["buyer"]] = row
    return state


def risks(docs, pages):
    terms = docs["terms"]
    seller, close = terms["seller"], terms["close"]
    paths = {n: shared_path(pages, seller, n, close) for n in terms["buyers"]}
    found = {}
    for run in terms["runs"]:
        bank = flows(docs["bank/" + run], seller)
        liens = effective(docs["notices/" + run]["rows"], close, terms["cutoff"])
        for n in terms["buyers"]:
            payment = bank[n]
            reasons = {}
            if paths[n]:
                reasons["connected"] = paths[n]
            if n in liens and liens[n]["action"] == "charge":
                reasons["pledged"] = [liens[n]["id"]]
            if payment["returned"] * 4 >= payment["gbp"]:
                reasons["recycled"] = [payment["receipt"], *payment["advances"]]
            found[run, n] = {k: v for k, v in reasons.items() if k in terms["tests"]}
    return found


def book_data(docs, group):
    runs = docs["terms"]["books"][group]
    totals = {r["buyer"]: r["gbp"] for r in docs["statement/" + group]["rows"]}
    rows = [docs["sales/" + run]["rows"] for run in runs]
    return runs, totals, rows


def worlds(docs, group):
    """Buyer-first exact cover of the open items within a statement period."""
    _runs, totals, rows = book_data(docs, group)
    choices = {}
    for buyer, balance in totals.items():
        candidates = [[x for x in lines if buyer in x["candidates"]] for lines in rows]
        choices[buyer] = [
            tuple(x["id"] for x in meeting)
            for meeting in product(*candidates)
            if sum(x["gbp"] for x in meeting) == balance
        ]
    order = sorted(choices, key=lambda b: len(choices[b]))
    allocation = {}

    def extend(i):
        if i == len(order):
            yield allocation.copy()
            return
        buyer = order[i]
        for ids in choices[buyer]:
            if not any(x in allocation for x in ids):
                allocation.update(dict.fromkeys(ids, buyer))
                yield from extend(i + 1)
                for x in ids:
                    del allocation[x]

    return list(extend(0))


def possibilities(docs):
    groups = [worlds(docs, book) for book in docs["terms"]["books"]]
    count = prod(map(len, groups))
    guard(0 < count <= 100_000, "inconsistent or excessively ambiguous records")
    return groups


def invoice_index(docs):
    return {
        r["id"]: (run, r["gbp"])
        for run in docs["terms"]["runs"]
        for r in docs["sales/" + run]["rows"]
    }


def assess(docs, pages, groups=None):
    """Compute tight portfolio bounds, not the sum of independent line extremes."""
    groups = possibilities(docs) if groups is None else groups
    risk = risks(docs, pages)
    bills = invoice_index(docs)
    pool = docs["certificate"]
    chosen = set(pool["invoices"])
    flags = defaultdict(list)
    partial = []
    for group in groups:
        options = []
        for match in group:
            good = defaultdict(int)
            for ref, buyer in match.items():
                if ref not in chosen:
                    continue
                run, amount = bills[ref]
                reasons = risk[run, buyer]
                flags[ref].append(reasons)
                if not reasons:
                    good[buyer] += amount
            options.append((good, match))
        partial.append(options)
    bounds = {}
    for parts in product(*partial):
        good = defaultdict(int)
        for by_buyer, _ in parts:
            for n, amount in by_buyer.items():
                good[n] += amount
        loss = pool["gbp"] - sum(min(pool["per_buyer_cap"], x) for x in good.values())
        for k, better in (("low", min), ("high", max)):
            if k not in bounds or better(bounds[k]["gbp"], loss) != bounds[k]["gbp"]:
                bounds[k] = {
                    "gbp": loss,
                    "assignment": {x: n for _, m in parts for x, n in m.items()},
                }
    findings = {}
    for ref, alternatives in flags.items():
        possible = set().union(*alternatives)
        if possible:
            findings[ref] = {
                "always": all(alternatives),
                "reasons": {
                    k: sorted({node for f in alternatives for node in f.get(k, [])})
                    for k in sorted(possible)
                },
            }
    status = (
        "misstatement"
        if bounds["low"]["gbp"]
        else "insufficient"
        if bounds["high"]["gbp"]
        else "consistent"
    )
    return dict(verdict=status, findings=findings, **bounds)
