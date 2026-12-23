"""Simulation, reporting and rendering. No network or writes to the source."""

from datetime import date, timedelta
from random import Random

from .graph import NOTICE
from .model import digest, guard


def evaluate(expression, values):
    return sum(c * values[k] for k, c in expression.items())


def simulate(option, plan, seed):
    spec = option["recipe"]
    balance = option["fact"]["value"]
    unit = plan.rounding
    gap = ((balance * plan.shift_bps + 5000 * unit) // (10000 * unit)) * unit
    delta = gap * spec["claim"][2][plan.pivot] * (1 if spec["direction"] == "over" else -1)
    rng = Random(digest([seed, option["fact"], spec, plan.pivot, plan.shift_bps, plan.rounding]))
    guard(gap > 0, "shift rounds to zero")
    for _ in range(64):
        ledger = {"balance": balance}
        for k, (low, high) in sorted(spec["ranges"].items()):
            move = delta if k == plan.pivot else 0
            floor = ((low * balance + 9999) // 10000 + max(0, -move) + unit - 1) // unit
            ceil = (high * balance // 10000 - max(0, move)) // unit
            guard(floor <= ceil, "shift exceeds band. Choose a smaller shift or finer rounding")
            ledger[k] = rng.randint(floor, ceil) * unit
        clean = dict(ledger)
        clean[plan.pivot] += delta
        if all(
            0 < evaluate(row[2], world) <= balance
            for world in (ledger, clean)
            for row in spec["rows"] + [spec["claim"]]
        ):
            return ledger, clean
    raise ValueError("no admissible ledgers within 64 draws")


def render(profile, option, plan, ledgers, variant, seed):
    """One view has the same claim, sources, textual vocabulary and IDs as its matched control."""
    spec = option["recipe"]
    ledger, clean = ledgers
    close = profile["filing"]["period"]
    company = "C:" + profile["company"]["number"]
    source = profile["filing"]["id"]
    values = clean if variant == "consistent" else ledger
    nodes = []
    edges = []

    def edge(a, role, b):
        edges.append({"from": a, "kind": role, "to": b})

    def add(label, offset, **fields):
        key = "S:" + digest([profile["base"], company, seed, label, offset])[:24]
        n = next((x for x in nodes if x["id"] == key), None)
        if n is None:
            n = dict(
                id=key,
                kind="schedule",
                title=label,
                as_of=close,
                prepared=(date.fromisoformat(close) + timedelta(days=offset)).isoformat(),
                currency="GBP",
                lines=[],
                **fields,
            )
            nodes.append(n)
            edge(company, "has_supplement", key)
            edge(key, "reconciles_to", source)
        return n

    for i, (title, item, expr, offset) in enumerate(spec["rows"]):
        n = add(title, offset)
        v = evaluate(expr, values)
        if variant == "insufficient" and plan.pivot in expr:
            v = None
        n["lines"].append(dict(item=item, amount=v))
        if spec["requires_controller"] and i == 0:
            edge(n["id"], "account_A_counterparty", "C:" + profile["controllers"][0]["parent"])
    title, item, expr, offset = spec["claim"]
    report = add(title, offset, policy=spec["policy"], basis=option["fact"]["tag"])
    report["lines"].append(dict(item=item, amount=evaluate(expr, clean)))
    return dict(
        notice=NOTICE,
        base=profile["base"],
        root=company,
        nodes=sorted(nodes, key=lambda n: n["id"]),
        edges=sorted(edges, key=lambda e: (e["from"], e["to"], e["kind"])),
    )
