"""Shared building blocks: seeded draws, dates around the close and the shape of a record."""

import re
from calendar import monthrange
from datetime import date, timedelta
from random import Random
from typing import NamedTuple

from ..model import digest, guard
from .rules import MAJORITY, in_force

CONTACTS = 7
OFFICE_PAPERS = {
    "Board minute": "The board noted the draft accounts and thanked the staff.",
    "Insurance summary": "Buildings and employer's liability cover were renewed.",
    "Office lease": "The office lease runs for five years with a break in year three.",
    "Payroll summary": "Salaries were paid on the last working day of each month.",
}
SERVICE_PROVIDERS = (
    "Courier",
    "Insurer",
    "IT support firm",
    "Office landlord",
    "Payroll bureau",
    "Print supplier",
    "Recruitment agency",
    "Web host",
)
NO_HELP = ("No reply was received.", "We hold no records that bear on this.")


class Line(NamedTuple):
    """A claimed line, the outside row that settles it and two rows it can trade values with.

    In the consistent version `row` carries a good value. Trading with `bad` makes the line
    fail. Trading with `gap` leaves it unresolved.
    """

    ref: str
    key: tuple
    row: dict
    bad: dict | None
    gap: dict | None
    loss: int


def record(source, kind, title, text, rows=()):
    return {"from": source, "kind": kind, "title": title, "text": text, "rows": list(rows)}


def owner(number, name, shares, since, until=None):
    return {"owner": number, "name": name, "shares": shares, "from": since, "to": until}


def register_entry(number, name, rows):
    text = (
        "Owners that are UK companies. Other owners are not shown. "
        "No end date means that the holding continues."
    )
    return record("Public register", "public register", f"{number} {name}", text, rows)


def shareholding(rights):
    """Read the share band from a control notification. Voting rights alone are not shares."""
    for right in rights.split("|"):
        band = re.fullmatch(r"ownership-of-shares-(\d+)-to-(\d+)-percent", right)
        if band:
            return f"{band[1]}-{band[2]}%"
    return "not stated"


def register_page(graph, number):
    """A real company's corporate owners, exactly as the snapshot records them."""
    firm = graph.resolve(number)
    with graph.connect() as db:
        rows = db.execute(
            """SELECT parent,name,rights,since,ended FROM link l JOIN psc p ON l.record=p.rowid
            JOIN company c ON c.number=l.parent WHERE l.child=? ORDER BY since,parent,origin""",
            (firm["number"],),
        ).fetchall()
    # "unknown" sorts after every date, so an undated notification never counts as in force.
    return register_entry(
        firm["number"],
        firm["name"],
        [
            owner(
                r["parent"],
                r["name"],
                shareholding(r["rights"]),
                r["since"] or "unknown",
                r["ended"],
            )
            for r in rows
        ],
    )


def group_pages(graph, number, close):
    """The company and every majority owner above it at the close, from the real register."""
    pages, waiting = {}, [number]
    while waiting:
        number = waiting.pop(0)
        if number not in pages:
            pages[number] = register_page(graph, number)
            rows = pages[number]["rows"]
            now = [r for r in rows if in_force(r, close)]
            clear = all(r["from"] != "unknown" for r in rows)
            clear = clear and all(r["shares"] != "not stated" for r in now)
            guard(clear, "the register does not say clearly who owned this company")
            waiting += [r["owner"] for r in now if r["shares"] in MAJORITY]
    guard(len(pages) <= 8, "ownership above this company is too deep for one investigation")
    return pages


def days_between(first, last):
    return (date.fromisoformat(last) - date.fromisoformat(first)).days


class World:
    """One draw of one case. Builders add papers, replies and register pages to it."""

    def __init__(self, graph, profile, fact, use_case, seed):
        firm, filing = profile["company"], profile["filing"]
        self.graph = graph
        self.number, self.name = firm["number"], firm["name"]
        self.close, self.today = filing["period"], graph.date
        self.filed, self.concept = fact["value"], fact["tag"].split(":")[-1]
        self.source = filing["id"]
        self.rng = Random(digest([graph.id, self.number, use_case, seed]))
        self.window = days_between(self.close, self.today)
        self.records = {}
        self.contacts = []

    # Draws

    def split(self, total, count):
        """Whole-pound parts of broadly similar size that add up to the total."""
        weights = [self.rng.randint(40, 160) for _ in range(count)]
        parts = [total * w // sum(weights) for w in weights]
        parts[0] += total - sum(parts)
        return parts

    def refs(self, prefix, count):
        return [f"{prefix}-{n}" for n in self.rng.sample(range(100, 1000), count)]

    def shuffled(self, items):
        return self.rng.sample(items, len(items))

    def pick(self, options, partner):
        """One or two lines that can trade places without using any row or line twice."""
        chosen = []
        for option in self.shuffled(options):
            other = getattr(option, partner)
            if all(option.ref != c.ref and other is not getattr(c, partner) for c in chosen):
                chosen.append(option)
        return chosen[: self.rng.randint(1, 2)]

    # Dates

    def day(self, offset):
        return (date.fromisoformat(self.close) + timedelta(days=offset)).isoformat()

    def before(self, near=20, far=400):
        return self.day(-self.rng.randint(near, far))

    def after(self):
        return self.day(self.rng.randint(5, self.window))

    def month_ends(self):
        """The close and two neighbouring month-ends, in order."""
        close = date.fromisoformat(self.close)

        def end(shift):
            year, month = divmod(close.year * 12 + close.month - 1 + shift, 12)
            return date(year, month + 1, monthrange(year, month + 1)[1]).isoformat()

        return self.rng.choice([[end(-2), end(-1), self.close], [end(-1), self.close, end(1)]])

    def periods(self):
        """Three back-to-back periods and the index of the one that covers the close."""
        now = self.rng.randrange(3)
        starts = sorted(-n for n in self.rng.sample(range(60, 2500), now + 1))
        starts += sorted(self.rng.sample(range(5, self.window), 2 - now))
        days = [self.day(n) for n in starts]
        return list(zip(days, days[1:] + [None])), now

    # Records

    def paper(self, title, text, rows=()):
        self.records["request", title] = record(self.name, "company paper", title, text, rows)

    def reply(self, name, role, text, rows=()):
        self.contacts.append({"name": name, "role": role})
        key = "confirm", name
        self.records[key] = record(name, "outside reply", "Reply from " + name, text, rows)
        return key

    def pad(self):
        """Add papers and contacts that have nothing to do with the claim."""
        for title in self.rng.sample(sorted(OFFICE_PAPERS), 2):
            self.paper(title, OFFICE_PAPERS[title])
        for name in self.rng.sample(SERVICE_PROVIDERS, CONTACTS - len(self.contacts)):
            self.reply(name, "service provider", self.rng.choice(NO_HELP))
