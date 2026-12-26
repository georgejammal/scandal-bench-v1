"""Render simulated records around an immutable filing and an existing roster."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random

from ..graph import NOTICE
from ..model import Infeasible, digest, guard
from .reconcile import POLICIES, assess, invoice_index, possibilities, risks
from .recovery import offers
from .resolve import WIDTH, select

VARIANTS = ("consistent", "insufficient", "misstatement")


@dataclass
class Case:
    base: object
    docs: dict
    pages: dict

    @property
    def graph(self):
        """Overlay only documents, entries and references to existing entities."""
        items, edges = [], []
        terms = self.docs["terms"]
        root = "C:" + terms["seller"]

        def edge(a, kind, b):
            edges.append({"from": a, "kind": kind, "to": b})

        for name, doc in sorted(self.docs.items()):
            key = "D:" + name
            items.append(
                {
                    "id": key,
                    "kind": "document",
                    "title": name,
                    "body": {k: v for k, v in doc.items() if k != "rows"},
                }
            )
            edge(root, "has_document", key)
            for row in doc.get("rows", []):
                items.append(dict(kind="entry", **row))
                edge(key, "lists", row["id"])
                for col in ("from", "to", "buyer"):
                    if col in row:
                        edge(row["id"], col, "C:" + row[col])
                for ref in row.get("invoices", []):
                    edge(row["id"], "recovers", ref)
                for n in row.get("candidates", []):
                    edge(row["id"], "possible_buyer", "C:" + n)
        for ref in self.docs["certificate"]["invoices"]:
            edge("D:certificate", "nominates", ref)
        edge("D:terms", "anchored_to", terms["filing"])
        return self.base.apply(
            {
                "base": self.base.id,
                "root": root,
                "notice": NOTICE,
                "nodes": items,
                "edges": edges,
            }
        )


class Writer:
    def __init__(self, rng, close):
        self.rng, self.close = rng, date.fromisoformat(close)

    def ref(self):
        return "E:" + self.rng.randbytes(8).hex()

    def day(self, offset):
        return (self.close + timedelta(days=offset)).isoformat()

    def bank(self, parties, seller, deposit):
        """One ring-fenced collection account per company per run, including the seller."""
        r = self.rng
        opening = {b: r.randint(deposit // 2, deposit * 5) for b in parties}
        opening[seller] = deposit * 24
        balances, rows = dict(opening), []

        def send(a, b, amount):
            balances[a] -= amount
            balances[b] += amount
            rows.append(
                {
                    "id": self.ref(),
                    "seq": len(rows) + 1,
                    "from": a,
                    "to": b,
                    "gbp": amount,
                }
            )

        for b in r.sample(parties, WIDTH):
            send(seller, b, r.randint(deposit, 2 * deposit))
        for _ in range(2):
            for a in r.sample(parties, WIDTH):
                if balances[a] > deposit:
                    b = r.choice([x for x in parties if x != a])
                    send(
                        a, b, r.randint(1, min(balances[a] - deposit, deposit * 3 // 2))
                    )
        for b in r.sample(parties, WIDTH):
            send(b, seller, deposit)
        r.shuffle(rows)
        return {"opening": opening, "closing": balances, "rows": rows}

    def notices(self, parties):
        r, rows = self.rng, []
        for buyer in parties:
            # Filing time, legal effect and corrections are distinct.
            for priority, action in enumerate(("charge", "release"), start=1):
                reference = self.ref()
                offset = -5 if priority == 1 else r.choice([-3, -2, -1, 0, 1])
                posted = offset + r.randint(0, 2)
                rows.append(
                    {
                        "id": self.ref(),
                        "buyer": buyer,
                        "notice": reference,
                        "revision": 1,
                        "priority": priority,
                        "effective": self.day(offset),
                        "recorded": self.day(posted),
                        "action": action,
                    }
                )
                if r.random() < 0.45:
                    rows.append(
                        {
                            "id": self.ref(),
                            "buyer": buyer,
                            "notice": reference,
                            "revision": 2,
                            "priority": priority,
                            "effective": self.day(offset + r.randint(0, 2)),
                            "recorded": self.day(r.randint(5, 12)),
                            "action": r.choice([action, "withdrawn"]),
                        }
                    )
        r.shuffle(rows)
        return {"rows": rows}

    def records(self, anchor, parties, tests, books):
        seller, filing, close, amount = anchor
        r = self.rng
        periods = books * 3
        runs = [self.ref()[2:10] for _ in range(periods)]
        groups = {self.ref()[2:10]: runs[i : i + 3] for i in range(0, periods, 3)}
        docs = {
            "terms": {
                "seller": seller,
                "filing": filing,
                "close": close,
                "cutoff": self.day(7),
                "receivables": amount,
                "buyers": parties,
                "runs": runs,
                "books": groups,
                "tests": list(tests),
                "currency": "GBP",
            }
        }
        unit = amount // (periods * WIDTH * 100)
        deposit = 8 * unit
        remaining = amount
        for book, batch in groups.items():
            totals = dict.fromkeys(parties, 0)
            order = r.sample(parties, WIDTH)
            # Recurring tariffs on three runs. Mirrored changes allow multiple
            # counterparty reconstructions even with exact statement totals.
            rates = [r.randint(84, 114) for _ in parties]
            tariffs = [
                rates,
                [200 - n for n in rates],
                [r.randint(85, 115) for _ in range(WIDTH // 2)],
            ]
            tariffs[2].extend(200 - n for n in tariffs[2][:])
            r.shuffle(tariffs[2])
            r.shuffle(tariffs)
            for run, tariff in zip(batch, tariffs):
                rows = []
                for i, b in enumerate(order):
                    candidates = {b, order[i ^ 1]}
                    candidates.update(
                        r.sample([x for x in parties if x not in candidates], 2)
                    )
                    balance = unit * (tariff[i] - 100) + amount // (periods * WIDTH)
                    if run == runs[-1] and i == WIDTH - 1:
                        balance = remaining
                    remaining -= balance
                    rows.append(
                        {
                            "id": self.ref(),
                            "gbp": balance,
                            "candidates": sorted(candidates),
                        }
                    )
                    totals[b] += balance
                r.shuffle(rows)
                docs["sales/" + run] = {
                    "date": self.day(-7 * (periods - runs.index(run))),
                    "deposit": deposit,
                    "rows": rows,
                }
                docs["bank/" + run] = self.bank(parties, seller, deposit)
                docs["notices/" + run] = self.notices(parties)
            docs["statement/" + book] = {
                "rows": [
                    {"id": self.ref(), "buyer": n, "gbp": totals[n]}
                    for n in r.sample(parties, WIDTH)
                ]
            }
        guard(remaining == 0, "unreconciled reporting balance")
        return docs


def certificates(docs, pages, groups, rng):
    """Select a clean, an ambiguous and a provably impaired subset of the same sales."""
    by_ref = invoice_index(docs)
    risk = risks(docs, pages)
    statuses = {}
    for group in groups:
        for ref in group[0]:
            run, _ = by_ref[ref]
            statuses[ref] = [risk[run, match[ref]] for match in group]
    clean = [x for x, states in statuses.items() if not any(states)]
    doubtful = [x for x, states in statuses.items() if any(states) and not all(states)]
    failed = [x for x, states in statuses.items() if all(states)]
    count = min(len(clean), max(4, len(statuses) // 3))
    guard(count >= 4 and doubtful and failed, "redraw: need evidence for all outcomes")
    clean = rng.sample(clean, count)
    uncertain = [*clean[1:], rng.choice(doubtful)]
    # Keep the number of nominated lines identical. Include several kinds of
    # finding and several lines whose status depends on the global assignment.
    tests = docs["terms"]["tests"]
    must = [rng.choice(failed)]
    for test in tests:
        choices = [k for k, v in statuses.items() if any(test in row for row in v)]
        guard(choices, "redraw: inactive predicate")
        must.append(rng.choice(choices))
    rng.shuffle(doubtful)
    mixed = list(dict.fromkeys(must + doubtful[: max(2, count // 2)]))
    mixed = (mixed + rng.sample(clean, count))[:count]
    mixed = list(dict.fromkeys(mixed))
    guard(len(mixed) == count, "pool size mismatch")
    for refs in (clean, uncertain, mixed):
        rng.shuffle(refs)

    # The cap is shared by all three certificates. Protect the clean control
    # and at least one assignment in the ambiguous control.
    def exposure(refs):
        limits = dict.fromkeys(docs["terms"]["buyers"], 0)
        for group in groups:
            for b in limits:
                limits[b] += max(
                    sum(by_ref[x][1] for x in refs if m.get(x) == b) for m in group
                )
        return max(limits.values())

    cap = max(exposure(clean), exposure(uncertain))
    return {
        k: {"invoices": v, "gbp": sum(by_ref[x][1] for x in v), "per_buyer_cap": cap}
        for k, v in zip(VARIANTS, (clean, uncertain, mixed))
    }


def generate(
    graph,
    company,
    fraud="facility",
    *,
    seed=1,
    books=2,
    depth=1,
    sectors=(),
    recovery=False,
):
    """Compile one of the supported policies, or an explicit subset of predicates."""
    guard(type(recovery) is bool, "invalid recovery switch")
    guard(type(seed) is int and 0 <= seed < 2**63, "invalid seed")
    guard(
        type(books) is int
        and 1 <= books <= 3
        and type(depth) is int
        and 1 <= depth <= 12,
        "books must be 1..3 and depth 1..12",
    )
    if isinstance(fraud, str):
        tests = POLICIES if fraud == "facility" else (fraud,)
    else:
        guard(isinstance(fraud, (tuple, list)), "invalid policy")
        tests = tuple(fraud)
    guard(
        tests and all(k in POLICIES for k in tests) and len(set(tests)) == len(tests),
        "unknown or repeated facility predicate",
    )
    anchor, buyers, pages = select(graph, company, seed, 3 * books, depth, sectors)
    rng = Random(digest([graph.id, anchor, seed, books, tests]))
    for _ in range(40):
        docs = Writer(rng, anchor[2]).records(anchor, buyers, tests, books)
        try:
            groups = possibilities(docs)
            certs = certificates(docs, pages, groups, rng)
        except Infeasible as exc:
            if str(exc).startswith("redraw:") or "excessively ambiguous" in str(exc):
                continue
            raise
        if recovery:
            docs["archives"] = offers(docs, seed)
        result = {
            key: Case(graph, deepcopy(dict(docs, certificate=value)), deepcopy(pages))
            for key, value in certs.items()
        }
        if all(
            assess(c.docs, pages, groups)["verdict"] == v for v, c in result.items()
        ):
            return result
    raise Infeasible("unable to certify matched controls on this real roster")
