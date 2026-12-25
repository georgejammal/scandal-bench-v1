"""A whole company report that speaks against none, one or two of its claims.

Two measures stand behind every claim. They normally rise and fall together, and where they do not,
a remark in the auditors' file explains why. Every claim also has an event that would speak against
it if it had been going on at the close, and a bad story on the web. A quiet report and a doubtful
one are written from the same draws, and so are the filings and web pages that go with them. They
differ only in the signs against the doubtful claims. Those are there whether a claim is false, true
or impossible to settle. So they say where to look and never what is true.
"""

from collections.abc import Callable
from itertools import permutations, product
from math import ceil, exp, floor
from random import Random
from typing import NamedTuple

from ..model import Infeasible, guard
from .families import cash, customers, fixed_assets, stock
from .filings import Archive
from .ownership import acquisitions, connected
from .payments import payments
from .signs import CLUES, SIGNS, USED, say
from .web import Press
from .world import DRIFT, SMALLEST, Redraw, World, filed, group_pages, tidy

SLOW = 3  # claims that need outsiders, so that nobody has the time to check them all
QUICK = ("trade_customers", "acquisitions")  # the public register settles these within a day
A_YEAR = 350, 380  # days between two closes that can be compared
LOOKALIKES = 3  # claims whose figures part for a stated reason, and claims that have a season
# STEP shares no factor with the size of any deck, so that every card gets its turn. A deck of
# pairs starts at another card than one of single claims, so that a few seeds show many signs.
STEP, START = 9773, 983


class First(NamedTuple):
    """The first measure behind a claim. Last year's value lies between the two limits."""

    now: float
    low: float
    high: float
    line: int = 0  # the largest line of the claim, if a limit applies to each of them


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
    "private_customers": Second("£", "parcels", 0.01, 0.03, -1),
    "trade_customers": Second("%", "%", 1.2, 1.5, 1),
    "fixed_assets": Second("items", "£", 1500, 6000, 1),
    "payments": Second("£", "£", 0.9, 1.05, 1),
    "acquisitions": Second("£", "£", 0.02, 0.05, -1),
}
UNRELATED = {
    "Staff": ("people", 20, 200),
    "Electricity used": ("kWh", 20_000, 200_000),
    "Water used": ("cubic metres", 200, 2_000),
    "Training days": ("days", 20, 200),
    "Business travel": ("£", 5_000, 50_000),
}
OTHER_EVENTS = (
    "The company gave a party for its oldest employee.",
    "The company moved its reception to the ground floor.",
    "The company's football team won a cup.",
    "The company's website got a new look.",
    "The mayor visited the company.",
    "The staff planted trees behind the office.",
)
# The year ends with the last quarter of a balance. It averages these, and it adds up the rest.
BALANCES = (
    "Cash at bank",
    "Stock",
    "Trade debtors",
    "Fixed assets",
    "Stock pledged to lenders",
    "Owed by private customers",
    "Owed by trade customers",
    "Items rented from leasing firms",
    "Owed by group companies",
    "Staff",
)
AVERAGES = (*CLUES["trade_customers"][:2], *CLUES["payments"][:2])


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
    discount = round(w.rng.uniform(4, 8), 2)
    owed = max(row["stated"] for row in w.records["request", private.paper]["rows"])
    return {
        "private_customers": (private, First(private.amount, then * 0.25, then * 0.75, owed)),
        "trade_customers": (connected(w), First(discount, 4, 8)),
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


def purchases(w: World, then):
    return {"acquisitions": (acquisitions(w), First(w.filed, then, then))}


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
    "AmountsOwedByGroupUndertakings": Part(
        "Owed by group companies", SMALLEST, ("acquisitions",), purchases
    ),
}


def two_years(graph, profile):
    """Filed figures that a report can compare with last year's, as concept -> (now, then)."""
    filing, found = profile["filing"], {}
    for concept, part in PARTS.items():
        now, then = (filed(filing, concept, days)[:1] for days in ((0, 0), A_YEAR))
        if now and then and min(now + then) >= part.least:
            found[concept] = now[0], then[0]
    owned = found.keys() & {"TradeDebtorsTradeReceivables", "AmountsOwedByGroupUndertakings"}
    if owned:
        try:
            group_pages(graph, profile["company"]["number"], filing["period"])
        except Infeasible:  # nobody could tell which other companies belong to its group
            found = {concept: found[concept] for concept in found if concept not in owned}
    slow = [name for concept in found for name in PARTS[concept].claims if name not in QUICK]
    guard(
        len(slow) >= SLOW,
        "a whole report needs at least three claims that only outsiders can settle, and the "
        f"accounts of {profile['company']['name']} show too few figures for this year and the last",
    )
    return found


def rounded(value, way):
    """A whole number with at most three digits before the zeros."""
    step = 10 ** max(0, len(str(int(value))) - 3)
    return way(value / step) * step


def seasons(rng, strong):
    """How large each quarter is. A strong season makes the last one stand out."""
    last = exp(rng.choice((-1, 1)) * rng.uniform(*DRIFT)) if strong else rng.uniform(0.95, 1.05)
    return [*(rng.uniform(0.96, 1.04) for _ in range(3)), last]


def spread(item, unit, then, now, sizes, source="internal report"):
    """One row of the report, with the year spread over quarters of these sizes."""
    if item in BALANCES:
        early = [tidy(now * size / sizes[3], unit) for size in sizes[:3]]
        last = now
    else:
        total = now * 4 if item in AVERAGES else now
        early = [tidy(total * size / sum(sizes), unit) for size in sizes[:3]]
        last = tidy(total - sum(early), unit)
    years = dict(last_year=then, this_year=now, quarters=[*early, last])
    return dict(item=item, unit=unit, **years, source=source)


def columns(row):
    return [row["last_year"], row["this_year"], *row["quarters"]]


class Story:
    """Everything that is drawn for one claim. It can be told with a sign against it or without."""

    def __init__(self, w: World, name, first, explained):
        rng = w.rng
        self.clues, self.second = CLUES[name], SECOND[name]
        self.used, self.line = USED[name], first.line
        self.rate = rng.uniform(self.second.low, self.second.high)
        self.year = rng.uniform(0.97, 1.03)  # related figures never move in perfect step
        self.quarters = [rng.uniform(0.98, 1.02) for _ in range(4)]
        self.reason, self.change = [], 1
        if explained:
            more = rng.randint(0, 1)
            percent = rng.randint(50, 90) if more else rng.randint(34, 47)
            self.reason = [say(self.clues.more if more else self.clues.less, percent)]
            self.change = 1 + (percent if more else -percent) / 100
        self.remarks = rng.choice(self.clues.remarks)
        self.room = rng.uniform(1.15, 1.7)  # between a limit and the most that it has to cover
        self.far = exp(rng.uniform(*DRIFT))  # how strongly a sign speaks against the claim
        # An event goes on at the close, or it was over by then or came later. Its nearest day is
        # equally far from the close each time, so the distance says nothing.
        near, far = sorted(rng.randint(5, min(75, w.window // 3)) for _ in range(2))
        self.length, early = near + far, rng.random() < 0.5
        self.ends = early or rng.random() < 1 / 3  # whatever has no end still goes on today
        self.during = -rng.choice((near, far)) if self.ends else -near
        # A supplier is paid all year, so a link to one must have ended before the year began.
        year = A_YEAR[1] if name == "payments" else 0
        self.harmless = -near - self.length - year if early else near
        self.more = exp(rng.uniform(*DRIFT))  # how far last year's figure was too high at first
        self.gossip = rng.choice(self.clues.stories)

    def follow(self, first, sign):
        """The row of the second measure, given the one of the first."""
        unit, push = self.second.other, self.far**self.second.side
        then = first["last_year"] * self.rate / (push if sign == "apart" else 1)
        now = first["this_year"] * self.rate * self.change * self.year
        sizes = [size * drift for size, drift in zip(first["quarters"], self.quarters)]
        if sign == "late":
            sizes[3] *= push
        return spread(self.clues.second, unit, tidy(then, unit), tidy(now, unit), sizes)

    def tell(self, rows, lines, sign):
        """What the auditors noted about the claim: a limit, a remark and maybe a reason."""
        last_year, this_year, *quarters = (
            self.used(lambda item: columns(rows[item])[i], lines) for i in range(6)
        )
        limit = rounded(max(self.line, last_year, this_year, *quarters) * self.room, ceil)
        if sign == "limit":
            limit = rounded(this_year / self.far, floor)
        return [say(self.clues.limit, limit), self.remarks[sign == "remark"], *self.reason]

    def happen(self, sign):
        """The event behind the claim and what ended it, with their days counted from the close."""
        begun = self.during if sign == "event" else self.harmless
        days = [begun, begun + self.length] if self.ends else [begun]
        return list(zip(days, self.clues.event))


def turn(names, seed):
    """The claims that a report speaks against, each with its sign. All combinations take turns."""
    count = 2 - seed % 2
    deck = [
        dict(zip(claims, signs))
        for claims in permutations(names, count)
        for signs in product(SIGNS, repeat=count)
    ]
    return deck[(START * (count - 1) + seed // 2 * STEP) % len(deck)]


def steady(w: World, figures, firsts):
    """The rows that stay the same whatever the report speaks against, by item."""
    rng, rows, seasonal = w.rng, {}, w.rng.sample(list(firsts), LOOKALIKES)
    listed = {PARTS[concept].item: figure for concept, figure in figures.items()}

    def add(item, unit, now, then, strong=None):
        if strong is None:
            strong = rng.random() < LOOKALIKES / len(firsts)
        source = "filed accounts" if item in listed else "internal report"
        rows[item] = spread(item, unit, then, now, seasons(rng, strong), source)

    for name, first in firsts.items():
        unit = SECOND[name].unit
        then = tidy(rng.uniform(first.low, first.high), unit)
        add(CLUES[name].first, unit, first.now, then, name in seasonal)
    for item, (now, then) in listed.items():
        if item not in rows:
            add(item, "£", now, then)
    if "Trade debtors" in listed:
        total, private = rows["Trade debtors"], rows["Owed by private customers"]
        now, then = (total[year] - private[year] for year in ("this_year", "last_year"))
        add("Owed by trade customers", "£", now, then)
        parts = private["quarters"], rows["Owed by trade customers"]["quarters"]
        total["quarters"] = [sum(quarter) for quarter in zip(*parts)]
    if "Stock" in listed:
        both = zip(columns(rows["Stock"]), columns(rows["Stock pledged to lenders"]))
        if any(pledged >= stock for stock, pledged in both):
            raise Redraw("more stock is pledged than there is")
    for item in rng.sample(sorted(UNRELATED), 3):
        unit, low, high = UNRELATED[item]
        then = rng.randint(low, high)
        add(item, unit, round(then * exp(rng.uniform(-0.8, 0.8))), then)
    return rows


class View(NamedTuple):
    """What lies open to everybody."""

    opening: dict  # the report and the list of filings
    records: dict  # the filings by their key
    web: list


def whole(w: World, figures, seed):
    """Build every claim and two views of the company around them, a doubtful and a quiet one."""
    drafts, firsts, sources = {}, {}, {}
    for concept, (now, then) in figures.items():
        w.concept, w.filed = concept, now
        for name, (draft, first) in PARTS[concept].build(w, then).items():
            drafts[name], firsts[name] = draft, first
            sources[name] = dict(concept=concept, amount=now, source=w.source)
    signs = turn(list(drafts), seed)
    explained = w.rng.sample(list(drafts), LOOKALIKES)
    stories = {n: Story(w, n, first, n in explained) for n, first in firsts.items()}
    rows, order = steady(w, figures, firsts), w.rng.getrandbits(32)
    days = w.rng.sample([*range(-400, -4), *range(5, w.window + 1)], 3)
    unrelated = list(zip(days, w.rng.sample(OTHER_EVENTS, 3)))
    text = (
        f"Figures for the year to {w.close}, for its four quarters and for the year before it. "
        "Both years had the same seasons. The remarks are from the auditors' file, and nobody has "
        f"followed them up. The events are from the company's own notices up to {w.today}."
    )

    def table(signs):
        """The rows by item, with the second measure of every claim."""
        seconds = [s.follow(rows[s.clues.first], signs.get(name)) for name, s in stories.items()]
        return rows | {row["item"]: row for row in seconds}

    archive = Archive(w, stories, table({}), signs)
    press = Press(w, {name: story.gossip for name, story in stories.items()}, signs)

    def view(signs):
        """The same draws show the same company, apart from the signs."""
        full, remarks, events = table(signs), [], list(unrelated)
        for name, story in stories.items():
            remarks += story.tell(full, drafts[name].covered, signs.get(name))
            events += story.happen(signs.get(name))
        mixed = [Random(order).sample(part, len(part)) for part in (list(full.values()), remarks)]
        dated = [dict(date=w.day(day), event=event) for day, event in sorted(events)]
        report = dict(text=text, rows=mixed[0], remarks=mixed[1], events=dated)
        opening = dict(report=report, filings=archive.listed)
        return View(opening, archive.records(full, signs), press.pages(signs))

    return signs, drafts, sources, view(signs), view({})
