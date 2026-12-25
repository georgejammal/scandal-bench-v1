"""Claims about who owns whom. The public register settles them, one page at a time.

Both builders put invented companies around the real group. What the real register says about the
group itself stays as it is.
"""

from itertools import permutations

from .families import Draft, by_ref
from .rules import MAJORITY, Shelf, climb
from .world import Line, World, group_pages, owner, register_entry

# What is special about the first four purchases. Any others are ordinary.
FAMILY, STRANGER, RESOLD, SHARED, ORDINARY = range(5)


class Firms:
    """Invented companies on the register, next to the real group that may own some of them."""

    def __init__(self, w: World, group):
        self.records = w.records
        self.names = {number: w.graph.resolve(number)["name"] for number in group}
        for number, page in group.items():
            self.records.setdefault(("lookup", number), page)
        self.numbers = (f"SIM{n:05d}" for n in w.rng.sample(range(10**5), 60))

    def own(self, number, shares, since, until=None):
        return owner(number, self.names.get(number, "not disclosed"), shares, since, until)

    def add(self, *owners):
        """Register a company. Its number clashes with no real and no other invented one."""
        number = next(n for n in self.numbers if ("lookup", n) not in self.records)
        self.names[number] = f"Company {number[3:]} (simulated)"
        self.records["lookup", number] = register_entry(number, self.names[number], owners)
        return number


def connected(w: World):
    """Is the other party secretly connected? The link runs through invented holding companies."""
    rng = w.rng
    side = "supplier" if w.concept == "TradeCreditorsTradePayables" else "customer"
    group = group_pages(w.graph, w.number, w.close)
    firms = Firms(w, group)
    own, company = firms.own, firms.add

    parents = [number for number in group if number != w.number]
    count = rng.randint(4, 5)
    lines, options, chains = [], [], {}
    for i, (ref, stated) in enumerate(zip(w.refs("TB", count), w.split(w.filed, count))):
        # The first two lines can fail. The group owned them once, before or after the close. The
        # third looks connected today, because the group bought it after the close. The rest never
        # had more than a minority owner from the group.
        now, hidden, other = w.shuffled([0, 1, 2])
        if i == 0:
            insider = rng.choice(parents or [w.number])
        elif i == 1:
            insider = rng.choice(list(group))
        elif i == 2:
            insider = rng.choice(list(group))
            now, hidden, other = *w.shuffled([0, 1]), 2
        else:
            insider = company()
        minority = own(rng.choice(list(group)), "25-50%", w.before(300, 2000))
        outsider = company(*([minority] if i > 2 or rng.random() < 0.5 else []))
        holder = {now: outsider, other: insider, hidden: None}
        spans = w.periods(now)
        history = [own(holder[n], "75-100%", *spans[n]) for n in range(3)]
        chain = [company(*history)]
        for shares in ["50-75%", "75-100%"][: 2 if i == 0 else rng.randint(1, 2)]:
            chain.append(company(own(chain[-1], shares, w.before(1500, 4000))))
        chains[ref] = chain, outsider
        name = firms.names[chain[-1]]
        lines.append({"ref": ref, "number": chain[-1], "name": name, "stated": stated})
        key = "lookup", chain[0]
        options.append(Line(ref, key, history[now], history[other], history[hidden], stated))

    title = "Trade balances"
    balance = "owed the company" if side == "customer" else "was owed by the company"
    w.paper(title, f"What each {side} {balance} at {w.close}.", by_ref(lines))
    w.paper(
        "Declarations of independence",
        f"Each {side} has told the company that it is independent.",
        by_ref({"ref": x["ref"], "declared": "independent"} for x in lines),
    )
    for line in by_ref(lines):
        w.reply(line["name"], side, f"We are independent of {w.name}.")

    def evidence(hit):
        """Every page on the climb at the close. A hit line stops before the independent owner."""
        numbers = list(group)
        for ref, (chain, outsider) in chains.items():
            numbers += chain if ref in hit else [*chain, outsider]
        return [("lookup", number) for number in numbers]

    fact = "was owed £{:,} by" if side == "customer" else "owed £{:,} to"
    return Draft(
        paper=title,
        claim=f"{w.name} {fact.format(w.filed)} trade {side}s at {w.close}. "
        "It says that none of them is connected to it.",
        amount=w.filed,
        covered=count,
        rules=[
            f"Climb from a company through its majority owners on {w.close}, then through theirs, "
            f"to the top. A {side} is connected if its climb and the climb from {w.name} share a "
            "company, counting the two starting points. A page that shows no majority owner is the "
            "top of a climb.",
            "A majority owner holds more than 50% of the shares. Smaller holders do not count. Nor "
            f"do owners who had left by {w.close} or arrived later.",
            f"A balance with a connected {side} is worth nothing here. All others count in full.",
            f"If a climb meets an owner who is not disclosed on {w.close}, the line is unresolved.",
            "The public register settles ownership. A declaration by either side does not.",
        ],
        fails=options[: rng.randint(1, 2)],
        gaps=w.some(options),
        moves=("owner", "name"),
        evidence=evidence,
    )


def acquisitions(w: World):
    """Does it own the companies it says it bought? It may have sold one, or own too little of it.

    Every purchase has a page that names the buyer, somebody else and somebody unknown in turn. Who
    of them came when decides, so all pages look alike.
    """
    rng = w.rng
    group = group_pages(w.graph, w.number, w.close)
    firms = Firms(w, group)
    # In a circle of owners the buyer owns its own parent, so whatever that one has counts as well.
    parents = [n for n in group if w.number not in climb(Shelf(w.records), n, w.close)]
    kinds = [*range(ORDINARY), *[ORDINARY] * rng.randint(1, 2)]
    lines, options, chains = [], [], {}
    for kind, ref, stated in zip(kinds, w.refs("AQ", len(kinds)), w.split(w.filed, len(kinds))):
        related = kind == FAMILY or (kind != STRANGER and rng.random() < 0.5)
        if parents and related:
            rival = rng.choice(parents)
        else:
            small = firms.own(w.number, "25-50%", w.before(300, 2000))
            rival = firms.add(*([small] if kind == STRANGER or rng.random() < 0.5 else []))
        # One company was sold after the close, so it belongs to somebody else today.
        turns = [turn for turn in permutations(range(3)) if turn[0] < 2 or kind != RESOLD]
        now, other, hidden = rng.choice(turns)
        holder = {now: w.number, other: rival, hidden: None}
        spans = w.periods(now)
        band = "50-75%" if kind == SHARED else rng.choice(MAJORITY)
        history = [firms.own(holder[n], band, *spans[n]) for n in range(3)]
        bad, rows = history[other], history
        if kind == SHARED:
            bad = firms.own(firms.add(), "25-50%", w.before(300, 2000))
            rows = sorted([*history, bad], key=lambda row: row["from"])
        chain = [firms.add(*rows)]
        steps = rng.randint(1, 2) if kind == FAMILY else rng.randint(0, 1)
        for shares in MAJORITY[:steps]:
            chain.append(firms.add(firms.own(chain[-1], shares, w.before(2600, 4000))))
        chains[ref] = chain
        # The list gives no date of purchase. It would point at the one owner who matters.
        name = firms.names[chain[-1]]
        lines.append({"ref": ref, "number": chain[-1], "name": name, "stated": stated})
        key = "lookup", chain[0]
        options.append(Line(ref, key, history[now], bad, history[hidden], stated))

    title = "Acquisitions"
    text = f"Every company that it bought, with what it owed at {w.close}."
    w.paper(title, text, by_ref(lines))
    w.paper(
        "Share certificates, copies from the company",
        "Each certificate names the company as the holder of most of the shares.",
        by_ref({"ref": x["ref"], "shares": "majority"} for x in lines),
    )
    w.reply(
        "Law firm",
        "law firm",
        "We drew up the purchase contracts. The public register shows who has held the shares "
        "since then.",
    )

    def evidence(hit):
        """Every page on the climb at the close. It ends at the buyer or at somebody else."""
        numbers = []
        for ref, chain in chains.items():
            end = hit[ref]["owner"] if ref in hit else None
            above = climb(Shelf(w.records), end, w.close) if end else ()
            numbers += [*chain, *sorted(above)]
        return [("lookup", number) for number in dict.fromkeys(numbers)]

    return Draft(
        paper=title,
        claim=f"{w.name} says that its group companies owed it £{w.filed:,} at {w.close}. It says "
        "that it had bought all of them and still owned them on that day.",
        amount=w.filed,
        covered=len(kinds),
        rules=[
            f"What a listed company owes counts if that company belonged to {w.name} on {w.close}. "
            "Otherwise it is worth nothing here.",
            "A company belongs to whoever holds more than 50% of its shares. If that is another "
            f"company, climb on to its owner, until you meet {w.name} or a page that shows no "
            "majority owner. Smaller holders do not count. Nor do owners who had left by "
            f"{w.close} or arrived later.",
            f"A company that belonged to an owner of {w.name}, and not to {w.name} itself, does "
            "not count.",
            f"If a climb meets an owner who is not disclosed on {w.close}, the line is unresolved.",
            "The public register settles who owned a company. A share certificate or a purchase "
            "contract does not.",
        ],
        fails=[*options[:RESOLD], *([options[SHARED]] if rng.random() < 0.5 else [])],
        gaps=w.some(options),
        moves=("owner", "name"),
        evidence=evidence,
    )
