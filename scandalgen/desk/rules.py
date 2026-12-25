"""The stated rules of each case, applied to whatever records have been opened so far.

Each rule takes one claimed line and says how much of it holds. Besides an amount it can say None,
when the record that should settle the line has a gap there, or UNREAD, when nobody has opened
that record yet. The two are kept apart because only the first is a finding.
"""

MAJORITY = ("50-75%", "75-100%")
UNREAD = "unread"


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


def climb(shelf, number, close):
    """A company and every majority owner above it at the close.

    The set also holds None if an owner was not disclosed and UNREAD if a page is still unopened.
    """
    seen, waiting = set(), [number]
    while waiting:
        number = waiting.pop()
        if number in seen:
            continue
        seen.add(number)
        rows = [] if number is None else shelf.rows("lookup", number)
        if rows is None:
            seen.add(UNREAD)
            continue
        waiting += [r["owner"] for r in rows if r["shares"] in MAJORITY and in_force(r, close)]
    return seen


def connected(start, line, shelf):
    """A balance counts unless its owner and the company climb to a company in common."""
    group = climb(shelf, start["company"]["number"], start["close"])
    above = climb(shelf, line["number"], start["close"])
    shared = (above & group) - {None, UNREAD}
    return worth(line["stated"], {not shared} | ((above | group) & {None, UNREAD}))


RULES = {"collateral": collateral, "cash": cash, "connected": connected, "customers": customers}


def claimed(line):
    """Stock that was not offered and people who only enquired are outside the claim."""
    return line.get("offered", True) and line.get("status") != "enquiry"


def settle(start, records):
    """Give each claimed line as (stated, supported) and the shelf of records it took."""
    shelf = Shelf(records)
    lines = shelf.rows("request", start["claim"]["paper"]) or []
    rule = RULES[start["use_case"]]
    return {x["ref"]: (x["stated"], rule(start, x, shelf)) for x in lines if claimed(x)}, shelf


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
