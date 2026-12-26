"""Minimum cost of a shared Boolean orientation across packet price tables."""

from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import product

from ..support import guard

_CUBES = {n: set(product((0, 1), repeat=n)) for n in (3, 6)}


def _partition(rows, indices):
    """Partition equal-price cells into disjoint conjunctions of fixed bits."""
    if len(rows) == 1 << len(indices):
        yield ()
        return
    fixed = tuple(
        (i, rows[0][i]) for i in indices if all(r[i] == rows[0][i] for r in rows)
    )
    if fixed:
        rest = [i for i in indices if all(i != j for j, _ in fixed)]
        for suffix in _partition(rows, rest):
            yield fixed + suffix
    else:
        i, *rest = indices
        for value in (0, 1):
            for suffix in _partition([r for r in rows if r[i] == value], rest):
                yield ((i, value),) + suffix


def _compile(tables):
    """Charge table minima unconditionally and price any excess exactly once."""
    base = 0
    ids = {}
    penalties = Counter()
    for names, table in tables.values():
        n = len(names)
        minimum = min(table.values())
        base += minimum
        groups = defaultdict(list)
        for bits, cost in table.items():
            if cost > minimum:
                groups[cost - minimum].append(bits)
        for extra, rows in groups.items():
            for cube in _partition(rows, range(n)):
                clause = []
                for i, value in cube:
                    v = ids.setdefault(names[i], len(ids) + 1)
                    clause.append(-v if value else v)
                penalties[tuple(sorted(clause))] += extra
    return base, ids, sorted((cost, clause) for clause, cost in penalties.items())


def _level(solver, paid, previous, top):
    """Sequential count. Entry i means at least k payments among the first i+1."""
    current = [0] * len(paid)
    for i, flag in enumerate(paid):
        # kth payment occurs either earlier or here after k-1 earlier ones.
        if previous and (not i or not previous[i - 1]):
            continue
        top += 1
        current[i] = top
        earlier = [current[i - 1]] if i and current[i - 1] else []
        need = [previous[i - 1]] if previous else []
        if earlier:
            solver.add_clause([-earlier[0], top])
        solver.add_clause([-flag, *(-x for x in need), top])
        for x in (flag, *need):
            solver.add_clause([-top, *earlier, x])
    return current, top


def _ordered(terms, top):
    """Search by number of paid penalties, then eliminate dominated prices."""
    from pysat.solvers import Cadical195

    # The all-straight orientation gives an upper bound and a valid witness.
    best = sum(w for w, c in terms if all(lit > 0 for lit in c))
    witness = []
    costs = [w for w, _ in terms]
    with Cadical195() as solver:
        paid = []
        for _, clause in terms:
            top += 1
            paid.append(top)
            solver.add_clause([*clause, top])
            for lit in clause:
                solver.add_clause([-top, -lit])
        if solver.solve(assumptions=[-p for p in paid]):
            return 0, solver.get_model()
        # Small price differences should not inflate the cardinality bound.
        # Branch on the number of larger payments. The cheaper ones stay in
        # the objective and are covered directly by the improvement cuts.
        # The 60% median split affects search order only.
        split = bisect_left(costs, (3 * costs[len(costs) // 2] + 4) // 5)
        minor = list(zip(paid[:split], costs[:split]))
        costs, paid = costs[split:], paid[split:]
        levels = []
        previous = []
        floor = 0
        for k in range(len(costs) + 1):
            if floor >= best:
                break
            level, top = _level(solver, paid, previous, top)
            levels.append(level)
            previous = level
            more = [level[-1]] if k < len(costs) else []
            while solver.solve(assumptions=[-x for x in more]):
                model = set(solver.get_model())
                chosen = [w for p, w in zip(paid, costs) if p in model]
                extras = [(p, w) for p, w in minor if p in model]
                price = sum(chosen) + sum(w for p, w in extras)
                if price < best:
                    best, witness = price, model
                # Any cheaper solution with k large payments must reduce
                # at least one sorted price or avoid a paid minor penalty.
                cut = []
                needed = best - sum(chosen)
                for p, w in reversed(extras):
                    if needed <= 0:
                        break
                    cut.append(-p)
                    needed -= w
                for j, w in enumerate(chosen):
                    end = bisect_left(costs, w) - 1
                    if end >= j:
                        cut.append(levels[j][end])
                solver.add_clause([*more, *cut])
                if k:
                    # Even the k-1 cheapest together cost floor-costs[k-1].
                    end = bisect_left(costs, best - floor + costs[k - 1]) - 1
                    if end < k - 1:
                        break
                    solver.add_clause([*more, levels[k - 1][end]])
            solver.add_clause(more)
            if k < len(costs):
                floor += costs[k]
    return best, witness


def _weighted(terms):
    """Use ordinary weighted MaxSAT for many low-arity, conflicting penalties."""
    from pysat.examples.rc2 import RC2
    from pysat.formula import WCNF

    formula = WCNF()
    for cost, clause in terms:
        formula.append(list(clause), weight=cost)
    with RC2(formula, solver="cadical195", adapt=True) as solver:
        model = solver.compute()
        return solver.cost, model


def _direct(tables):
    """Return exact minimum GBP and one sorted set of true master IDs."""
    base, ids, terms = _compile(tables)
    if not terms:
        return base, []
    if sum(len(row) == 3 for _, row in terms) * 2 >= len(terms):
        cost, model = _ordered(terms, len(ids))
    else:
        cost, model = _weighted(terms)
    positive = set(model)
    chosen = {name for name, id_ in ids.items() if id_ in positive}
    return base + cost, sorted(chosen)


def _pairs(tables):
    """Get the common first-to-second reading correspondence, when present."""
    other = {}
    for names, _ in tables.values():
        if len(names) != 6:
            return None
        for x, y in zip(names[:3], names[3:]):
            if other.setdefault(x, y) != y:
                return None
    if len(set(other.values())) != len(other) or set(other).intersection(
        other.values()
    ):
        return None
    return other


def _paired(tables, other):
    """Branch on whether each card differs between readings.

    Minimize each packet over its first-reading orientation, for every fixed
    difference pattern. Adding these local minima gives a rigorous lower bound
    because different packets may have chosen incompatible orientations.
    """
    unary = {m: [0, 0] for m in other}
    factors = []
    constant = 0
    for names, table in tables.values():
        projected = {}
        for bits, price in table.items():
            diff = tuple(a ^ b for a, b in zip(bits[:3], bits[3:]))
            projected.setdefault(diff, {})[bits[:3]] = price
        lower = {d: min(t.values()) for d, t in projected.items()}
        base = min(lower.values())
        constant += base
        lower = {d: v - base for d, v in lower.items()}
        # Move unavoidable unary prices out of the table. Every residual
        # stays nonnegative, so unassigned residuals can be omitted safely.
        for i, m in enumerate(names[:3]):
            for value in (0, 1):
                group = [d for d in lower if d[i] == value]
                amount = min(lower[d] for d in group)
                unary[m][value] += amount
                for d in group:
                    lower[d] -= amount
        factors.append((names[:3], lower, projected))

    order = sorted(other, key=lambda m: abs(unary[m][0] - unary[m][1]), reverse=True)
    rank = {m: i for i, m in enumerate(order)}
    completed = [[] for m in order]
    for names, lower, _ in factors:
        completed[max(rank[m] for m in names)].append((names, lower))
    best = sum(max(table.values()) for _, table in tables.values()) + 1
    witness = []
    diff = {}

    def key(names):
        return tuple(diff[m] for m in names)

    def search(i, bound):
        nonlocal best, witness
        if bound >= best:
            return
        if i == len(order):
            reduced = {
                j: (names, projected[key(names)])
                for j, (names, _, projected) in enumerate(factors)
            }
            value, true = _direct(reduced)
            if value < best:
                best = value
                witness = sorted(
                    true + [other[m] for m in other if (m in true) ^ diff[m]]
                )
            return
        m = order[i]
        for b in sorted((0, 1), key=unary[m].__getitem__):
            diff[m] = b
            cost = bound + unary[m][b] - min(unary[m])
            if cost < best:
                cost += sum(lower[key(ns)] for ns, lower in completed[i])
                search(i + 1, cost)

    search(0, constant + sum(min(costs) for costs in unary.values()))
    return best, witness


def minimize(tables):
    """Return exact minimum GBP and a sorted list of true master IDs."""
    # Validate even when all expensive branches would otherwise be pruned.
    for names, table in tables.values():
        guard(
            len(names) in _CUBES
            and len(set(names)) == len(names)
            and table.keys() == _CUBES[len(names)]
            and all(isinstance(b, int) for bits in table for b in bits),
            "invalid orientation table",
        )
        guard(
            all(type(cost) is int and cost >= 0 for cost in table.values()),
            "invalid cost",
        )
    other = _pairs(tables)
    optimum, witness = _paired(tables, other) if other else _direct(tables)
    chosen = set(witness)
    value = sum(
        table[tuple(int(m in chosen) for m in names)]
        for names, table in tables.values()
    )
    guard(value == optimum, "price and witness disagree")
    return value, witness
