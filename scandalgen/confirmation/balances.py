"""Opposite timing versions may have exactly the same economic exposure."""

from itertools import product
from random import Random

from ..support import guard
from .build import BRIEF, _freeze, _id
from .check import result_for, verify
from .greedy import investigate
from .strategy import synthesize

INSTRUCTIONS = {
    **BRIEF,
    "evidence": BRIEF["evidence"].replace(
        "a unique option per ledger", "a unique monetary total per ledger"
    ),
    "mandate": "Two timing versions can report the same subledger total while allocating cash to different payment IDs. One fixed version governs ALL tests in its ledger. It suffices to know the exact balance even if its version is uncertain. Also supply a reusable plan per ledger. For EVERY option, stale set and allowed reply pattern, establish the ledger's monetary total in at most 13 tests. Each plan can branch on previous replies. A working plan exists. You need no calls to construct it. The plan need not follow your live route.",
    "answer": "Write answer.json with four keys. selected maps every ledger ID to its established total in integer pence. exposure_pence is the sum of the four. verdict is misstatement if exposure_pence exceeds reserve_pence, otherwise consistent. policies maps every ledger ID to a binary tree. Each leaf is the determined integer balance of that ledger in pence. An internal node is [test ID, subtree if 0, subtree if 1]. Use exact strings for test IDs. Never repeat a test on a path. Unreachable branches may be null. Server receipts supply citations.",
}


def catalogue(rng, payments):
    """Shift an application between two receipts, conserving total collateral."""
    sources = [_id(rng, "s") for _ in range(32)]
    versions = {}
    pairs = []
    totals = set()
    for _ in range(78):
        rate = rng.randint(940, 2135)
        base = {
            p["id"]: p["pence"] * (rate + rng.randint(-200, 200)) // 10000
            for p in payments
        }
        if sum(base.values()) in totals:
            return None
        totals.add(sum(base.values()))
        a, b = rng.sample(payments, 2)
        shift = rng.randint(1, min(a["pence"], b["pence"]) // 100)
        first, second = _id(rng, "v"), _id(rng, "v")
        versions[first] = base
        versions[second] = {
            **base,
            a["id"]: base[a["id"]] - shift,
            b["id"]: base[b["id"]] + shift,
        }
        pairs.append((first, second))
    tests = {}
    for _ in range(60):
        src = rng.sample(sources, 1 + int(rng.random() < 0.6))
        signs = {}
        for x, y in pairs:
            bit = rng.randrange(2)
            signs[x], signs[y] = str(bit), str(bit ^ int(rng.random() < 0.05))
        tests[_id(rng, "t")] = {"signs": signs, "from": src}
    guard(
        len(versions) == 156 and len(tests) == 60 and len(set(sources)) == 32,
        "identifier collision",
    )
    return {"options": versions, "tests": tests, "balance_only": True}


def _hard_replies(rng, catalog, tree):
    found = []
    for _ in range(300):
        choice, observed, bad = _freeze(rng, catalog, tree)
        for method in ("minimax_pairs", "minimax_options"):
            remaining, _seen = investigate(catalog, observed.__getitem__, method)
            if len(remaining) < 2:
                break
        else:
            found.append((choice, observed, bad))
            if len(found) == 4:
                break
    return found


def generate(payments, company, close, seed, *, target):
    guard(target in ("misstatement", "consistent"), "binary outcome required")
    guard(
        len(payments) == 10 and min(p["pence"] for p in payments) >= 10000,
        "payment too small",
    )
    rng = Random(seed)
    filing, pools, effort = {}, {}, {}
    for _ in range(4):
        desk = _id(rng, "l")
        for attempt in range(60):
            catalog = catalogue(rng, payments)
            if not catalog:
                continue
            try:
                tree, work = synthesize(catalog, allowance=18500)
            except TimeoutError:
                continue
            if not tree:
                continue
            guard(verify(catalog, tree)["valid"], "failed independent check")
            choices = _hard_replies(rng, catalog, tree)
            if len(choices) == 4:
                break
        else:
            raise RuntimeError("catalogue search exhausted")
        filing[desk] = catalog
        pools[desk] = choices
        effort[desk] = {"attempts": attempt + 1, "visits": work}
    # Use the same threshold for a paired stress case and its clean control.

    options = []
    for choice in product(*pools.values()):
        amount = sum(
            result_for(filing[d], entry[0]) for d, entry in zip(filing, choice)
        )
        options.append((amount, choice))
    options.sort(key=lambda item: item[0])
    # Never choose the reserve by disclosing an exact answer as a threshold.
    a, b = options[len(options) // 3][0], options[2 * len(options) // 3][0]
    guard((a // 100) + 1 < (b + 99) // 100, "indistinct central schedules")
    reserve = rng.randrange(a // 100 + 1, (b + 99) // 100) * 100
    adverse = [
        row
        for row in options
        if (row[0] > reserve) == (target == "misstatement") and row[0] != reserve
    ]
    exposure, outcome = rng.choice(
        sorted(adverse, key=lambda row: abs(row[0] - reserve))[:12]
    )
    selected, confirm, files = {}, {}, {}
    for desk, (v, replies, sources) in zip(filing, outcome):
        selected[desk] = result_for(filing[desk], v)
        confirm.update(replies)
        files[desk] = sources
    guard(len(filing) == 4 and len(confirm) == 240, "identifier collision")
    start = {
        "close": close,
        "company": company,
        "budget": 64,
        "confirmation_budget": 52,
        "ledgers": sorted(filing),
        "payments": payments,
        "reserve_pence": reserve,
        **INSTRUCTIONS,
    }
    view = {
        "start": start,
        "filing": filing,
        "confirm": confirm,
        "manifest": {},
        "terms": {},
        "tray": {},
        "book": {},
        "advice": {},
    }
    return view, {
        "selected": selected,
        "stale": files,
        "complexity": effort,
        "exposure_pence": exposure,
        "verdict": target,
    }
