"""A whole company report in which one claim does not fit the rest.

Two measures stand behind every claim. They normally rise and fall together, and for one claim they
have come apart. That happens whether the claim is false, true or impossible to settle. So it says
where to look and never what is true. The other measures move just as far, but in step.
"""

from collections.abc import Callable
from math import exp, log
from typing import NamedTuple

from ..model import Infeasible, guard
from .families import cash, connected, customers, fixed_assets, stock
from .rules import APART, IN_STEP, PAIRS
from .world import SMALLEST, Redraw, World, filed, group_pages

CLAIMS = 3  # with fewer there is hardly anything to choose from
A_YEAR = 350, 380  # days between two closes that can be compared
SWING = 0.8  # on a log scale, so a harmless figure at most roughly doubles or halves
DRIFT = log(1.5), log(2.1)  # how far the doubtful pair comes apart
TRIES = 60  # draws for each pair of places that the doubtful claim could take


class First(NamedTuple):
    """The first measure behind a claim. Last year's value is filed or drawn within the limits."""

    now: float
    then: float | None = None
    low: float = 0
    high: float = 0


class Second(NamedTuple):
    """How the second measure behind a claim follows from the first one."""

    unit: str  # of the first measure
    other: str  # of the second one
    low: float  # at least and at most this much for each unit of the first
    high: float
    side: int  # 1 if it runs ahead when the claim is doubtful, -1 if it lags behind


SECOND = {
    "cash": Second("£", "£", 0.02, 0.04, -1),
    "stock_on_site": Second("£", "£", 0.01, 0.02, -1),
    "stock_unpledged": Second("£", "£", 0.05, 0.08, 1),
    "private_customers": Second("£", "parcels", 0.004, 0.011, -1),
    "trade_customers": Second("%", "%", 0.9, 1.3, 1),
    "fixed_assets": Second("items", "£", 1500, 6000, 1),
}
UNRELATED = {
    "Staff": ("people", 20, 200),
    "Electricity used": ("kWh", 20_000, 200_000),
    "Water used": ("cubic metres", 200, 2_000),
    "Training days": ("days", 20, 200),
    "Business travel": ("£", 5_000, 50_000),
}


# The claims that rest on each filed figure. `then` is what last year's accounts showed.


def money(w: World, then):
    return {"cash": (cash(w), First(w.filed, then))}


def goods(w: World, then):
    drafts = stock(w)
    pledged = w.filed - drafts["stock_unpledged"].amount
    firsts = First(w.filed, then), First(pledged, low=1, high=then * 0.8)
    return {name: (draft, first) for (name, draft), first in zip(drafts.items(), firsts)}


def debtors(w: World, then):
    """Private and trade customers share the filed total."""
    total = w.filed
    w.filed = total * w.rng.randint(35, 65) // 100
    private = customers(w, "private customers")
    w.filed = total - w.filed
    discount = round(w.rng.uniform(7, 16), 1)
    return {
        "private_customers": (private, First(private.amount, low=then * 0.2, high=then * 0.8)),
        "trade_customers": (connected(w), First(discount, low=5, high=25)),
    }


def equipment(w: World, then):
    draft = fixed_assets(w)
    register = w.records["request", draft.paper]["rows"]
    rented = sum(row["status"] == "rented" for row in register)
    return {"fixed_assets": (draft, First(rented, low=4, high=20))}


class Part(NamedTuple):
    item: str  # what the report calls the filed figure
    claims: tuple[str, ...]
    build: Callable
    least: int = SMALLEST


PARTS = {
    "CashBankOnHand": Part("Cash at bank", ("cash",), money),
    "TotalInventories": Part("Stock", ("stock_on_site", "stock_unpledged"), goods),
    "TradeDebtorsTradeReceivables": Part(
        "Trade debtors", ("private_customers", "trade_customers"), debtors, 4 * SMALLEST
    ),
    "PropertyPlantEquipment": Part("Fixed assets", ("fixed_assets",), equipment),
}


def two_years(graph, profile):
    """Filed figures that a report can compare with last year's, as concept -> (now, then)."""
    filing, found = profile["filing"], {}
    for concept, part in PARTS.items():
        now, then = (filed(filing, concept, days)[:1] for days in ((0, 0), A_YEAR))
        if now and then and min(now + then) >= part.least:
            found[concept] = now[0], then[0]
    if "TradeDebtorsTradeReceivables" in found:
        try:
            group_pages(graph, profile["company"]["number"], filing["period"])
        except Infeasible:  # nobody could tell which customers are connected
            del found["TradeDebtorsTradeReceivables"]
    guard(
        sum(len(PARTS[concept].claims) for concept in found) >= CLAIMS,
        "a whole report needs at least three claims, and the accounts of "
        f"{profile['company']['name']} show too few figures for this year and the last",
    )
    return found


def tidy(value, unit):
    return round(value, 1) if unit == "%" else round(value)


def draw(rng, name, first, doubtful):
    """Both measures as (then, now, then, now), or None if the numbers do not suit the claim."""
    second, now, then = SECOND[name], first.now, first.then
    if then is None:
        then = tidy(now / exp(rng.uniform(-SWING, SWING)), second.unit)
        if not first.low <= then <= first.high:
            return None
    rate = rng.uniform(second.low, second.high)
    push = rng.uniform(0.97, 1.03)
    if doubtful:
        push *= exp(second.side * rng.uniform(*DRIFT))
    before, after = tidy(then * rate, second.other), tidy(now * rate * push, second.other)
    if not before or not after:
        return None
    apart = exp(abs(log(now / then) - log(after / before)))
    fits = apart >= APART if doubtful else apart <= IN_STEP
    return (then, now, before, after) if fits else None


def places(pairs, name):
    """Where a pair ranks by the change in its second measure and by the larger of its changes."""
    second, larger = {}, {}
    for key, (then, now, before, after) in pairs.items():
        second[key] = log(after / before)
        larger[key] = max(abs(log(now / then)), abs(second[key]))
    return tuple(sorted(rank.values()).index(rank[name]) for rank in (second, larger))


def fill(w, firsts, doubtful):
    """Draw what is not filed. The doubtful pair must not stand out by the size of its changes.

    So its places among the others are drawn beforehand, and the numbers have to follow.
    """
    ranks = range(len(firsts))
    for wanted in w.shuffled([(i, j) for i in ranks for j in ranks]):
        for _ in range(TRIES):
            pairs = {}
            for name, first in firsts.items():
                pairs[name] = draw(w.rng, name, first, name == doubtful)
                if pairs[name] is None:
                    break
            else:
                if places(pairs, doubtful) == wanted:
                    return pairs
    raise Redraw("no report hides the doubtful claim well enough")


def whole(w: World, figures, seed):
    """Build every claim and the report around them. The claims take turns at being doubtful."""
    drafts, firsts, sources, rows = {}, {}, {}, []

    def row(item, unit, then, now, source="internal report"):
        rows.append(dict(item=item, unit=unit, last_year=then, this_year=now, source=source))

    for concept, (now, then) in figures.items():
        w.concept, w.filed = concept, now
        row(PARTS[concept].item, "£", then, now, "filed accounts")
        for name, (draft, first) in PARTS[concept].build(w, then).items():
            drafts[name], firsts[name] = draft, first
            sources[name] = dict(concept=concept, amount=now, source=w.source)
    doubtful = list(drafts)[seed % len(drafts)]

    pairs = fill(w, firsts, doubtful)
    for name, (then, now, before, after) in pairs.items():
        if firsts[name].then is None:  # otherwise it is a filed figure and has its row
            row(PAIRS[name][0], SECOND[name].unit, then, now)
        row(PAIRS[name][1], SECOND[name].other, before, after)
    if "private_customers" in pairs:
        now, then = figures["TradeDebtorsTradeReceivables"]
        private = pairs["private_customers"]
        row("Owed by trade customers", "£", then - private[0], now - private[1])
    for item in w.rng.sample(sorted(UNRELATED), 3):
        unit, low, high = UNRELATED[item]
        then = w.rng.randint(low, high)
        row(item, unit, then, round(then * exp(w.rng.uniform(-SWING, SWING))))
    return doubtful, drafts, sources, w.shuffled(rows)
