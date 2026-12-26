"""Graph-quantified answers. Verify any tied optimum, never the generator's planted mapping."""

from collections import Counter
from dataclasses import dataclass

from ..discovery.matching import match, triples
from ..support import guard
from .bounds import minima
from .robust import feasible, solve

READINGS = ("original", "revised")
CATEGORIES = ("both", "original_only", "revised_only", "neither")


@dataclass
class Key:
    answer: dict
    prices: list


def answer(case, *, refinement_limit=None):
    points = minima(case.costs, case.scenarios)
    charges = [p[0] for p in points]
    labels = Counter(
        CATEGORIES[2 * int(a > 0) + int(b > 0)]
        for a, b in zip(charges[::2], charges[1::2])
    )
    counts = {k: labels[k] for k in CATEGORIES}
    verdict = (
        "misstatement"
        if min(charges) > 0
        else "consistent"
        if max(charges) == 0
        else "insufficient"
    )
    response = {"counts": counts, "links": case.links, "verdict": verdict}

    def invoices(dropped):
        return [
            min((v, k) for k, v in case.packets[name]["invoices"])[1]
            for name in dropped
        ]

    for i, reading in enumerate(READINGS):
        response[reading] = {}
        for extreme, func in (("low", min), ("high", max)):
            idx = func(range(i, len(points), 2), key=charges.__getitem__)
            price, removed, crossed = points[idx]
            response[reading][extreme] = {
                "gbp": price,
                "first": sorted(case.worlds[idx // 2]),
                "withdraw": invoices(removed),
                "crossed": crossed,
            }
    amount, common = solve(
        case.costs, case.scenarios, refinement_limit=refinement_limit
    )
    guard(amount >= max(charges), "common action does not cover the worst graph")
    response["protect"] = {"gbp": amount, "withdraw": invoices(common)}
    return Key(response, charges)


def ids(values, pool):
    return (
        type(values) is list
        and all(type(x) is str and x in pool for x in values)
        and len(values) == len(set(values))
    )


def grade(case, key, submission):
    target = key.answer
    billed = {
        ref: (p, j, cost)
        for p, packet in case.packets.items()
        for j, (ref, cost) in enumerate(packet["invoices"])
    }
    serials = {
        m for p in case.packets.values() for layer in p["keys"] for m, _ in layer
    }
    checks = {}
    item = submission if type(submission) is dict else {}
    checks["schema"] = set(item) == set(target)
    checks["verdict"] = item.get("verdict") == target["verdict"]
    checks["links"] = item.get("links") == target["links"]
    counts = item.get("counts")
    checks["counts"] = counts == target["counts"] and all(
        type(x) is int for x in counts.values()
    )

    def paid(row, expected):
        if not isinstance(row, dict) or set(row) != set(expected):
            return False
        price = row["gbp"]
        refs = row["withdraw"]
        return (
            type(price) is int
            and price == expected["gbp"]
            and ids(refs, billed)
            and price == sum(billed[x][2] for x in refs)
        )

    def endpoint(row, expected, i):
        if (
            not paid(row, expected)
            or not ids(row["first"], case.schedule["desks"])
            or not ids(row["crossed"], serials)
        ):
            return False
        world = frozenset(row["first"])
        if (
            world not in case.worlds
            or key.prices[case.worlds.index(world) * 2 + i] != row["gbp"]
        ):
            return False
        crossed = set(row["crossed"])
        dropped = {billed[x][0]: billed[x][1] for x in row["withdraw"]}
        if len(dropped) != len(row["withdraw"]):
            return False
        for k, p in case.packets.items():
            settings = []
            for j, (m, flip) in enumerate(p["keys"][i]):
                changes = case.masks[k][i][j] if case.masks else ()
                settings.append(
                    (int(m in crossed) ^ flip ^ sum(c in world for c in changes)) % 2
                )
            if match(triples(p, *settings), dropped.get(k)) is None:
                return False
        return True

    for i, name in enumerate(READINGS):
        section = item.get(name)
        if not isinstance(section, dict) or set(section) != {"low", "high"}:
            checks["schema"] = False
            section = {}
        for which in ("low", "high"):
            row = section.get(which)
            checks[name + "_" + which] = endpoint(row, target[name][which], i)
    protection = item.get("protect")
    checks["protect_amount"] = paid(protection, target["protect"])
    checks["protect_all"] = False
    if checks["protect_amount"]:
        dropped = {billed[x][0] for x in protection["withdraw"]}
        checks["protect_all"] = len(dropped) == len(protection["withdraw"]) and all(
            feasible(s, dropped) for s in case.scenarios
        )
    return {"passed": all(checks.values()), "checks": checks}
