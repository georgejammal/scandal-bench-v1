"""Minimum-cost fixed withdrawal across admissible graphs and contract readings.

A retained packet rules out one assignment to three master cards. A neutral
packet imposes no restriction. A withdrawal releases that packet in every
scenario, but the remaining cards may be oriented anew in each scenario.
"""

from ..support import guard


class RefinementLimit(Exception):
    """Stop screening expensive drafts without releasing an unverified verdict."""


def _clause(row, variables):
    # Block the indicated conjunction by disjoining its negated literals.
    return tuple(-variables[name] if bit else variables[name] for name, bit in row)


def feasible(scenario, removed):
    """Check a proposed withdrawal directly on one scenario without selectors."""
    from pysat.solvers import Cadical195

    dropped = set(removed)
    variables = {}
    with Cadical195() as solver:
        for key, row in scenario.items():
            if key not in dropped and row is not None:
                for master, _ in row:
                    variables.setdefault(master, len(variables) + 1)
                solver.add_clause(_clause(row, variables))
        return solver.solve()


def _compile(solver, scenarios, rank):
    """Install each distinct packet constraint once, guarded by a selector.

    A single SAT call enables the retained constraints in just one scenario.
    All other selectors can be false. Separate calls share learned clauses
    without requiring identical orientations across different scenarios.
    """
    variables = {}
    switches = {}
    for scenario in scenarios:
        rows = []
        for key, row in scenario.items():
            if row is None:
                continue
            packet = rank[key]
            for master, _ in row:
                variables.setdefault(master, len(variables) + len(switches) + 1)
            clause = _clause(row, variables)
            pair = packet, clause
            if pair not in switches:
                switch = len(variables) + len(switches) + 1
                switches[pair] = switch
                solver.add_clause([-switch, *clause])
            rows.append((packet, switches[pair]))
        yield rows


class _Repairs:
    """Branch on packets of a violated conflict, remembering cuts across branches."""

    def __init__(self, solver, scenarios, rank, prices, refinement_limit):
        self.refinement_limit = refinement_limit
        self.solver = solver
        self.scenarios = list(_compile(solver, scenarios, rank))
        self.prices = prices
        self.limit = 2 * prices[0]
        self.answer = None
        # Each conflict is a bit set of packet indices in ascending price order.
        # For each packet keep the inverse bit set of conflicts it would repair.
        self.conflicts = []
        self.hits = [0] * len(prices)

    def conflict(self, chosen):
        """Return zero if all worlds pass, else a mandatory set of alternatives."""
        for i, rows in enumerate(self.scenarios):
            active = [s for packet, s in rows if packet not in chosen]
            if self.solver.solve(assumptions=active):
                continue
            # A smaller conflict permits fewer branches. Every returned core
            # is infeasible on its own, so the cut also applies at the root.
            if (
                self.refinement_limit is not None
                and len(self.conflicts) >= self.refinement_limit
            ):
                raise RefinementLimit
            core = set(self.solver.get_core())
            for s in sorted(core):
                if s in core and not self.solver.solve(assumptions=sorted(core - {s})):
                    core = set(self.solver.get_core())
            self.scenarios[0], self.scenarios[i] = rows, self.scenarios[0]
            mask = 0
            for packet, s in rows:
                if s in core:
                    mask |= 1 << packet
                    self.hits[packet] |= 1 << len(self.conflicts)
            guard(mask, "empty packet conflict")
            self.conflicts.append(mask)
            return mask
        return 0

    def search(self, chosen, cost, available):
        """Explore only actions strictly cheaper than the current bound."""
        missing = (1 << len(self.conflicts)) - 1
        for packet in chosen:
            missing &= ~self.hits[packet]
        if missing:
            conflict = self.conflicts[missing.bit_length() - 1]
        else:
            conflict = self.conflict(chosen)
            if not conflict:
                self.limit, self.answer = cost, chosen
                return

        candidates = conflict & available
        if cost + 2 * self.prices[0] >= self.limit:
            # At most one additional packet can improve the bound. It must
            # hit every unaddressed conflict, including any newly discovered.
            while missing and candidates:
                i = missing.bit_length() - 1
                candidates &= self.conflicts[i]
                missing ^= 1 << i
            while candidates:
                packet = (candidates & -candidates).bit_length() - 1
                price = cost + self.prices[packet]
                if price >= self.limit:
                    return
                trial = (*chosen, packet)
                new = self.conflict(trial)
                if not new:
                    self.limit, self.answer = price, trial
                    return
                candidates &= new
            return

        # Partition the search by the first withdrawn member of this
        # conflict. Earlier members are excluded from all later siblings.
        while candidates:
            bit = candidates & -candidates
            packet = bit.bit_length() - 1
            price = cost + self.prices[packet]
            if price >= self.limit:
                return
            available ^= bit
            candidates ^= bit
            self.search((*chosen, packet), price, available)


def solve(costs, scenarios, *, refinement_limit=None):
    """Return the exact least common price and one sorted list of paid packet IDs.

    Each cost is the cheapest single invoice in a packet whose withdrawal
    restores support for every local orientation. The generator independently
    checks that precondition. Positive prices make larger local deletions
    unnecessary. The global search allows any number of distinct payments.
    """
    from pysat.solvers import Cadical195

    guard(all(type(v) is int and v > 0 for v in costs.values()), "invalid packet price")
    keys = sorted(costs, key=lambda k: (costs[k], k))
    rank = {k: i for i, k in enumerate(keys)}
    prices = [costs[k] for k in keys]
    if not prices:
        guard(all(not any(s.values()) for s in scenarios), "missing packet prices")
        return 0, []
    with Cadical195() as solver:
        search = _Repairs(solver, scenarios, rank, prices, refinement_limit)
        while True:
            search.search((), 0, (1 << len(keys)) - 1)
            if search.answer is not None:
                return search.limit, sorted(keys[i] for i in search.answer)
            # Widen the price bound geometrically until a feasible action
            # is included. Withdrawing every packet is always feasible.
            search.limit += max(prices[0], search.limit // 4)
