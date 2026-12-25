"""Payments, and the people behind the companies that received them.

The register here leaves real people out on purpose. So everyone in this file is made up, and every
name says that it is simulated. Nobody is called Greykettle, and the towns are on no map.
"""

from typing import NamedTuple

from .families import Draft, by_ref
from .rules import MAJORITY, in_force
from .world import Line, World, owner, register_entry, register_page

COLOURS = "Amber Black Blue Brown Copper Gold Green Grey Iron Red Silver White".split()
THINGS = "anvil basket bobbin buckle hinge kettle ladder latch satchel spindle thimble".split()
ANIMALS = "Badger Bramble Falcon Heron Otter Quail Raven Thistle".split()
PLACES = "barrow gate mere moor wharf wick".split()
TRADES = "Equipment", "Services", "Supplies", "Trading"
STREETS = "Cooper's Yard", "Lantern Row", "Mill Bank", "Orchard Lane", "Station Parade"
TOWNS = "Fableton", "Mockbury", "Sampleford", "Testwick"
MONTHS = [f"{year}-{month:02d}" for year in range(1948, 1991) for month in range(1, 13)]
ENOUGH = 60  # more of each than one case can use up

GOODS = {"PropertyPlantEquipment": ("fixed assets", "them"), "TotalInventories": ("stock", "it")}
UNKNOWN = {"paid_to": "not available", "address": None}
NOBODY = {"owner": "not disclosed", "born": None, "address": None}
OWNERS = (
    "Owners and registered address. An owner with a month of birth is a person. "
    "No end date means that the holding continues."
)
BOARD = (
    " The directors are invented for this exercise. No end date means that a director still serves."
)

# What is special about the first six payments. Any others are ordinary. The twin was paid too.
HIDDEN, DIVERTED, LATER, NAMESAKE, GUEST, NEIGHBOUR, ORDINARY, TWIN = range(8)


class Firm(NamedTuple):
    number: str
    name: str
    address: str

    @property
    def payee(self):
        return {"paid_to": self.name, "address": self.address}


class Cast:
    """Invented people and companies. No two share a name or an address by accident.

    The insider and the colleague are directors on every payment day. The guest never is.
    """

    def __init__(self, w: World):
        self.w = w

        def fresh(choices):
            return iter(w.rng.sample(choices, ENOUGH))

        self.surnames = fresh([colour + thing for colour in COLOURS for thing in THINGS])
        self.months = fresh(MONTHS)
        self.firms = fresh([f"{a}{b} {c}" for a in ANIMALS for b in PLACES for c in TRADES])
        self.homes = fresh([f"{n} {s}, {t}" for n in range(1, 90) for s in STREETS for t in TOWNS])
        self.numbers = (f"SIM{n:05d}" for n in fresh(range(10**5)))
        self.insider, self.colleague, self.guest = (self.person() for _ in range(3))
        self.serving = self.insider, self.colleague

    def person(self, name=None):
        """Somebody new. With a name, somebody else who happens to have it as well."""
        initial = self.w.rng.choice("ABCDEFGHJKLMNPRSTW")
        name = name or f"{initial}. {next(self.surnames)} (simulated)"
        return {"owner": name, "born": next(self.months), "address": next(self.homes)}

    def company(self, rows, name=None, address=None):
        """Put a company on the register. Its number can never clash with a real one."""
        records = self.w.records
        number = next(n for n in self.numbers if ("lookup", n) not in records)
        name, address = name or next(self.firms) + " (simulated)", address or next(self.homes)
        page = register_entry(number, name, sorted(rows, key=since), OWNERS)
        records["lookup", number] = {**page, "address": address}
        return Firm(number, name, address)

    def board(self):
        """Seat the directors. At the close the insider has left or the guest has arrived."""
        w, key = self.w, ("lookup", self.w.number)
        if w.rng.random() < 0.5:
            seats = [seat(self.insider, long_ago(w), lately(w))]
            seats.append(seat(self.guest, long_ago(w), w.before(360, 900)))
        else:
            seats = [seat(self.insider, long_ago(w)), seat(self.guest, lately(w))]
        seats = sorted([*seats, seat(self.colleague, long_ago(w))], key=since)
        page = w.records.get(key) or register_page(w.graph, w.number)
        w.records[key] = {**page, "text": page["text"] + BOARD, "rows": page["rows"] + seats}
        return seats


def since(row):
    return row["from"]


def held(person, shares, start, end=None):
    return {**person, "shares": shares, "from": start, "to": end}


def seat(person, start, end=None):
    name, born, address = person.values()
    return {"director": name, "born": born, "address": address, "from": start, "to": end}


def long_ago(w):
    return w.before(1200, 4000)


def lately(w):
    """After the last payment and before the close."""
    return w.before(5, 60)


class Stake(NamedTuple):
    """Who was behind a company that got a payment. Two of the rows can trade places with `mine`."""

    firm: Firm
    chain: list[str]  # register numbers from that company up to the last one
    mine: dict  # the owner on every payment day
    bad: dict | None  # a director who owned it at another time
    gap: dict  # a time when nobody disclosed the owner


def stake(cast, kind, days, steps=0, name=None):
    """Register a company that three owners held in turn, and up to two more companies below it.

    They all look alike, so the form of a page never says whether a director owned the company.
    """
    w, rng = cast.w, cast.w.rng
    stranger, other = cast.person(), cast.person()
    now, other = {
        HIDDEN: (stranger, cast.insider),
        DIVERTED: (stranger, rng.choice(cast.serving)),
        LATER: (stranger, cast.colleague),
        NAMESAKE: (cast.person(rng.choice(cast.serving)["owner"]), other),
        GUEST: (cast.guest, other),
        ORDINARY: (stranger, rng.choice([*cast.serving, other])),
        TWIN: (rng.choice(cast.serving), other),
    }.get(kind, (stranger, other))
    turns = [1, 2, 0] if kind == LATER else w.shuffled([0, 1, 2])
    spans = w.periods(turns[0], min(days), max(days))
    if kind == LATER:
        bought = lately(w)
        spans = [spans[0], (spans[1][0], bought), (bought, None)]
    band, minority, address = rng.choice(MAJORITY), [], None
    if kind == NEIGHBOUR:
        band, director = "50-75%", rng.choice(cast.serving)
        minority, address = [held(director, "25-50%", long_ago(w))], director["address"]
    mine, bad, gap = (held(x, band, *spans[i]) for x, i in zip((now, other, NOBODY), turns))
    firm = cast.company([mine, bad, gap, *minority], name, address)
    chain = [firm.number]
    for shares in ("50-75%", "75-100%")[:steps]:
        firm = cast.company([owner(firm.number, firm.name, shares, long_ago(w))])
        chain.insert(0, firm.number)
    return Stake(firm, chain, mine, bad if other in cast.serving else None, gap)


def payments(w: World):
    """Did the money go to a director's own company? No single record shows that it did."""
    rng, cast = w.rng, Cast(w)
    goods, them = GOODS[w.concept]
    seats = cast.board()
    services = rng.sample([f"Payment service {letter}" for letter in "ABCDEF"], 3)
    keys = [("confirm", name) for name in services[:2]]
    kinds = [*range(ORDINARY), *[ORDINARY] * rng.randint(0, 2)]
    stepped = rng.sample([LATER, NAMESAKE, GUEST], 2)
    again = rng.choice([kind for kind in range(ORDINARY) if kind != DIVERTED])
    refs = iter(w.refs("PY", len(kinds) + 4))
    lines, replies = [], ([], [])
    climbs = {}  # who got money, as name and address -> register numbers from there upwards

    def pay(turn, supplier, payee, day, stated=0):
        """List a payment and let its service say where it went. Without a value it came back."""
        ref, status = next(refs), "paid" if stated else "returned"
        line = {"ref": ref, "supplier": supplier, "through": services[turn], "status": status}
        lines.append({**line, "stated": stated})
        row = {"ref": ref, "date": w.day(day), **payee}
        replies[turn].append(row)
        return row

    def some_day():
        """Any day will do for any payment, so the order of two payments says nothing."""
        return -rng.randint(90, 330)

    sent, owned = [[], []], []
    turns = w.shuffled([i % 2 for i in range(len(kinds))])
    for kind, turn, stated in zip(kinds, turns, w.split(w.filed, len(kinds))):
        days, other = (some_day(), some_day()), None  # the second one if the money came back
        found = stake(cast, kind, days, rng.randint(1, 2) if kind == HIDDEN else kind in stepped)
        firm, supplier = found.firm, found.firm.name
        climbs[firm.name, firm.address] = found.chain
        if kind == DIVERTED:
            # The money went to another company than the supplier on the list. A second company of
            # the same name was paid as well and sent the money back. A director owned that one.
            supplier = cast.company([held(cast.person(), "75-100%", long_ago(w))]).name
            twin = stake(cast, TWIN, days, name=firm.name)
            climbs[twin.firm.name, twin.firm.address] = twin.chain
            other = pay(turn, supplier, twin.firm.payee, days[1])
        if kind == again:
            pay(turn, supplier, firm.payee, days[1])
        row = pay(turn, supplier, firm.payee, days[0], stated)
        sent[turn].append(Line(row["ref"], keys[turn], row, other, None, stated))
        key = "lookup", found.chain[-1]
        bad = None if other else found.bad  # one fault is enough for the diverted payment
        owned.append(Line(row["ref"], key, found.mine, bad, found.gap, stated))

    # Each service has lost track of one payment that came back.
    for turn, service in enumerate(services[:2]):
        usual = [line["supplier"] for line in lines if line["through"] == service]
        blank = pay(turn, rng.choice(usual), UNKNOWN, some_day())
        sent[turn] = [line._replace(gap=blank) for line in sent[turn]]

    title = "Payments to suppliers"
    text = f"Every payment for the {goods} in the accounts, with its value there at {w.close}. "
    w.paper(title, text + "Returned payments came back.", by_ref(lines))
    w.paper(
        "Directors' declarations, copies from the company",
        "Everyone on the board at the close has declared whether they own one of the suppliers.",
        [
            {"director": x["director"], "owns_a_supplier": "no"}
            for x in seats
            if in_force(x, w.close)
        ],
    )
    w.paper(
        "Supplier approval memo",
        "Our purchasing team approved every supplier on the list. It did not check who owns them.",
    )
    text = "Every payment we made for this company in that time, with the company that received it."
    for service, rows in zip(services, replies):
        w.reply(service, "payment service", text, by_ref(rows))
    w.reply(services[2], "payment service", "This company opened an account and never used it.")

    def evidence(hit):
        """The board, and every page from whoever got a payment up to a person."""
        pages = [w.number]
        for line in sent[0] + sent[1]:
            row = hit.get(line.ref, line.row)
            row = row if "paid_to" in row else line.row
            pages += climbs.get((row["paid_to"], row["address"]), [])
        return keys + [("lookup", number) for number in pages]

    return Draft(
        paper=title,
        claim=f"{w.name} reports {goods} worth £{w.filed:,} at {w.close}. It says that none of the "
        f"money paid for {them} went to a company that belonged to one of its directors.",
        amount=w.filed,
        covered=len(kinds),
        rules=[
            "A payment counts unless the company that received it belonged, on the day of the "
            f"payment, to someone who was a director of {w.name} on that day. Such a payment is "
            "worth nothing here.",
            "The payment service settles who received a payment and when. It is no fault by itself "
            "if that is not the supplier on the list. If two companies share a name, the one at "
            "the given address was paid.",
            "A company belongs to whoever holds more than 50% of its shares. If that is another "
            "company, climb on to its owner, until you reach a person. Smaller holders do not "
            "count. Nor do owners who had left by that day or arrived later.",
            "Two entries are the same person only if name and month of birth both agree. A shared "
            "address proves nothing.",
            "The public register settles who owned a company and who its directors were. "
            "Declarations do not.",
            "A payment is unresolved if its recipient is not available, or if the climb meets an "
            "owner who is not disclosed on that day.",
            "Returned payments came back and are outside the claim.",
        ],
        fails=[line for line in sent[0] + sent[1] if line.bad]
        + [x for i, x in enumerate(owned) if x.bad and (i == HIDDEN or rng.random() < 0.5)],
        gaps=w.one_from_each(rng.sample([*sent, owned, owned], rng.randint(1, 2))),
        moves=("owner", "born", "address", "paid_to", "date"),
        evidence=evidence,
    )
