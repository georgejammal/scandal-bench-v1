"""The kinds of claim. Each builder writes the honest version and marks what could differ.

A builder never decides the outcome. It lists the rows that would trade values to make a line
fail or leave it open. Company papers say the same reassuring thing whatever the truth is.

Every stated rule decides something in every set of three versions. So a reader who gets a single
rule wrong cannot get all three right.
"""

from collections.abc import Callable
from typing import NamedTuple

from .rules import CHECKS
from .world import Line, World

NUMBER_CHECKS = {
    "Phone number checking service": "phone number",
    "Account number checking bank": "account",
}


class Draft(NamedTuple):
    paper: str  # the company's list of lines
    claim: str  # what the company says about it
    amount: int
    covered: int  # lines the claim covers
    rules: list[str]
    fails: list[Line]
    gaps: list[Line]
    moves: tuple[str, ...]  # the columns that trade places
    # Lines hit in this version, each with the row it traded with -> records the answer rests on.
    evidence: Callable


def by_ref(rows):
    return sorted(rows, key=lambda row: row["ref"])


def ask(w, name, role, text, column, mine, good, others, spare):
    """One outsider's list. The first two spare values are a bad one and a gap.

    They start on lines that the claim leaves out, where they mean no harm.
    """
    rows = [{"ref": x["ref"], column: value} for x, value in zip(mine + others, good + spare)]
    key = w.reply(name, role, text, by_ref(rows))
    bad, gap = rows[len(mine)], rows[len(mine) + 1]
    return key, [Line(x["ref"], key, r, bad, gap, x["stated"]) for x, r in zip(mine, rows)]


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
    options = []  # one entry per outsider: its key and the offered lots on its list
    for i, site in enumerate(sites):
        mine = [x for x in offered if x["stored_at"] == site]
        # One lot left after the close. That looks odd and is allowed.
        good = [w.after()] + ["still on site"] * (len(mine) - 1)
        others = w.shuffled(kept[i::2])
        text = f"Every lot we stored for this company around {w.close}, with the date any lot left."
        spare = [w.before(), "no record"] + ["still on site"] * len(others)
        options.append(ask(w, site, "warehouse", text, "left", mine, good, others, spare))
    pledged = rng.sample(offered, 6)
    # One lender never let go of a lot. The other let go too late.
    for lender, mine, bad in zip(
        lenders, (pledged[:3], pledged[3:]), ("still in force", w.after())
    ):
        good = [w.before() for _ in mine]
        text = "Every lot we have held a charge over, with the date we released it."
        others = rng.sample(kept, 3)
        spare = [bad, "not confirmed", "still in force"]
        options.append(ask(w, lender, "lender", text, "released", mine, good, others, spare))
    keys, groups = zip(*options)
    stores, charges = w.shuffled(groups[:2]), groups[2:]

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
        evidence=lambda hit: keys,
    )


def holders(w, names, role, text, mine, others):
    """Two outsiders who once had a hold on lines of the claim and still have one on others."""
    replies = []
    # The first never let go of one line. The second let go of one too late.
    for i, (name, bad) in enumerate(zip(names, ("still in force", w.after()))):
        good = [w.before() for _ in mine[i::2]]
        spare = [bad, "not confirmed", "not confirmed"] + ["still in force"] * len(others[i])
        replies.append(ask(w, name, role, text, "released", mine[i::2], good, others[i], spare))
    return zip(*replies)


def stock(w: World):
    """Two claims about one list. Lots may be gone, or a lender may hold more than is admitted."""
    rng = w.rng
    sites = rng.sample([f"Warehouse {n}" for n in range(1, 7)], 2)
    lenders = rng.sample([f"Lender {letter}" for letter in "ABCDEF"], 2)
    counts = {"free": rng.randint(8, 10), "pledged": rng.randint(3, 4), "sold": rng.randint(6, 8)}
    kinds = [status for status, count in counts.items() for _ in range(count)]
    values = w.split(w.filed, counts["free"] + counts["pledged"]) + [0] * counts["sold"]
    lines = [
        {"ref": ref, "stored_at": sites[i % 2], "status": status, "stated": stated}
        for i, (ref, status, stated) in enumerate(zip(w.refs("LOT", len(kinds)), kinds, values))
    ]
    free, pledged, sold = ([x for x in lines if x["status"] == status] for status in counts)

    text = f"Every lot we stored for this company around {w.close}, with the date any lot left."
    replies = []
    for site in sites:
        mine = w.shuffled([x for x in free + pledged if x["stored_at"] == site])
        # Two lots left after the close. That looks odd and is allowed.
        good = [w.after(), w.after()] + ["still on site"] * (len(mine) - 2)
        others = w.shuffled([x for x in sold if x["stored_at"] == site])
        spare = [w.before(), "no record", "no record"] + ["still on site"] * len(others)
        replies.append(ask(w, site, "warehouse", text, "left", mine, good, others, spare))
    site_keys, stores = zip(*replies)
    text = "Every lot we have held a charge over, with the date we released it."
    # Each lender holds declared lots. It cannot say whether it released two that were sold.
    others = [[pledged[i], *sold[i::2][:2], *pledged[i + 2 :: 2]] for i in range(2)]
    lender_keys, charges = holders(w, lenders, "lender", text, rng.sample(free, 6), others)

    title = "Stock list"
    text = f"Every lot on the books at {w.close}. Lots marked sold are no longer part of the stock."
    w.paper(title, text, by_ref(lines))
    w.paper(
        "Stock count, copy from the company",
        "Our own staff counted every lot in stock at the close.",
        by_ref({"ref": x["ref"], "counted": "yes"} for x in free + pledged),
    )
    w.paper(
        "Release letters, copies from the company",
        "Every lot marked free is free of any charge.",
        by_ref({"ref": x["ref"], "charge": "none"} for x in free),
    )
    unpledged = sum(x["stated"] for x in free)
    return {
        "stock_on_site": Draft(
            paper=title,
            claim=f"{w.name} reports stock worth £{w.filed:,}. It says that every lot was on site "
            f"at {w.close}.",
            amount=w.filed,
            covered=len(free + pledged),
            rules=[
                f"A lot counts if its warehouse had it on site on {w.close}. Otherwise it is worth "
                f"nothing. A lot that left after {w.close} was still on site that day.",
                "Lots marked sold are outside the claim.",
            ],
            fails=w.one_from_each(rng.sample(stores, rng.randint(1, 2))),
            gaps=w.one_from_each(rng.sample(stores, rng.randint(1, 2))),
            moves=("left",),
            evidence=lambda hit: site_keys,
        ),
        "stock_unpledged": Draft(
            paper=title,
            claim=f"{w.name} says that stock worth £{unpledged:,} was pledged to nobody at "
            f"{w.close}. It declares the rest as pledged.",
            amount=unpledged,
            covered=len(free),
            rules=[
                f"A lot marked free counts if no lender held a charge over it on {w.close}. "
                "Otherwise it is worth nothing. A charge released after "
                f"{w.close} was still in force that day.",
                "A lender lists every lot it has ever held a charge over. It never held one over a "
                "lot missing from its list.",
                "Lots marked pledged or sold are outside the claim.",
            ],
            fails=w.one_from_each(charges),
            gaps=w.one_from_each(rng.sample(charges, rng.randint(1, 2))),
            moves=("released",),
            evidence=lambda hit: lender_keys,
        ),
    }


def fixed_assets(w: World):
    """Does the company own what it uses? A leasing firm may still own some of it."""
    rng = w.rng
    firms = rng.sample([f"Leasing firm {letter}" for letter in "ABCDEF"], 2)
    count, rented = rng.randint(8, 11), rng.randint(8, 10)
    values = w.split(w.filed, count) + [0] * rented
    lines = [
        {"ref": ref, "status": "owned" if i < count else "rented", "stated": stated}
        for i, (ref, stated) in enumerate(zip(w.refs("FA", len(values)), values))
    ]
    text = "Every item we have leased to this company, with the date we released ownership of it."
    mine, others = rng.sample(lines[:count], 6), [lines[count + i :: 2] for i in range(2)]
    keys, titles = holders(w, firms, "leasing firm", text, mine, others)

    title = "Fixed asset register"
    text = f"Everything in use at {w.close}. Items marked rented are not counted as assets."
    w.paper(title, text, by_ref(lines))
    w.paper(
        "Purchase invoices, copies from the company",
        "Each invoice shows that the company paid for the item in full.",
        by_ref({"ref": x["ref"], "paid": "in full"} for x in lines[:count]),
    )
    return Draft(
        paper=title,
        claim=f"{w.name} reports fixed assets worth £{w.filed:,} at {w.close}. It says that it "
        "owned all of them and that none belonged to a leasing firm.",
        amount=w.filed,
        covered=count,
        rules=[
            f"An item marked owned counts if no leasing firm owned it on {w.close}. Otherwise it "
            f"is worth nothing. An item released after {w.close} still belonged to the leasing "
            "firm that day.",
            "A leasing firm lists every item it has ever leased to this company. It never owned an "
            "item missing from its list.",
            "Items marked rented are outside the claim.",
        ],
        fails=w.one_from_each(titles),
        gaps=w.one_from_each(rng.sample(titles, rng.randint(1, 2))),
        moves=("released",),
        evidence=lambda hit: keys,
    )


def customers(w: World, who="customers"):
    """Are the customers real? A padded list still has the right rows and the right total."""
    rng = w.rng
    count = rng.randint(16, 22)
    fakes = rng.sample(range(count), round(count * rng.uniform(0.25, 0.9)))
    honest = rng.sample([i for i in range(count) if i not in fakes], len(CHECKS))
    blanks = rng.sample([i for i in range(count) if i not in honest], rng.randint(1, 3))

    def holding(holder, since=None, until=None):
        return {"holder": holder, "from": since, "to": until}

    def genuine():
        return holding("same name", w.before(60, 3000))

    def fake(n):
        """The three ways in which a number gives a customer away, in turn."""
        ways = (
            holding("another name", w.before(30, 2500)),
            holding("not in use"),
            holding("same name", w.after()),
        )
        return ways[n % 3]

    # Enquiries never bought anything. Some gave numbers that do not check out, which is normal.
    unknown = holding("no record")
    partners = [(i, n % 2, fake(n)) for n, i in enumerate(fakes)]  # each passes the other check
    partners += [(i, rng.randrange(2), unknown) for i in blanks]
    spare = [(fake(rng.randrange(3)), unknown), (unknown, fake(rng.randrange(3)))]
    spare.append((genuine(), genuine()))

    size = count + len(partners) + len(spare)
    refs, digits = iter(w.refs("CU", size)), iter(rng.sample(range(1000), size))
    accounts = iter(rng.sample(range(10**7, 10**8), size))
    keys = [("confirm", name) for name in NUMBER_CHECKS]
    lines, replies = [], ([], [])

    def add(status, stated, pair):
        """List somebody. One outsider knows whose phone number that is, and one whose account."""
        ref = next(refs)
        listed = {"ref": ref, "name": f"Contact {ref[3:]}", "phone": phone(rng, next(digits))}
        listed |= {"account": f"SIM{next(accounts)}", "status": status, "stated": stated}
        lines.append(listed)
        rows = [{"ref": ref, **held} for held in pair]
        for reply, row in zip(replies, rows):
            reply.append(row)
        return rows

    mine = []
    for i, stated in enumerate(w.split(w.filed, count)):
        pair = genuine(), genuine()
        if i in honest:
            pair[honest.index(i)]["to"] = w.after()  # given up after the close, which is allowed
        mine.append(add("customer", stated, pair))
    options = []
    for i, check, held in partners:
        pair = [genuine(), genuine()]
        pair[check] = held
        row, other = mine[i][check], add("enquiry", 0, pair)[check]
        bad, gap = (None, other) if held is unknown else (other, None)
        options.append(Line(row["ref"], keys[check], row, bad, gap, lines[i]["stated"]))
    for pair in spare:
        add("enquiry", 0, pair)

    kind = who[:-1].capitalize()
    title = kind + " list"
    w.paper(title, f"Everyone on file at {w.close}, with what they owe.", by_ref(lines))
    w.paper(
        kind + " verification memo",
        "Our sales team has spoken to every customer on the list. No outside check was made.",
    )
    for check, (name, what), rows in zip(CHECKS, NUMBER_CHECKS.items(), replies):
        text = f"Whether each listed {what} was held in the listed name, and from when to when."
        w.reply(name, f"{check} number checks", text, by_ref(rows))
    w.reply(
        "Postcode checking service",
        "postcode checks",
        "The list holds no addresses, so there is nothing to check.",
    )
    return Draft(
        paper=title,
        claim=f"{w.name} says that {count} {who} owed it £{w.filed:,} at {w.close}.",
        amount=w.filed,
        covered=count,
        rules=[
            f"A customer's balance counts if both the listed phone number and the listed account "
            f"were held in that customer's name on {w.close}. Otherwise it is worth nothing.",
            f"A phone number or an account that was given up after {w.close} still counts. One "
            "that was taken up after it does not.",
            "Rows marked enquiry never bought anything and are outside the claim.",
        ],
        fails=[x for x in options if x.bad],
        gaps=[x for x in options if x.gap],
        moves=("holder", "from", "to"),
        evidence=lambda hit: keys,
    )


def phone(rng, n):
    """Ranges that Ofcom keeps for drama, so nobody can own these numbers."""
    return rng.choice(("07700 900", "0113 496 0", "01632 960")) + f"{n:03d}"
