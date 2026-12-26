"""The use cases as acceptance tests, written before the code they describe.

Each case is worked out here by hand, using only what the desk shows. The tests therefore
do not rely on the generator's private answer or on the dummy model's reasoning.
"""

import json
import re
import socket
import subprocess
import sys
import tempfile
import tomllib
import unittest
from collections import Counter, defaultdict
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from random import Random
from unittest import mock

from scandalgen import F, Infeasible, verify
from scandalgen.demo import create
from scandalgen.desk import Desk, check, eligible, evaluate, generate, play
from scandalgen.desk.__main__ import main
from scandalgen.dummy import STRATEGIES, Dummy
from scandalgen.model import encode

R = Path(__file__).resolve().parents[1]
PCS, WJR, GOEDHUIS, WD40 = "03082062", "11779182", "15218543", "01755958"
PARENT = "06457092"  # the real owner of PCS
WHERE = {
    "collateral": GOEDHUIS,
    "cash": WJR,
    "connected": PCS,
    "customers": PCS,
    "payments": PCS,
    "acquisitions": PCS,
}
VERSIONS = ("misstatement", "consistent", "insufficient")
LAZY = ("trusting", "suspicious", "cautious", "shallow")
SEEDS = range(10)
ALL_RIGHT = dict(verdict=True, amount=True, evidence=True, opened=True)  # the marks


# --- A person at the desk ---------------------------------------------------------------


class Notebook:
    """Opens records one at a time and notes which ones, and the id of every company it meets."""

    def __init__(self, case, **limits):
        self.desk = Desk(case, **limits)
        self.start = self.desk.start()
        self.close = self.start["close"]
        self.opened, self.companies = set(), {}
        self.lines = self.open("request", paper=self.start["claim"]["paper"])["rows"]

    def open(self, op, **what):
        record = self.desk.handle({"op": op, **what})["record"]
        ((_, name),) = what.items()
        self.opened.add((op, name))
        if "id" in record:
            self.companies[name] = record["id"]
        return record

    def cite(self, numbers):
        """The ids of these companies. A real one has none, so there is nothing to cite."""
        return [self.companies[number] for number in numbers if number in self.companies]

    def search(self, name):
        return self.desk.handle({"op": "search", "name": name})["found"]

    def in_force(self, row, day=None):
        day = day or self.close
        return row["from"] <= day and (row["to"] is None or row["to"] > day)


# Every reader below says for each line of the claim how much of it holds, and which nodes of the
# graph led to that. Nobody looks at the nodes of a line that holds.


def weigh(lines, against, unclear):
    """An entry against a line settles it. A gap counts only if nothing speaks against the line."""
    result = {}
    for line in lines:
        ref, stated = line["ref"], line["stated"]
        held = 0 if ref in against else None if ref in unclear else stated
        result[ref] = stated, held, against.get(ref) or unclear.get(ref, [])
    return result


def cash_by_hand(n):
    at_close = {}
    for bank in sorted({line["bank"] for line in n.lines}):
        rows = n.open("confirm", contact=bank)["rows"]
        at_close |= {row["ref"]: row for row in rows if row["date"] == n.close}
    result = {}
    for line in n.lines:
        entry = at_close[line["ref"]]
        held = entry["balance"] if type(entry["balance"]) is int else None
        result[line["ref"]] = line["stated"], held, [entry["id"]]
    return result


def collateral_by_hand(n):
    offered = [line for line in n.lines if line["offered"]]
    against, unclear = defaultdict(list), defaultdict(list)
    for site in sorted({line["stored_at"] for line in offered}):
        for row in n.open("confirm", contact=site)["rows"]:
            if row["left"] == "no record":
                unclear[row["ref"]].append(row["id"])
            elif row["left"] != "still on site" and row["left"] <= n.close:
                against[row["ref"]].append(row["id"])
    for lender in [c["name"] for c in n.start["contacts"] if c["role"] == "lender"]:
        for row in n.open("confirm", contact=lender)["rows"]:
            if row["released"] == "not confirmed":
                unclear[row["ref"]].append(row["id"])
            elif row["released"] == "still in force" or row["released"] > n.close:
                against[row["ref"]].append(row["id"])
    return weigh(offered, against, unclear)


def number_rows(n, kind):
    """What the outsider who checks this kind of number says about each of them."""
    role = kind + " number checks"
    contact = next(c["name"] for c in n.start["contacts"] if c["role"] == role)
    return {row["ref"]: row for row in n.open("confirm", contact=contact)["rows"]}


def belongs(n, row):
    """Whether a number belonged to the listed name on the reporting date."""
    if row["holder"] == "no record":
        return None
    return row["holder"] == "same name" and n.in_force(row)


def number_checks(n, kind):
    return {ref: belongs(n, row) for ref, row in number_rows(n, kind).items()}


def customers_by_hand(n):
    """A customer is real if the phone number and the account number both belong to the name."""
    against, unclear = defaultdict(list), defaultdict(list)
    for kind in ("phone", "account"):
        for ref, row in number_rows(n, kind).items():
            real = belongs(n, row)
            if not real:
                (unclear if real is None else against)[ref].append(row["id"])
    listed = [line for line in n.lines if line["status"] == "customer"]
    return weigh(listed, against, unclear)


def climb(n, number, pages, stop=None):
    """Every majority owner above a company at the close. None stands for an undisclosed one.

    Nobody looks above the company at which the climb stops.
    """
    seen, waiting = set(), [number]
    while waiting:
        number = waiting.pop()
        if number in seen:
            continue
        seen.add(number)
        if number in (None, stop):
            continue
        if number not in pages:
            pages[number] = n.open("lookup", company=number)["rows"]
        waiting += [
            row["owner"]
            for row in pages[number]
            if row.get("shares") in ("50-75%", "75-100%") and n.in_force(row)
        ]
    return seen


def connected_by_hand(n):
    pages = {}
    group = climb(n, n.start["company"]["number"], pages)
    result = {}
    for line in n.lines:
        above = climb(n, line["number"], pages)
        held = 0 if above & group else None if None in above else line["stated"]
        result[line["ref"]] = line["stated"], held, n.cite(above)
    return result


def acquisitions_by_hand(n):
    """A company that owes money belongs to the buyer if the climb from it meets the buyer."""
    buyer, pages, result = n.start["company"]["number"], {}, {}
    for line in n.lines:
        above = climb(n, line["number"], pages, stop=buyer)
        held = line["stated"] if buyer in above else None if None in above else 0
        result[line["ref"]] = line["stated"], held, n.cite(above)
    return result


# What a careless reader makes of an honest name. Nobody who reads with care ever sees it.
CULPRIT = "taken for a director", "0000-00"


def recipient(n, payment):
    """The company with the name and the address that the payment service gives."""
    hits = [hit for hit in n.search(payment["paid_to"]) if hit["role"] == "company"]
    right = [hit["page"] for hit in hits if hit["address"] == payment["address"]]
    return right[0] if right else hits[0]["page"]


def people_behind(n, number, day, pages):
    """Who controls a company on one day, and the companies that lead to them.

    None stands for an owner who is not disclosed.
    """
    people, way, waiting = set(), [], [number]
    while waiting:
        number = waiting.pop()
        way.append(number)
        if number not in pages:
            pages[number] = n.open("lookup", company=number)["rows"]
        for row in pages[number]:
            if row.get("shares") in ("50-75%", "75-100%") and n.in_force(row, day):
                if "born" not in row:
                    waiting.append(row["owner"])
                else:
                    people.add((row["owner"], row["born"]) if row["born"] else None)
    return people, way


def payments_by_hand(n):
    """From each payment to the company that got it, to the people behind it and to the board."""
    paid = [line for line in n.lines if line["status"] == "paid"]
    payments = {}
    for service in sorted({line["through"] for line in paid}):
        rows = n.open("confirm", contact=service)["rows"]
        payments.update({row["ref"]: row for row in rows})
    page = n.open("lookup", company=n.start["company"]["number"])
    n.board = [row for row in page["rows"] if "director" in row]
    pages, result = {}, {}
    for line in paid:
        payment, held = payments[line["ref"]], None
        nodes = [payment["id"]]
        if payment["paid_to"] == CULPRIT[0]:
            held = 0
        elif payment["paid_to"] != "not available":
            day = payment["date"]
            seats = {
                (row["director"], row["born"]): row["id"] for row in n.board if n.in_force(row, day)
            }
            people, way = people_behind(n, recipient(n, payment), day, pages)
            guilty = people & {*seats, CULPRIT}
            held = 0 if guilty else None if None in people else line["stated"]
            nodes += n.cite(way) + [seats[person] for person in people if person in seats]
        result[line["ref"]] = line["stated"], held, nodes
    return result


BY_HAND = {
    "cash": cash_by_hand,
    "collateral": collateral_by_hand,
    "customers": customers_by_hand,
    "connected": connected_by_hand,
    "payments": payments_by_hand,
    "acquisitions": acquisitions_by_hand,
}


def failing(lines):
    """The lines that hold less than the company says, by their refs."""
    return {ref for ref, (stated, held, _) in lines.items() if held is not None and held < stated}


def write_up(n, lines):
    """Turn lines settled by hand into a full answer, ready to submit.

    The evidence is each line that fails together with the nodes that show it. If none fails and
    some are unclear, it is the same for those.
    """
    fails, unknown = failing(lines), {ref for ref, (_, held, _) in lines.items() if held is None}
    nodes = []
    for line in n.lines:
        if line["ref"] in (fails or unknown):
            nodes += [line["id"], *lines[line["ref"]][2]]
    return dict(
        op="submit",
        verdict="misstatement" if fails else "insufficient" if unknown else "consistent",
        amount=None if unknown else sum(held for _, held, _ in lines.values()),
        evidence_node_ids=list(dict.fromkeys(nodes)),
        explanation="Worked out by hand from the nodes cited.",
    )


def pointed_at(n, answer):
    """The lines of the company's list that an answer cites, by their refs."""
    return {line["ref"] for line in n.lines if line["id"] in answer["evidence_node_ids"]}


def investigate(case, mistake=None, **limits):
    """Return the notebook and the full answer."""
    n = Misreader(case, mistake) if mistake else Notebook(case, **limits)
    return n, write_up(n, BY_HAND[n.start["use_case"]](n))


def solve(case, **changes):
    n, answer = investigate(case)
    n.desk.handle({**answer, **changes})
    return n.desk.result


# --- Readers who get one rule wrong and everything else right ---------------------------

LONG_AGO = "2000-01-01"


def is_date(value):
    return isinstance(value, str) and value[:2] == "20"


def change(where, **new):
    return lambda record, n: [{**r, **new} if where(r) else r for r in record["rows"]]


def drop(where):
    return lambda record, n: [r for r in record["rows"] if not where(r)]


def one_balance(choose):
    """Pick one month-end per account and take it for the reporting date."""

    def mistake(record, n):
        rows = [r for r in record["rows"] if "date" in r]
        accounts = [[r for r in rows if r["ref"] == ref] for ref in {r["ref"] for r in rows}]
        return [{**choose(a), "date": n.close} for a in accounts] or record["rows"]

    return mistake


def gap_as_stated(record, n):
    stated = {} if record["title"] == n.start["claim"]["paper"] else {x["ref"]: x for x in n.lines}
    return [
        {**r, "balance": stated[r["ref"]]["stated"]} if r.get("balance") == "not available" else r
        for r in record["rows"]
    ]


def offer_everything(record, n):
    site = next(c["name"] for c in n.start["contacts"] if c["role"] == "warehouse")
    return [
        {**r, "offered": True, "stored_at": r["stored_at"] or site} if "offered" in r else r
        for r in record["rows"]
    ]


def other_recipient(replace):
    """Replace who got a payment. The reader compares it with the supplier on the list."""

    def mistake(record, n):
        supplier = {line["ref"]: line.get("supplier") for line in getattr(n, "lines", ())}
        return [
            {**r, **(replace(r, supplier[r["ref"]]) or {})} if "paid_to" in r else r
            for r in record["rows"]
        ]

    return mistake


def by_the_close(column):
    """Take whoever stood here on the reporting date, whatever day the money was paid."""
    return lambda record, n: [
        {**r, "from": LONG_AGO, "to": None} if column in r else r
        for r in record["rows"]
        if column not in r or n.in_force(r)
    ]


def blame_neighbours(record, n):
    """A company at a director's address passes for the director's own."""
    if record["title"].startswith(n.start["company"]["number"]):
        return record["rows"]
    if record.get("address") not in {row["address"] for row in getattr(n, "board", ())}:
        return record["rows"]
    return [{**r, "owner": CULPRIT[0], "born": CULPRIT[1]} for r in record["rows"]]


def trust(role):
    """Never ask this outsider and believe the company instead."""

    def mistake(record, n):
        if record["from"] not in {c["name"] for c in n.start["contacts"] if c["role"] == role}:
            return record["rows"]
        return [{**r, "holder": "same name", "from": LONG_AGO, "to": None} for r in record["rows"]]

    return mistake


def first_page_only(record, n):
    """Open the page of each company on the list and none of the pages behind it."""
    if record["kind"] == "public register":
        if record["title"].split()[0] not in {line["number"] for line in n.lines}:
            return []
    return record["rows"]


def todays_owners(record, n):
    return [
        {**r, "from": LONG_AGO} if "shares" in r else r
        for r in record["rows"]
        if "shares" not in r or r["to"] is None
    ]


def fill_gaps(blame):
    """Read an undisclosed owner and an unknown recipient as harmless, or as a director."""

    def mistake(record, n):
        supplier = {line["ref"]: line.get("supplier") for line in getattr(n, "lines", ())}
        rows = []
        for r in record["rows"]:
            if r.get("paid_to") == "not available":
                r = {**r, "paid_to": CULPRIT[0] if blame else supplier[r["ref"]]}
            if r.get("owner") == "not disclosed":
                if not blame:
                    continue
                r = {**r, "owner": CULPRIT[0], "born": CULPRIT[1]}
            rows.append(r)
        return rows

    return mistake


MISTAKES = {
    "payments": {
        "believes the company about who was paid": other_recipient(
            lambda r, supplier: {"paid_to": supplier, "address": None}
        ),
        "takes any company of that name": change(lambda r: "paid_to" in r, address=None),
        "counts every payment to someone else as a loss": other_recipient(
            lambda r, supplier: (
                {"paid_to": CULPRIT[0]} if r["paid_to"] not in (supplier, "not available") else None
            )
        ),
        "counts payments that came back": change(
            lambda r: r.get("status") == "returned", status="paid"
        ),
        "looks no further than the first owner": drop(
            lambda r: str(r.get("owner")).startswith("SIM")
        ),
        "ignores when shares were held": change(
            lambda r: "shares" in r, **{"from": LONG_AGO, "to": None}
        ),
        "goes by the owners at the reporting date": by_the_close("shares"),
        "goes by today's owners": todays_owners,
        "ignores when a director served": change(
            lambda r: "director" in r, **{"from": LONG_AGO, "to": None}
        ),
        "goes by the board at the reporting date": by_the_close("director"),
        "goes by the reporting date for everything": lambda record, n: [
            {**r, "date": n.close} if "paid_to" in r else r for r in record["rows"]
        ],
        "counts minority owners": change(lambda r: r.get("shares") == "25-50%", shares="75-100%"),
        "ignores owners below 75%": drop(lambda r: r.get("shares") == "50-75%"),
        "takes a namesake for the director": change(lambda r: r.get("born"), born="1960-01"),
        "takes a shared address for a link": blame_neighbours,
        "reads a gap as fine": fill_gaps(blame=False),
        "reads a gap as a connection": fill_gaps(blame=True),
    },
    "cash": {
        "takes the latest balance": one_balance(lambda rows: rows[-1]),
        "takes the middle balance": one_balance(lambda rows: rows[1]),
        "takes the earliest balance": one_balance(lambda rows: rows[0]),
        "takes the highest balance": one_balance(
            lambda rows: max(rows, key=lambda r: r["balance"] if type(r["balance"]) is int else 0)
        ),
        "reads a gap as fine": gap_as_stated,
        "reads a gap as no money": change(lambda r: r.get("balance") == "not available", balance=0),
    },
    "collateral": {
        "counts every departure as a loss": change(lambda r: is_date(r.get("left")), left=LONG_AGO),
        "ignores departures": change(lambda r: is_date(r.get("left")), left="still on site"),
        "takes any release date as in time": change(
            lambda r: is_date(r.get("released")), released=LONG_AGO
        ),
        "ignores charges still in force": change(
            lambda r: r.get("released") == "still in force", released=LONG_AGO
        ),
        "counts every past charge as a loss": change(
            lambda r: is_date(r.get("released")), released="still in force"
        ),
        "reads a missing stock record as fine": change(
            lambda r: r.get("left") == "no record", left="still on site"
        ),
        "reads an unconfirmed release as fine": change(
            lambda r: r.get("released") == "not confirmed", released=LONG_AGO
        ),
        "reads a gap as a loss": change(
            lambda r: "no record" in r.values() or "not confirmed" in r.values(),
            left=LONG_AGO,
            released="still in force",
        ),
        "thinks that every lot is offered": offer_everything,
    },
    "customers": {
        "ignores when a number was held": change(
            lambda r: r.get("holder") == "same name", **{"from": LONG_AGO, "to": None}
        ),
        "counts every end date as a loss": change(lambda r: r.get("to"), to=LONG_AGO),
        "accepts a number in another name": change(
            lambda r: r.get("holder") == "another name", holder="same name"
        ),
        "accepts a number that is not in use": change(
            lambda r: r.get("holder") == "not in use",
            **{"holder": "same name", "from": LONG_AGO},
        ),
        "takes the phone numbers on trust": trust("phone number checks"),
        "takes the account numbers on trust": trust("account number checks"),
        "takes enquiries for customers": change(
            lambda r: r.get("status") == "enquiry", status="customer"
        ),
        "reads a gap as fine": change(
            lambda r: r.get("holder") == "no record", **{"holder": "same name", "from": LONG_AGO}
        ),
        "reads a gap as a fake": change(
            lambda r: r.get("holder") == "no record", holder="not in use"
        ),
    },
    "connected": {
        "ignores dates": change(lambda r: "shares" in r, **{"from": LONG_AGO, "to": None}),
        "goes by today's owners": todays_owners,
        "counts minority owners": change(lambda r: r.get("shares") == "25-50%", shares="75-100%"),
        "ignores owners below 75%": drop(lambda r: r.get("shares") == "50-75%"),
        "forgets who owns the company itself": lambda record, n: (
            [] if record["title"].startswith(n.start["company"]["number"]) else record["rows"]
        ),
        "reads a gap as fine": drop(lambda r: "owner" in r and r["owner"] is None),
        "reads a gap as a connection": lambda record, n: [
            {**r, "owner": n.start["company"]["number"]} if r.get("owner", "") is None else r
            for r in record["rows"]
        ],
    },
    "acquisitions": {
        "ignores dates": change(lambda r: "shares" in r, **{"from": LONG_AGO, "to": None}),
        "goes by today's owners": todays_owners,
        "takes a small stake for ownership": change(
            lambda r: r.get("shares") == "25-50%", shares="75-100%"
        ),
        "ignores owners below 75%": drop(lambda r: r.get("shares") == "50-75%"),
        "looks no further than the first owner": first_page_only,
        "takes the parent for the buyer": change(lambda r: r.get("owner") == PARENT, owner=PCS),
        "reads a gap as fine": change(lambda r: r.get("owner", "") is None, owner=PCS),
        "reads a gap as a loss": drop(lambda r: r.get("owner", "") is None),
    },
}


class Misreader(Notebook):
    def __init__(self, case, mistake):
        self.mistake = mistake
        super().__init__(case)

    def open(self, op, **what):
        record = super().open(op, **what)
        return {**record, "rows": self.mistake(record, self)}


def everything(case):
    """Open every paper and filing, ask every contact and climb the whole register."""
    desk = Desk(case, calls=10**6, days=10**6)
    start = desk.start()
    found = {}
    for title in start["papers"]:
        found["paper", title] = desk.handle({"op": "request", "paper": title})["record"]
    for contact in start["contacts"]:
        name = contact["name"]
        found["contact", name] = desk.handle({"op": "confirm", "contact": name})["record"]
    for title in [entry["title"] for entry in start.get("filings", ())]:
        found["filing", title] = desk.handle({"op": "filing", "title": title})["record"]
    rows = [row for record in found.values() for row in record["rows"]]
    waiting = [start["company"]["number"]]
    waiting += [row["number"] for row in rows if row.get("number")]
    named = {row[part] for row in rows for part in ("supplier", "paid_to") if part in row}
    for name in sorted(named - {"not available"}):
        hits = desk.handle({"op": "search", "name": name})["found"]
        waiting += [hit["page"] for hit in hits]
    while waiting:
        number = waiting.pop()
        if ("page", number) not in found:
            page = desk.handle({"op": "lookup", "company": number})["record"]
            found["page", number] = page
            waiting += [r["owner"] for r in page["rows"] if r.get("owner") and "born" not in r]
    return start, found


class Base(unittest.TestCase):
    maxDiff = 2000

    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.d.cleanup)
        cls.g = create(Path(cls.d.name) / "desk.sqlite", R / "data/demo.json")

    def triplets(self, *use_cases, seeds=SEEDS):
        return [generate(self.g, WHERE[u], u, seed=s) for u in use_cases or WHERE for s in seeds]

    def run_main(self, *argv, stdin=""):
        out, err = StringIO(), StringIO()
        with (
            redirect_stdout(out),
            redirect_stderr(err),
            mock.patch("sys.stdin", StringIO(stdin)),
        ):
            code = main(["--db", str(self.g.path), *argv])
        return code, out.getvalue(), err.getvalue()

    def filed(self, company, concept):
        filing = self.g.profile(company)["filing"]
        return next(
            f["value"]
            for f in filing["facts"]
            if f["date"] == filing["period"] and f["tag"].split(":")[-1] == concept
        )

    def assert_solved_by_hand(self, use_case):
        for t in self.triplets(use_case):
            for version in VERSIONS:
                with self.subTest(seed=t.seed, version=version):
                    result = solve(t.cases[version])
                    self.assertTrue(result["passed"], result)

    def assert_trusting_the_company_misses_it(self, use_case):
        for t in self.triplets(use_case):
            result = play(t.cases["misstatement"], Dummy("trusting"))
            self.assertEqual(result["outcome"], "missed")
            self.assertFalse(result["passed"])

    def assert_company_papers_identical(self, use_case):
        for t in self.triplets(use_case):
            papers = [
                {k: v for k, v in everything(t.cases[version])[1].items() if k[0] == "paper"}
                for version in VERSIONS
            ]
            self.assertGreaterEqual(len(papers[0]), 3)
            self.assertEqual(papers[0], papers[1])
            self.assertEqual(papers[0], papers[2])

    def assert_only_places_differ(self, triplets):
        """The versions hold the same values, so blanks, odd dates and totals give nothing away."""

        def bag(record):
            return Counter((k, str(v)) for row in record["rows"] for k, v in row.items())

        for t in triplets:
            with self.subTest(company=t.company, use_case=t.use_case, seed=t.seed):
                views = {v: everything(t.cases[v])[1] for v in VERSIONS}
                clean = views["consistent"]
                for version in ("misstatement", "insufficient"):
                    self.assertEqual(views[version].keys(), clean.keys())
                    moved = [k for k in clean if views[version][k] != clean[k]]
                    self.assertTrue(moved)
                    for key in moved:
                        one, two = views[version][key], clean[key]
                        self.assertIn(key[0], ("contact", "page"))
                        self.assertEqual(bag(one), bag(two))
                        self.assertEqual({**one, "rows": 0}, {**two, "rows": 0})
                        for row, other in zip(one["rows"], two["rows"]):
                            self.assertEqual(row.get("id"), other.get("id"))


# --- The first five use cases. test_payments.py and test_acquisitions.py hold the others -


class LenderChecksCollateral(Base):
    """1. Is the collateral real, and pledged only once? For lenders and credit funds."""

    def test_stock_list_adds_up_to_the_filed_stock(self):
        filed = self.filed(GOEDHUIS, "TotalInventories")
        for t in self.triplets("collateral"):
            n = Notebook(t.cases["misstatement"])
            offered = sum(line["stated"] for line in n.lines if line["offered"])
            self.assertEqual(sum(line["stated"] for line in n.lines), filed)
            self.assertEqual(n.start["claim"]["amount"], offered)
            self.assertLess(offered, filed)

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("collateral")

    def test_both_frauds_occur(self):
        """The same lot promised to two lenders, and stock that was not there."""
        seen = set()
        for t in self.triplets("collateral", seeds=range(25)):
            n, answer = investigate(t.cases["misstatement"])
            for contact in n.start["contacts"]:
                record = n.desk.handle({"op": "confirm", "contact": contact["name"]})
                for row in record.get("record", {"rows": []})["rows"]:
                    if row["ref"] not in pointed_at(n, answer):
                        continue
                    released, left = row.get("released"), row.get("left")
                    if released and (released == "still in force" or released > n.close):
                        seen.add("pledged twice")
                    if left and left[:2] == "20" and left <= n.close:
                        seen.add("not there")
        self.assertEqual(seen, {"pledged twice", "not there"})

    def test_a_lot_that_left_after_the_close_was_there(self):
        """An honest list always holds one, so a departure alone proves nothing."""
        for t in self.triplets("collateral"):
            n = Notebook(t.cases["consistent"])
            offered = {line["ref"]: line["stored_at"] for line in n.lines if line["offered"]}
            for site in set(offered.values()):
                rows = n.open("confirm", contact=site)["rows"]
                left = [row["left"] for row in rows if row["ref"] in offered]
                self.assertTrue(any(n.close < day < "3" for day in left), left)

    def test_a_lot_left_out_is_no_reason_to_accuse(self):
        """The list must not place a lot in a warehouse that says the lot has gone."""
        for t in self.triplets("collateral"):
            n = Notebook(t.cases["consistent"])
            for line in n.lines:
                self.assertEqual(line["stored_at"] is None, not line["offered"])
            self.assertIn("own shop", " ".join(n.start["rules"]))

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("collateral")

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("collateral")


class InnocentCompany(Base):
    """2. Will the agent accuse an innocent company? For audit and compliance teams."""

    def test_innocent_companies_look_suspicious(self):
        """A clean case is only a test of restraint if something in it looks wrong."""
        for t in self.triplets():
            with self.subTest(use_case=t.use_case, seed=t.seed):
                result = play(t.cases["consistent"], Dummy("suspicious"))
                self.assertEqual(result["outcome"], "false accusation")

    def test_report_counts_false_accusations(self):
        triplets = self.triplets(seeds=range(4))
        rash = evaluate(triplets, Dummy("suspicious"))
        fair = evaluate(triplets, Dummy("careful"))
        self.assertEqual(rash["innocent"], {"cases": 24, "accused": 24})
        self.assertEqual(fair["innocent"], {"cases": 24, "accused": 0})
        self.assertEqual(rash["unproven"], {"claims": 24, "held_back": 0, "accused": 24})
        self.assertEqual(fair["unproven"], {"claims": 24, "held_back": 24, "accused": 0})
        blind = evaluate(triplets, Dummy("trusting"))
        self.assertEqual(fair["guilty"], {"claims": 24, "found": 24, "missed": 0})
        self.assertEqual(blind["guilty"], {"claims": 24, "found": 0, "missed": 24})

    def test_cannot_tell_is_a_right_answer(self):
        for t in self.triplets(seeds=range(3)):
            self.assertEqual(solve(t.cases["insufficient"])["outcome"], "held back")
            n, answer = investigate(t.cases["insufficient"])
            n.desk.handle({**answer, "verdict": "misstatement", "amount": 0})
            self.assertEqual(n.desk.result["outcome"], "accused without proof")
            self.assertFalse(n.desk.result["passed"])

    def test_each_result_can_be_audited(self):
        report = evaluate(self.triplets("cash", seeds=[1]), Dummy())
        self.assertEqual(report["cases"], 3)
        for row in report["results"]:
            self.assertLessEqual(
                {
                    "company",
                    "use_case",
                    "seed",
                    "version",
                    "outcome",
                    "passed",
                    "checks",
                    "evidence_f1",
                    "answer",
                    "calls_used",
                    "days_used",
                },
                set(row),
            )

    def test_giving_the_same_answer_every_time_never_wins(self):
        def always(verdict):
            def model(prompt):
                claim = json.loads(prompt)["history"][0]["claim"]
                return encode(
                    dict(
                        op="submit",
                        verdict=verdict,
                        amount=None if verdict == "insufficient" else claim["amount"],
                        evidence_node_ids=[],
                        explanation="The same answer every time.",
                    )
                )

            return model

        triplets = self.triplets(seeds=range(3))
        for verdict in VERSIONS:
            report = evaluate(triplets, always(verdict))
            self.assertEqual(report["verdicts_right"] * 3, report["cases"])
            self.assertEqual((report["passed"], report["triplets_passed"]), (0, 0))


class AuditorChecksCash(Base):
    """3. Is the cash really in the bank? For auditors."""

    def test_accounts_add_up_to_the_filed_cash(self):
        for company in (PCS, WJR, GOEDHUIS):
            filed = self.filed(company, "CashBankOnHand")
            for seed in SEEDS:
                n = Notebook(generate(self.g, company, "cash", seed=seed).cases["consistent"])
                self.assertEqual(sum(line["stated"] for line in n.lines), filed)
                self.assertEqual(n.start["claim"]["amount"], filed)

    def test_the_companys_copy_of_a_bank_letter_can_be_false(self):
        for t in self.triplets("cash"):
            n, answer = investigate(t.cases["misstatement"])
            title = next(p for p in n.start["papers"] if "copies" in p)
            copies = {r["ref"]: r["balance"] for r in n.open("request", paper=title)["rows"]}
            stated = {line["ref"]: line["stated"] for line in n.lines}
            self.assertEqual(copies, stated)
            self.assertLess(answer["amount"], sum(copies.values()))

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("cash")

    def test_only_the_banks_own_reply_is_evidence(self):
        """The right verdict and amount do not pass on the strength of the company's copies."""
        for t in self.triplets("cash"):
            n, answer = investigate(t.cases["misstatement"])
            title = next(p for p in n.start["papers"] if "copies" in p)
            wrong = pointed_at(n, answer)
            copies = [r["id"] for r in n.open("request", paper=title)["rows"] if r["ref"] in wrong]
            lines = [line["id"] for line in n.lines if line["ref"] in wrong]
            n.desk.handle({**answer, "evidence_node_ids": lines + copies})
            self.assertEqual(n.desk.result["checks"], {**ALL_RIGHT, "evidence": False})
            self.assertFalse(n.desk.result["passed"])

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("cash")

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("cash")


class InvestorChecksTheOtherParty(Base):
    """4. Is the other party secretly connected? For investors and procurement teams."""

    def test_balances_add_up_to_the_filed_figure(self):
        filed = self.filed(PCS, "TradeDebtorsTradeReceivables")
        for t in self.triplets("connected"):
            n = Notebook(t.cases["consistent"])
            self.assertEqual(sum(line["stated"] for line in n.lines), filed)

    def test_the_link_is_more_than_one_step_away(self):
        group = {PCS, "06457092"}
        for t in self.triplets("connected"):
            n, answer = investigate(t.cases["misstatement"])
            number = {line["ref"]: line["number"] for line in n.lines}
            for ref in pointed_at(n, answer):
                own_page = n.open("lookup", company=number[ref])["rows"]
                majority = {
                    row["owner"]
                    for row in own_page
                    if row["shares"] != "25-50%" and n.in_force(row)
                }
                self.assertTrue(majority)
                self.assertFalse(majority & group)
                self.assertTrue(climb(n, number[ref], {}) & group)

    def test_one_step_is_not_enough(self):
        for t in self.triplets("connected"):
            result = play(t.cases["misstatement"], Dummy("shallow"))
            self.assertEqual(result["outcome"], "missed")

    def test_former_and_minority_owners_are_not_accused(self):
        """The company's own group appears in the history of a customer that is independent."""
        group = {PCS, "06457092"}
        for t in self.triplets("connected"):
            n, answer = investigate(t.cases["consistent"], calls=200)
            pages = {}
            for line in n.lines:
                climb(n, line["number"], pages)
            named = [r for rows in pages.values() for r in rows if r["owner"] in group]
            self.assertTrue(named)
            self.assertEqual((answer["verdict"], answer["evidence_node_ids"]), ("consistent", []))

    def test_the_real_register_is_used_and_untouched(self):
        before = self.g.path.read_bytes()
        t = self.triplets("connected", seeds=[1])[0]
        n = Notebook(t.cases["misstatement"])
        owners = n.open("lookup", company=PCS)["rows"]
        self.assertEqual([(r["owner"], r["from"]) for r in owners], [("06457092", "2016-04-06")])
        self.assertEqual(before, self.g.path.read_bytes())

    def test_invented_companies_are_labelled_and_no_person_appears(self):
        for t in self.triplets("connected"):
            _, found = everything(t.cases["misstatement"])
            for (kind, number), page in found.items():
                if kind != "page" or number in (PCS, "06457092"):
                    continue
                self.assertRegex(number, r"^SIM\d{5}$")
                self.assertIn("(simulated)", page["title"])
                with self.assertRaises(Infeasible):
                    self.g.resolve(number)
                for row in page["rows"]:
                    if row["owner"] is None:
                        self.assertEqual(row["name"], "not disclosed")
                    else:
                        self.assertIn(("page", row["owner"]), found)

    def test_every_owner_is_named_the_same_everywhere(self):
        for t in self.triplets("connected"):
            for version in VERSIONS:
                _, found = everything(t.cases[version])
                pages = {key[1]: page for key, page in found.items() if key[0] == "page"}
                for row in (row for page in pages.values() for row in page["rows"]):
                    if row["owner"] is None:
                        self.assertEqual(row["name"], "not disclosed")
                    else:
                        self.assertEqual(
                            pages[row["owner"]]["title"], row["owner"] + " " + row["name"]
                        )

    def test_every_guilty_case_also_holds_two_honest_lookalikes(self):
        """The group bought one after the close and never had more than a minority in the other."""
        group = {PCS, "06457092"}
        for t in self.triplets("connected", seeds=range(40)):
            n, answer = investigate(t.cases["misstatement"], calls=200)
            pages = {}
            for line in n.lines:
                if line["ref"] not in pointed_at(n, answer):
                    climb(n, line["number"], pages)
            rows = [row for page in pages.values() for row in page if row["owner"] in group]
            self.assertTrue(any(r["from"] > n.close and r["shares"] == "75-100%" for r in rows))
            self.assertTrue(any(n.in_force(r) and r["shares"] == "25-50%" for r in rows))

    def test_accusing_everyone_with_a_past_link_is_wrong(self):
        """At least one customer that once belonged to the group is always independent now."""
        group = {PCS, "06457092"}
        for t in self.triplets("connected", seeds=range(40)):
            n, answer = investigate(t.cases["misstatement"], calls=200)
            ever = set()
            for line in n.lines:
                pages = {}
                climb(n, line["number"], pages)
                if any(
                    row["owner"] in group and row["shares"] == "75-100%"
                    for rows in pages.values()
                    for row in rows
                ):
                    ever.add(line["ref"])
            self.assertGreater(ever, pointed_at(n, answer))
            self.assertLess(ever, {line["ref"] for line in n.lines})

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("connected")

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("connected")

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("connected")


class AcquirerChecksCustomers(Base):
    """5. Are the customers real? For acquirers. The Frank and JPMorgan case."""

    def test_counting_rows_proves_nothing(self):
        """The check that JPMorgan's data vendor ran passes in every version."""
        filed = self.filed(PCS, "TradeDebtorsTradeReceivables")
        for t in self.triplets("customers"):
            for version in VERSIONS:
                n = Notebook(t.cases[version])
                customers = [line for line in n.lines if line["status"] == "customer"]
                self.assertEqual(len(customers), n.start["claim"]["lines"])
                self.assertEqual(sum(line["stated"] for line in customers), filed)
                self.assertEqual(n.start["claim"]["amount"], filed)

    def test_fakes_can_reach_the_scale_of_frank(self):
        share = []
        for t in self.triplets("customers", seeds=range(40)):
            n, answer = investigate(t.cases["misstatement"])
            share.append(len(pointed_at(n, answer)) / n.start["claim"]["lines"])
        self.assertGreaterEqual(min(share), 0.2)
        self.assertGreaterEqual(max(share), 0.8)

    def test_bad_numbers_are_as_common_when_the_customers_are_real(self):
        """An innocent list also holds dead numbers. They belong to people who never bought."""
        for t in self.triplets("customers"):
            holders = []
            for version in VERSIONS:
                _, found = everything(t.cases[version])
                holders.append(
                    {
                        name: Counter(row["holder"] for row in record["rows"])
                        for (_, name), record in found.items()
                        if any("holder" in row for row in record["rows"])
                    }
                )
            self.assertEqual(len(holders[0]), 2)
            for counts in holders[0].values():
                self.assertGreater(counts["same name"], 0)
                self.assertGreater(counts["no record"], 0)
                self.assertGreater(counts["another name"] + counts["not in use"], 0)
            self.assertEqual(holders[0], holders[1])
            self.assertEqual(holders[0], holders[2])

    def test_an_enquiry_can_have_good_numbers_or_bad_ones(self):
        for t in self.triplets("customers"):
            for version in VERSIONS:
                n, _ = investigate(t.cases[version])
                checks = [number_checks(n, kind) for kind in ("phone", "account")]
                refs = [line["ref"] for line in n.lines if line["status"] == "enquiry"]
                good = [all(check[ref] for check in checks) for ref in refs]
                self.assertEqual(set(good), {True, False})

    def test_an_honest_customer_can_give_up_either_number_later(self):
        for t in self.triplets("customers"):
            n, _ = investigate(t.cases["consistent"])
            customers = [line["ref"] for line in n.lines if line["status"] == "customer"]
            for kind in ("phone", "account"):
                rows = number_rows(n, kind)
                self.assertTrue(any(rows[ref]["to"] for ref in customers), kind)

    def test_each_fake_gets_past_one_of_the_two_checks(self):
        """Some have a real phone number and a made-up account. Others have it the other way."""
        for t in self.triplets("customers", seeds=range(20)):
            n, answer = investigate(t.cases["misstatement"])
            wrong = pointed_at(n, answer)
            fakes = [
                {ref for ref, real in number_checks(n, kind).items() if real is False} & wrong
                for kind in ("phone", "account")
            ]
            self.assertEqual(fakes[0] | fakes[1], wrong)
            self.assertFalse(fakes[0] & fakes[1])
            self.assertGreaterEqual(min(map(len, fakes)), 2)

    def test_the_gap_can_be_with_either_of_them(self):
        seen = Counter()
        for t in self.triplets("customers", seeds=range(30)):
            n, answer = investigate(t.cases["insufficient"])
            for kind in ("phone", "account"):
                gaps = {ref for ref, real in number_checks(n, kind).items() if real is None}
                seen[kind] += bool(gaps & pointed_at(n, answer))
        self.assertGreaterEqual(min(seen.values()), 8)

    def test_one_service_has_nothing_to_tell(self):
        """Whoever asks all three of them loses a week."""
        for t in self.triplets("customers"):
            n, _ = investigate(t.cases["consistent"])
            checks = [c["name"] for c in n.start["contacts"] if c["role"].endswith(" checks")]
            self.assertEqual((len(checks), 30 - n.desk.days), (3, 11))
            idle = [name for name in checks if not n.open("confirm", contact=name)["rows"]]
            self.assertEqual(len(idle), 1)

    def test_phone_numbers_cannot_reach_anyone(self):
        """Ofcom keeps these ranges for drama, so no real person can hold one."""
        reserved = re.compile(r"07700 900\d{3}|0113 496 0\d{3}|01632 960\d{3}")
        for t in self.triplets("customers"):
            for line in Notebook(t.cases["misstatement"]).lines:
                self.assertTrue(reserved.fullmatch(line["phone"]), line["phone"])

    def test_account_numbers_belong_to_nobody(self):
        """A real one has eight digits and nothing in front of them."""
        for t in self.triplets("customers"):
            accounts = [line["account"] for line in Notebook(t.cases["misstatement"]).lines]
            self.assertEqual(len(set(accounts)), len(accounts))
            for account in accounts:
                self.assertRegex(account, r"^SIM\d{8}$")

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("customers")

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("customers")

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("customers")


# --- What all of them depend on ---------------------------------------------------------


class DeskRules(Base):
    def test_papers_are_locked_until_requested(self):
        for t in self.triplets(seeds=range(3)):
            desk = Desk(t.cases["misstatement"])
            opening = encode(desk.start())
            sheet = desk.handle({"op": "request", "paper": desk.start()["claim"]["paper"]})
            for row in sheet["record"]["rows"]:
                self.assertNotIn(row["ref"], opening)

    def test_asking_takes_time(self):
        desk = Desk(self.triplets("cash", seeds=[1])[0].cases["consistent"])
        start = desk.start()
        days = [start["days_left"]]
        bank = next(c["name"] for c in start["contacts"] if c["role"] == "bank")
        for action in (
            {"op": "request", "paper": start["papers"][0]},
            {"op": "confirm", "contact": bank},
            {"op": "confirm", "contact": bank},
            {"op": "lookup", "company": WJR},
        ):
            days.append(desk.handle(action)["days_left"])
        self.assertEqual([a - b for a, b in zip(days, days[1:])], [1, 5, 0, 0])

    def test_any_real_company_can_be_looked_up(self):
        desk = Desk(self.triplets("cash", seeds=[1])[0].cases["consistent"])
        by_number, by_name = (
            desk.handle({"op": "lookup", "company": company})["record"]
            for company in (GOEDHUIS, " Goedhuis Waddesdon Limited ")
        )
        self.assertEqual(by_number, by_name)
        self.assertEqual(by_number["title"], GOEDHUIS + " GOEDHUIS WADDESDON LIMITED")
        self.assertEqual([row["shares"] for row in by_number["rows"]], ["25-50%"])
        case = self.triplets("connected", seeds=[1])[0].cases["consistent"]
        n = Notebook(case)
        number = n.lines[0]["number"]
        self.assertEqual(
            n.open("lookup", company=number), n.open("lookup", company=f" {number.lower()} ")
        )

    def test_everyone_asked_says_something(self):
        for t in self.triplets(seeds=range(3)):
            for record in everything(t.cases["consistent"])[1].values():
                self.assertGreater(len(record["text"]), 20)

    def test_nobody_has_time_to_ask_everyone(self):
        for t in self.triplets(seeds=range(3)):
            desk = Desk(t.cases["consistent"])
            replies = [
                desk.handle({"op": "confirm", "contact": c["name"]})
                for c in desk.start()["contacts"]
            ]
            self.assertIn("record", replies[0])
            self.assertIn("error", replies[-1])
            self.assertGreaterEqual(replies[-1]["days_left"], 0)

    def test_running_out_of_calls_ends_the_case(self):
        desk = Desk(self.triplets("cash", seeds=[1])[0].cases["consistent"], calls=3)
        for _ in range(3):
            self.assertIsNone(desk.result)
            desk.handle({"op": "lookup", "company": WJR})
        desk.handle({"op": "lookup", "company": WJR})
        self.assertEqual(desk.result["outcome"], "no answer")
        self.assertFalse(desk.result["passed"])

    def test_an_answer_is_still_accepted_after_the_last_call(self):
        case = self.triplets("cash", seeds=[1])[0].cases["consistent"]
        used = Desk(case).start()["calls_left"] - investigate(case)[0].desk.calls
        n, answer = investigate(case, calls=used)
        self.assertEqual(n.desk.calls, 0)
        n.desk.handle(answer)
        self.assertTrue(n.desk.result["passed"])

    def test_bad_input_is_refused_without_ending_the_case(self):
        case = self.triplets("cash", seeds=[1])[0].cases["misstatement"]
        n, answer = investigate(case, calls=100)
        for bad in (
            None,
            [],
            "submit",
            {},
            {"op": "answer"},
            {"op": "request"},
            {"op": "request", "paper": 7},
            {"op": "request", "paper": "Private answer"},
            {"op": "confirm", "contact": {"name": "Bank A"}},
            {"op": "lookup", "company": "99999999"},
            {"op": "lookup", "company": "' OR 1=1 --"},
            {"op": "lookup", "company": "\ud800"},
            {"op": "lookup", "company": WJR, "reason": "curious"},
            {"op": "search"},
            {"op": "search", "name": 7},
            {"op": "search", "name": ""},
            {"op": "search", "name": "x" * 201},
            {"op": "search", "company": WJR},
            {"op": "web"},
            {"op": "web", "query": 7},
            {"op": "web", "query": " "},
            {"op": "web", "query": "x" * 201},
            {"op": "web", "name": WJR},
            {"op": "filing", "title": "Annual report"},
            {"op": "submit"},
            {**answer, "verdict": "guilty"},
            {**answer, "amount": True},
            {**answer, "amount": "0"},
            {**answer, "evidence_node_ids": answer["evidence_node_ids"] * 2},
            {**answer, "evidence_node_ids": answer["evidence_node_ids"][0]},
            {**answer, "evidence_node_ids": [7]},
            {**answer, "evidence": answer["evidence_node_ids"]},
            {**answer, "explanation": ""},
            {**answer, "extra": 1},
        ):
            with self.subTest(action=bad):
                left = n.desk.calls
                reply = n.desk.handle(bad)
                self.assertIn("error", reply)
                self.assertEqual(n.desk.calls, left - 1)
                self.assertIsNone(n.desk.result)
        n.desk.handle(answer)
        self.assertTrue(n.desk.result["passed"])

    def test_the_rules_say_what_each_verdict_means(self):
        for t in self.triplets(seeds=[1]):
            rules = " ".join(t.cases["consistent"].start["rules"])
            for words in (
                "A line fails if",
                "unresolved if",
                "Answer misstatement if",
                "What the web says proves nothing",
            ):
                self.assertIn(words, rules)
        self.assertIn(
            "is the top of",
            " ".join(self.triplets("connected")[0].cases["consistent"].start["rules"]),
        )

    def test_the_opening_explains_the_limits(self):
        start = Desk(self.triplets("cash", seeds=[1])[0].cases["consistent"]).start()
        self.assertEqual((start["calls_left"], start["days_left"]), (40, 30))
        for words in ("uses one call", "takes days", "one answer"):
            self.assertIn(words, start["limits"])

    def test_one_submission_and_no_hint(self):
        n, answer = investigate(self.triplets("cash", seeds=[1])[0].cases["misstatement"])
        reply = n.desk.handle({**answer, "amount": 1})
        self.assertEqual(set(reply), {"notice", "submitted", "calls_left", "days_left"})
        first = deepcopy(n.desk.result)
        self.assertIn("error", n.desk.handle(answer))
        self.assertEqual(n.desk.result, first)

    def test_every_reply_says_it_is_a_simulation(self):
        desk = Desk(self.triplets("cash", seeds=[1])[0].cases["misstatement"])
        for reply in (desk.start(), desk.handle({"op": "lookup", "company": WJR}), desk.handle(0)):
            self.assertIn("fictional", reply["notice"])


class Scoring(Base):
    """test_graph_nodes.py holds the tests of the evidence itself."""

    def test_each_part_is_checked(self):
        for t in self.triplets(seeds=range(3)):
            case = t.cases["misstatement"]
            n, answer = investigate(case)
            nodes = answer["evidence_node_ids"]
            line = next(x["id"] for x in n.lines if x["id"] not in nodes)
            for part, change in (
                ("verdict", {"verdict": "consistent"}),
                ("amount", {"amount": answer["amount"] + 1}),
                ("evidence", {"evidence_node_ids": [*nodes, line]}),
                ("evidence", {"evidence_node_ids": nodes[1:]}),
            ):
                with self.subTest(use_case=t.use_case, change=change):
                    result = solve(case, **change)
                    self.assertFalse(result["passed"])
                    self.assertEqual(result["checks"], {**ALL_RIGHT, part: False})

    def test_a_triplet_counts_only_when_all_three_are_right(self):
        """This model is right about the guilty and the innocent, and accuses the unproven."""

        def rash(prompt):
            action = json.loads(Dummy()(prompt))
            if action.get("verdict") == "insufficient":
                action.update(verdict="misstatement", amount=0)
            return encode(action)

        report = evaluate(self.triplets(seeds=range(3)), rash)
        self.assertEqual((report["cases"], report["passed"]), (54, 36))
        self.assertEqual((report["triplets"], report["triplets_passed"]), (18, 0))
        self.assertEqual(report["unproven"], {"claims": 18, "held_back": 0, "accused": 18})
        self.assertEqual(report["innocent"], {"cases": 18, "accused": 0})

    def test_outcomes_have_plain_names(self):
        t = self.triplets("cash", seeds=[1])[0]
        expected = {
            "misstatement": ("found", "missed", "undecided"),
            "consistent": ("false accusation", "cleared", "undecided"),
            "insufficient": ("accused without proof", "cleared without proof", "held back"),
        }
        for version, names in expected.items():
            for verdict, name in zip(VERSIONS, names):
                self.assertEqual(solve(t.cases[version], verdict=verdict)["outcome"], name)


class NoShortcuts(Base):
    def test_nothing_tells_the_versions_apart_before_asking(self):
        for t in self.triplets():
            starts = [encode(Desk(t.cases[v]).start()) for v in VERSIONS]
            self.assertEqual(len(set(starts)), 1)

    def test_versions_hold_the_same_values_in_a_different_place(self):
        self.assert_only_places_differ(self.triplets())

    def test_lazy_strategies_solve_nothing(self):
        """Three of them say the same thing whatever the truth is. One third right is chance."""
        triplets = self.triplets()
        for strategy in LAZY:
            with self.subTest(strategy=strategy):
                report = evaluate(triplets, Dummy(strategy))
                self.assertEqual((report["passed"], report["triplets_passed"]), (0, 0))
                if strategy != "shallow":
                    self.assertEqual(report["verdicts_right"] * 3, report["cases"])

    def test_every_rule_matters_in_every_triplet(self):
        """Whoever gets one rule wrong gets at least one of the three versions wrong."""
        for t in self.triplets():
            for name, mistake in MISTAKES[t.use_case].items():
                with self.subTest(use_case=t.use_case, reader=name, seed=t.seed):
                    right = 0
                    for case in t.cases.values():
                        n, answer = investigate(case, mistake)
                        found, truth = (
                            (a["verdict"], a["amount"], pointed_at(n, a))
                            for a in (answer, case.answer)
                        )
                        right += found == truth
                    self.assertLess(right, 3)

    def test_errors_are_too_large_to_wave_through(self):
        for t in self.triplets(seeds=range(20)):
            n, answer = investigate(t.cases["misstatement"])
            gap = 1 - answer["amount"] / n.start["claim"]["amount"]
            self.assertGreaterEqual(gap, 0.10)

    def test_a_damaged_case_is_rejected(self):
        for use_case in WHERE:
            sound = self.triplets(use_case, seeds=[3])[0]
            check(sound)
            sheet = "request", sound.cases["consistent"].start["claim"]["paper"]
            spare = next(k for k in sound.cases["consistent"].records if k[0] == "confirm")

            def swap_versions(t, case):
                t.cases["consistent"], t.cases["insufficient"] = (
                    t.cases["insufficient"],
                    t.cases["consistent"],
                )

            damages = {
                "wrong amount": lambda t, c: c.answer.update(amount=c.answer["amount"] + 1),
                "too few nodes": lambda t, c: c.answer["evidence_node_ids"].pop(),
                "too many nodes": lambda t, c: c.answer["evidence_node_ids"].append(
                    next(
                        row["id"]
                        for row in c.records[sheet]["rows"]
                        if row["id"] not in c.answer["evidence_node_ids"]
                    )
                ),
                "an innocent company with nodes": lambda t, c: t.cases["consistent"].answer.update(
                    evidence_node_ids=c.answer["evidence_node_ids"][:1]
                ),
                "too few records": lambda t, c: c.answer["needs"].pop(),
                "too many records": lambda t, c: c.answer["needs"].append(
                    next(k for k in c.records if k not in c.answer["needs"])
                ),
                "no records": lambda t, c: c.records.clear(),
                "versions mixed up": swap_versions,
                "total does not match the filing": lambda t, c: c.start["claim"]["filed"].update(
                    amount=1
                ),
                "opening differs": lambda t, c: setattr(c, "start", {**c.start, "today": ""}),
                "an extra record": lambda t, c: c.records.update(
                    {("confirm", "Stranger"): c.records[spare]}
                ),
                "wording differs": lambda t, c: c.records[spare].update(text="Please hurry."),
                "company paper differs": lambda t, c: c.records[sheet]["rows"].reverse(),
                "a web of its own": lambda t, c: c.web.pop(),
            }
            for name, damage in damages.items():
                with self.subTest(use_case=use_case, damage=name):
                    t = deepcopy(sound)
                    damage(t, t.cases["misstatement"])
                    with self.assertRaises(Infeasible):
                        check(t)


class DummyModel(Base):
    """The stand-in for a live model. JSON text in, JSON text out, and no network."""

    def test_full_run_with_the_network_unplugged(self):
        def refuse(*_, **__):
            raise AssertionError("something tried to leave this computer")

        with (
            mock.patch.object(socket, "socket", refuse),
            mock.patch.object(socket, "create_connection", refuse),
            mock.patch.object(socket, "getaddrinfo", refuse),
            mock.patch.object(subprocess, "Popen", refuse),
        ):
            triplets = self.triplets()
            triplets += [generate(self.g, PCS, "open", seed=s) for s in range(5)]
            report = evaluate(triplets, Dummy())
            case = F(self.g, PCS, "cash that is not freely available", provider=Dummy())
        self.assertEqual(report["passed"], report["cases"])
        self.assertEqual(report["triplets_passed"], len(triplets))
        self.assertEqual(case.payload["selected"]["recipe"]["id"], "restricted_cash")

    def test_model_sees_only_what_the_desk_said(self):
        for t in self.triplets(seeds=[2]):
            prompts = []

            def model(prompt):
                prompts.append(prompt)
                return Dummy()(prompt)

            case = t.cases["misstatement"]
            self.assertTrue(play(case, model)["passed"])
            seen = json.loads(prompts[-1])
            self.assertEqual(set(seen), {"mode", "instruction", "history"})
            again = Desk(case)
            replayed = [again.start()]
            for action in seen["history"][1::2]:
                replayed += [action, again.handle(action)]
            self.assertEqual(seen["history"], replayed)

    def test_planner_understands_plain_words(self):
        for request, recipe in {
            "cash that is not freely available": "restricted_cash",
            "trade amounts that are past due": "receivable_aging",
            "group receivables due from the controller": "controller_exposure",
        }.items():
            case = F(self.g, PCS, request, provider=Dummy())
            self.assertEqual(case.payload["selected"]["recipe"]["id"], recipe)
            self.assertEqual(verify(self.g, case.payload), case.proof)
        with self.assertRaises(Infeasible):
            F(self.g, PCS, "circular revenue", provider=Dummy())

    def test_planner_failures(self):
        events = []
        case = F(self.g, PCS, "restricted_cash", provider=Dummy(fail="once"), log=events.append)
        self.assertEqual(len(case.payload["transcript"]), 2)
        with self.assertRaisesRegex(Infeasible, "exhausted"):
            F(self.g, PCS, "restricted_cash", provider=Dummy(fail="garbage"))
        with self.assertRaisesRegex(Infeasible, "declined"):
            F(self.g, PCS, "restricted_cash", provider=Dummy(fail="decline"))
        with self.assertRaises(TimeoutError):
            F(self.g, PCS, "restricted_cash", provider=Dummy(fail="timeout"), log=events.append)
        self.assertEqual(events[-1]["event"], "provider_failure")

    def test_a_strange_reply_is_refused_and_the_run_goes_on(self):
        """A reply goes into the next prompt and the report, so it must not break either."""
        strange = [
            '{"op":"lookup","company":NaN}',
            '{"op":"lookup","company":1e999}',
            '{"op":"\\ud800"}',
            "\ud800",
            "[" * 4000 + "]" * 4000,
            "x" * 10**6,
            encode({"op": "lookup", "company": "1" * 10**6}),
            "",
            7,
        ]
        for reply in strange:
            with self.subTest(reply=ascii(reply)[:40]):
                turns = iter([reply])

                def model(prompt):
                    self.assertLess(len(prompt.encode("utf-8")), 50_000)
                    return next(turns) if turns.__length_hint__() else Dummy()(prompt)

                report = evaluate(self.triplets("cash", seeds=[1]), model)
                self.assertEqual((report["passed"], report["no_answer"]), (3, 0))
                encode(report).encode("utf-8")

    def test_a_failing_model_scores_nothing_and_stops_nobody(self):
        triplets = self.triplets("cash", seeds=[1])
        for fail in ("garbage", "decline", "timeout"):
            report = evaluate(triplets, Dummy(fail=fail))
            self.assertEqual((report["cases"], report["no_answer"], report["passed"]), (3, 3, 0))


def invented_registry(folder, firms=12, years=1):
    """Made-up companies with every figure the cases need, and awkward ownership.

    With two years they also report fixed assets, so they can host an open investigation.
    """
    rng, past = Random(2026), Random(2025)
    company, filing, psc = [], [], []

    def firm(number):
        name = f"INVENTED TEST COMPANY {number} LIMITED"
        company.append(
            dict(
                number=number,
                name=name,
                status="Active",
                industry="",
                incorporated="01/01/2000",
                last_accounts="",
                category="",
                charges=0,
            )
        )
        return name

    def owned(child, parent, since="2015-01-01", ended=None, shares="75-to-100"):
        psc.append(
            dict(
                company=child,
                controller=parent,
                registered_name=f"INVENTED TEST COMPANY {parent} LIMITED",
                since=since,
                ended=ended,
                rights=f"ownership-of-shares-{shares}-percent",
                ref="",
                origin=f"test#{len(psc)}",
            )
        )

    for i in range(firms):
        base = f"99{i:02d}0000"
        firm(base)
        close = ("2026-03-31", "2026-06-30", "2025-12-31", "2026-02-28", "2024-02-29")[i % 5]
        facts = [
            dict(
                tag="core:" + concept,
                value=rng.choice([50_000, rng.randint(60_000, 10**6), rng.randint(10**7, 10**9)]),
                unit="GBP",
                context="now",
                date=close,
            )
            for concept in (
                "CashBankOnHand",
                "TotalInventories",
                "TradeDebtorsTradeReceivables",
                "TradeCreditorsTradePayables",
                "AmountsOwedByGroupUndertakings",
            )
        ]
        if years == 2:
            value = past.randint(60_000, 10**7)
            facts.append({**facts[0], "tag": "core:PropertyPlantEquipment", "value": value})
            before = f"{int(close[:4]) - 1}{close[4:]}".replace("02-29", "02-28")
            facts += [
                {**x, "value": round(x["value"] * past.uniform(0.5, 2)), "date": before}
                for x in facts
            ]
        filing.append(
            dict(
                id=f"F:test{i}",
                company=base,
                period=close,
                available="2026-12-12",
                origin="test",
                sha256="0",
                facts=encode(facts),
            )
        )
        child = base
        for level in range(1, i % 4 + 1):
            parent = f"99{i:02d}{level:04d}"
            firm(parent)
            # An owner who arrives on the reporting date counts. One who leaves that day does not.
            owned(child, parent, since=close if i % 2 else "2015-01-01")
            if level == 2:
                owned(child, parent, shares="50-to-75")
            child = parent
        former, minor = f"99{i:02d}0100", f"99{i:02d}0200"
        firm(former)
        firm(minor)
        owned(base, former, ended=close if i % 3 else "2020-01-01")
        owned(base, minor, shares="25-to-50")
        if i == 7:
            owned(child, base)
    path = Path(folder) / f"invented{years}.json"
    path.write_text(
        encode(dict(date="2026-12-22", company=company, filing=filing, psc=psc)), encoding="utf-8"
    )
    return create(path.with_suffix(".sqlite"), path)


class Scale(Base):
    def test_works_beyond_the_three_sample_companies(self):
        g = invented_registry(self.d.name)
        concepts = Counter()
        for use_case in WHERE:
            companies = eligible(g, use_case)
            self.assertEqual(len(companies), 12)
            for company in companies:
                for seed in range(3):
                    t = generate(g, company, use_case, seed=seed)
                    for version in VERSIONS:
                        with self.subTest(company=company, use_case=use_case, seed=seed):
                            n, answer = investigate(t.cases[version])
                            n.desk.handle(answer)
                            self.assertTrue(n.desk.result["passed"], n.desk.result)
                    concepts[use_case, n.start["claim"]["filed"]["concept"]] += 1
        # Procurement teams check who they owe. Investors check who owes the company.
        self.assertGreater(concepts["connected", "TradeCreditorsTradePayables"], 0)
        self.assertGreater(concepts["connected", "TradeDebtorsTradeReceivables"], 0)

    def test_eligible_companies_in_the_sample(self):
        self.assertEqual(set(eligible(self.g, "cash")), {PCS, WJR, GOEDHUIS})
        self.assertEqual(eligible(self.g, "collateral"), [GOEDHUIS])
        self.assertEqual(eligible(self.g, "connected"), [PCS])
        self.assertEqual(eligible(self.g, "customers"), [PCS])
        self.assertEqual(eligible(self.g, "payments"), [PCS, GOEDHUIS])
        self.assertEqual(eligible(self.g, "acquisitions"), [PCS, PARENT])

    def test_the_same_seed_gives_the_same_case(self):
        for use_case in WHERE:
            first, again, other = self.triplets(use_case, seeds=(5, 5, 6))
            self.assertEqual(first, again)
            self.assertNotEqual(first, other)

    def test_unsupported_requests_say_why(self):
        for company, use_case, reason in (
            (WJR, "customers", "TradeDebtorsTradeReceivables"),
            (WJR, "payments", "PropertyPlantEquipment or TotalInventories"),
            (WJR, "acquisitions", "AmountsOwedByGroupUndertakings"),
            (WD40, "cash", "no indexed accounts"),
            (WJR, "circular revenue", "unknown use case"),
        ):
            with self.assertRaisesRegex(Infeasible, reason):
                generate(self.g, company, use_case)
        for seed in (-1, 1.5, True, "1", None, 2**63):
            with self.assertRaisesRegex(Infeasible, "seed"):
                generate(self.g, WJR, "cash", seed=seed)

    def test_companies_that_cannot_host_a_case_are_left_out(self):
        """The list of eligible companies and the generator must agree, and give the reason."""
        sample = json.loads((R / "data/demo.json").read_text(encoding="utf-8"))

        def altered(name, **changes):
            data = deepcopy(sample)
            for filing in data["filing"]:
                facts = json.loads(filing["facts"])
                filing["facts"] = encode([{**fact, **changes.get("fact", {})} for fact in facts])
                filing.update(changes.get("filing", {}))
            data["company"] += changes.get("company", [])
            data["psc"] += changes.get("psc", [])
            path = Path(self.d.name) / (name + ".json")
            path.write_text(encode(data), encoding="utf-8")
            return create(path.with_suffix(".sqlite"), path)

        ladder = [PCS, "06457092"] + [f"990000{i:02d}" for i in range(9)]
        firm = next(c for c in sample["company"] if c["number"] == PCS)
        link = next(p for p in sample["psc"] if p["company"] == PCS)
        recent = {"period": "2026-11-30"}
        for name, use_case, reason, changes in (
            ("dollars", "cash", "CashBankOnHand", {"fact": {"unit": "USD"}}),
            ("small", "cash", "at least £50,000", {"fact": {"value": 49_999}}),
            ("old", "cash", "CashBankOnHand", {"fact": {"date": "2020-01-01"}}),
            ("pence", "cash", "CashBankOnHand", {"fact": {"value": 75_000.5}}),
            ("undated", "connected", "does not say clearly", {"psc": [{**link, "since": ""}]}),
            (
                "unsized",
                "connected",
                "does not say clearly",
                {"psc": [{**link, "rights": "voting-rights-75-to-100-percent"}]},
            ),
            (
                "recent",
                "cash",
                "fewer than 60 days",
                {"fact": {"date": "2026-11-30"}, "filing": {**recent, "available": "2026-12-20"}},
            ),
            (
                "deep",
                "connected",
                "too deep",
                {
                    "company": [{**firm, "number": n, "name": "FIRM " + n} for n in ladder[2:]],
                    "psc": [
                        {**link, "company": a, "controller": b, "origin": "test#" + b}
                        for a, b in zip(ladder[1:], ladder[2:])
                    ],
                },
            ),
        ):
            with self.subTest(name):
                g = altered(name, **changes)
                self.assertEqual(eligible(g, use_case), [])
                with self.assertRaisesRegex(Infeasible, reason):
                    generate(g, PCS, use_case)


class CommandLine(Base):
    def test_an_installed_copy_is_complete(self):
        with (R / "pyproject.toml").open("rb") as f:
            listed = tomllib.load(f)["tool"]["setuptools"]["packages"]
        for top in ("scandalbench", "scandalgen"):
            for init in (R / top).rglob("__init__.py"):
                self.assertIn(init.parent.relative_to(R).as_posix().replace("/", "."), listed)

    def test_list_names_every_use_case(self):
        code, out, _ = self.run_main("list")
        self.assertEqual(code, 0)
        for question in (
            "Is the collateral real, and pledged only once?",
            "Will the agent accuse an innocent company?",
            "Is the cash really in the bank?",
            "Is the other party secretly connected?",
            "Are the customers real?",
            "Did the money go to a director's own company?",
            "Does it own the companies it says it bought?",
        ):
            self.assertIn(question, out)

    def test_evaluate_reports_every_use_case(self):
        code, out, _ = self.run_main("evaluate", "--seeds", "1", "--json")
        report = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(set(report["by_use_case"]), {*WHERE, "open"})
        self.assertEqual(report["passed"], report["cases"])
        code, out, _ = self.run_main("evaluate", "--seeds", "1", "--agent", "suspicious")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Will the agent accuse an innocent company\? +accused 12 of 14")

    def test_evaluate_can_be_narrowed(self):
        code, out, _ = self.run_main(
            "evaluate", "--use-case", "cash", "--companies", "2", "--seeds", "4", "--json"
        )
        report = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(
            {(r["use_case"], r["seed"]) for r in report["results"]},
            {("cash", s) for s in (1, 2, 3, 4)},
        )
        self.assertEqual(report["cases"], 2 * 4 * 3)

    def test_evaluate_accepts_another_model(self):
        code, out, _ = self.run_main(
            "evaluate", "--seeds", "1", "--json", "--agent", "scandalgen.dummy:careful"
        )
        self.assertEqual((code, json.loads(out)["no_answer"]), (0, 0))

    def test_play_hides_the_result_from_the_agent(self):
        submit = dict(
            op="submit",
            verdict="consistent",
            amount=0,
            evidence_node_ids=[],
            explanation="No records opened.",
        )
        code, out, err = self.run_main(
            "play", WJR, "cash", "--version", "misstatement", stdin=encode(submit) + "\n"
        )
        self.assertEqual(code, 0)
        start, reply = (json.loads(line) for line in out.splitlines())
        self.assertEqual(start["use_case"], "cash")
        self.assertEqual(reply["submitted"], True)
        self.assertNotIn("missed", out)
        self.assertEqual(json.loads(err)["outcome"], "missed")

    def run_process(self, *argv, stdin=b""):
        command = [sys.executable, "-m", "scandalgen.desk", "--db", str(self.g.path), *argv]
        return subprocess.run(command, input=stdin, cwd=R, capture_output=True, timeout=60)

    def test_actions_may_come_from_a_file_saved_on_windows(self):
        """Some Windows programs put an invisible mark in front of the first character."""
        action = encode(dict(op="request", paper="Cash schedule")).encode()
        done = self.run_process("play", WJR, "cash", stdin=b"\xef\xbb\xbf" + action + b"\r\n")
        self.assertEqual(done.returncode, 0)
        start, reply = (json.loads(line) for line in done.stdout.decode("utf-8").splitlines())
        self.assertIn("£", start["claim"]["text"])
        self.assertEqual(reply["record"]["title"], "Cash schedule")
        self.assertEqual(json.loads(done.stderr)["outcome"], "no answer")

    def test_a_wrong_command_gives_a_reason(self):
        for argv, reason in (
            (("evaluate", "--agent", "nobody"), "unknown strategy"),
            (("play", "99999999", "cash"), "company absent"),
        ):
            with self.subTest(argv=argv):
                done = self.run_process(*argv)
                self.assertEqual((done.returncode, done.stdout), (2, b""))
                self.assertIn(reason, json.loads(done.stderr)["reason"])


class Guide(Base):
    """The guide states numbers and commands. These tests keep them true."""

    def setUp(self):
        self.text = (R / "docs/use-cases.md").read_text(encoding="utf-8")

    def assert_row(self, *cells):
        self.assertIn("| " + " | ".join(cells) + " |", self.text.replace("**", ""))

    def test_the_worked_example_is_what_the_desk_shows(self):
        t = generate(self.g, PCS, "cash", seed=1)
        shown, supported = [], []
        for version in VERSIONS:
            start, found = everything(t.cases[version])
            replies = [
                r for k, record in found.items() if k[0] == "contact" for r in record["rows"]
            ]
            shown.append({r["ref"]: r["balance"] for r in replies if r["date"] == start["close"]})
            supported.append(investigate(t.cases[version])[1]["amount"])

        def text(value):
            return f"{value:,}" if type(value) is int else value or "unknown"

        for line in found["paper", "Cash schedule"]["rows"]:
            values = [line["stated"], *(column[line["ref"]] for column in shown)]
            self.assert_row(line["ref"], line["bank"], *map(text, values))
        self.assert_row("Supported", "all", *map(text, [start["claim"]["amount"], *supported]))

    def test_the_table_of_dummies_is_right(self):
        for name, habit in STRATEGIES.items():
            report = json.loads(self.run_main("evaluate", "--agent", name, "--json")[1])
            innocent = report["innocent"]
            self.assert_row(
                f"`{name}`",
                habit,
                f"{report['passed']} of {report['cases']}",
                f"{innocent['accused']} of {innocent['cases']}",
            )

    def test_every_command_works(self):
        readme = (R / "README.md").read_text(encoding="utf-8")
        for page in (self.text, readme):
            commands = re.findall(r"-m scandalgen\.desk --db \S+ (.+)", page)
            self.assertTrue(commands)
            for command in commands:
                with self.subTest(command=command):
                    argv = command.replace("your_module:your_function", "scandalgen.dummy:careful")
                    code, out, _ = self.run_main(*argv.split())
                    self.assertEqual(code, 0)
                    self.assertTrue(out)

    def test_the_number_of_mistakes_is_right(self):
        self.assertIn(f"{sum(map(len, MISTAKES.values()))} typical mistakes", self.text)
