"""Construct paired views over the same fictional remittance ledger."""

from random import Random

from ..support import guard
from .coverage import layout
from .reconcile import solve

ARMS = ("internal", "copy", "register")
OUTCOMES = ("misstatement", "consistent", "insufficient")
BUDGET = 64

BRIEF = {
    "scope": (
        "Simulated audit. No allegation. UK register and payment identifiers refer to real records. "
        "All facility terms, assertions, allocations, archives and accounting relationships are fictional. "
        "The supplier states that cash already received against receivables still reported outstanding "
        "in the pledged pool does not exceed reserve_pence. Assess only the ten listed batches as of close."
    ),
    "access": (
        "Responses use result. This start consumed one of 64 calls. Use ./docket manifest DIRECTORY once "
        "for a complete box -> posting ID list, ./docket tray BOX for all posting rows in that box, "
        "and ./docket filing BATCH for each batch in batches. Substitute exact identifiers. "
        "Or ./docket stream with one command per line, e.g. filing CODE. Every line costs one call "
        "including errors and repeats. No resets. No other lookup is needed. Store replies locally. "
        "Evidence standard requires fetching all ten filings and all 320 distinct postings. "
        "Server receipts are your citations. A full cover in 52 tray calls exists. Plan before opening boxes."
    ),
    "rules": (
        "All amounts are integer pence excluding VAT. Identical posting IDs in several boxes are copies, count once. "
        "One world is a set of pledged lot IDs. A lot's standing allocation applies to BOTH of its postings. "
        "In EACH panel exactly two of its four distinct lots are pledged. Each posting settles either its "
        "pledged amount against a still-listed pledged invoice if its lot is pledged, or its free amount "
        "against an outside invoice otherwise. In each batch the sum of selected amounts across ALL its "
        "postings must lie in the intersection of all cash intervals in its filing, endpoints included. "
        "The internal schedule truncates to whole pounds. A copy adds no evidence. If provided, the "
        "register payment settles this batch exactly. Different payment IDs are distinct even for equal values. "
        "There are no other restrictions. Exposure is the total of selected pledged amounts across all batches. "
        "Count each feasible world once. Support for a lot counts worlds in which that lot is pledged."
    ),
    "answer": (
        "Write answer.json with exactly these five keys. verdict is misstatement if minimum exposure > reserve_pence, "
        "consistent if maximum exposure <= reserve_pence, otherwise insufficient. worlds is the integer number "
        "of feasible worlds. support maps every lot ID (including zero counts) to its integer support. "
        "low and high each contain exactly pence (integer exposure at the respective global minimum or maximum) "
        "and lots (array of every pledged lot ID in one feasible world attaining that bound). "
        "Any tie and any ordering accepted. Do not submit extra fields."
    ),
}


def _code(rng, prefix):
    return f"{prefix}{rng.getrandbits(64):016x}"


def ledger(records, rng):
    """Choose a feasible routing. Apply a common adjustment to both prices.

    A batch has no special residual posting. Both possible prices on a row
    receive the same rebasing, regardless of which one was used to balance.
    """
    receipts = {_code(rng, "b"): r for r in records}
    guard(len(receipts) == 10, "need ten distinct batches")
    batches = list(receipts)
    rng.shuffle(batches)
    lines = {b: [] for b in batches}
    chosen = set()
    for u, v in zip(batches, batches[1:] + batches[:1]):
        for _ in range(4):
            panel = _code(rng, "p")
            lots = [_code(rng, "l") for _ in range(4)]
            chosen.update(rng.sample(lots, 2))
            for lot in lots:
                for batch in (u, v):
                    lines[batch].append(
                        {
                            "id": _code(rng, "r"),
                            "batch": batch,
                            "panel": panel,
                            "lot": lot,
                        }
                    )
    for batch, rows in lines.items():
        total = receipts[batch]["pence"]
        avg = total // len(rows)
        guard(avg >= 700, "payment too small for panel model")
        rng.shuffle(rows)
        balance = total
        for row in rows:
            center = rng.randint(3 * avg // 4, 5 * avg // 4)
            delta = rng.choice((-25, 25)) * rng.randint(1, 12)
            row["free"] = center - delta // 2
            row["pledged"] = row["free"] + delta
            balance -= row["pledged" if row["lot"] in chosen else "free"]
        base, extra = divmod(balance, len(rows))
        for j, row in enumerate(rows):
            for k in ("free", "pledged"):
                row[k] += base + (j < extra)
                guard(row[k] > 0, "invalid rebasing")
    return receipts, [r for items in lines.values() for r in items]


def _filing(record, arm):
    cash = record["pence"]
    floor = cash // 100 * 100
    advice = {"origin": "internal", "interval": [floor, floor + 99]}
    facts = {
        k: v
        for k, v in record.items()
        if k not in ("value_pence", "pence", "published")
    }
    statements = [advice]
    if arm == "copy":
        statements.append(
            {
                "origin": "Internal remittance schedule copy",
                "interval": advice["interval"][:],
                "published": record["published"],
            }
        )
    if arm == "register":
        statements.append(
            {
                "origin": "UK Payments Transparency Register",
                "published": record["published"],
                "interval": [cash, cash],
            }
        )
    return {"payment": facts, "cash": statements}


def limits(filings):
    return {
        b: [
            max(s["interval"][0] for s in f["cash"]),
            min(s["interval"][1] for s in f["cash"]),
        ]
        for b, f in filings.items()
    }


def verdict(answer, reserve):
    if answer["low"]["pence"] > reserve:
        return "misstatement"
    if answer["high"]["pence"] <= reserve:
        return "consistent"
    return "insufficient"


def _reserve(broad, narrow, target, rng):
    lo, hi = (narrow[k]["pence"] for k in ("low", "high"))
    left, right = (broad[k]["pence"] for k in ("low", "high"))
    guard(
        left < lo < hi < right and broad["worlds"] > narrow["worlds"],
        "insufficient source effect",
    )
    a, b = {
        "misstatement": (left, lo),
        "consistent": (hi, right),
        "insufficient": (lo, hi),
    }[target]
    # Pick a whole-pound reserve inside the target interval where possible.
    if (a + 99) // 100 < (b + 99) // 100:
        return rng.randrange((a + 99) // 100, (b + 99) // 100) * 100
    return rng.randrange(a, b)


def _balance(rows, receipts, reserve, rng):
    """Remove the gross-cash shortcut, preserving all feasible worlds.

    Each batch always takes 16 pledged and 16 free prices. Opposite shifts
    cancel in every cash equation and translate all exposures equally.
    The new published reserve depends on gross payments and a separate
    random draw, never on the desired outcome.
    """
    gross = sum(r["pence"] for r in receipts.values())
    shown = 100 * ((gross * rng.randint(4850, 5150) + 500_000) // 1_000_000)
    units = (shown - reserve + 8) // 16
    offsets = {}
    running = allocated = 0
    for batch, r in receipts.items():
        running += r["pence"]
        prefix = units * running // gross
        offsets[batch] = prefix - allocated
        allocated = prefix
    for row in rows:
        offset = offsets[row["batch"]]
        row["pledged"] += offset
        row["free"] -= offset
        guard(min(row["free"], row["pledged"]) > 0, "price adjustment out of range")
    return shown, shown - 16 * units


def paired(records, company, close, seed, target, *, stable=False):
    """Return all three arms. Sample a reserve only after solving both evidence sets."""
    guard(target in OUTCOMES, "unknown outcome")
    rng = Random(seed)
    receipts, rows = ledger(records, rng)
    filings = {arm: {b: _filing(r, arm) for b, r in receipts.items()} for arm in ARMS}
    broad, narrow = (solve(rows, limits(filings[k])) for k in ("internal", "register"))
    archive_seed = rng.getrandbits(64)
    directory = _code(rng, "d")
    threshold = _reserve(broad, narrow, target, rng)
    if stable:
        guard(target != "insufficient", "stable requires a definitive outcome")
        threshold = (
            broad["low"]["pence"] - 1000
            if target == "misstatement"
            else broad["high"]["pence"] + 1000
        )
    reserve, effective = _balance(rows, receipts, threshold, Random(f"reserve:{seed}"))
    guard(
        verdict(narrow, effective) == target
        and verdict(broad, effective) == (target if stable else "insufficient"),
        "threshold rounding changed outcome",
    )
    by_id = {r["id"]: r for r in rows}
    index = layout(list(by_id), archive_seed)
    view = {
        "start": dict(
            budget=BUDGET,
            confirmation_budget=0,
            close=close,
            company=company,
            batches=sorted(receipts),
            directory=directory,
            reserve_pence=reserve,
            **BRIEF,
        ),
        "manifest": {directory: index},
        "tray": {box: [by_id[k] for k in refs] for box, refs in index.items()},
        "book": {},
        "advice": {},
        "terms": {},
        "confirm": {},
    }
    return {arm: {**view, "filing": f} for arm, f in filings.items()}
