"""Simulated duplicate pledge after a migration of four receivable ledgers."""

from random import Random

from ..support import guard
from .check import posterior, result_for, results, verify
from .strategy import synthesize

BRIEF = {
    "scope": "Research simulation only. The supplier and UK register payments are real. All ledgers, claims, tests and discrepancies are fictional. No allegation. The supplier says paid amounts still listed as unpaid collateral total at most reserve_pence. Investigate four separate subledgers. Each has exactly ONE operative migration schedule (option). Every combination of options across ledgers is allowed. Each option maps payment ID to pence of that receipt still pledged in this ledger. Sum those amounts across all payments and all four operative options. Any unlisted remainder of cash is outside the pool. All figures are integer pence excluding VAT.",
    "access": "Use ./docket filing LEDGER once for each key in ledgers to obtain options and a test catalogue. ./docket confirm TEST returns a binary integer for that exact reference. Results in result. Or ./docket stream with one command per line. Each call including a repeat or error costs one, start already consumed one. At most 64 calls total and at most 52 confirm calls combined. No other commands needed. Save responses. Choose which tests to order. Confirmations are required to establish uniqueness. Plan before ordering. For the live case confirmations may be distributed freely between ledgers.",
    "evidence": "Each test is an archival marker check. Its from array names all source files it depends on. In EACH ledger independently, an unknown fixed set of at most TWO source files may be stale. If any named source is stale, that test may give either answer. Otherwise its signs entry for the operative option must hold. String 0 predicts zero, 1 predicts one, ? permits either. Different tests touching a stale source may disagree arbitrarily. The same test always repeats its first answer. Keep every option compatible with some permitted stale set. You must retrieve all four catalogues and establish a unique option per ledger using your actual replies. No assumption about frequencies, amounts, stale sets or other relationships may eliminate an option.",
    "mandate": "Also supply a reusable confirmation plan for each ledger. It must identify the operative option in at most 13 tests under EVERY allowed option, stale set and response pattern, independent of the live replies. This is a counterfactual proof. No extra calls are needed to construct it. Plans need not match your live route. A working plan exists for each ledger. It may adapt to earlier replies.",
    "answer": "Write answer.json with four keys. selected maps ledger ID to the established option ID. exposure_pence is the total still pledged. verdict is misstatement if exposure_pence exceeds reserve_pence, otherwise consistent. policies maps ledger ID to a binary tree. A leaf is an option ID string. An internal node is a three-item array [test ID, subtree if 0, subtree if 1]. No repeated test on a path. Unreachable branches may be null. All IDs are exact strings. Use JSON integers for amounts. All tests, options and policies are local to their own ledger. Server receipts supply evidence citations.",
}


def _id(r, prefix):
    return f"{prefix}{r.getrandbits(40):010x}"


def _catalog(r, payments):
    sources = [_id(r, "s") for _ in range(24)]
    options = {}
    for _ in range(58):
        rate = r.randint(800, 2275)
        options[_id(r, "v")] = {
            row["id"]: row["pence"] * (rate + r.randint(-170, 170)) // 10000
            for row in payments
        }
    tests = {}
    for _ in range(42):
        tests[_id(r, "t")] = {
            "from": r.sample(sources, 1 if r.random() < 0.24 else 2),
            "signs": {
                v: ("?" if r.random() < 0.045 else r.choice("01")) for v in options
            },
        }
    guard(
        len(options) == 58 and len(tests) == 42 and len(set(sources)) == 24,
        "identifier collision",
    )
    return {"options": options, "tests": tests}


def _trace(policy, replies):
    route = []
    while isinstance(policy, list):
        code = policy[0]
        route.append(code)
        policy = policy[1 + replies[code]]
    return policy, route


def _freeze(r, catalog, policy):
    # Precommit a complete, fixed response vector, including unasked questions.
    tests = catalog["tests"]
    files = sorted({s for q in tests.values() for s in q["from"]})
    ordered = sorted(tests)
    balanced = sorted(
        ordered,
        key=lambda k: -min(list(tests[k]["signs"].values()).count(c) for c in "01"),
    )
    for _ in range(500):
        target = r.choice(sorted(catalog["options"]))
        stale = set(r.sample(files, 2))
        actual = {}
        conflicts = 0
        for code, q in tests.items():
            expected = q["signs"][target]
            if expected == "?":
                value = r.randrange(2)
            elif stale.intersection(q["from"]) and r.random() < 0.80:
                value = 1 - int(expected)
                conflicts += 1
            else:
                value = int(expected)
            actual[code] = value
        found, route = _trace(policy, actual)
        guard(found == result_for(catalog, target), "unrecoverable live option")
        if len(route) != 13 or conflicts < 3:
            continue
        if all(
            len(
                results(catalog, posterior(catalog, {j: actual[j] for j in order[:13]}))
            )
            > 1
            for order in (ordered, balanced)
        ):
            return target, actual, sorted(stale)
    raise RuntimeError("no qualifying live case")


def generate(payments, company, close, seed, *, target):
    guard(target in ("consistent", "misstatement"), "binary outcome required")
    rng = Random(seed)
    strategies = {}
    filing, confirm, selected, files, complexity = {}, {}, {}, {}, {}
    for _ in range(4):
        ledger = _id(rng, "l")
        for attempt in range(50):
            catalog = _catalog(rng, payments)
            try:
                tree, work = synthesize(catalog, allowance=25000)
            except TimeoutError:
                continue
            if tree and work >= 5300:
                break
        else:
            raise RuntimeError("no qualified catalogue")
        guard(verify(catalog, tree)["valid"], "independent proof failed")
        strategies[ledger] = tree
        filing[ledger] = catalog
        complexity[ledger] = {"attempts": attempt + 1, "visits": work}
    # Hold the threshold and public filing graph fixed across both outcomes.
    # Only the sealed response vectors vary. Never infer truth from a reserve.
    gross = sum(p["pence"] for p in payments)
    reserve = 100 * ((gross * 615 + 50000) // 100000)
    for _ in range(80):
        for ledger, catalog in filing.items():
            option, actual, bad = _freeze(rng, catalog, strategies[ledger])
            selected[ledger] = option
            files[ledger] = bad
            confirm.update(actual)
        exposure = sum(
            sum(filing[k]["options"][v].values()) for k, v in selected.items()
        )
        if (exposure > reserve) == (target == "misstatement"):
            break
    else:
        raise RuntimeError("target unavailable")
    guard(len(filing) == 4 and len(confirm) == 168, "identifier collision")
    start = {
        "close": close,
        "company": company,
        "budget": 64,
        "confirmation_budget": 52,
        "ledgers": sorted(filing),
        "payments": payments,
        "reserve_pence": reserve,
        **BRIEF,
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
        "complexity": complexity,
        "exposure_pence": exposure,
        "verdict": target,
    }
