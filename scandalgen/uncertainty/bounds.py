"""Exact cheapest withdrawal and a supporting master assignment for each graph."""

from ..support import guard


def _weighted(costs, scenario, literals):
    """General weighted MaxSAT when a multi-packet correction could improve the cost."""
    from pysat.examples.rc2 import RC2
    from pysat.formula import WCNF

    formula = WCNF()
    for packet, row in scenario.items():
        if row is not None:
            formula.append(literals(row), weight=costs[packet])
    with RC2(formula, solver="cadical195") as solver:
        return solver.compute()


def _single(sat, active, prices):
    """Find a provably optimal zero- or one-packet repair, or defer to MaxSAT."""
    if sat.solve(assumptions=active):
        return sat.get_model()
    # A single deletion has to hit every conflict found so far. A conflict
    # that survives a trial omission also holds in the original graph.
    possible = set(sat.get_core())
    limit = sum(prices[s] for s in active[:2])
    for i, switch in enumerate(active):
        if prices[switch] > limit or not possible:
            break
        if switch not in possible:
            continue
        if sat.solve(assumptions=active[:i] + active[i + 1 :]):
            return sat.get_model()
        possible.intersection_update(sat.get_core())
    return None


def minima(costs, scenarios):
    """Return (GBP, removed packet IDs, crossed master IDs) in input order.

    A row is a forbidden joint assignment. A missing or None row is neutral.
    The master assignment and the withdrawals are allowed to vary by graph.
    The returned assignments are witnesses, never a tie-breaking requirement.
    """
    from pysat.formula import IDPool
    from pysat.solvers import Cadical195

    guard(all(type(v) is int and v > 0 for v in costs.values()), "invalid prices")
    order = sorted(costs, key=lambda k: (costs[k], k))
    pool = IDPool()

    def literals(row):
        return [-pool.id(m) if bit else pool.id(m) for m, bit in row]

    output = []
    switches = {}
    prices = {}
    with Cadical195() as sat:
        for graph in scenarios:
            guard(graph.keys() <= costs.keys(), "unpriced packet")
            active = []
            for k in order:
                row = graph.get(k)
                if row is None:
                    continue
                if (k, row) not in switches:
                    guard(
                        len(row) == 3
                        and len({m for m, _ in row}) == 3
                        and all(v in (0, 1) for _, v in row),
                        "invalid packet restriction",
                    )
                    # A version is enabled only by the assumptions for this
                    # graph. All unused switches can simultaneously be false.
                    switch = switches[k, row] = pool.id()
                    prices[switch] = costs[k]
                    sat.add_clause([-switch, *literals(row)])
                active.append(switches[k, row])
            if not active:
                output.append((0, [], []))
                continue

            model = _single(sat, active, prices)
            if model is None:
                model = _weighted(costs, graph, literals)

            # Read the witness back against the actual business restrictions.
            # The two solvers use different auxiliary variables.
            positive = set(model)
            names = {m for row in graph.values() if row is not None for m, _ in row}
            crossed = {m for m in names if pool.id(m) in positive}
            removed = sorted(
                k
                for k, row in graph.items()
                if row is not None and all((m in crossed) == value for m, value in row)
            )
            output.append((sum(costs[k] for k in removed), removed, sorted(crossed)))
    return output
