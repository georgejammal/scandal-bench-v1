"""The stated rules of each case, applied to whatever records have been opened so far.

Each rule takes one claimed line. It says how much of the line holds and which nodes of the graph
led there. Besides an amount it can say None, when the record that should settle the line has a gap
there, or UNREAD, when nobody has opened that record yet. The two are kept apart because only the
first is a finding.
"""

from typing import NamedTuple

MAJORITY = ("50-75%", "75-100%")
UNREAD = "unread"
CHECKS = ("phone", "account")  # numbers of a customer that an outsider can check

# Lines that the company lists but keeps out of its claim.
ASIDE = {
    "customers": ("enquiry",),
    "private_customers": ("enquiry",),
    "stock_on_site": ("sold",),
    "stock_unpledged": ("sold", "pledged"),
    "fixed_assets": ("rented",),
    "payments": ("returned",),
}


class Settled(NamedTuple):
    """What became of one line, with the nodes that show its fault or its gap."""

    stated: int
    held: int | str | None
    why: list[str]


class Shelf:
    """Opened records, with a note of which ones mattered and which are still missing."""

    def __init__(self, records):
        self.records = records
        self.used = []
        self.needs = []

    def rows(self, op, name):
        record = self.records.get((op, name))
        pile = self.needs if record is None else self.used
        if (op, name) not in pile:
            pile.append((op, name))
        return None if record is None else record["rows"]

    def find(self, name, address):
        """The number of the company with this name and address, by its page or by a search.

        UNREAD means that nobody has searched for the name yet. None means that there is no such
        company. A search is not evidence, so it never counts as used.
        """
        for (op, number), record in self.records.items():
            if op == "lookup" and record["title"] == f"{number} {name}":
                if record.get("address") == address:
                    return number
        search = self.records.get(("search", name))
        if search is None:
            self.needs.append(("search", name))
            return UNREAD
        return next((hit["page"] for hit in search["rows"] if hit["address"] == address), None)

    def nodes(self, numbers):
        """The ids of these companies. The page of a real one shows none, so it is left out."""
        pages = [self.records.get(("lookup", number), {}) for number in numbers]
        return [page["id"] for page in pages if "id" in page]


def in_force(row, day):
    return row["from"] <= day and (row["to"] is None or row["to"] > day)


def worth(stated, tests):
    """Combine the tests on one line. Each says whether the line passed, and which nodes say so.

    A single failure settles the line, whatever else is missing.
    """
    found = {}
    for passed, nodes in tests:
        found.setdefault(passed, []).extend(nodes)
    for passed, held in ((False, 0), (UNREAD, UNREAD), (None, None)):
        if passed in found:
            return held, found[passed]
    return stated, []


def cash(start, line, shelf):
    """An account is worth what its own bank reports for the reporting date."""
    rows = shelf.rows("confirm", line["bank"])
    if rows is None:
        return UNREAD, []
    for row in rows:
        if row["ref"] == line["ref"] and row["date"] == start["close"]:
            return row["balance"] if type(row["balance"]) is int else None, [row["id"]]
    return None, []


def outsiders(start, *roles):
    """The names of the contacts in these roles."""
    return [contact["name"] for contact in start["contacts"] if contact["role"] in roles]


def ask(start, shelf, name, line, judge, missing=None):
    """How this outsider's entry about a line looks to the judge, with the entry itself."""
    rows = shelf.rows("confirm", name)
    if rows is None:
        return UNREAD, []
    for row in rows:
        if row["ref"] == line["ref"]:
            return judge(row, start["close"]), [row["id"]]
    return missing, []


def on_site(row, close):
    if row["left"] == "no record":
        return None
    return row["left"] == "still on site" or row["left"] > close


def released(row, close):
    if row["released"] == "not confirmed":
        return None
    return row["released"] != "still in force" and row["released"] <= close


def genuine(row, close):
    if row["holder"] == "no record":
        return None
    return row["holder"] == "same name" and in_force(row, close)


def free(start, line, shelf, role):
    """One test for each outsider in this role. Whoever does not list the line never held it."""
    names = outsiders(start, role)
    return [ask(start, shelf, name, line, released, missing=True) for name in names]


def collateral(start, line, shelf):
    """An offered lot counts if it was on site and free of every other lender's charge."""
    stored = ask(start, shelf, line["stored_at"], line, on_site)
    return worth(line["stated"], [stored, *free(start, line, shelf, "lender")])


def stock_on_site(start, line, shelf):
    """A lot counts if its warehouse still had it at the close."""
    return worth(line["stated"], [ask(start, shelf, line["stored_at"], line, on_site)])


def free_of(role):
    """A line counts if no outsider in this role had a hold on it at the close."""
    return lambda start, line, shelf: worth(line["stated"], free(start, line, shelf, role))


def customers(start, line, shelf):
    """A customer counts if both listed numbers were in that customer's name at the close."""
    services = outsiders(start, *(check + " number checks" for check in CHECKS))
    return worth(line["stated"], [ask(start, shelf, name, line, genuine) for name in services])


def who(row):
    """An owner as other pages know them: a company by its number, a person by name and birth."""
    if "born" not in row:
        return row["owner"]
    return (row["owner"], row["born"]) if row["born"] else None


def climb(shelf, number, day, stop=None):
    """A company and every majority owner above it on one day. Nobody looks above `stop`.

    Each of them comes with the companies that lead there. None stands for an owner who was not
    disclosed, and UNREAD for a page that is still unopened.
    """
    found, waiting = {}, [(number, [])]
    while waiting:
        owner, way = waiting.pop()
        if owner in found:
            continue
        found[owner] = way
        # Nobody owns a person, so a climb ends there.
        ends = owner == stop or not isinstance(owner, str)
        rows = [] if ends else shelf.rows("lookup", owner)
        if rows is None:
            found[UNREAD] = way
            continue
        above = [who(r) for r in rows if r.get("shares") in MAJORITY and in_force(r, day)]
        waiting += [(other, [*way, owner]) for other in above]
    return found


def loose_ends(shelf, *climbs):
    """One test for each climb that broke off, with the companies up to that point."""
    ends = [(end, found) for found in climbs for end in (None, UNREAD) if end in found]
    return [(end, shelf.nodes(found[end])) for end, found in ends]


def connected(start, line, shelf):
    """A balance counts unless its owner and the company climb to a company in common."""
    group = climb(shelf, start["company"]["number"], start["close"])
    above = climb(shelf, line["number"], start["close"])
    tests = loose_ends(shelf, above, group)
    if shared := (above.keys() & group.keys()) - {None, UNREAD}:
        nearest = min((above[number] for number in shared), key=len)
        tests.append((False, shelf.nodes(nearest)))
    return worth(line["stated"], tests)


def acquisitions(start, line, shelf):
    """A balance counts if the climb from the company that owes it meets the buyer."""
    buyer = start["company"]["number"]
    above = climb(shelf, line["number"], start["close"], stop=buyer)
    if buyer in above:
        return line["stated"], []
    return worth(line["stated"], loose_ends(shelf, above) or [(False, shelf.nodes(above))])


def payments(start, line, shelf):
    """A payment counts unless the company that got it belonged to a director on that day."""
    sent = shelf.rows("confirm", line["through"])
    page = shelf.rows("lookup", start["company"]["number"])
    if sent is None or page is None:
        return UNREAD, []
    payment = next((row for row in sent if row["ref"] == line["ref"]), None)
    if payment is None:
        return None, []
    if payment["paid_to"] == "not available":
        return None, [payment["id"]]
    number, day = shelf.find(payment["paid_to"], payment["address"]), payment["date"]
    if number in (None, UNREAD):
        return number, [payment["id"]]
    above = climb(shelf, number, day)
    tests = loose_ends(shelf, above)
    for seat in page:
        person = seat.get("director"), seat.get("born")
        if person in above and in_force(seat, day):
            tests.append((False, [*shelf.nodes(above[person]), seat["id"]]))
    held, nodes = worth(line["stated"], tests)
    return held, [payment["id"], *nodes]


RULES = {
    "collateral": collateral,
    "cash": cash,
    "connected": connected,
    "customers": customers,
    "stock_on_site": stock_on_site,
    "stock_unpledged": free_of("lender"),
    "private_customers": customers,
    "trade_customers": connected,
    "fixed_assets": free_of("leasing firm"),
    "payments": payments,
    "acquisitions": acquisitions,
}


def focus(start, name):
    """Turn one claim of a whole report into the opening of a case about that claim alone."""
    claim = next(claim for claim in start["claims"] if claim["id"] == name)
    return {**start, "use_case": name, "claim": claim}


def claimed(line, use_case):
    """Whether the company counts this line. It lists others too, such as stock already sold."""
    return line.get("offered", True) and line.get("status") not in ASIDE.get(use_case, ())


def settle(start, records):
    """Settle each claimed line by its ref, and give the shelf of records that it took."""
    shelf, lines = Shelf(records), {}
    use_case = start["use_case"]
    for line in shelf.rows("request", start["claim"]["paper"]) or []:
        if claimed(line, use_case):
            held, nodes = RULES[use_case](start, line, shelf)
            shown = nodes and held not in (line["stated"], UNREAD)
            why = [line["id"], *nodes] if shown else []
            lines[line["ref"]] = Settled(line["stated"], held, why)
    return lines, shelf


def conclude(lines):
    """Turn settled lines into an answer. There is none while a line is still unread."""
    held = [line.held for line in lines.values()]
    if not held or UNREAD in held:
        return None
    fails = [line for line in lines.values() if line.held is not None and line.held < line.stated]
    gaps = [line for line in lines.values() if line.held is None]
    return dict(
        verdict="misstatement" if fails else "insufficient" if gaps else "consistent",
        amount=None if gaps else sum(held),
        evidence_node_ids=listed_once(line.why for line in fails or gaps),
    )


def listed_once(lists):
    """The nodes of several lines. One director may stand behind two payments."""
    return list(dict.fromkeys(node for nodes in lists for node in nodes))
