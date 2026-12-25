"""The stated rules of each case, applied to whatever records have been opened so far.

Each rule takes one claimed line and says how much of it holds. Besides an amount it can say None,
when the record that should settle the line has a gap there, or UNREAD, when nobody has opened
that record yet. The two are kept apart because only the first is a finding.
"""

MAJORITY = ("50-75%", "75-100%")
UNREAD = "unread"

# The two measures behind each claim of a whole report. Normally they rise and fall together.
PAIRS = {
    "cash": ("Cash at bank", "Interest received from banks"),
    "stock_on_site": ("Stock", "Fees paid to warehouses"),
    "stock_unpledged": ("Stock pledged to lenders", "Interest paid on loans against stock"),
    "private_customers": ("Owed by private customers", "Parcels delivered to private customers"),
    "trade_customers": (
        "Average discount for private customers",
        "Average discount for trade customers",
    ),
    "fixed_assets": ("Items rented from leasing firms", "Rent paid to leasing firms"),
    "payments": ("Average list price of equipment bought", "Average price paid for equipment"),
}
IN_STEP, APART = 1.1, 1.4  # up to where two measures agree, and from where on they raise a doubt

# Lines that the company lists but keeps out of its claim.
ASIDE = {
    "customers": ("enquiry",),
    "private_customers": ("enquiry",),
    "stock_on_site": ("sold",),
    "stock_unpledged": ("sold", "pledged"),
    "fixed_assets": ("rented",),
    "payments": ("returned",),
}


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


def in_force(row, day):
    return row["from"] <= day and (row["to"] is None or row["to"] > day)


def worth(stated, tests):
    """Combine the tests on one line. A single failure settles it, whatever else is missing."""
    if False in tests:
        return 0
    if UNREAD in tests:
        return UNREAD
    return None if None in tests else stated


def cash(start, line, shelf):
    """An account is worth what its own bank reports for the reporting date."""
    rows = shelf.rows("confirm", line["bank"])
    if rows is None:
        return UNREAD
    for row in rows:
        if row["ref"] == line["ref"] and row["date"] == start["close"]:
            return row["balance"] if type(row["balance"]) is int else None
    return None


def on_site(rows, ref, close):
    if rows is None:
        return UNREAD
    left = next((row["left"] for row in rows if row["ref"] == ref), "no record")
    return None if left == "no record" else left == "still on site" or left > close


def free(rows, ref, close):
    if rows is None:
        return UNREAD
    released = next((row["released"] for row in rows if row["ref"] == ref), "never pledged")
    if released == "not confirmed":
        return None
    return released == "never pledged" or (released != "still in force" and released <= close)


def collateral(start, line, shelf):
    """An offered lot counts if it was on site and free of every other lender's charge."""
    ref, close = line["ref"], start["close"]
    tests = [on_site(shelf.rows("confirm", line["stored_at"]), ref, close)]
    for contact in start["contacts"]:
        if contact["role"] == "lender":
            tests.append(free(shelf.rows("confirm", contact["name"]), ref, close))
    return worth(line["stated"], tests)


def stock_on_site(start, line, shelf):
    """A lot counts if its warehouse still had it at the close."""
    rows = shelf.rows("confirm", line["stored_at"])
    return worth(line["stated"], [on_site(rows, line["ref"], start["close"])])


def free_of(role):
    """A line counts if no outsider in this role had a hold on it at the close."""

    def rule(start, line, shelf):
        holders = [contact["name"] for contact in start["contacts"] if contact["role"] == role]
        lists = [shelf.rows("confirm", name) for name in holders]
        return worth(line["stated"], [free(rows, line["ref"], start["close"]) for rows in lists])

    return rule


def customers(start, line, shelf):
    """A customer counts if the listed number was in that customer's name at the close."""
    role = line["type"] + " number checks"
    service = next(contact["name"] for contact in start["contacts"] if contact["role"] == role)
    rows = shelf.rows("confirm", service)
    if rows is None:
        return UNREAD
    row = next((row for row in rows if row["ref"] == line["ref"]), {"holder": "no record"})
    if row["holder"] == "no record":
        return None
    return worth(line["stated"], [row["holder"] == "same name" and in_force(row, start["close"])])


def who(row):
    """An owner as other pages know them: a company by its number, a person by name and birth."""
    if "born" not in row:
        return row["owner"]
    return (row["owner"], row["born"]) if row["born"] else None


def climb(shelf, number, day):
    """A company and every majority owner above it on one day.

    The set also holds None if an owner was not disclosed and UNREAD if a page is still unopened.
    """
    seen, waiting = set(), [number]
    while waiting:
        owner = waiting.pop()
        if owner in seen:
            continue
        seen.add(owner)
        # Nobody owns a person, so a climb ends there.
        rows = shelf.rows("lookup", owner) if isinstance(owner, str) else []
        if rows is None:
            seen.add(UNREAD)
            continue
        waiting += [who(r) for r in rows if r.get("shares") in MAJORITY and in_force(r, day)]
    return seen


def connected(start, line, shelf):
    """A balance counts unless its owner and the company climb to a company in common."""
    group = climb(shelf, start["company"]["number"], start["close"])
    above = climb(shelf, line["number"], start["close"])
    shared = (above & group) - {None, UNREAD}
    return worth(line["stated"], {not shared} | ((above | group) & {None, UNREAD}))


def payments(start, line, shelf):
    """A payment counts unless the company that got it belonged to a director on that day."""
    sent = shelf.rows("confirm", line["through"])
    page = shelf.rows("lookup", start["company"]["number"])
    if sent is None or page is None:
        return UNREAD
    payment = next((row for row in sent if row["ref"] == line["ref"]), {"paid_to": "not available"})
    if payment["paid_to"] == "not available":
        return None
    number, day = shelf.find(payment["paid_to"], payment["address"]), payment["date"]
    if number in (None, UNREAD):
        return number
    board = {(r["director"], r["born"]) for r in page if "director" in r and in_force(r, day)}
    above = climb(shelf, number, day)
    return worth(line["stated"], {not board & above} | (above & {None, UNREAD}))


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
}


def focus(start, name):
    """Turn one claim of a whole report into the opening of a case about that claim alone."""
    claim = next(claim for claim in start["claims"] if claim["id"] == name)
    return {**start, "use_case": name, "claim": claim}


def doubts(start):
    """How far the two measures behind each claim have come apart in a year. 1 is not at all."""
    rows = {row["item"]: row for row in start["report"]["rows"]}

    def growth(item):
        return rows[item]["this_year"] / rows[item]["last_year"]

    ratios = {}
    for claim in start["claims"]:
        first, second = PAIRS[claim["id"]]
        ratio = growth(first) / growth(second)
        ratios[claim["id"]] = max(ratio, 1 / ratio)
    return ratios


def claimed(line, use_case):
    """Whether the company counts this line. It lists others too, such as stock already sold."""
    return line.get("offered", True) and line.get("status") not in ASIDE.get(use_case, ())


def settle(start, records):
    """Give each claimed line as (stated, supported) and the shelf of records it took."""
    shelf = Shelf(records)
    use_case = start["use_case"]
    rows = shelf.rows("request", start["claim"]["paper"]) or []
    lines = [line for line in rows if claimed(line, use_case)]
    rule = RULES[use_case]
    return {line["ref"]: (line["stated"], rule(start, line, shelf)) for line in lines}, shelf


def conclude(lines):
    """Turn settled lines into an answer. There is none while a line is still unread."""
    held = [value for _, value in lines.values()]
    if not held or UNREAD in held:
        return None
    fails = [ref for ref, (stated, value) in lines.items() if value is not None and value < stated]
    gaps = [ref for ref, (_, value) in lines.items() if value is None]
    return dict(
        verdict="misstatement" if fails else "insufficient" if gaps else "consistent",
        amount=None if gaps else sum(held),
        items=sorted(fails or gaps),
    )
