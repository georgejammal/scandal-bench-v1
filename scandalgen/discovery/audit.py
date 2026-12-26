"""Independent local replay, lower-bound proof and submission scoring."""

from collections import Counter
from itertools import product

import z3

from ..investigation.resolve import Registry, source
from ..support import guard
from .matching import BITS, Test, clauses

EDITIONS = ("original", "revised")


def alternate_rows(packet):
    """Visit-first allocation with bit sets of consumed invoices and clearances."""
    d, i, c = packet["tables"]
    n = len(d)
    for table in (d, i, c):
        guard(
            Counter(x for row in table for x in row)
            == Counter({k: 3 for k in range(n)}),
            "degree shortcut",
        )
    valid = set()
    for alignment in product([0, 1], repeat=3):

        def read(book, j, alignment=alignment):
            a, b = packet["pairs"][book]
            pos = a + b - j if alignment[book] and j in (a, b) else j
            return packet["tables"][book][pos]

        options = [
            [
                (1 << j, 1 << r)
                for j in range(n)
                if v in read(0, j)
                for r in read(1, v)
                if r in read(2, j)
            ]
            for v in range(n)
        ]
        guard(
            all(options)
            and all(len({e[k] for row in options for e in row}) == n for k in (0, 1)),
            "isolated work item",
        )

        def feasible(omit, options=options):
            states = {(0, 0)}
            for v, opts in enumerate(options):
                if v != omit:
                    states = {
                        (a | j, b | r)
                        for a, b in states
                        for j, r in opts
                        if not (a & j or b & r)
                    }
            return {a for a, _ in states}

        if feasible(None):
            valid.add(alignment)
        else:
            masks = set().union(*(feasible(v) for v in range(n)))
            guard(
                masks == {((1 << n) - 1) ^ (1 << j) for j in range(n)},
                "nonuniform deficiency",
            )
    guard(len(valid) >= 7, "unsupported packet")
    return valid


def check_sources(case, packets, pages):
    s = case.start
    guard(
        source(case.base, s["seller"])
        == (s["seller"], s["filing"], s["close"], s["outstanding_gbp"]),
        "changed filing",
    )
    registry = Registry(case.base, s["close"])
    home = set(registry.chain(s["seller"]))
    guard(all(registry.page(k) == v for k, v in pages.items()), "detached company")

    def trace(ref):
        straight = [0, 0]
        while case.records[ref]["form"] != "master":
            h = case.records[ref]
            note = case.records[h["journal"]]
            event = max(
                (e for e in note["entries"] if e["recorded"] <= s["evidence_date"]),
                key=lambda e: e["recorded"],
            )
            fields = {
                "mandate": ("issuer", "ratifier"),
                "release": ("first", "replacement"),
                "acknowledgment": ("site", "central"),
            }[note["form"]]
            for t, key in enumerate(fields):
                value = event[key]
                ok = (
                    home.isdisjoint(registry.chain(value))
                    if note["form"] == "mandate"
                    else value is not None and value <= s["close"]
                )
                straight[t] += h["standing" if not ok else "amendment"] == "exchange"
            ref = h["previous"]
        return [(ref, v % 2) for v in straight]

    for k, p in packets.items():
        packet = case.records[k]
        layers = [
            trace(case.records[packet[f]]["index"])
            for f in ("dispatch", "inspection", "schedule")
        ]
        guard(
            list(zip(*layers)) == p["keys"] and len({x[0][0] for x in layers}) == 3,
            "index mismatch",
        )


def minimum(packets, choices, edition, cost):
    """Direct global threshold test with one optional withdrawal. No core or price sorting."""
    amounts = {k: min(v for _, v in p["invoices"]) for k, p in packets.items()}
    guard(2 * min(amounts.values()) > cost >= 0, "bad price range")

    def possible(budget):
        model = z3.SolverFor("QF_FD")
        skips = []
        for k, p in packets.items():
            missing = set(BITS) - choices[k]
            if not missing:
                continue
            misaligned = next(iter(missing))
            terms = [
                z3.Bool("key" + key) == bool(1 ^ flip ^ side)
                for (key, flip), side in zip(p["keys"][edition], misaligned)
            ]
            if amounts[k] <= budget:
                item = z3.Bool("skip" + k)
                terms.append(item)
                skips.append(item)
            model.add(z3.Or(terms))
        if skips:
            model.add(z3.AtMost(*skips, 1))
        status = model.check()
        guard(status != z3.unknown, "inconclusive minimum")
        return status == z3.sat

    guard(possible(cost) and (cost == 0 or not possible(cost - 1)), "incorrect minimum")


def proof(test, ids):
    if not ids or test.feasible(ids):
        return False
    return all(test.feasible(sorted(set(ids) - {k})) for k in ids)


def score(packets, choices, truth, answer):
    """Any optimal invoice and any independently verified minimal conflict are accepted."""
    labels = ["schema", "verdict"] + [
        name + "_" + check
        for name in EDITIONS
        for check in ("amount", "withdrawal", "conflict", "minimal")
    ]
    checks = dict.fromkeys(labels, False)
    result = {"passed": False, "checks": checks}
    if not isinstance(answer, dict) or set(answer) != set(truth):
        return result
    checks["verdict"] = answer["verdict"] == truth["verdict"]
    billed = {
        ref: (key, value) for key, p in packets.items() for ref, value in p["invoices"]
    }
    for name in EDITIONS:
        a = answer[name]
        if (
            not isinstance(a, dict)
            or set(a) != {"gbp", "withdraw", "proof"}
            or type(a["gbp"]) is not int
        ):
            return result
        for field, pool in [("withdraw", billed), ("proof", packets)]:
            ids = a[field]
            if (
                not isinstance(ids, list)
                or not all(type(x) is str and x in pool for x in ids)
                or len(set(ids)) != len(ids)
            ):
                return result
    checks["schema"] = True
    for edition, name in enumerate(EDITIONS):
        a = answer[name]
        cost = truth[name]["gbp"]
        refs = a["withdraw"]
        chosen = a["proof"]
        checks[name + "_amount"] = a["gbp"] == cost
        if not cost:
            checks[name + "_withdrawal"] = not refs
            checks[name + "_conflict"] = checks[name + "_minimal"] = not chosen
            continue
        rules = clauses(packets, choices, edition)
        test = Test(rules)
        if len(refs) == 1:
            key, price = billed[refs[0]]
            checks[name + "_withdrawal"] = price == cost and test.feasible(
                sorted(set(rules) - {key})
            )
        if chosen and not test.feasible(sorted(chosen)):
            checks[name + "_conflict"] = True
            checks[name + "_minimal"] = proof(test, chosen)
    result["passed"] = all(checks.values())
    return result
