"""Public archive index, exact set cover and reproducible search baselines.

One anchor batch per weekly run is filed in all four duplicate archives.
Cross-references give other batches four to eight locations. The anchor
batches are indistinguishable by ID. They prove a floor on calls but do
not give a cover. A qualifying layout is sampled by solving its public index.
"""

from collections import Counter
from itertools import combinations
from random import Random


def _partition(rows, n):
    """Find disjoint minimum-degree records exhausting all boxes, if any."""
    from pysat.solvers import Cadical195

    degree = min(map(len, rows))
    if n % degree:
        return []
    candidates = [r for r in rows if len(r) == degree]
    incident = [[] for _ in range(n)]
    for j, row in enumerate(candidates, 1):
        for v in row:
            incident[v - 1].append(j)
    with Cadical195(bootstrap_with=incident) as sat:
        for group in incident:
            for a, b in combinations(group, 2):
                sat.add_clause([-a, -b])
        if sat.solve():
            return [candidates[v - 1] for v in sat.get_model() if v > 0]
    return []


def _solve(index, limit, conflicts=None):
    from pysat.solvers import Cadical195, Minicard

    boxes = sorted(index)
    by_record = {}
    for j, box in enumerate(boxes, 1):
        for bundle in sorted(set(index[box])):
            by_record.setdefault(bundle, []).append(j)
    if not by_record:
        return []
    rows = list(by_record.values())
    groups = _partition(rows, len(boxes))
    if len(groups) > limit:
        return None
    if groups and len(groups) < limit and conflicts is None:
        # A looser cap may still admit a packing-tight solution.
        tight_cover = _solve(index, len(groups), 40000)
        if tight_cover is not None:
            return tight_cover
    # At the packing bound each group must contribute exactly one box.
    # With slack or no packing, fall back to the full cardinality constraint.
    tight = bool(groups) and len(groups) == limit
    with (Cadical195 if tight else Minicard)(bootstrap_with=rows) as sat:
        if tight:
            for row in groups:
                for a, b in combinations(row, 2):
                    sat.add_clause([-a, -b])
        elif limit < len(boxes):
            sat.add_atmost(list(range(1, len(boxes) + 1)), limit)
        if conflicts is None:
            result = sat.solve()
        else:
            sat.conf_budget(conflicts)
            result = sat.solve_limited()
        if result:
            return [boxes[v - 1] for v in sat.get_model() if v > 0]
    return None


def cover(index: dict[str, list[str]], limit: int = 52) -> list[str] | None:
    """Return a full cover within the call cap, or None only on infeasibility."""
    if limit < 0:
        return None
    return _solve(index, limit)


def layout(bundle_ids: list[str], seed: int) -> dict[str, list[str]]:
    """Compile from sorted IDs. Only the compiler ever uses the random seed."""
    if len(bundle_ids) != 320 or len(set(bundle_ids)) != 320:
        raise ValueError("expected 320 distinct bundles")
    rng = Random(seed)
    for _ in range(64):
        refs = sorted(bundle_ids)
        rng.shuffle(refs)
        boxes = [f"bx{rng.getrandbits(64):016x}" for _ in range(208)]
        if len(set(boxes)) != len(boxes):
            continue
        index = {b: [refs[i // 4]] for i, b in enumerate(boxes)}
        for i, ref in enumerate(refs[52:]):
            for b in rng.sample(boxes, 4 if i < 95 else rng.randint(6, 8)):
                index[b].append(ref)
        # Avoid nearly empty folders without exposing a singleton record.
        degree = Counter(r for records in index.values() for r in records)
        for box in boxes:
            for _attempt in range(100):
                if len(index[box]) >= 4:
                    break
                ref = rng.choice(refs[147:])
                if ref not in index[box] and degree[ref] < 8:
                    degree[ref] += 1
                    index[box].append(ref)
        if min(map(len, index.values())) < 4:
            continue
        index = {b: sorted(index[b]) for b in sorted(index)}
        if _solve(index, 52, 40000) and min(baselines(index).values()) > 52:
            return index
    raise RuntimeError("no qualifying archive within sampling allowance")


def baselines(index: dict[str, list[str]], limit: int = 52) -> dict[str, int]:
    """Best complete cover sizes, continuing past the cap to measure the gap."""
    trials = [_trial(index, limit, seed) for seed in (1201, 3847, 6503)]
    return {name: min(t[name] for t in trials) for name in trials[0]}


def _trial(index, limit, seed):
    rng = Random(seed)
    boxes = sorted(index)
    frequency = Counter(ref for b in boxes for ref in set(index[b]))
    if not frequency:
        return {}
    bit = {ref: 1 << i for i, ref in enumerate(sorted(frequency))}
    masks = [sum(bit[ref] for ref in set(index[b])) for b in boxes]
    full = (1 << len(bit)) - 1
    ids = list(range(len(boxes)))

    def union(selection):
        result = 0
        for j in selection:
            result |= masks[j]
        return result

    def trim(order):
        suffix = [0]
        for j in reversed(order):
            suffix.append(suffix[-1] | masks[j])
        used = 0
        kept = []
        for j in order:
            suffix.pop()
            if masks[j] & ~(used | suffix[-1]):
                kept.append(j)
                used |= masks[j]
        return kept

    def greedy(order, initial=()):
        picked = list(initial)
        left = full ^ union(picked)
        while left:
            j = max(order, key=lambda i: (masks[i] & left).bit_count())
            picked.append(j)
            left &= ~masks[j]
        return trim(picked)

    def prefix(order):
        used = 0
        for k, i in enumerate(order, 1):
            used |= masks[i]
            if used == full:
                return k

    rare = sorted(
        ids, key=lambda i: -sum(1 / frequency[r] for r in sorted(index[boxes[i]]))
    )
    result = {"frequency": prefix(rare), "greedy": len(greedy(ids))}
    best = min((greedy(rng.sample(ids, len(ids))) for _ in range(96)), key=len)
    result["random_greedy"] = len(best)
    result["sampling"] = min(len(trim(rng.sample(ids, len(ids)))) for _ in range(512))
    # Destroy and repair, accepting sideways moves on equal cost.
    for _ in range(2000):
        if len(best) <= limit:
            break
        rng.shuffle(ids)
        keep = rng.sample(best, max(0, len(best) - rng.randint(2, 7)))
        candidate = greedy(ids, keep)
        if len(candidate) <= len(best):
            best = candidate
    result["local_search"] = len(best)
    return result
