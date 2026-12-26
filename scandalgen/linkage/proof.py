"""Full evidence concordance, constructive support and independent minimum/conflict checks."""

import z3

from ..discovery.audit import EDITIONS, score
from ..discovery.matching import allow, answer, clauses, match, relations, triples
from ..support import guard


def witness(packets, choices, index, withdraw):
    model = z3.SolverFor("QF_FD")
    rules = clauses(packets, choices, index)
    keys = set()
    for k, p in packets.items():
        keys.update(m for m, _ in p["keys"][index])
        if not any(i in withdraw for i, _ in p["invoices"]):
            model.add(*(allow(row) for row in rules[k]))
    guard(model.check() == z3.sat, "missing support witness")
    values = model.model()
    return sorted(m for m in keys if z3.is_true(values.eval(z3.Bool("m" + m))))


def certify(packets, links):
    choices = relations(packets)
    result = answer(packets, choices)
    result["links"] = links
    for i, name in enumerate(EDITIONS):
        result[name]["crossed"] = witness(packets, choices, i, result[name]["withdraw"])
    return result


def supported(packets, index, submitted):
    names = submitted["crossed"]
    if not isinstance(names, list) or not all(type(m) is str for m in names):
        return False
    active = set(names)
    known = set()
    if len(active) != len(names):
        return False
    dropped = set(submitted["withdraw"])
    for p in packets.values():
        orientation = []
        for serial, flip in p["keys"][index]:
            known.add(serial)
            orientation.append(int(serial in active) ^ flip)
        removed = [j for j, (ref, _) in enumerate(p["invoices"]) if ref in dropped]
        if (
            len(removed) > 1
            or match(triples(p, *orientation), removed[0] if removed else None) is None
        ):
            return False
    return active <= known


def legacy(obj):
    return {
        "verdict": obj["verdict"],
        **{n: {k: v for k, v in obj[n].items() if k != "crossed"} for n in EDITIONS},
    }


def grade(packets, truth, submission):
    valid = (
        isinstance(submission, dict)
        and set(submission) == set(truth)
        and all(
            isinstance(submission[n], dict) and set(submission[n]) == set(truth[n])
            for n in EDITIONS
        )
    )
    result = score(
        packets, relations(packets), legacy(truth), legacy(submission) if valid else {}
    )
    checks = result["checks"]
    checks["links"] = valid and submission["links"] == truth["links"]
    for index, name in enumerate(EDITIONS):
        checks[name + "_witness"] = checks["schema"] and supported(
            packets, index, submission[name]
        )
    result["passed"] = all(checks.values())
    return result
