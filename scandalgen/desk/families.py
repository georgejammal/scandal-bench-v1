"""Four kinds of case. Each builder writes the honest version and marks what could differ.

A builder never decides the outcome. It lists the rows that would trade values to make a line
fail or leave it open. Company papers say the same reassuring thing whatever the truth is.

Every stated rule decides something in every set of three versions. So a reader who gets a single
rule wrong cannot get all three right.
"""

from collections.abc import Callable
from typing import NamedTuple

from .world import Line, World, group_pages, owner, register_entry


class Draft(NamedTuple):
    paper: str  # the company's list of lines
    claim: str  # what the company says about it
    amount: int
    covered: int  # lines the claim covers
    rules: list[str]
    fails: list[Line]
    gaps: list[Line]
    moves: tuple[str, ...]  # the columns that trade places
    evidence: Callable  # lines hit in this version -> outside records the answer rests on


def by_ref(rows):
    return sorted(rows, key=lambda row: row["ref"])


def cash(w: World):
    """Is the cash really in the bank? The money may have been there on another date."""
    rng = w.rng
    *banks, idle = rng.sample([f"Bank {letter}" for letter in "ABCDEF"], 4)
    homes = w.shuffled(banks + rng.choices(banks, k=rng.randint(1, 3)))
    # Banks report different months, so neither the first, the middle nor the last one is a guide.
    windows = w.month_ends()
    months = dict(zip(banks, [*windows, rng.choice(windows)]))
    lines, options, rows = [], [], {bank: [] for bank in banks}
    for ref, bank, stated in zip(w.refs("AC", len(homes)), homes, w.split(w.filed, len(homes))):
        dates = months[bank]
        thin, blank = rng.sample([d for d in dates if d != w.close], 2)
        low = stated * rng.randint(4, 55) // 100
        shown = {w.close: stated, thin: low, blank: "not available"}
        mine = {d: {"ref": ref, "date": d, "balance": shown[d]} for d in dates}
        rows[bank] += mine.values()
        lines.append({"ref": ref, "bank": bank, "stated": stated})
        key = "confirm", bank
        options.append(Line(ref, key, mine[w.close], mine[thin], mine[blank], stated - low))

    title = "Cash schedule"
    w.paper(title, f"The accounts that hold the company's cash at {w.close}.", by_ref(lines))
    w.paper(
        "Bank letters, copies from the company",
        "Each letter confirms the balance in the cash schedule.",
        by_ref({"ref": x["ref"], "date": w.close, "balance": x["stated"]} for x in lines),
    )
    keys = [
        w.reply(bank, "bank", "Month-end balances from our own ledger.", by_ref(rows[bank]))
        for bank in banks
    ]
    w.reply(idle, "bank", "We offer an undrawn overdraft. We hold no deposits for this company.")
    return Draft(
        paper=title,
        claim=f"{w.name} reports £{w.filed:,} of cash at {w.close}. "
        "Its cash schedule lists the accounts that hold it.",
        amount=w.filed,
        covered=len(lines),
        rules=[
            f"An account is worth the balance its bank reports for {w.close}. "
            "Balances for other dates do not count, whether higher or lower."
        ],
        fails=w.some(options),
        gaps=w.some(options),
        moves=("balance",),
        evidence=lambda hit: keys,
    )


def collateral(w: World):
    """Is the collateral real, and pledged only once? A lot may be gone, or promised twice."""
    rng = w.rng
    sites = rng.sample([f"Warehouse {n}" for n in range(1, 7)], 2)
    lenders = rng.sample([f"Lender {letter}" for letter in "ABCDEF"], 2)
    offers = rng.randint(7, 9)
    count = offers + rng.randint(6, 8)
    lines = [
        {
            "ref": ref,
            "offered": i < offers,
            "stored_at": sites[i % 2] if i < offers else None,
            "stated": stated,
        }
        for i, (ref, stated) in enumerate(zip(w.refs("LOT", count), w.split(w.filed, count)))
    ]
    offered, kept = lines[:offers], lines[offers:]
    options = {}  # outsider -> the offered lots on its list

    def ask(name, role, text, column, mine, good, others, spare):
        """One outsider's list. Its bad and missing entries start on lots nobody offered."""
        rows = [
            {"ref": x["ref"], column: value}
            for x, value in zip(mine + others, good + spare + spare[2:] * len(others))
        ]
        key = w.reply(name, role, text, by_ref(rows))
        bad, gap = rows[len(mine)], rows[len(mine) + 1]
        options[key] = [Line(x["ref"], key, r, bad, gap, x["stated"]) for x, r in zip(mine, rows)]

    for i, site in enumerate(sites):
        mine = [x for x in offered if x["stored_at"] == site]
        # One lot left after the close. That looks odd and is allowed.
        good = [w.after()] + ["still on site"] * (len(mine) - 1)
        others = w.shuffled(kept[i::2])
        text = f"Every lot we stored for this company around {w.close}, with the date any lot left."
        spare = [w.before(), "no record", "still on site"]
        ask(site, "warehouse", text, "left", mine, good, others, spare)
    pledged = rng.sample(offered, 6)
    # One lender never let go of a lot. The other let go too late.
    for lender, mine, bad in zip(
        lenders, (pledged[:3], pledged[3:]), ("still in force", w.after())
    ):
        good = [w.before() for _ in mine]
        text = "Every lot we have held a charge over, with the date we released it."
        spare = [bad, "not confirmed", "still in force"]
        ask(lender, "lender", text, "released", mine, good, rng.sample(kept, 3), spare)
    stores, charges = w.shuffled(list(options.values())[:2]), list(options.values())[2:]

    title = "Stock offered as security"
    text = f"All stock owned at {w.close}. A warehouse is given only for the lots offered."
    w.paper(title, text, by_ref(lines))
    w.paper(
        "Stock count and release letters, copies from the company",
        "Every offered lot was counted at the close and is free of other charges.",
        by_ref({"ref": x["ref"], "counted": "yes", "charge": "none"} for x in offered),
    )
    amount = sum(x["stated"] for x in offered)
    return Draft(
        paper=title,
        claim=f"{w.name} offers stock worth £{amount:,} as security for a loan. It says that every "
        f"offered lot was on site at {w.close} and was pledged to nobody else.",
        amount=amount,
        covered=offers,
        rules=[
            f"An offered lot is worth its stated value if, on {w.close}, its warehouse had it on "
            "site and no lender held a charge over it. Otherwise it is worth nothing.",
            f"A lot that left after {w.close} was still on site that day. A charge released after "
            f"{w.close} was still in force that day.",
            "A lender lists every lot it has ever held a charge over. It never held one over a lot "
            "missing from its list.",
            "Lots that are not offered are outside the claim. The company is free to keep them in "
            "its own shop or pledge them to others.",
        ],
        fails=w.one_from_each([*charges, *stores[: rng.randint(1, 2)]]),
        gaps=w.one_from_each([rng.choice(charges), rng.choice(stores)]),
        moves=("left", "released"),
        evidence=lambda hit: list(options),
    )


def customers(w: World):
    """Are the customers real? A padded list still has the right rows and the right total."""
    rng = w.rng
    count = rng.randint(16, 22)
    types = w.shuffled([("mobile", "landline")[i % 2] for i in range(count)])
    fakes = rng.sample(range(count), round(count * rng.uniform(0.25, 0.9)))
    honest = rng.choice([i for i in range(count) if i not in fakes])
    blanks = rng.sample([i for i in range(count) if i != honest], rng.randint(1, 3))

    def holding(holder, since=None, until=None):
        return {"holder": holder, "from": since, "to": until}

    def genuine():
        return holding("same name", w.before(60, 3000))

    def fake(n):
        """The three ways in which a number gives a customer away, in turn."""
        ways = (
            holding("another name", w.before(30, 2500)),
            holding("not in service"),
            holding("same name", w.after()),
        )
        return ways[n % 3]

    # Enquiries never bought anything. Some gave numbers that do not check out, which is normal.
    partners = [("bad", i, types[i], fake(n)) for n, i in enumerate(fakes)]
    partners += [("gap", i, types[i], holding("no record")) for i in blanks]
    for kind in ("mobile", "landline"):
        held = (fake(rng.randrange(3)), holding("no record"), genuine())
        partners += [("", None, kind, x) for x in held]

    refs = w.refs("CU", count + len(partners))
    digits = rng.sample(range(1000), len(refs))

    def phone(kind, n):
        """Ranges that Ofcom keeps for drama, so nobody can own these numbers."""
        if kind == "mobile":
            return f"07700 900{n:03d}"
        return rng.choice([f"0113 496 0{n:03d}", f"01632 960{n:03d}"])

    lines, options, replies = [], [], {"mobile": [], "landline": []}

    def add(kind, status, stated, held):
        i = len(lines)
        row = {"ref": refs[i], **held}
        replies[kind].append(row)
        lines.append(
            {
                "ref": refs[i],
                "name": f"Contact {refs[i][3:]}",
                "type": kind,
                "phone": phone(kind, digits[i]),
                "status": status,
                "stated": stated,
            }
        )
        return row

    balances = w.split(w.filed, count)
    mine = []
    for i in range(count):
        held = genuine()
        if i == honest:
            held["to"] = w.after()  # gave the number up after the close, which is allowed
        mine.append(add(types[i], "customer", balances[i], held))
    keys = {kind: ("confirm", f"{kind.capitalize()} number checking service") for kind in replies}
    for part, i, kind, held in partners:
        other = add(kind, "enquiry", 0, held)
        if part:
            bad, gap = (other, None) if part == "bad" else (None, other)
            options.append(Line(mine[i]["ref"], keys[kind], mine[i], bad, gap, balances[i]))

    title = "Customer list"
    w.paper(title, f"Everyone on file at {w.close}, with what they owe.", by_ref(lines))
    w.paper(
        "Customer verification memo",
        "Our sales team has spoken to every customer on the list. No outside check was made.",
    )
    text = "Whether each listed number was held in the listed name, and from when to when."
    for kind, (_, name) in keys.items():
        w.reply(name, f"{kind} number checks", text, by_ref(replies[kind]))
    w.reply(
        "Freephone number checking service",
        "freephone number checks",
        "None of the listed numbers is a freephone number.",
    )
    return Draft(
        paper=title,
        claim=f"{w.name} says that {count} customers owed it £{w.filed:,} at {w.close}.",
        amount=w.filed,
        covered=count,
        rules=[
            f"A customer's balance counts if the listed number was held in that customer's name on "
            f"{w.close}. Otherwise it is worth nothing.",
            f"A number given up after {w.close} still counts. A number taken up after it does not.",
            "Rows marked enquiry never bought anything and are outside the claim.",
        ],
        fails=[x for x in options if x.bad],
        gaps=[x for x in options if x.gap],
        moves=("holder", "from", "to"),
        evidence=lambda hit: list(keys.values()),
    )


def connected(w: World):
    """Is the other party secretly connected? The link runs through invented holding companies."""
    rng = w.rng
    side = "supplier" if w.concept == "TradeCreditorsTradePayables" else "customer"
    group = group_pages(w.graph, w.number, w.close)
    names = {number: w.graph.resolve(number)["name"] for number in group}
    w.records.update({("lookup", number): page for number, page in group.items()})
    fresh = iter(rng.sample(range(10**5), 60))

    def own(number, shares, since, until=None):
        return owner(number, names.get(number, "not disclosed"), shares, since, until)

    def company(*owners):
        """Register an invented company. Its number can never clash with a real one."""
        number = f"SIM{next(fresh):05d}"
        names[number] = f"Company {number[3:]} (simulated)"
        w.records["lookup", number] = register_entry(number, names[number], owners)
        return number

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
        lines.append({"ref": ref, "number": chain[-1], "name": names[chain[-1]], "stated": stated})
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


BUILDERS = {
    "collateral": collateral,
    "cash": cash,
    "connected": connected,
    "customers": customers,
}
