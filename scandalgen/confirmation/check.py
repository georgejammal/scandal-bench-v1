"""Check a policy directly by branching on explanations for discrepancies.

For each candidate, list every minimal set of up to two files that can
account for the response history. No strategy or pair-bitset code is used.
"""

from ..support import Infeasible, guard


def initial(catalog):
    return {x: {frozenset()} for x in catalog["options"]}


def advance(state, q, value):
    sources = set(q["from"])
    left = {}
    for x, alternatives in state.items():
        if q["signs"][x] in ("?", str(value)):
            left[x] = alternatives
            continue
        out = set()
        for bad in alternatives:
            if bad & sources:
                out.add(bad)
            elif len(bad) < 2:
                out.update(bad | frozenset([s]) for s in sources)
        if out:
            left[x] = {bad for bad in out if not any(other < bad for other in out)}
    return left


def posterior(catalog, replies):
    state = initial(catalog)
    for code, value in replies.items():
        state = advance(state, catalog["tests"][code], value)
    return state


def result_for(catalog, option):
    return (
        sum(catalog["options"][option].values())
        if catalog.get("balance_only")
        else option
    )


def results(catalog, state):
    return {result_for(catalog, k) for k in state}


def verify(catalog, policy, depth=13):
    """Either returns a proof summary or the first admissible counterexample."""
    stats = {"leaves": 0, "max_depth": 0, "nodes": 0}
    trail = {}

    def visit(state, tree):
        if not state:
            return
        stats["nodes"] += 1
        if type(tree) is (int if catalog.get("balance_only") else str):
            guard(results(catalog, state) == {tree}, "wrong or ambiguous leaf")
            stats["leaves"] += 1
            stats["max_depth"] = max(stats["max_depth"], len(trail))
            return
        guard(type(tree) is list and len(tree) == 3, "missing reachable branch")
        key = tree[0]
        guard(len(trail) < depth, "excessive depth")
        guard(
            type(key) is str and key in catalog["tests"] and key not in trail,
            "invalid or repeated request",
        )
        for value in (0, 1):
            trail[key] = value
            visit(advance(state, catalog["tests"][key], value), tree[value + 1])
            del trail[key]

    try:
        visit(initial(catalog), policy)
    except Infeasible as exc:
        options = posterior(catalog, trail)
        return {
            "valid": False,
            "reason": str(exc),
            "history": list(trail.items()),
            "survivors": sorted(options),
        }
    return {"valid": True, **stats}
