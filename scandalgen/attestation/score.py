"""Certify the same invoice-to-visit-to-clearance schedule under all completions."""

from ..discovery.matching import triples
from ..support import guard
from ..uncertainty import score as base
from .allocation import compile_tables, schedule
from .certificate import certify_price
from .optimize import minimize


def possible(packet, masks, worlds, crossed, withdrawn):
    # Enumerate reachable triples of effective reversals. Intersect actual
    # physical pairs independently of the price table construction.
    states = set()
    for i, keys in enumerate(packet["keys"]):
        for world in worlds:
            states.add(
                tuple(
                    (
                        flip
                        ^ (m in crossed[i])
                        ^ (sum(c in world for c in masks[i][j]) % 2)
                    )
                    for j, (m, flip) in enumerate(keys)
                )
            )
    versions = [triples(packet, *state) for state in states]
    left = [
        set.intersection(*(set(v[j]) for v in versions))
        for j, (ref, _) in enumerate(packet["invoices"])
        if ref not in withdrawn
    ]
    free = {(0, 0)}
    for domain in sorted(left, key=len):
        free = {
            (a | (1 << v), b | (1 << c))
            for a, b in free
            for v, c in domain
            if not (a >> v & 1 or b >> c & 1)
        }
        if not free:
            return False
    return True


def evidence(study, row):
    if type(row) is not dict or set(row) != {"gbp", "withdraw", "original", "revised"}:
        return False
    amounts = {k: v for p in study.packets.values() for k, v in p["invoices"]}
    masters = {m for p in study.packets.values() for keys in p["keys"] for m, _ in keys}
    if not (
        type(row["gbp"]) is int
        and base.ids(row["withdraw"], amounts)
        and row["gbp"] == sum(amounts[k] for k in row["withdraw"])
        and all(base.ids(row[r], masters) for r in base.READINGS)
    ):
        return False
    crossed = [set(row[r]) for r in base.READINGS]
    dropped = set(row["withdraw"])
    empty = [[(), (), ()]] * 2
    return all(
        possible(packet, study.masks.get(k, empty), study.worlds, crossed, dropped)
        for k, packet in study.packets.items()
    )


def answer(study, standard):
    tables = compile_tables(study)
    price, crossed = minimize(tables)
    decision = schedule(study, set(crossed))
    guard(
        price == decision["gbp"] >= standard.answer["protect"]["gbp"], "bad fixed cost"
    )
    return dict(standard.answer, protect=decision)


def grade(study, standard, submission):
    obj = submission if type(submission) is dict else {}
    item = dict(obj)
    if "protect" in item:
        item["protect"] = None
    checks = base.grade(study, standard, item)["checks"]
    row = obj.get("protect")
    valid = evidence(study, row)
    checks["protect_all"] = valid
    checks["protect_amount"] = valid and certify_price(
        compile_tables(study), row["gbp"]
    )
    return {"checks": checks, "passed": all(checks.values())}
