"""Reduce a binding invoice schedule to 64 costs per packet."""

from functools import lru_cache
from itertools import product

from ..discovery.matching import turn
from ..support import guard


def choices(study, key):
    """Possible effective reversals in each log before choosing its master."""
    packet = study.packets[key]
    names = tuple(name for name, _ in packet["keys"][0])
    guard(
        len(set(names)) == 3 and names == tuple(name for name, _ in packet["keys"][1]),
        "master identities must persist across readings",
    )
    outcomes = [set() for _ in range(6)]
    for i, keys in enumerate(packet["keys"]):
        for j, (_, flip) in enumerate(keys):
            codes = study.masks[key][i][j] if study.masks else ()
            outcomes[3 * i + j].update(
                flip ^ (sum(code in world for code in codes) % 2)
                for world in study.worlds
            )
    return tuple(str(i) + m for i in range(2) for m in names), outcomes


def orientations(flags, bits):
    return tuple(
        tuple(sorted({bit ^ bits[j] for j in (i, i + 3) for bit in flags[j]}))
        for i in range(3)
    )


def common_rows(packet, flips):
    # Intersection distributes over conjunction, even for correlated flips.
    tables = []
    for base, pair, flags in zip(packet["tables"], packet["pairs"], flips):
        variants = [turn(base, pair, f) for f in sorted(flags)]
        tables.append(
            [sorted(set.intersection(*map(set, rows))) for rows in zip(*variants)]
        )
    return tables


def local(invoices, tables):
    dispatch, inspect, release = tables
    options = [
        [(v, c) for v in visits for c in inspect[v] if c in release[j]]
        for j, visits in enumerate(dispatch)
    ]
    order = sorted(range(len(options)), key=lambda j: len(options[j]))

    @lru_cache(None)
    def search(i, used, spent):
        if i == len(order):
            return 0, ()
        j = order[i]
        best = None
        for v, c in options[j]:
            if used >> v & 1 or spent >> c & 1:
                continue
            cost, rows = search(i + 1, used | 1 << v, spent | 1 << c)
            if best is None or cost < best[0]:
                best = cost, ((j, v, c), *rows)
            if not cost:
                return best
        amount = invoices[j][1]
        if best is None or amount < best[0]:
            cost, rows = search(i + 1, used, spent)
            if best is None or cost + amount < best[0]:
                best = cost + amount, rows
        return best

    cost, rows = search(0, 0, 0)
    assigned = {j: (v, c) for j, v, c in rows}
    search.cache_clear()
    return cost, assigned


def compile_tables(study):
    tables = {}
    for k, packet in study.packets.items():
        names, flags = choices(study, k)
        costs = {}
        cache = {}
        for bits in product((0, 1), repeat=6):
            sides = orientations(flags, bits)
            if sides not in cache:
                cache[sides] = local(packet["invoices"], common_rows(packet, sides))[0]
            costs[bits] = cache[sides]
        tables[k] = names, costs
    return tables


def schedule(study, crossed):
    """Recover a binding physical allocation with reading-specific master settings."""
    paid = 0
    dropped = []
    for k, packet in study.packets.items():
        names, flags = choices(study, k)
        bits = tuple(int(m in crossed) for m in names)
        cost, rows = local(
            packet["invoices"], common_rows(packet, orientations(flags, bits))
        )
        paid += cost
        dropped.extend(
            ref for j, (ref, _) in enumerate(packet["invoices"]) if j not in rows
        )
    return {
        "gbp": paid,
        "withdraw": sorted(dropped),
        "original": sorted(m[1:] for m in crossed if m[0] == "0"),
        "revised": sorted(m[1:] for m in crossed if m[0] == "1"),
    }
