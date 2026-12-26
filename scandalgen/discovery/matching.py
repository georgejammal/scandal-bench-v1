"""Packet reconciliation and proof checking without generator state."""

from itertools import product

import z3

from ..support import guard

BITS = tuple(product(range(2), repeat=3))


def turn(matrix, pair, side):
    rows = list(matrix)
    if side:
        a, b = pair
        rows[a], rows[b] = rows[b], rows[a]
    return rows


def triples(packet, x, y, z):
    a, b, c = packet["tables"]
    a = turn(a, packet["pairs"][0], x)
    b = turn(b, packet["pairs"][1], y)
    c = turn(c, packet["pairs"][2], z)
    return [[(v, r) for v in a[j] for r in b[v] if r in c[j]] for j in range(len(a))]


def match(options, omit=None):
    """Exact cover by smallest invoice domain, returning one witness if it exists."""
    order = sorted(
        (i for i in range(len(options)) if i != omit), key=lambda i: len(options[i])
    )
    result = {}

    def visit(index, used, releases):
        if index == len(order):
            return True
        j = order[index]
        for v, r in options[j]:
            if (used >> v) & 1 or (releases >> r) & 1:
                continue
            result[j] = (v, r)
            if visit(index + 1, used | (1 << v), releases | (1 << r)):
                return True
        return False

    return result if visit(0, 0, 0) else None


def domains(packet):
    return {bits: triples(packet, *bits) for bits in BITS}


def relations(packets):
    return {
        name: {xy for xy, t in domains(p).items() if match(t) is not None}
        for name, p in packets.items()
    }


def clauses(packets, choices, edition):
    """Each unsupported local alignment rules out one joint setting."""
    clauses = {}
    for name, p in packets.items():
        clauses[name] = [
            tuple((k, x ^ a) for (k, a), x in zip(p["keys"][edition], bits))
            for bits in BITS
            if bits not in choices[name]
        ]
    return clauses


def allow(row):
    return z3.Or(*(z3.Bool("m" + str(k)) != bool(x) for k, x in row))


class Z3Test:
    def __init__(self, constraints):
        self.solver = z3.SolverFor("QF_FD")
        self.labels = {}
        for k, v in constraints.items():
            if not v:
                continue
            key = z3.Bool("p" + k)
            self.labels[k] = key
            for row in v:
                self.solver.add(z3.Implies(key, allow(row)))
        self.names = {str(x): k for k, x in self.labels.items()}

    def feasible(self, keys):
        status = self.solver.check(*(self.labels[k] for k in keys if k in self.labels))
        guard(status != z3.unknown, "inconclusive investigation")
        return status == z3.sat

    def core(self):
        return {self.names[str(k)] for k in self.solver.unsat_core()}

    def minimal(self):
        if self.feasible(self.labels):
            return set()
        core = self.core()
        for k in sorted(core):
            if k in core and not self.feasible(sorted(core - {k})):
                core = self.core()
        return core


class FastTest(Z3Test):
    """Optional incremental SAT backend for the many subset checks at release scale."""

    def __init__(self, constraints):
        from pysat.solvers import Cadical195

        self.solver = Cadical195()
        self.labels = {}
        ids = {}
        for k, v in constraints.items():
            if not v:
                continue
            switch = len(self.labels) + 1
            self.labels[k] = switch
            for row in v:
                body = []
                for key, x in row:
                    var = ids.setdefault(key, len(constraints) + 1 + len(ids))
                    body.append(var if not x else -var)
                self.solver.add_clause([-switch, *body])
        self.names = {x: k for k, x in self.labels.items()}

    def feasible(self, keys):
        return self.solver.solve(
            assumptions=[self.labels[k] for k in keys if k in self.labels]
        )

    def core(self):
        return {self.names[k] for k in self.solver.get_core()}


def Test(constraints):
    try:
        return FastTest(constraints)
    except ImportError:
        return Z3Test(constraints)


def solve(packets, choices, edition):
    rules = clauses(packets, choices, edition)
    test = Test(rules)
    core = test.minimal()
    if not core:
        return {"gbp": 0, "withdraw": [], "proof": []}
    # A one-invoice correction must touch every conflict. All generated
    # obstructed alignments are repairable by removing any one local invoice.
    candidates = sorted(
        (min((v, k) for k, v in packets[name]["invoices"]), name) for name in core
    )
    for (cost, ref), key in candidates:
        if test.feasible(sorted(test.labels.keys() - {key})):
            j = next(i for i, (k, _) in enumerate(packets[key]["invoices"]) if k == ref)
            guard(
                all(match(t, j) is not None for t in domains(packets[key]).values()),
                "unsupported repair",
            )
            guard(
                2 * min(v for p in packets.values() for _, v in p["invoices"]) > cost,
                "multiple withdrawals may cost less",
            )
            return {"gbp": cost, "withdraw": [ref], "proof": sorted(core)}
    raise ValueError("no one-invoice repair")


def answer(packets, choices=None):
    if choices is None:
        choices = relations(packets)
    a, b = [solve(packets, choices, k) for k in range(2)]
    verdict = (
        "misstatement"
        if min(a["gbp"], b["gbp"])
        else ("insufficient" if a["gbp"] + b["gbp"] else "consistent")
    )
    return {"verdict": verdict, "original": a, "revised": b}
