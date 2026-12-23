"""F leaves its input untouched. The resulting graph is a private, reversible artifact."""

from copy import deepcopy
from secrets import randbits

from .graph import NOTICE, day, digest, require, select
from .model import (
    MODES,
    ROLES,
    TITLES,
    TOPICS,
    construct,
    flows,
    observations,
    render,
    rng,
)
from .verify import audit


def _build(graph, company, fraud, seed, variant, as_of, scale, currency):
    require(fraud in TOPICS, "unknown fraud family")
    require(variant in MODES, "unknown variant")
    require(
        type(seed) is int and 0 <= seed < 2**128, "seed must be a nonnegative 128-bit integer"
    )
    require(type(scale) is int and 1 <= scale <= 1000, "scale must be an integer in 1..1000")
    require(currency in ("EUR", "GBP", "USD"), "unsupported scenario currency")
    c = select(graph, company, as_of)
    out = deepcopy(graph)
    by_id = {n["id"]: n for n in out["nodes"]}
    require(
        all(
            by_id[k].get("presentation_currency", currency) == currency
            for k in c["docs"].values()
        ),
        "carrier currency differs from scenario currency",
    )
    deadline = day(by_id[c["docs"]["parent_current"]]["date_filed"])
    require((deadline - day(c["period"])).days >= 13, "no room for subsequent events")
    cases = {}
    slots = {r: [] for r in ROLES}
    for key in TOPICS:
        mode = variant if key == fraud else "clean"
        case = construct(key, seed, c, scale, mode)
        cases[key] = case
        for role, f in observations(key, case, c).items():
            slots[role].append(dict(section=TITLES[key], values=f, text=render(key, role, f, c)))
    for role, notes in slots.items():
        rng(seed, "sections/" + role).shuffle(notes)
        by_id[c["docs"][role]]["scenario_notes"] = notes
    out["_simulation"] = dict(
        notice=NOTICE,
        version=1,
        base_digest=digest(graph),
        seed=seed,
        context=c,
        scale=scale,
        currency=currency,
        fraud=fraud,
        variant=variant,
        cases=cases,
        flows=flows(cases, c),
    )
    return out


def F(
    OSINT_graph,
    company,
    fraud,
    *,
    seed=None,
    variant="fraud",
    as_of=None,
    scale=1,
    currency="EUR",
):
    """Generate a private graph. With an explicit seed this is a pure, repeatable transform."""
    if seed is None:
        seed = randbits(128)
    out = _build(OSINT_graph, company, fraud, seed, variant, as_of, scale, currency)
    audit(out)
    return out


def restore(updated):
    """Remove the overlay. Reject any concurrent change to source data."""
    result = deepcopy(updated)
    info = result.pop("_simulation")
    for n in result["nodes"]:
        n.pop("scenario_notes", None)
    require(digest(result) == info["base_digest"], "baseline hash mismatch")
    return result


def verify(updated, original=None):
    """Against a trusted base, also detect substitution of the entire input snapshot."""
    base = restore(updated)
    if original is not None:
        require(digest(base) == digest(original), "different trusted input")
    info = updated["_simulation"]
    c = info["context"]
    rebuilt = _build(
        base,
        c["company"],
        info["fraud"],
        info["seed"],
        info["variant"],
        c["cutoff"],
        info["scale"],
        info["currency"],
    )
    require(
        digest(rebuilt) == digest(updated), "private artifact differs from deterministic replay"
    )
    return audit(updated)
