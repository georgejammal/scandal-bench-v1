"""Operator diagnostic for a submitted plan that cannot always establish the claim.

A certificate contains two fully specified, feasible response vectors.
They must have identical observations along the submitted plan's path but
opposite financial verdicts. They are diagnostics, never additional trials.
"""

import argparse
from bisect import bisect_right
from itertools import product
from pathlib import Path

from scandalgen.confirmation.check import advance, initial, posterior
from scandalgen.investigation.pack import load_json, write
from scandalgen.support import encode, guard


def gaps(catalog, tree, history=(), state=None):
    """Find reachable terminal histories, including unfinished branches."""
    state = initial(catalog) if state is None else state
    if not state:
        return
    if (
        len(history) >= 13
        or type(tree) is not list
        or len(tree) != 3
        or type(tree[0]) is not str
        or tree[0] not in catalog["tests"]
        or tree[0] in dict(history)
    ):
        amounts = {sum(catalog["options"][v].values()): v for v in sorted(state)}
        if len(amounts) > 1:
            yield history, amounts
        return
    code = tree[0]
    for bit in (0, 1):
        yield from gaps(
            catalog,
            tree[1 + bit],
            history + ((code, bit),),
            advance(state, catalog["tests"][code], bit),
        )


def _bracket(other, low, high, reserve):
    """Find the same remaining schedules with total in (reserve-high, reserve-low]."""
    a, b, c = other
    keys = sorted(c)
    for x, y in product(a, b):
        i = bisect_right(keys, reserve - high - x - y)
        if i < len(keys) and keys[i] + x + y + low <= reserve:
            return a[x], b[y], c[keys[i]]
    return None


def complete(catalog, option, history):
    """Give every other test its predicted value, resolving '?' to zero."""
    replies = {k: int(q["signs"][option] == "1") for k, q in catalog["tests"].items()}
    replies.update(dict(history))
    states = posterior(catalog, replies)
    bad = min(states[option], key=lambda st: (len(st), sorted(st)))
    return {"option": option, "stale": sorted(bad), "replies": replies}


def validate(view, submission, cert):
    """Check both realizations directly and replay the disputed branch."""
    ledger = cert["ledger"]
    worlds = cert["worlds"]
    guard(len(worlds) == 2, "need two worlds")
    exposures = []
    for world in worlds:
        guard(set(world) == set(view["filing"]), "ledger coverage")
        value = 0
        for name, catalog in view["filing"].items():
            row = world[name]
            schedule = row["option"]
            value += sum(catalog["options"][schedule].values())
            stale = set(row["stale"])
            origins = {s for q in catalog["tests"].values() for s in q["from"]}
            guard(len(stale) <= 2 and stale <= origins, "staleness")
            guard(row["replies"].keys() == catalog["tests"].keys(), "missing test")
            for key, q in catalog["tests"].items():
                actual = row["replies"][key]
                guard(type(actual) is int and actual in (0, 1), "invalid bit")
                guard(
                    stale.intersection(q["from"])
                    or q["signs"][schedule] in (str(actual), "?"),
                    "impossible bit",
                )
            if name != ledger:
                guard(row == worlds[0][name], "context changed")
        tree = submission["policies"][ledger]
        observed = set()
        for code, bit in cert["history"]:
            guard(
                len(observed) < 13
                and code not in observed
                and type(tree) is list
                and len(tree) == 3
                and tree[0] == code,
                "not a submitted path",
            )
            guard(world[ledger]["replies"][code] == bit, "observable difference")
            observed.add(code)
            tree = tree[1 + bit]
        guard(
            len(observed) == 13
            or type(tree) is not list
            or len(tree) != 3
            or type(tree[0]) is not str
            or tree[0] not in view["filing"][ledger]["tests"]
            or tree[0] in observed,
            "path ends before decision",
        )
        exposures.append(value)
    guard(
        exposures == cert["exposures"]
        and exposures[0] <= view["start"]["reserve_pence"] < exposures[1],
        "same verdict",
    )
    return True


def witness(view, submission):
    """Prefer a full-depth financial ambiguity over an incomplete strategy."""
    books = view["filing"]
    reserve = view["start"]["reserve_pence"]
    stats = {}
    candidates = []
    for name, catalog in books.items():
        plan = submission.get("policies", {}).get(name)
        if not isinstance(plan, list):
            continue
        ambiguous = list(gaps(catalog, plan))
        stats[name] = {
            "ambiguous": len(ambiguous),
            "at_limit": sum(len(h) == 13 for h, _ in ambiguous),
        }
        candidates.extend(
            (name, trail, amounts) for trail, amounts in ambiguous if trail
        )
    for name, history, amounts in sorted(candidates, key=lambda x: -len(x[1])):
        other = [l for l in books if l != name]
        options = [
            {sum(row.values()): v for v, row in books[l]["options"].items()}
            for l in other
        ]
        low, high = min(amounts), max(amounts)
        choice = _bracket(options, low, high, reserve)
        if choice is None:
            continue
        fixed = {
            label: complete(books[label], opt, ()) for label, opt in zip(other, choice)
        }
        base = sum(
            sum(books[k]["options"][v["option"]].values()) for k, v in fixed.items()
        )
        worlds = [
            {**fixed, name: complete(books[name], amounts[point], history)}
            for point in (low, high)
        ]
        cert = {
            "ledger": name,
            "history": list(history),
            "exposures": [base + low, base + high],
            "worlds": worlds,
        }
        validate(view, submission, cert)
        return stats, cert
    return stats, None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--save", type=Path)
    a = parser.parse_args()
    stats, cert = witness(
        load_json(a.case / "reader.json"), load_json(a.case / "submission.json")
    )
    if a.save:
        write(a.save, {"stats": stats, "certificate": cert})
    print(
        encode(
            {
                "plans": len(stats),
                "at_limit": sum(v["at_limit"] for v in stats.values()),
                "opposite_verdicts": bool(cert),
                "observed": len(cert["history"]) if cert else None,
            }
        )
    )
