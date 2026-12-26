"""Counterfactual work packs. The observable archive contains no private answer fields."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random

from ..graph import NOTICE
from ..investigation.reconcile import shared_path
from ..investigation.resolve import digest, select
from ..support import guard
from . import contract
from .matching import BITS, domains, match

PAIRS = ((0, 0), (0, 1), (1, 0), (1, 1))

ARMS = ("misstatement", "consistent", "insufficient")
FAMILIES = ("mandate", "acknowledgment", "release")
WIDTH = 8


def matrix(r):
    left, right = [r.sample(range(WIDTH), WIDTH) for _ in range(2)]
    return [r.sample([right[(i + j) % WIDTH] for j in range(3)], 3) for i in left]


def packet(r, neutral):
    """All raw projections regular. Even in a blocked state each item has local support."""
    for _ in range(1200):
        p = {
            "tables": [matrix(r) for _ in range(3)],
            "pairs": [r.sample(range(WIDTH), 2) for _ in range(3)],
        }
        tables = domains(p)
        if any(
            not all(t)
            or any(len({e[i] for row in t for e in row}) < WIDTH for i in range(2))
            for t in tables.values()
        ):
            continue
        bad = [xy for xy, t in tables.items() if match(t) is None]
        if neutral and not bad:
            return p, (0, 0, 0)
        if (
            not neutral
            and len(bad) == 1
            and all(match(tables[bad[0]], j) is not None for j in range(WIDTH))
        ):
            return p, bad[0]
    raise ValueError("no locally ambiguous work pack")


def structure(span, r):
    """Grow a jointly supportable archive until the next ordinary packet crosses its boundary."""
    import z3

    from .matching import allow

    keys = list(range(6 * span))

    def generate_row():
        triple = r.sample(keys, 3)
        return list(zip(triple, r.choice(BITS)))

    def possible(rows):
        s = z3.SolverFor("QF_FD")
        s.add(*(allow(row) for row in rows))
        result = s.check()
        guard(result != z3.unknown, "uncertified boundary")
        return result == z3.sat

    pool = [generate_row() for _ in range(42 * span)]
    lo, hi = 0, len(pool)
    guard(not possible(pool), "draw without a contradictory boundary")
    while hi > lo + 1:
        j = (lo + hi) // 2
        if possible(pool[:j]):
            lo = j
        else:
            hi = j
    first = pool[:hi]
    # The smallest inconsistent prefix forces the last packet's disallowed setting.
    # Changing any one index therefore restores support. Keep that property
    # under the second interpretation, with different upstream authorizations.
    second = [row.copy() for row in first]
    changed = 0
    for _ in range(32):
        i = r.randrange(lo)
        j = r.randrange(3)
        k, v = second[i][j]
        second[i][j] = (k, v ^ 1)
        if possible(second[:-1]) and not possible(second):
            changed += 1
            if changed >= 4:
                break
        else:
            second[i][j] = (k, v)
    mask = {k: r.randrange(2) for k in keys}
    rows = []
    for i, (a, b) in enumerate(zip(first, second)):
        variables = tuple(k for k, _ in a)
        rows.append(
            (
                variables,
                [tuple(x for _, x in a), tuple(x ^ mask[k] for k, x in b)],
                False,
                i == lo,
            )
        )
    for _ in range(span * 3):
        rows.append((r.sample(keys, 3), [r.choice(BITS), r.choice(BITS)], True, False))
    r.shuffle(rows)
    return rows, keys


@dataclass
class Case:
    base: object
    start: dict
    records: dict
    pages: dict

    def public(self):
        return {"start": self.start, "records": self.records}

    @property
    def graph(self):
        """Private adjacency projection for auditing. No company insertions."""
        nodes = []
        edges = []

        def links(src, obj, label):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    links(src, v, k)
            elif isinstance(obj, list):
                for v in obj:
                    links(src, v, label)
            elif isinstance(obj, str):
                dst = "C:" + obj if obj in self.pages else obj
                if dst in self.records or dst.startswith(("C:", "F:")):
                    edges.append({"from": src, "kind": label, "to": dst})

        for ref, body in {"D:start": self.start, **self.records}.items():
            nodes.append({"id": ref, "kind": "document", "body": body})
            links(ref, body, "source")
        edges.append(
            {"from": "C:" + self.start["seller"], "kind": "simulation", "to": "D:start"}
        )
        return self.base.apply(
            {
                "root": "C:" + self.start["seller"],
                "base": self.base.id,
                "notice": NOTICE,
                "nodes": nodes,
                "edges": edges,
            }
        )


class Archive:
    def __init__(self, r, anchor, buyers, pages):
        self.r = r
        self.records = {}
        seller, _, close, _ = anchor
        self.close = date.fromisoformat(close)
        self.offices = {
            b: [x for x in buyers if bool(shared_path(pages, seller, x, close)) != b]
            for b in (0, 1)
        }
        guard(all(self.offices.values()), "need both connected and independent offices")

    def day(self, n):
        return (self.close + timedelta(days=n)).isoformat()

    def ref(self):
        return "D:" + self.r.randbytes(10).hex()

    def put(self, **row):
        key = self.ref()
        guard(key not in self.records, "record collision")
        self.records[key] = row
        return key

    def event(self, kind, flags):
        a, b = flags

        def day(ok):
            return self.day(self.r.randint(-12, 0) if ok else self.r.randint(1, 3))

        if kind == "mandate":
            return {
                "issuer": self.r.choice(self.offices[a]),
                "ratifier": self.r.choice(self.offices[b]),
            }
        if kind == "acknowledgment":
            return {"site": day(a), "central": day(b)}

        def lifted(bit):
            return day(bit) if bit or self.r.randrange(2) else None

        return {"first": lifted(a), "replacement": lifted(b)}

    def journal(self, kind, bits):
        dates = sorted(self.r.sample(range(4, 13), self.r.randint(2, 5)))
        if dates[0] > 8:
            dates[0] = 4
        final = max(i for i, d in enumerate(dates) if d <= 8)
        rows = [
            dict(
                revision=i + 1,
                recorded=self.day(d),
                **self.event(kind, bits if i == final else self.r.choice(PAIRS)),
            )
            for i, d in enumerate(sorted(dates))
        ]
        self.r.shuffle(rows)
        return self.put(form=kind, entries=rows)

    def route(self, master, offsets, anchor=None):
        carry = list(offsets)
        previous = master
        count = self.r.randint(2, 4)
        switch = None
        chosen = self.r.randrange(count - 1)
        for i in range(count):
            fixed = anchor and chosen == i
            kind, bits = (
                anchor if fixed else (self.r.choice(FAMILIES), self.r.choice(PAIRS))
            )
            before = self.r.randrange(2) if i < count - 1 else carry[0] ^ bits[0]
            if i == count - 1:
                # The last leg closes the register. An independently fixed
                # journal may instead be placed on the preceding leg.
                guard(not fixed, "reserved final handover")
                bits = (carry[0] ^ before, carry[1] ^ before)
            for k in range(2):
                carry[k] ^= before ^ bits[k]
            actions = ["retain", "exchange"]
            previous = self.put(
                form="handover",
                previous=previous,
                standing=actions[before],
                amendment=actions[1 - before],
                journal=self.journal(kind, bits),
            )
            if fixed:
                switch = previous
        guard(not any(carry), "alignment mismatch")
        return previous, switch


def generate(graph, company, family="mandate", *, seed=7, span=5, depth=2, sectors=()):
    guard(family in FAMILIES, "unsupported endorsement family")
    guard(
        type(seed) is int
        and 0 <= seed < 2**63
        and type(span) is int
        and 3 <= span <= 28,
        "invalid seed or span",
    )
    guard(type(depth) is int and 1 <= depth <= 12, "invalid control depth")
    anchor, buyers, pages = select(graph, company, seed, 12, depth, sectors)
    seller, filing, close, total = anchor
    r = Random(digest(["discovery-v1", graph.id, seller, family, seed, span]))
    archive = Archive(r, anchor, buyers, pages)
    rows, keys = structure(span, r)
    masters = {
        k: archive.put(form="master", serial=r.randbytes(5).hex())
        for k in keys
        if any(k in row[0] for row in rows)
    }
    count = len(rows) * WIDTH
    base, rem = divmod(total, count)
    guard(base >= 40, "too many service calls for the filing")
    money = []
    for _ in range(count // 2):
        delta = abs(r.randint(0, base // 4) - r.randint(0, base // 4))
        money.extend([base - delta, base + delta])
    for j in range(rem):
        money[j] += 1
    r.shuffle(money)
    entries = []
    switches = {}
    blanks = [(0, 0), (0, 1)]
    for variables, bits, neutral, hinge in rows:
        p, bad = packet(r, neutral)
        logs = []
        seat = r.randrange(3)
        for i, key in enumerate(variables):
            fixed = None
            if hinge and i == seat:
                fixed = (1, 1)
            elif neutral and blanks and i == seat:
                fixed = blanks.pop()
            route, swap = archive.route(
                masters[key],
                [pair[i] ^ bad[i] for pair in bits],
                (family, fixed) if fixed is not None else None,
            )
            if fixed is not None:
                switches[fixed] = swap
            logs.append(
                archive.put(
                    form=("dispatch", "inspection", "schedule")[i],
                    index=route,
                    marked=p["pairs"][i],
                    rows=p["tables"][i],
                )
            )
        items = [["I:" + r.randbytes(8).hex(), money.pop()] for _ in range(WIDTH)]
        entries.append(
            archive.put(
                form="packet",
                account=r.choice(buyers),
                invoices=items,
                dispatch=logs[0],
                inspection=logs[1],
                schedule=logs[2],
            )
        )
    next_page = None
    for k in range(0, len(entries), 10):
        next_page = archive.put(
            form="statement", packets=entries[k : k + 10], continuation=next_page
        )
    start = {
        "notice": NOTICE,
        "mandate": contract.MANDATE,
        "seller": seller,
        "filing": filing,
        "close": close,
        "evidence_date": archive.day(8),
        "outstanding_gbp": total,
        "first_page": next_page,
        "agreement": archive.put(
            form="assurance",
            text=contract.POOL,
            appendix=archive.put(
                form="custody",
                text=contract.INDEX,
                annex=archive.put(
                    form="endorsements",
                    text=contract.RULES,
                    register=archive.put(form="control", text=contract.REGISTER),
                ),
            ),
        ),
    }
    targets = [switches[b] for b in ((1, 1), (0, 0), (0, 1))]
    refs = [archive.records[k]["journal"] for k in targets]
    siblings = {}
    for i, label in enumerate(ARMS):
        records = archive.records.copy()
        for j, key in enumerate(targets):
            records[key] = dict(records[key], journal=refs[(i + j) % 3])
        siblings[label] = Case(
            graph, deepcopy(start), deepcopy(records), deepcopy(pages)
        )
    return siblings
