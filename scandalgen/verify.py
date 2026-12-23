"""Independent witness checks and Z3 entailment proof using only visible amounts."""

from datetime import date

import z3

from .model import Infeasible, guard


class Dispensable(Infeasible):
    """A complete case must require each independent evidence schedule."""


def total(expr, values):
    return sum(values[name] if sign == 1 else -values[name] for name, sign in expr.items())


def check_ledgers(option, plan, pair):
    spec = option["recipe"]
    balance = option["fact"]["value"]
    for world in pair:
        guard(
            set(world) == set(spec["ranges"]) | {"balance"} and world["balance"] == balance,
            "wrong source balance",
        )
        for k, (lo, hi) in spec["ranges"].items():
            v = world[k]
            guard(
                type(v) is int
                and lo * balance <= v * 10000 <= hi * balance
                and v % plan.rounding == 0,
                "infeasible component",
            )
        for row in spec["rows"] + [spec["claim"]]:
            guard(0 < total(row[2], world) <= balance, "component sum exceeds population")
    first, second = pair
    guard(
        [k for k in first if first[k] != second[k]] == [plan.pivot], "more than one economic change"
    )
    difference = total(spec["claim"][2], second) - total(spec["claim"][2], first)
    guard(difference * (1 if spec["direction"] == "over" else -1) > 0, "wrong direction")
    guard(
        abs(10000 * abs(difference) - balance * plan.shift_bps) <= 5000 * plan.rounding,
        "incorrect magnitude",
    )
    return difference


def observations(view, profile, option):
    spec = option["recipe"]
    close = profile["filing"]["period"]

    def key(row):
        return row[0], row[1]

    mapping = {}
    for node in view["nodes"]:
        for line in node["lines"]:
            k = node["title"], line["item"]
            guard(
                k not in mapping and node["as_of"] == close and node["currency"] == "GBP",
                "schedule mismatch",
            )
            mapping[k] = (line["amount"], node["prepared"])
    rows = spec["rows"] + [spec["claim"]]
    guard(set(mapping) == {key(r) for r in rows}, "missing or unknown lines")
    for row in rows:
        v, at = mapping[key(row)]
        guard(
            (date.fromisoformat(at) - date.fromisoformat(close)).days == row[3]
            and at <= profile["filing"]["available"],
            "invalid dates",
        )
        guard(v is None or type(v) is int, "noninteger evidence")
    return [mapping[key(row)][0] for row in rows]


def prove(spec, observed, balance, skip=None):
    # No generation ranges, pivot or direction in this reasoning model.
    xs = {name: z3.Int("component_" + name) for name in spec["ranges"]}
    s = z3.Solver()
    s.set(timeout=2000)
    for x in xs.values():
        s.add(x >= 0, x <= balance)
    xs["balance"] = balance
    for row, v in zip(spec["rows"], observed[:-1], strict=True):
        expr = total(row[2], xs)
        s.add(expr >= 0, expr <= balance)
        if v is not None and row[0] != skip:
            s.add(expr == v)
    claim = total(spec["claim"][2], xs)
    s.add(claim >= 0, claim <= balance)
    guard(observed[-1] is not None, "missing claim")

    def possible(test):
        answer = s.check(test)
        guard(answer != z3.unknown, "solver indeterminate")
        return answer == z3.sat

    yes = possible(claim == observed[-1])
    no = possible(claim != observed[-1])
    guard(yes or no, "inconsistent evidence")
    return "insufficient" if yes and no else ("consistent" if yes else "misstatement")


def check_structure(profile, option, view):
    """Check source, temporal scope and endpoints separately from the renderer."""
    root = "C:" + profile["company"]["number"]
    filing = profile["filing"]
    guard(view["base"] == profile["base"] and view["root"] == root, "wrong tenant")
    guard(
        option["fact"] in filing["facts"] and option["fact"]["date"] == filing["period"],
        "unbound fact",
    )
    spec = option["recipe"]
    nodes = view["nodes"]
    ids = {n["id"] for n in nodes}
    guard(len(ids) == len(nodes) and all(k.startswith("S:") for k in ids), "nonunique supplement")
    expected = {(root, "has_supplement", k) for k in ids} | {
        (k, "reconciles_to", filing["id"]) for k in ids
    }
    if spec["requires_controller"]:
        guard(len(profile["controllers"]) == 1, "ambiguous relationship")
        controller = profile["controllers"][0]
        guard(
            controller["since"] <= filing["period"] and not controller["ended"], "control inactive"
        )
        first = next(
            n
            for n in nodes
            if n["title"] == spec["rows"][0][0] and n["lines"][0]["item"] == spec["rows"][0][1]
        )
        expected.add((first["id"], "account_A_counterparty", "C:" + controller["parent"]))
    actual = {(e["from"], e["kind"], e["to"]) for e in view["edges"]}
    guard(actual == expected and len(actual) == len(view["edges"]), "invalid graph structure")
    claims = [n for n in nodes if "policy" in n]
    guard(
        len(claims) == 1
        and claims[0]["policy"] == spec["policy"]
        and claims[0]["basis"] == option["fact"]["tag"],
        "policy mismatch",
    )


def verify_views(profile, option, plan, pair, views):
    difference = check_ledgers(option, plan, pair)
    spec = option["recipe"]
    proof = {}
    for kind in ("consistent", "misstatement", "insufficient"):
        v = views[kind]
        check_structure(profile, option, v)
        values = observations(v, profile, option)
        world = pair[1] if kind == "consistent" else pair[0]
        expected = [
            None if kind == "insufficient" and plan.pivot in r[2] else total(r[2], world)
            for r in spec["rows"]
        ]
        guard(values == expected + [total(spec["claim"][2], pair[1])], "incorrect witness")
        verdict = prove(spec, values, world["balance"])
        guard(kind == verdict, "unexpected model verdict")
        proof[kind] = verdict
        if kind == "misstatement":
            for title in {r[0] for r in spec["rows"]}:
                if prove(spec, values, world["balance"], title) != "insufficient":
                    raise Dispensable("a schedule is dispensable")
        guard(v["edges"] == views["consistent"]["edges"], "control topology mismatch")
    return dict(
        signed_error_gbp=difference,
        verdicts=proof,
        required_evidence_schedules=len({r[0] for r in spec["rows"]}),
    )
