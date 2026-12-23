"""Small economic worlds. All values are integer thousands of the scenario currency."""

from __future__ import annotations

from datetime import timedelta
from random import Random

from .graph import day, digest, require

TOPICS = ("related_party", "guarantee", "dividend")
MODES = ("fraud", "clean", "insufficient")
ROLES = ("issuer_prior", "parent_prior", "parent_current", "issuer_current")
TITLES = dict(
    related_party="Group service income", guarantee="Credit support", dividend="Distributions"
)


def rng(seed, purpose):
    return Random(int(digest([seed, purpose]), 16))


def pair(r, lo, hi, step):
    """Exchangeable allocations. Keep totals unchanged across alternative histories."""
    x, y = r.sample(range(lo, hi), 2)
    return [step * x, step * y]


def design(topic, seed, anchor, scale):
    r = rng(seed, topic)
    t = day(anchor["period"])
    if topic == "related_party":
        return dict(
            opening=pair(r, 3, 16, 20 * scale),
            share=r.choice([10, 15, 20, 25, 30]),
            spend=r.randrange(18, 30) * 20 * scale,
            credits=r.randrange(2, 6) * 20 * scale,
        )
    if topic == "guarantee":
        movements = []
        for series in ("A", "B"):
            for delta, sign in [(-125, 1), (-34, -1), (9, -1)]:
                movements.append(
                    dict(
                        series=series,
                        amount=r.randrange(3, 12) * 100 * sign * scale,
                        effective=str(t + timedelta(days=delta + r.randrange(-4, 5))),
                    )
                )
        r.shuffle(movements)
        return dict(
            opening=pair(r, 35, 75, 100 * scale),
            series=r.choice(["A", "B"]),
            share=r.choice([40, 50, 60, 70, 80]),
            movements=movements,
        )
    return dict(
        opening=pair(r, 15, 53, 20 * scale),
        share=r.choice([10, 20, 30, 40, 50]),
        declared=r.randrange(1450, 2750) * 10 * scale,
        closing=r.randrange(12, 55) * 20 * scale,
    )


def fraction(base, rate):
    result, rem = divmod(base * rate, 100)
    require(not rem and 0 < rate < 100, "non-integral or invalid share")
    return result


def settle(topic, w, period):
    """Post economic flows independently of anything the issuer will report."""
    a, b = w["opening"]
    if topic == "related_party":
        pool = a + w["spend"] - w["credits"]
        billed = fraction(pool, w["share"])
        return dict(pool=pool, absorbed=pool - billed, billed=billed, actual=billed)
    if topic == "guarantee":
        balances = {"A": a, "B": b}
        for m in sorted(w["movements"], key=lambda x: x["effective"]):
            if m["effective"] <= period:
                balances[m["series"]] += m["amount"]
                require(balances[m["series"]] >= 0, "negative borrowing")
        principal = balances[w["series"]]
        covered = fraction(principal, w["share"])
        return dict(
            balances=balances, covered=covered, uncovered=principal - covered, actual=covered
        )
    offset = fraction(a, w["share"])
    cash = a + w["declared"] - offset - w["closing"]
    return dict(offset=offset, cash=cash, actual=cash)


def swap(w):
    return dict(w, opening=w["opening"][::-1])


def construct(topic, seed, anchor, scale, mode):
    w = design(topic, seed, anchor, scale)
    # Freeze the disclosure before choosing an alternative economic history.
    reported = settle(topic, w, anchor["period"])["actual"]
    if mode != "clean":
        w = swap(w)
    ledger = settle(topic, w, anchor["period"])
    return dict(
        world=w,
        ledger=ledger,
        reported=reported,
        combined_only=mode == "insufficient",
        difference=reported - ledger["actual"],
    )


def observations(topic, case, ctx):
    """Each field here is disclosed. The allocation, ledger and intent stay private."""
    w = case["world"]
    start = ctx["previous"]
    end = ctx["period"]
    a, b = w["opening"]
    split = (
        {"total": a + b} if case["combined_only"] else {"total": a + b, "first": a, "second": b}
    )
    if topic == "related_party":
        terms = {"percent": w["share"]}
        current = {"additions": w["spend"], "credits": w["credits"]}
    elif topic == "guarantee":
        terms = {"percent": w["share"], "series": w["series"]}
        current = {"movements": w["movements"]}
    else:
        terms = {"percent": w["share"]}
        current = {"declared": w["declared"], "closing": w["closing"]}
    facts = [terms, split, current, {"amount": case["reported"]}]
    return {
        role: dict(f, period=start if role.endswith("prior") else end)
        for role, f in zip(ROLES, facts)
    }


def render(topic, role, f, c):
    """Render only from observable fields. No access to the verdict or seed."""
    root = c["number"]
    hold = c["parent_number"]
    period = c["period"]
    if role == "issuer_current":
        subjects = {
            "related_party": f"Service fees billed to the immediate parent ({hold}) under the cost-sharing arrangement",
            "guarantee": f"Maximum exposure on the outstanding principal guaranteed for the parent ({hold}) at year end",
            "dividend": f"Cash dividends paid to the immediate parent ({hold}) in the year, excluding offsets",
        }
        return f"{subjects[topic]} amounted to {f['amount']:,}."
    if role == "issuer_prior":
        pct = f["percent"]
        if topic == "related_party":
            return (
                f"For the year ending {period}, the parent ({hold}) is charged {pct}% of the "
                "systems pool carried forward plus new eligible systems expenditure less credits, "
                "with the rate applied to the net total. Premises are excluded."
            )
        if topic == "guarantee":
            return (
                f"Through {period} the company guarantees {pct}% of drawn principal on the "
                f"parent’s facility ({hold}), series {f['series']} only. Changes apply on their effective dates."
            )
        return (
            f"For the year ending {period}, {pct}% of the dividend payable at this year end to "
            f"the parent ({hold}) will settle against an existing receivable from it. "
            "All other settlements during that year will be in cash."
        )
    if role == "parent_prior":
        labels = {
            "related_party": (
                "Deferred service pools with our operating subsidiary",
                "systems",
                "premises",
            ),
            "guarantee": ("Principal drawn on the two-series facility", "series A", "series B"),
            "dividend": (
                "Other receivables from our operating subsidiary",
                "dividend due",
                "refundable deposit",
            ),
        }
        name, x, y = labels[topic]
        detail = (
            f"including {f['first']:,} for {x} and {f['second']:,} for {y}"
            if "first" in f
            else f"{x} and {y} combined"
        )
        return f"{name} at the reporting date totalled {f['total']:,} ({detail})."
    if topic == "related_party":
        return (
            f"Under the standing arrangement with subsidiary {root}, the systems pool had "
            f"eligible additions of {f['additions']:,} and credits of {f['credits']:,} before allocation. "
            "The full net pool was allocated. No other service fees arose."
        )
    if topic == "guarantee":
        events = " · ".join(
            f"{m['effective']} / {m['series']} / {m['amount']:+,}" for m in f["movements"]
        )
        return (
            f"Two-series facility movements including subsequent events (effective date / series / signed change) "
            f"{events}. No other changes to principal or to the undertaking from {root}."
        )
    return (
        f"Dividends recognised from subsidiary {root} during the year were {f['declared']:,}. "
        f"Unpaid dividends at closing were {f['closing']:,}. The agreed opening-balance offset "
        "was made in full. No other non-cash settlements or write-offs occurred."
    )


def flows(cases, ctx):
    """Mirror both sides of the simulated intercompany events. Guarantees are non-cash."""
    sub, owner = ctx["company"], ctx["parent"]
    result = []

    def post(event, value, debtor, creditor, debit1, credit1, debit2, credit2):
        result.append(
            dict(
                event=event,
                amount=value,
                entries=[
                    dict(company=debtor, debit=debit1, credit=credit1),
                    dict(company=creditor, debit=debit2, credit=credit2),
                ],
            )
        )

    post(
        "service",
        cases["related_party"]["ledger"]["billed"],
        owner,
        sub,
        "service expense",
        "fees payable",
        "fees receivable",
        "service income",
    )
    div = cases["dividend"]
    post(
        "declared",
        div["world"]["declared"],
        sub,
        owner,
        "reserves",
        "dividend payable",
        "dividend receivable",
        "dividend income",
    )
    post(
        "offset",
        div["ledger"]["offset"],
        sub,
        owner,
        "dividend payable",
        "other receivable",
        "other payable",
        "dividend receivable",
    )
    post(
        "cash",
        div["ledger"]["cash"],
        sub,
        owner,
        "dividend payable",
        "cash",
        "cash",
        "dividend receivable",
    )
    return result
