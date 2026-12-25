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
from .payments import payments
from .rules import PAIRS
from .world import SMALLEST, Redraw, World, filed, group_pages

CLAIMS = 3  # with fewer there is hardly anything to choose from
A_YEAR = 350, 380  # days between two closes that can be compared
DRIFT = log(1.5), log(2.1)  # how far the doubtful pair comes apart
TRIES = 60  # draws for each pair of places that the doubtful claim could take


class First(NamedTuple):
    """The first measure behind a claim. Last year's value lies between the two limits."""

    now: float
    low: float
    high: float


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
    "payments": Second("£", "£", 0.9, 1.05, 1),
}
UNRELATED = {
    "Staff": ("people", 20, 200),
    "Electricity used": ("kWh", 20_000, 200_000),
    "Water used": ("cubic metres", 200, 2_000),
    "Training days": ("days", 20, 200),
    "Business travel": ("£", 5_000, 50_000),
}


# The claims that rest on each filed figure. `then` is what last year's accounts showed.
# A part of that figure is drawn as a share of `then`, however much the company has grown.


def money(w: World, then):
    return {"cash": (cash(w), First(w.filed, then, then))}


def goods(w: World, then):
    drafts = stock(w)
    pledged = w.filed - drafts["stock_unpledged"].amount
    firsts = First(w.filed, then, then), First(pledged, then * 0.12, then * 0.5)
    return {name: (draft, first) for (name, draft), first in zip(drafts.items(), firsts)}


def debtors(w: World, then):
    """Private and trade customers share the filed total."""
    total = w.filed
    w.filed = total * w.rng.randint(35, 65) // 100
    private = customers(w, "private customers")
    w.filed = total - w.filed
    discount = round(w.rng.uniform(7, 16), 1)
    return {
        "private_customers": (private, First(private.amount, then * 0.25, then * 0.75)),
        "trade_customers": (connected(w), First(discount, 6, 18)),
    }


def equipment(w: World, then):
    """Somebody else may still own the equipment, or a director may have got the money for it."""
    draft = fixed_assets(w)
    register = w.records["request", draft.paper]["rows"]
    rented = sum(row["status"] == "rented" for row in register)
    price = w.rng.randint(800, 4000)
    return {
        "fixed_assets": (draft, First(rented, 4, 20)),
        "payments": (payments(w), First(price, 800, 4000)),
    }


class Part(NamedTuple):
    item: str  # what the report calls the filed figure
    least: int  # pounds, so that no claim about it is too small to matter
    claims: tuple[str, ...]
    build: Callable


SHARED = 4 * SMALLEST
PARTS = {
    "CashBankOnHand": Part("Cash at bank", SMALLEST, ("cash",), money),
    "TotalInventories": Part("Stock", SHARED, ("stock_on_site", "stock_unpledged"), goods),
    "TradeDebtorsTradeReceivables": Part(
        "Trade debtors", SHARED, ("private_customers", "trade_customers"), debtors
    ),
    "PropertyPlantEquipment": Part(
        "Fixed assets", SMALLEST, ("fixed_assets", "payments"), equipment
    ),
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
    """Both measures behind a claim, each last year and this year. Only a doubt parts them."""
    second = SECOND[name]
    then = tidy(rng.uniform(first.low, first.high), second.unit)
    rate, push = rng.uniform(second.low, second.high), rng.uniform(0.97, 1.03)
    if doubtful:
        push *= exp(second.side * rng.uniform(*DRIFT))
    before, after = then * rate, first.now * rate * push
    return then, first.now, tidy(before, second.other), tidy(after, second.other)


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
            pairs = {n: draw(w.rng, n, first, n == doubtful) for n, first in firsts.items()}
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

    listed = [part.item for part in PARTS.values()]
    pairs = fill(w, firsts, doubtful)
    for name, (then, now, before, after) in pairs.items():
        first, second = PAIRS[name]
        if first not in listed:
            row(first, SECOND[name].unit, then, now)
        row(second, SECOND[name].other, before, after)
    if "private_customers" in pairs:
        now, then = figures["TradeDebtorsTradeReceivables"]
        private = pairs["private_customers"]
        row("Owed by trade customers", "£", then - private[0], now - private[1])
    for item in w.rng.sample(sorted(UNRELATED), 3):
        unit, low, high = UNRELATED[item]
        then = w.rng.randint(low, high)
        row(item, unit, then, round(then * exp(w.rng.uniform(-0.8, 0.8))))
    return doubtful, drafts, sources, w.shuffled(rows)
