"""Independent strict lower-bound check on the price of a fixed allocation."""

from collections import defaultdict
from itertools import product

import z3

from ..support import guard

_CUBES = {n: frozenset(product((0, 1), repeat=n)) for n in (3, 6)}


def _reduce(tables):
    """Eliminate dominated relative orientations of the two readings.

    Each second-reading card must occur exclusively with one first-reading
    card, in matching columns. Fall back to the full tables otherwise. For
    a proposed parity, changing a disagreeing pair to agree changes each
    incident price by at most the largest signed increase in its table.
    If these bounds sum to at most zero, at least one optimum uses the
    proposed parity. Enforcing one such relation cannot invalidate the
    other comparisons, as we change only the second card in each pair.
    """
    paired = {}
    first = set()
    for names, _ in tables:
        if len(names) != 6:
            return tables
        first.update(names[:3])
        for a, b in zip(names, names[3:]):
            if paired.setdefault(b, a) != a:
                return tables
    if first.intersection(paired):
        return tables

    fixed = {}
    while True:
        change = defaultdict(lambda: [0, 0])
        for names, prices in tables:
            for j, b in enumerate(names[3:], 3):
                if b in fixed:
                    continue
                for proposed in (0, 1):
                    change[b][proposed] += max(
                        prices[bits[:j] + (1 - bits[j],) + bits[j + 1 :]] - cost
                        for bits, cost in prices.items()
                        if bits[j] ^ bits[j - 3] != proposed
                    )
        new = {
            b: values.index(min(values))
            for b, values in change.items()
            if min(values) <= 0
        }
        if not new:
            break
        fixed.update(new)
        narrowed = []
        for names, prices in tables:
            checks = [(j, new[b]) for j, b in enumerate(names[3:], 3) if b in new]
            trimmed = {
                bits: cost
                for bits, cost in prices.items()
                if all(bits[j] ^ bits[j - 3] == p for j, p in checks)
            }
            narrowed.append((names, trimmed))
        tables = narrowed

    reduced = []
    for names, prices in tables:
        keep = [j for j, b in enumerate(names) if b not in fixed]
        reduced.append(
            (
                tuple(names[j] for j in keep),
                {tuple(bits[j] for j in keep): price for bits, price in prices.items()},
            )
        )
    return reduced


def certify_price(tables, total):
    """True exactly when no shared orientation costs strictly less than total.

    This is only the lower bound. The caller separately checks an attainable
    schedule at total. Each table contributes its unavoidable minimum. For the
    remainder, a Boolean records each distinct positive local surcharge. The
    actual assignment forces its surcharge via implication. Other surcharges
    are free to be false and cannot help meet the strict upper bound, so this
    one-way encoding is exact.
    """
    guard(type(total) is int and total >= 0, "invalid claimed price")
    for names, prices in tables.values():
        guard(
            len(names) in _CUBES
            and len(set(names)) == len(names)
            and prices.keys() == _CUBES[len(names)]
            and all(type(v) is int and v >= 0 for v in prices.values()),
            "invalid local cost table",
        )
    cutoff = total
    local = []
    for names, prices in _reduce(list(tables.values())):
        low = min(prices.values())
        cutoff -= low
        if low != max(prices.values()):
            local.append((names, prices, low))
    if cutoff <= 0:
        return True
    if sum(max(table.values()) - low for _, table, low in local) < cutoff:
        return False

    cards = {}
    clauses = []
    payments = []
    for names, prices, low in local:
        for name in names:
            if name not in cards:
                cards[name] = z3.Bool(f"master_{len(cards)}")
        selectors = {}
        for bits, amount in prices.items():
            delta = amount - low
            if not delta:
                continue
            match = z3.And(
                *(cards[n] if bit else z3.Not(cards[n]) for n, bit in zip(names, bits))
            )
            if delta >= cutoff:
                clauses.append(z3.Not(match))
                continue
            if delta not in selectors:
                selectors[delta] = z3.Bool(f"paid_{len(payments)}")
                payments.append((selectors[delta], delta))
            clauses.append(z3.Implies(match, selectors[delta]))

    # Z3's PB interface accepts C integer weights. Use unbounded integer
    # arithmetic for large amounts so narrowing cannot affect the result.
    weight_sum = sum(value for _, value in payments)
    if weight_sum >= 2**31:
        solver = z3.Solver()
        solver.add(z3.Sum([z3.If(flag, value, 0) for flag, value in payments]) < cutoff)
    else:
        solver = z3.SolverFor("QF_FD")
        if cutoff <= weight_sum:
            solver.add(z3.PbLe(payments, cutoff - 1))
    solver.add(clauses)
    status = solver.check()
    guard(status != z3.unknown, "inconclusive attestation bound")
    return status == z3.unsat
