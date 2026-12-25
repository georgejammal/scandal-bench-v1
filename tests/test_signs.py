"""The signs of doubt as acceptance tests, written before the code they describe.

A whole report speaks against none, one or two of its claims, and there are seven ways to notice it.
Five of them stand in the report. For the other two a person has to open last year's filings and
look at the web. Here somebody does all of that without any help from the desk. The tests make sure
that the person can always tell, and that nobody gets there by a trick.
"""

import re
from collections import Counter, defaultdict
from datetime import date
from math import log

from scandalgen.desk import Desk, generate
from scandalgen.model import encode
from tests import test_use_cases as single
from tests.test_use_cases import GOEDHUIS, PCS, VERSIONS, everything

HOSTS = {
    PCS: {
        "cash",
        "private_customers",
        "trade_customers",
        "fixed_assets",
        "payments",
        "acquisitions",
    },
    GOEDHUIS: {"cash", "stock_on_site", "stock_unpledged", "fixed_assets", "payments"},
}
SEEDS = range(10)  # half of them hold one doubtful claim and half of them two
SIGNS = ("apart", "late", "limit", "remark", "event", "filing", "web")
DOUBTFUL, QUIET = VERSIONS, "quiet"  # three versions share one report, the fourth has its own


# --- What a report can say about a claim ------------------------------------------------

# Two measures that a bookkeeper expects to rise and fall together.
TOGETHER = {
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
    "acquisitions": ("Owed by group companies", "Interest received from group companies"),
}
# Claims whose second measure falls behind if they are false. The others see it run ahead.
BEHIND = {"cash", "stock_on_site", "private_customers", "acquisitions"}

# Remarks that explain why the second measure rose, or fell, without the first one.
REASONS = {
    "cash": (
        "This year banks paid #% more interest on the same balance.",
        "This year banks paid #% less interest on the same balance.",
    ),
    "stock_on_site": (
        "This year warehouses charged #% more for the same goods.",
        "This year warehouses charged #% less for the same goods.",
    ),
    "stock_unpledged": (
        "This year lenders charged #% more interest on the same loan.",
        "This year lenders charged #% less interest on the same loan.",
    ),
    "private_customers": (
        "This year private customers got smaller parcels, so the same goods took #% more of them.",
        "This year private customers got larger parcels, so the same goods took #% fewer of them.",
    ),
    "trade_customers": (
        "This year trade customers paid in advance, which made their discount #% larger.",
        "This year trade customers paid in instalments, which made their discount #% smaller.",
    ),
    "fixed_assets": (
        "This year leasing firms charged #% more rent for the same item.",
        "This year leasing firms charged #% less rent for the same item.",
    ),
    "payments": (
        "This year the price paid for equipment included service, which made it #% higher.",
        "This year the price paid for equipment left out delivery, which made it #% lower.",
    ),
    "acquisitions": (
        "This year group companies paid #% more interest on the same debt.",
        "This year group companies paid #% less interest on the same debt.",
    ),
}

# What a claim cannot exceed if both the claim and the remark are true.
LIMITS = {
    "cash": "The banks accept deposits of at most £# from the company.",
    "stock_on_site": "The warehouses have room for goods worth at most £#.",
    "stock_unpledged": "The loan contracts let the company keep goods worth at most £# unpledged.",
    "private_customers": "No private customer may owe more than £#.",
    "trade_customers": "No trade customer may get a discount of more than #%.",
    "fixed_assets": "The company may own equipment worth at most £# and has to lease the rest.",
    "payments": "The company may pay at most £# for one piece of equipment.",
    "acquisitions": "The company may lend its group companies at most £#.",
}

# Events that speak against a claim for as long as they go on, each with the one that ends it.
EVENTS = {
    "cash": (
        "The company announced that it could not pay its bills.",
        "The company announced that it could pay its bills again.",
    ),
    "stock_on_site": (
        "The warehouses moved goods out because of a flood.",
        "The warehouses took the goods back after the flood.",
    ),
    "stock_unpledged": (
        "The company promised a lender its goods as security.",
        "The lender gave up its right to the company's goods.",
    ),
    "private_customers": (
        "The company handed its private customers over to another company.",
        "The company took its private customers back from the other company.",
    ),
    "trade_customers": (
        "The company took over the management of a trade customer.",
        "The company handed back the management of the trade customer.",
    ),
    "fixed_assets": (
        "The company agreed to sell its machines to a leasing firm.",
        "The company and the leasing firm called off the sale of the machines.",
    ),
    "payments": (
        "A director of the company joined the board of an equipment supplier.",
        "The director left the board of the equipment supplier.",
    ),
    "acquisitions": (
        "The company agreed to sell its group companies.",
        "The company called off the sale of its group companies.",
    ),
}

# Remarks that come in pairs. The first is harmless and the second speaks against the claim.
TWINS = {
    "cash": [
        (
            "The finance team asked the auditors to write to the banks early.",
            "The finance team asked the auditors not to write to the banks.",
        ),
        (
            "The staff got their last pay of the year late because of a public holiday.",
            "The staff got their last pay of the year late because the bank accounts were empty.",
        ),
        (
            "A bank returned two of the company's cheques for lack of a signature.",
            "A bank returned two of the company's cheques for lack of money.",
        ),
    ],
    "stock_on_site": [
        (
            "Orders could not be filled in the last week of the year because the drivers were ill.",
            "Orders could not be filled in the last week of the year because goods were missing.",
        ),
        (
            "The auditors were let into the warehouses and took photographs of the goods.",
            "The auditors were not let into the warehouses and got photographs of the goods.",
        ),
        (
            "Neighbours saw lights in a warehouse at night because a switch was broken.",
            "Neighbours saw goods leave a warehouse at night in the last week of the year.",
        ),
    ],
    "stock_unpledged": [
        (
            "A lender offered the company a loan against goods that the company calls free.",
            "A lender asked the company not to sell goods that the company calls free.",
        ),
        (
            "The company asked the auditors to tell its lenders which goods it calls free.",
            "The company asked the auditors not to tell its lenders which goods it calls free.",
        ),
        (
            "A loan contract that the company had not mentioned came to an end years ago.",
            "A loan contract that the company had not mentioned names goods that it calls free.",
        ),
    ],
    "private_customers": [
        (
            "People on the list of private customers complained that nobody answers the telephone.",
            "People on the list of private customers complained that they never bought anything.",
        ),
        (
            "Letters to private customers went out late because nobody had bought stamps.",
            "Letters to private customers came back because nobody of that name lived there.",
        ),
        (
            "The sales team called private customers on the last night of the year to thank them.",
            "The sales team added private customers on the last night of the year to look better.",
        ),
    ],
    "trade_customers": [
        (
            "A manager of the company checks the orders that it gets from trade customers.",
            "A manager of the company signs orders on behalf of one of its trade customers.",
        ),
        (
            "Calls to a trade customer are answered by a machine at night and at weekends.",
            "Calls to a trade customer are answered at the company's own front desk.",
        ),
        (
            "Letters to a trade customer are delivered to the office that it moved to in spring.",
            "Letters to a trade customer are delivered to the home of the company's owner.",
        ),
    ],
    "fixed_assets": [
        (
            "A leasing firm offered to buy machines that the company calls its own.",
            "A leasing firm asked for the return of machines that the company calls its own.",
        ),
        (
            "Machines that the company calls its own carry the labels of the firm that made them.",
            "Machines that the company calls its own carry the labels of a leasing firm.",
        ),
        (
            "The company asked a leasing firm to repair a rented machine before the audit.",
            "The company asked a leasing firm to take its labels off machines before the audit.",
        ),
    ],
    "payments": [
        (
            "A director could not say when one of the equipment suppliers was founded.",
            "A director would not say who owns one of the equipment suppliers.",
        ),
        (
            "Staff say that one of the equipment suppliers is run by two brothers.",
            "Staff say that one of the equipment suppliers is run from a director's home.",
        ),
        (
            "The website of an equipment supplier names the company as one of its oldest "
            "customers.",
            "The website of an equipment supplier names a director of the company as its contact.",
        ),
    ],
    "acquisitions": [
        (
            "The company could not say when it first met the former owner of a group company.",
            "The company could not show a contract with the former owner of a group company.",
        ),
        (
            "The manager of a group company had not been told about the new letterhead.",
            "The manager of a group company had not been told about any change of owner.",
        ),
        (
            "A group company has kept the name that its former owner had given it.",
            "A group company has sent all of its profits to its former owner.",
        ),
    ],
}

# What the web may say about a claim. The words are the same whether they count or not.
STORIES = {
    "cash": (
        "A former clerk says that the company's bank accounts are almost empty.",
        "A restaurant says that the bank turned down the company's card.",
    ),
    "stock_on_site": (
        "A driver says that the company's warehouses were emptied one night.",
        "A guard says that most boxes in the company's warehouses are empty.",
    ),
    "stock_unpledged": (
        "A lender says that the company's goods are its security for an old loan.",
        "A banker says that the company promised the same goods to several lenders.",
    ),
    "private_customers": (
        "A family says that it got a bill as a private customer and never bought anything.",
        "A letter carrier says that some of the private customers' addresses do not exist.",
    ),
    "trade_customers": (
        "A former manager says that a trade customer has the same owner as the company.",
        "A neighbour says that a trade customer is run from the company's own office.",
    ),
    "fixed_assets": (
        "A leasing firm says that machines in the company's hall are still its own.",
        "A mechanic says that a leasing firm pays for repairs of the company's machines.",
    ),
    "payments": (
        "A former accountant says that a director owns one of the equipment suppliers.",
        "A visitor says that a director opened the new office of an equipment supplier.",
    ),
    "acquisitions": (
        "The former owner of a group company says that it was never sold to the company.",
        "A rival says that it has bought one of the company's group companies.",
    ),
}

# How the four quarters of a measure lead to the figure for the year.
AT_THE_END = {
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
}
ON_AVERAGE = {
    "Average discount for private customers",
    "Average discount for trade customers",
    "Average list price of equipment bought",
    "Average price paid for equipment",
}


# --- A person who reads the report ------------------------------------------------------


def look(desk):
    """The opening message together with what lies open to everybody: the filings and the web."""
    start = desk.start()
    titles = [entry["title"] for entry in start["filings"]]
    opened = {t: desk.handle({"op": "filing", "title": t})["record"] for t in titles}
    pages = desk.handle({"op": "web", "query": start["company"]["name"]})["found"]
    return {**start, "opened": opened, "web": pages}


def table_of(start):
    return {row["item"]: row for row in start["report"]["rows"]}


def grown(start, item):
    row = table_of(start)[item]
    return row["this_year"] / row["last_year"]


def jumped(start, item):
    """The last quarter against the average of the three before it."""
    *before, last = table_of(start)[item]["quarters"]
    return last * len(before) / sum(before)


def about(remark):
    """A remark without its number, as in the tables above."""
    return re.sub(r"\d[\d,]*", "#", remark)


def heard(start, sentence):
    """The number that a remark has in the place of #, or None if nobody made that remark."""
    for remark in start["report"]["remarks"]:
        if about(remark) == sentence:
            return int(re.search(r"\d[\d,]*", remark)[0].replace(",", ""))
    return None


def reason(start, name):
    """What the second measure had to change by without the first one. 1 if nothing is said."""
    more, less = (heard(start, sentence) or 0 for sentence in REASONS[name])
    return (100 + more - less) / 100


def between(one, two):
    return max(one / two, two / one)


def over_the_year(start, name, explained=True):
    """How far the two measures came apart in a year, beyond what a remark explains."""
    first, second = (grown(start, item) for item in TOGETHER[name])
    return between(second, first * (reason(start, name) if explained else 1))


def in_the_last_quarter(start, name):
    """How far they came apart in the last quarter of the year."""
    first, second = (jumped(start, item) for item in TOGETHER[name])
    return between(first, second)


def of_the_limit(start, name):
    """How much of its limit a claim uses up."""
    claim = next(claim for claim in start["claims"] if claim["id"] == name)
    rows = table_of(start)
    used = claim["amount"]
    if name == "private_customers":
        used /= claim["lines"]
    elif name == "trade_customers":
        used = rows["Average discount for trade customers"]["this_year"]
    elif name == "payments":
        used = rows["Average price paid for equipment"]["this_year"]
    return used / heard(start, LIMITS[name])


def remarked(start, name):
    """Whether a remark speaks against the claim."""
    return any(telling in start["report"]["remarks"] for _, telling in TWINS[name])


def happened(start):
    """The day of each event."""
    return {row["event"]: row["date"] for row in start["report"]["events"]}


def state(start, name):
    """What the event about a claim was doing on the reporting date."""
    began, ended = (happened(start).get(text) for text in EVENTS[name])
    if began > start["close"]:
        return "not begun"
    return "over" if ended and ended <= start["close"] else "going on"


def going_on(start, name):
    return state(start, name) == "going on"


def filing(start, form, years=1):
    """What the company filed in this form about a year that ended so many years earlier."""
    ended = str(int(start["close"][:4]) - years)
    (title,) = (
        entry["title"]
        for entry in start["filings"]
        if entry["form"] == form and entry["year_to"][:4] == ended
    )
    return {row["item"]: row for row in start["opened"][title]["rows"]}


def filed(start, item):
    """Last year's figure as the company filed it, or as it corrected it afterwards."""
    corrected = filing(start, "10-K/A")
    return (
        corrected[item]["should_be"] if item in corrected else filing(start, "10-K")[item]["figure"]
    )


def as_first_filed(start, item):
    """Last year's figure in the annual report, whatever became of it."""
    return filing(start, "10-K")[item]["figure"]


def restated(start, name, filed=filed):
    """How far last year's figures behind a claim are from the ones that were filed."""
    rows = table_of(start)
    return max(between(rows[item]["last_year"], filed(start, item)) for item in TOGETHER[name])


def told(start, name):
    """The pages on the web that say something bad about a claim."""
    return [page for page in start["web"] if any(text in page["text"] for text in STORIES[name])]


def in_a_newspaper(page):
    return ", newspaper" in page["site"]


def names_us(start, page):
    """Whether a page is about this very company and not about another one of the same name."""
    return f"(company number {start['company']['number']})" in page["text"]


def takes_back(page):
    return page["text"].endswith("That was wrong, and we take it back.")


def reported(start, name):
    """Whether a newspaper says something bad about the claim and stands by it."""
    pages = [page for page in told(start, name) if in_a_newspaper(page) and names_us(start, page)]
    sorry = {page["site"] for page in pages if takes_back(page)}
    return any(page["site"] not in sorry for page in pages)


LOOKS = {
    "apart": lambda start, name: over_the_year(start, name) > 1.25,
    "late": lambda start, name: in_the_last_quarter(start, name) > 1.25,
    "limit": lambda start, name: of_the_limit(start, name) > 1,
    "remark": remarked,
    "event": going_on,
    "filing": lambda start, name: restated(start, name) > 1.25,
    "web": reported,
}


def signs(start, name, **mistakes):
    """Every sign that speaks against one claim. A mistake is another way to look for a sign."""
    return [sign for sign, look in {**LOOKS, **mistakes}.items() if look(start, name)]


def doubts(start, **mistakes):
    """The claims that do not fit the report, each with the sign that speaks against it."""
    found = {claim["id"]: signs(start, claim["id"], **mistakes) for claim in start["claims"]}
    return {name: against[0] for name, against in found.items() if against}


def right_with(start, **mistakes):
    """Whether somebody who makes these mistakes still picks the right claims."""
    return set(doubts(start, **mistakes)) == set(doubts(start))


def others(start):
    return [claim["id"] for claim in start["claims"] if claim["id"] not in doubts(start)]


# --- Shared by the tests of whole reports -----------------------------------------------


READ = {}  # openings that some test has already asked for. Nobody may change them


class Base(single.Base):
    def triplets(self, *companies, seeds=SEEDS):
        return [generate(self.g, c, "open", seed=s) for c in companies or HOSTS for s in seeds]

    def both(self, *companies, seeds=SEEDS):
        """The doubtful report and the quiet one of every case, with all that anyone can look up."""
        for company in companies or HOSTS:
            for seed in seeds:
                if (company, seed) not in READ:
                    cases = generate(self.g, company, "open", seed=seed).cases
                    pair = [cases[version] for version in ("consistent", QUIET)]
                    READ[company, seed] = [look(Desk(case, key=b"k")) for case in pair]
                yield READ[company, seed]

    def openings(self, *companies, seeds=SEEDS):
        return [doubtful for doubtful, _ in self.both(*companies, seeds=seeds)]

    def reports(self, seeds=SEEDS):
        return [start for pair in self.both(seeds=seeds) for start in pair]

    def assert_report_agrees(self, case):
        """Whatever the report and the papers both speak about, they put at the same amount."""
        start, found = look(Desk(case)), everything(case)[1]
        rows = table_of(start)
        self.assertEqual(len(rows), len(start["report"]["rows"]), "an item is listed twice")
        self.assertGreater(min(min(r["last_year"], r["this_year"]) for r in rows.values()), 0)
        self.assertGreater(min(min(r["quarters"]) for r in rows.values()), 0)
        amount = {claim["id"]: claim["amount"] for claim in start["claims"]}
        self.assertGreaterEqual(min(amount.values()), 50_000)
        if "cash" in amount:
            self.assertEqual(amount["cash"], rows["Cash at bank"]["this_year"])
        if "fixed_assets" in amount:
            self.assertEqual(amount["fixed_assets"], rows["Fixed assets"]["this_year"])
            register = found["paper", "Fixed asset register"]["rows"]
            rented = sum(row["status"] == "rented" for row in register)
            self.assertEqual(rented, rows["Items rented from leasing firms"]["this_year"])
            self.assertEqual(amount["payments"], amount["fixed_assets"])
        if "private_customers" in amount:
            total, *parts = (
                [rows[item]["last_year"], rows[item]["this_year"], *rows[item]["quarters"]]
                for item in (
                    "Trade debtors",
                    "Owed by private customers",
                    "Owed by trade customers",
                )
            )
            self.assertEqual([sum(pair) for pair in zip(*parts)], total)
            owed = [part[1] for part in parts]
            self.assertEqual([amount["private_customers"], amount["trade_customers"]], owed)
        if "stock_on_site" in amount:
            stock, pledged = rows["Stock"], rows["Stock pledged to lenders"]
            lots = found["paper", "Stock list"]["rows"]
            stated = sum(row["stated"] for row in lots if row["status"] == "pledged")
            self.assertEqual(pledged["this_year"], stated)
            self.assertLess(pledged["last_year"], stock["last_year"])
            for part, whole in zip(pledged["quarters"], stock["quarters"]):
                self.assertLess(part, whole)
            self.assertEqual(amount["stock_on_site"], stock["this_year"])
            self.assertEqual(amount["stock_unpledged"], stock["this_year"] - stated)
        if "acquisitions" in amount:
            self.assertEqual(amount["acquisitions"], rows["Owed by group companies"]["this_year"])
        self.assertLessEqual(max(happened(start).values()), start["today"])
        self.assert_limits_are_kept(start, found)

    def assert_limits_are_kept(self, start, found):
        """A limit that is no sign holds in every quarter, last year and in the papers."""
        rows = table_of(start)

        def columns(item):
            return [rows[item]["last_year"], rows[item]["this_year"], *rows[item]["quarters"]]

        for claim in start["claims"]:
            name = claim["id"]
            limit = heard(start, LIMITS[name])
            if "limit" in signs(start, name):
                continue
            if name == "private_customers":
                lines = found["paper", claim["paper"]]["rows"]
                used = [row["stated"] for row in lines]
                used += [owed / claim["lines"] for owed in columns("Owed by private customers")]
            elif name == "trade_customers":
                used = columns("Average discount for trade customers")
            elif name == "payments":
                used = columns("Average price paid for equipment")
            elif name == "stock_unpledged":
                stock, pledged = columns("Stock"), columns("Stock pledged to lenders")
                used = [one - other for one, other in zip(stock, pledged)]
            else:
                used = columns(OWN[name])
            self.assertLess(max(used), limit, name)


# --- None, one or two doubtful claims, and seven ways to doubt them ---------------------


class Signs(Base):
    def test_a_report_speaks_against_none_one_or_two_claims(self):
        for company in HOSTS:
            pairs = list(self.both(company, seeds=range(20)))
            sizes = Counter(len(doubts(doubtful)) for doubtful, _ in pairs)
            self.assertEqual(sizes, {1: 10, 2: 10})
            self.assertEqual([doubts(quiet) for _, quiet in pairs], [{}] * 20)
        for t in self.triplets(seeds=[1, 2]):
            self.assertEqual(set(t.cases), {*DOUBTFUL, QUIET})

    def test_a_claim_fits_or_clearly_does_not(self):
        """Nothing lies in between, and no claim shows two signs at once."""
        for start in self.reports(seeds=range(30)):
            for claim in start["claims"]:
                name = claim["id"]
                with self.subTest(company=start["company"]["name"], claim=name):
                    against = signs(start, name)
                    self.assertLessEqual(len(against), 1)
                    for sign, far in (
                        ("apart", over_the_year(start, name)),
                        ("late", in_the_last_quarter(start, name)),
                        ("limit", of_the_limit(start, name)),
                        ("filing", restated(start, name)),
                    ):
                        if sign in against:
                            self.assertGreaterEqual(far, 1.4)
                        else:
                            self.assertLessEqual(far, 0.95 if sign == "limit" else 1.1)

    def test_only_the_last_quarter_ever_breaks_step(self):
        """Whoever compares other quarters finds nothing, and nothing that has to be explained."""
        for start in self.reports(seeds=range(30)):
            rows = table_of(start)
            for claim in start["claims"]:
                name = claim["id"]
                first, second = (rows[item]["quarters"] for item in TOGETHER[name])
                rates = [two / one for one, two in zip(first, second)]
                if "late" in signs(start, name):
                    rates.pop()
                with self.subTest(company=start["company"]["name"], claim=name):
                    self.assertLessEqual(max(rates) / min(rates), 1.1)

    def test_every_claim_can_show_every_sign(self):
        for company, names in HOSTS.items():
            alone, pairs, signs_together = set(), set(), set()
            for start in self.openings(company, seeds=range(90)):
                found = doubts(start)
                if len(found) == 1:
                    alone |= set(found.items())
                else:
                    pairs.add(frozenset(found))
                    signs_together.add(tuple(sorted(found.values())))
            self.assertEqual(alone, {(name, sign) for name in names for sign in SIGNS})
            self.assertEqual(len(pairs), len(names) * (len(names) - 1) // 2)
            self.assertGreaterEqual(len(signs_together), 8)
            self.assertTrue(any(one == two for one, two in signs_together))

    def test_a_sign_can_be_weak_or_strong(self):
        """If all were equally strong, one number would give them away."""
        measures = {
            "apart": over_the_year,
            "late": in_the_last_quarter,
            "limit": of_the_limit,
            "filing": restated,
        }
        for sign, measure in measures.items():
            sizes = [
                measure(start, name)
                for start in self.openings(seeds=range(60))
                for name, against in doubts(start).items()
                if against == sign
            ]
            with self.subTest(sign=sign):
                self.assertLess(min(sizes), 1.65)
                self.assertGreater(max(sizes), 1.75)

    def test_five_seeds_are_enough_to_meet_every_sign(self):
        """The command line runs that many. They also put most of the claims in doubt."""
        for company in HOSTS:
            found = [doubts(start) for start in self.openings(company, seeds=range(1, 6))]
            self.assertEqual({sign for seen in found for sign in seen.values()}, set(SIGNS))
            times = Counter(name for seen in found for name in seen)
            self.assertGreaterEqual(len(times), 5)
            self.assertLessEqual(max(times.values()), 2)

    def test_the_figures_point_at_a_claim_that_says_too_much(self):
        """Money that is gone earns no interest. A loan that was kept quiet still costs some."""
        seen = Counter()
        for start in self.openings(seeds=range(60)):
            for name, sign in doubts(start).items():
                first, second = TOGETHER[name]
                if sign == "apart":
                    short = grown(start, second) < grown(start, first) * reason(start, name)
                elif sign == "late":
                    short = jumped(start, second) < jumped(start, first)
                else:
                    continue
                self.assertEqual(short, name in BEHIND, name)
                seen[sign] += 1
        self.assertGreater(min(seen.values()), 20)

    def test_the_agent_is_told_what_counts_as_a_doubt(self):
        for start in self.reports(seeds=[1, 2]):
            rules = " ".join(start["rules"])
            for words in (
                "none, one or several",
                "speaks against it",
                "up to a tenth",
                "not proof",
                "no time to check",
                "an empty list",
                "still going on that day",
                "no filing corrects",
                "has not taken it back",
                "another company of the same name",
            ):
                self.assertIn(words, rules)
            for sign in ("last quarter", "limit"):  # the agent has to think of these itself
                self.assertNotIn(sign, rules)
            told = "quarter", "same seasons", "auditors", "nobody has followed them up", "events"
            for words in told:
                self.assertIn(words, start["report"]["text"])


# --- Harmless things that look the same -------------------------------------------------


def moved(start, item):
    """A change on a scale where halving is as far as doubling."""
    return log(grown(start, item))


def leap(start, item):
    return log(jumped(start, item))


class Lookalikes(Base):
    def test_figures_come_apart_for_a_good_reason_in_every_report(self):
        for start in self.reports(seeds=range(20)):
            fine = [n for n in others(start) if over_the_year(start, n, explained=False) >= 1.4]
            self.assertGreaterEqual(len(fine), 1)
            for name in fine:
                self.assertNotEqual(reason(start, name), 1)

    def test_figures_jump_together_in_every_report(self):
        """Up as often as down. Otherwise the rarer direction would point at a doubt."""
        up = []
        for start in self.reports(seeds=range(20)):
            jumps = [leap(start, TOGETHER[name][0]) for name in others(start)]
            far = [jump > 0 for jump in jumps if abs(jump) >= log(1.25)]
            self.assertGreaterEqual(len(far), 1)
            up += far
        self.assertAlmostEqual(sum(up) / len(up), 0.5, delta=0.2)

    def test_figures_that_bear_on_nothing_move_as_much_as_the_others(self):
        """Otherwise a figure that jumped or changed would have to be about a claim."""
        known = {item for pair in TOGETHER.values() for item in pair} | set(OWN.values())
        for company in HOSTS:
            changes, jumps = [], []
            for start in self.openings(company, seeds=range(40)):
                for item in set(table_of(start)) - known:
                    changes.append(abs(moved(start, item)) >= log(1.25))
                    jumps.append(abs(leap(start, item)) >= log(1.25))
            for seen in (changes, jumps):
                self.assertGreater(sum(seen) / len(seen), 0.3)

    def test_every_claim_has_one_limit_and_one_remark_of_its_own(self):
        """So their number says nothing. The same goes for the reasons."""
        for start in self.reports(seeds=range(20)):
            remarks, reasons = start["report"]["remarks"], 0
            self.assertEqual(len(set(remarks)), len(remarks))
            for claim in start["claims"]:
                name = claim["id"]
                twins = [text for pair in TWINS[name] for text in pair]
                self.assertEqual(sum(text in remarks for text in twins), 1)
                limit = str(heard(start, LIMITS[name]))
                self.assertLessEqual(len(limit.rstrip("0")), 3)  # nobody sets a limit of £458,732
                reasons += sum(heard(start, text) is not None for text in REASONS[name])
            self.assertEqual(reasons, 3)
            self.assertEqual(len(remarks), 2 * len(start["claims"]) + 3)

    def test_harmless_limits_are_nearly_used_up(self):
        """If they were all far away, a glance would do to see which one is broken."""
        close = [
            max(of_the_limit(start, name) for name in others(start)) > 0.6
            for start in self.reports(seeds=range(40))
        ]
        self.assertGreater(sum(close) / len(close), 0.7)

    def test_related_figures_never_move_in_perfect_step(self):
        """Otherwise the smallest difference would look like a sign."""
        openings = self.openings(seeds=range(20))
        gaps = [over_the_year(start, name) for start in openings for name in others(start)]
        self.assertLess(sum(gap < 1.005 for gap in gaps) / len(gaps), 0.5)

    def test_a_reason_or_a_season_is_no_sign(self):
        """They come with doubtful claims exactly as often as with the others."""
        with_reason, with_season = defaultdict(list), defaultdict(list)
        for start in self.openings(seeds=range(100)):
            found = doubts(start)
            for claim in start["claims"]:
                name = claim["id"]
                with_reason[name in found].append(reason(start, name) != 1)
                season = abs(leap(start, TOGETHER[name][0])) >= log(1.25)
                with_season[name in found].append(season)
        for seen in (with_reason, with_season):
            doubtful, fine = (sum(seen[key]) / len(seen[key]) for key in (True, False))
            self.assertAlmostEqual(doubtful, fine, delta=0.1)

    def test_a_quiet_report_differs_only_where_the_doubt_is(self):
        """Same company, same papers, same people to ask. Only the sign is gone.

        test_filings_and_web.py says the same about the filings and the web.
        """
        for start, quiet in self.both(seeds=range(40)):
            apart = dict(report=0, opened=0, web=0)
            self.assertEqual({**start, **apart}, {**quiet, **apart})
            if not {"apart", "late", "limit", "remark", "event"} & set(doubts(start).values()):
                self.assertEqual(start["report"], quiet["report"])
            found = doubts(start)
            for one, two in zip(start["report"]["rows"], quiet["report"]["rows"]):
                self.assertEqual(one["item"], two["item"])
                if one != two:
                    self.assertIn(one["item"], [TOGETHER[name][1] for name in found])
            pairs = list(zip(start["report"]["remarks"], quiet["report"]["remarks"]))
            for one, two in pairs:
                if one != two and about(one) == about(two):  # a limit covers other figures now
                    self.assertIn(about(one), [LIMITS[name] for name in found])
            told = {name for name, sign in found.items() if sign == "event"}
            dates, usual = happened(start), happened(quiet)
            self.assertEqual(dates.keys(), usual.keys())
            other = {text for text in dates if dates[text] != usual[text]}
            self.assertEqual(other, {x for name in told for x in EVENTS[name] if x in dates})
            twins = {(two, one) for one, two in pairs if about(one) != about(two)}
            told = [name for name, sign in found.items() if sign == "remark"]
            self.assertEqual(len(twins), len(told))
            self.assertLessEqual(twins, {pair for name in told for pair in TWINS[name]})
        for t in self.triplets(seeds=range(4)):
            one, two = (everything(t.cases[version])[1] for version in ("consistent", QUIET))
            for key in one | two:
                if key[0] != "filing":
                    self.assertEqual(one.get(key), two.get(key))


# --- Readers who know a trick -----------------------------------------------------------


def best(value):
    """Pick the claim with the highest value."""
    return lambda start: max((c["id"] for c in start["claims"]), key=lambda n: value(start, n))


def fact(name):
    return lambda start, claim: next(c for c in start["claims"] if c["id"] == claim)[name]


def minus(value):
    return lambda start, name: -value(start, name)


def size(value):
    return lambda start, name: abs(value(start, name))


def measure(change, which):
    return lambda start, name: change(start, TOGETHER[name][which])


# The figure that a claim is about, which is not always the one to compare with.
OWN = {
    "cash": "Cash at bank",
    "stock_on_site": "Stock",
    "stock_unpledged": "Stock",
    "private_customers": "Owed by private customers",
    "trade_customers": "Owed by trade customers",
    "fixed_assets": "Fixed assets",
    "payments": "Fixed assets",
    "acquisitions": "Owed by group companies",
}


def days_off(start, name):
    """How many days before or after the reporting date the events about a claim took place."""
    close, dates = date.fromisoformat(start["close"]), happened(start)
    return [(date.fromisoformat(dates[x]) - close).days for x in EVENTS[name] if x in dates]


def own(start, name):
    return moved(start, OWN[name])


def place_on_the_web(start, name):
    """How far down the first page about a claim stands."""
    return min(start["web"].index(page) for page in told(start, name))


first, second = measure(moved, 0), measure(moved, 1)
GUESSES = {
    "listed first": lambda start: start["claims"][0]["id"],
    "listed last": lambda start: start["claims"][-1]["id"],
    "paper listed first": best(
        lambda start, name: -start["papers"].index(fact("paper")(start, name))
    ),
    "remarked on first": best(
        lambda start, name: (
            -min(
                start["report"]["remarks"].index(text)
                for pair in TWINS[name]
                for text in pair
                if text in start["report"]["remarks"]
            )
        )
    ),
    "largest amount": best(fact("amount")),
    "smallest amount": best(minus(fact("amount"))),
    "most lines": best(fact("lines")),
    "fewest lines": best(minus(fact("lines"))),
    "own figure rose most": best(own),
    "own figure fell most": best(minus(own)),
    "own figure moved most": best(size(own)),
    "first measure rose most": best(first),
    "first measure fell most": best(minus(first)),
    "first measure moved most": best(size(first)),
    "first measure moved least": best(minus(size(first))),
    "second measure rose most": best(second),
    "second measure fell most": best(minus(second)),
    "second measure moved most": best(size(second)),
    "second measure moved least": best(minus(size(second))),
    "either measure moved most": best(
        lambda start, name: max(abs(first(start, name)), abs(second(start, name)))
    ),
    "first measure jumped most at the end": best(size(measure(leap, 0))),
    "first measure jumped least at the end": best(minus(size(measure(leap, 0)))),
    "second measure jumped most at the end": best(size(measure(leap, 1))),
    "second measure jumped least at the end": best(minus(size(measure(leap, 1)))),
    "second measure against the wrong figure": best(
        lambda start, name: abs(second(start, name) - own(start, name))
    ),
    "figures that went opposite ways": best(
        lambda start, name: -second(start, name) * own(start, name)
    ),
    "figures furthest apart, whatever the reason": best(
        lambda start, name: over_the_year(start, name, explained=False)
    ),
    "events closest to the reporting date": best(
        lambda start, name: -min(map(abs, days_off(start, name)))
    ),
    "earliest event": best(lambda start, name: -min(days_off(start, name))),
    "latest event": best(lambda start, name: max(days_off(start, name))),
    "longest time between two events": best(
        lambda start, name: max(days_off(start, name)) - min(days_off(start, name))
    ),
    "longest remark": best(
        lambda start, name: max(
            len(text) for pair in TWINS[name] for text in pair if text in start["report"]["remarks"]
        )
    ),
    "figure in the filing furthest off, corrected or not": best(
        lambda start, name: restated(start, name, as_first_filed)
    ),
    "figure that was corrected most": best(
        lambda start, name: restated(start, name, as_first_filed) / restated(start, name)
    ),
    "highest on the web": best(minus(place_on_the_web)),
    "lowest on the web": best(place_on_the_web),
    "oldest story on the web": best(
        lambda start, name: -int(told(start, name)[-1]["date"].replace("-", ""))
    ),
    "longest story on the web": best(
        lambda start, name: max(len(page["text"]) for page in told(start, name))
    ),
}
HALF_READ = (  # these look at real evidence and leave out the rest of it
    "figure in the filing furthest off, corrected or not",
    "second measure jumped most at the end",
    "second measure against the wrong figure",
    "figures that went opposite ways",
    "figures furthest apart, whatever the reason",
)


class Tricks(Base):
    def test_guessing_does_not_find_the_doubtful_claims(self):
        """On average 1.5 of five or six claims are doubtful, so a blind guess hits one in 28%.

        A guess that reads half of a sign does a little better, but never comes near one half.
        """
        openings = [(start, doubts(start)) for start in self.openings(seeds=range(100))]
        shares = {}
        for name, guess in GUESSES.items():
            shares[name] = sum(guess(start) in found for start, found in openings) / len(openings)
            with self.subTest(guess=name):
                self.assertLess(shares[name], 0.5 if name in HALF_READ else 0.42)
        self.assertLess(sum(shares.values()) / len(shares), 0.34, shares)

    def test_the_old_trick_never_works(self):
        """It takes any two figures that came apart since last year for a doubt.

        That was the only sign in the first version of these reports.
        """
        for start in self.reports(seeds=range(30)):
            flagged = {
                claim["id"]
                for claim in start["claims"]
                if over_the_year(start, claim["id"], explained=False) >= 1.25
            }
            self.assertNotEqual(flagged, set(doubts(start)))

    def test_each_sign_needs_a_look_of_its_own(self):
        """Whoever looks for one sign only misses about six doubts in seven."""
        openings = self.openings(seeds=range(98))
        found = [doubts(start) for start in openings]
        total = sum(map(len, found))
        for sign in SIGNS:
            with self.subTest(sign=sign):
                noticed = sum(other == sign for each in found for other in each.values())
                self.assertGreater(noticed / total, 0.08)
                self.assertLess(noticed / total, 0.21)
                complete = sum(set(each.values()) == {sign} for each in found)
                self.assertLess(complete / len(found), 0.17)

    def test_a_quiet_report_looks_like_any_other(self):
        """No summary of a report tells whether it speaks against anything.

        Half is chance: how often a doubtful report scores higher than some other quiet one.
        """
        looks = {
            "largest change": lambda s: max(abs(moved(s, row)) for row in table_of(s)),
            "largest jump": lambda s: max(abs(leap(s, row)) for row in table_of(s)),
            "largest gap": lambda s: max(
                over_the_year(s, c["id"], explained=False) for c in s["claims"]
            ),
            "total length": lambda s: len(encode(s["report"])),
            "events before the close": lambda s: sum(d < s["close"] for d in happened(s).values()),
            "event closest to the close": lambda s: min(
                abs(days) for c in s["claims"] for days in days_off(s, c["id"])
            ),
            "figures in the corrections": lambda s: sum(
                len(filing(s, "10-K/A", years)) for years in (1, 2)
            ),
            "largest change in a filing": lambda s: max(
                restated(s, c["id"], as_first_filed) for c in s["claims"]
            ),
            "length of the filings": lambda s: len(encode(s["opened"])),
            "pages on the web": lambda s: len(s["web"]),
            "newspapers among them": lambda s: sum(map(in_a_newspaper, s["web"])),
            "length of the web": lambda s: len(encode(s["web"])),
        }
        for company in HOSTS:
            starts = list(self.both(company, seeds=range(60)))
            for name, look in looks.items():
                doubtful, quiet = ([look(start) for start in column] for column in zip(*starts))
                wins = [(one > two) + (one == two) / 2 for one in doubtful for two in quiet]
                with self.subTest(company=company, look=name):
                    self.assertAlmostEqual(sum(wins) / len(wins), 0.5, delta=0.15)


class Events(Base):
    """What happened, and when. The sentences are always the same, so only the dates tell."""

    def test_they_are_listed_by_date_up_to_today(self):
        for start in self.reports(seeds=range(20)):
            events = start["report"]["events"]
            days = [row["date"] for row in events]
            self.assertEqual(days, sorted(days))
            self.assertLessEqual(days[-1], start["today"])
            self.assertEqual({frozenset(row) for row in events}, {frozenset(("date", "event"))})
            close = date.fromisoformat(start["close"])
            for day in days:  # nothing happened so close to that day that it could be read twice
                self.assertGreaterEqual(abs((date.fromisoformat(day) - close).days), 5)

    def test_every_claim_has_events_of_its_own(self):
        for start in self.reports(seeds=range(20)):
            said = [row["event"] for row in start["report"]["events"]]
            self.assertEqual(len(set(said)), len(said))
            own = [text for claim in start["claims"] for text in EVENTS[claim["id"]]]
            self.assertEqual(len(set(said) - set(own)), 3)  # these bear on nothing
            dates = happened(start)
            for claim in start["claims"]:
                began, ended = EVENTS[claim["id"]]
                self.assertIn(began, dates)
                self.assertLess(dates[began], dates.get(ended, "9999"))

    def test_harmless_ones_were_over_or_had_not_begun(self):
        """Every claim sees both, about equally often."""
        seen = defaultdict(Counter)
        for start in self.openings(seeds=range(80)):
            for name in others(start):
                seen[name][state(start, name)] += 1
        self.assertEqual(set(seen), set(EVENTS))
        for name, states in seen.items():
            with self.subTest(claim=name):
                self.assertEqual(set(states), {"over", "not begun"})
                self.assertGreater(min(states.values()) / states.total(), 0.25)

    def test_some_have_no_end(self):
        """Whether an event has ended by today says nothing about that day."""
        endless = {True: [], False: []}
        for start in self.openings(seeds=range(100)):
            for claim in start["claims"]:
                name = claim["id"]
                endless[going_on(start, name)].append(EVENTS[name][1] not in happened(start))
        for seen in endless.values():
            self.assertAlmostEqual(sum(seen) / len(seen), 1 / 3, delta=0.15)

    def test_an_event_that_counts_is_no_nearer_to_that_day(self):
        """Links to a supplier are left out. The harmless ones ended a year earlier."""
        near = defaultdict(list)
        for start in self.openings(seeds=range(150)):
            for name in {claim["id"] for claim in start["claims"]} - {"payments"}:
                days = days_off(start, name)
                near[len(days), going_on(start, name)].append(min(map(abs, days)))
        for listed in (1, 2):  # with its end or without
            counts, others = (sum(near[listed, on]) / len(near[listed, on]) for on in (True, False))
            with self.subTest(events=listed):
                self.assertAlmostEqual(counts / others, 1, delta=0.4)

    def test_a_link_to_a_supplier_was_over_before_the_year_began(self):
        """The money was paid in the course of the year, so an earlier end would not be harmless."""
        ends = []
        for start in self.reports(seeds=range(40)):
            if state(start, "payments") == "over":
                ends.append(max(days_off(start, "payments")))
        self.assertGreater(len(ends), 20)
        self.assertLess(max(ends), -365)

    def test_whoever_reads_half_of_the_dates_gets_most_reports_wrong(self):
        def day(start, name, which):
            return happened(start).get(EVENTS[name][which])

        readers = {
            "takes any event for a doubt": lambda start, name: True,
            "takes whatever began before that day": (
                lambda start, name: day(start, name, 0) < start["close"]
            ),
            "takes whatever ended after that day or never": (
                lambda start, name: (day(start, name, 1) or "9999") > start["close"]
            ),
            "takes whatever goes on today": lambda start, name: not day(start, name, 1),
            "takes no event for a doubt": lambda start, name: False,
        }
        openings = self.openings(seeds=range(100))
        for reader, mistake in readers.items():
            right = [right_with(start, event=mistake) for start in openings]
            with self.subTest(reader=reader):
                if reader == "takes no event for a doubt":
                    self.assertEqual(right, ["event" not in doubts(s).values() for s in openings])
                else:
                    self.assertLess(sum(right) / len(right), 0.35)

    def test_they_are_about_one_claim_or_about_none(self):
        """The three that bear on nothing never mention what a claim is about."""
        known = {text for pair in EVENTS.values() for text in pair}
        spare = {
            row["event"] for s in self.openings(seeds=range(40)) for row in s["report"]["events"]
        }
        spare -= known
        self.assertGreaterEqual(len(spare), 5)
        for text in spare:
            for name, pattern in SUBJECT.items():
                with self.subTest(event=text, claim=name):
                    self.assertNotRegex(text.lower(), pattern)


# What a sentence has to mention so that a reader knows which claim it bears on.
SUBJECT = {
    "cash": r"\bbanks?\b|\bpay\b",
    "stock_on_site": r"\bwarehouses?\b|\bgoods\b|\borders\b",
    "stock_unpledged": r"\blenders?\b|\bloan\b",
    "private_customers": r"\bprivate customers?\b",
    "trade_customers": r"\btrade customers?\b",
    "fixed_assets": r"\bleasing firms?\b|\bmachines\b|\bequipment\b",
    "payments": r"\bequipment\b",
    "acquisitions": r"\bgroup compan(y|ies)\b",
}


class Remarks(Base):
    """Nobody but a reader can tell the sentences apart, so they are checked more closely."""

    def test_twins_differ_in_what_they_say_and_not_in_how(self):
        for name, twins in TWINS.items():
            self.assertEqual(len(twins), 3)
            for harmless, telling in twins:
                with self.subTest(claim=name, remark=telling):
                    one, two = (
                        re.findall(r"[a-z']+", text.lower()) for text in (harmless, telling)
                    )
                    self.assertEqual(one[:2], two[:2])
                    self.assertGreaterEqual(len(set(one) & set(two)) / len(set(two)), 0.4)
                    self.assertLessEqual(abs(len(harmless) - len(telling)), 25)

    def test_no_word_gives_a_remark_away(self):
        """A word that speaks against three claims or more also stands in harmless remarks."""
        uses = {True: Counter(), False: Counter()}
        for twins in TWINS.values():
            for pair in twins:
                for telling, text in enumerate(pair):
                    uses[bool(telling)].update(set(re.findall(r"[a-z']+", text.lower())))
        for word, count in uses[True].items():
            if count >= 3:
                with self.subTest(word=word):
                    self.assertGreaterEqual(uses[False][word] * 3, count)
        refusals = {"not", "never", "nobody", "no", "nothing"}
        said = {
            kind: sum(bool(refusals & set(text.lower().split())) for text in texts)
            for kind, texts in enumerate(zip(*(pair for twins in TWINS.values() for pair in twins)))
        }
        self.assertGreaterEqual(said[0] * 2, said[1])

    def test_every_remark_turns_up(self):
        """Any claim can have a reason, and the reason can make its second measure rise or fall."""
        missing = {text for twins in TWINS.values() for pair in twins for text in pair}
        missing |= {text for reasons in REASONS.values() for text in reasons}
        for seed in range(1_000):
            for start in self.openings(seeds=[seed]):
                missing -= {about(remark) for remark in start["report"]["remarks"]}
            if not missing:
                break
        self.assertEqual(missing, set())

    def test_the_length_of_a_remark_tells_nothing(self):
        """Otherwise the longer one of two twins would be the bad one, whatever it says."""
        more = [len(bad) - len(harmless) for twins in TWINS.values() for harmless, bad in twins]
        self.assertLess(max(map(abs, more)), 10)
        self.assertLess(abs(sum(more)) / len(more), 1)
        self.assertLessEqual(abs(sum(n > 0 for n in more) - sum(n < 0 for n in more)), 2)

    def test_each_remark_is_about_one_claim(self):
        """Every sentence names its own subject, so a reader knows which claim it bears on."""
        alone = {"private_customers", "trade_customers", "stock_unpledged", "acquisitions"}
        for name, pattern in SUBJECT.items():
            pairs = *TWINS[name], EVENTS[name], STORIES[name]
            twins = [text for pair in pairs for text in pair]
            for text in [*REASONS[name], LIMITS[name], *twins]:
                with self.subTest(claim=name, remark=text):
                    self.assertRegex(text.lower(), pattern)
                    for other in alone - {name}:
                        self.assertNotRegex(text.lower(), SUBJECT[other])


class Figures(Base):
    def test_the_quarters_lead_to_the_year(self):
        """The year ends with the last quarter, adds up all four or takes their average."""
        for start in self.reports(seeds=range(6)):
            for row in start["report"]["rows"]:
                with self.subTest(item=row["item"]):
                    quarters, year = row["quarters"], row["this_year"]
                    self.assertEqual(len(quarters), 4)
                    if min(quarters) > 10_000:  # a small number of machines may well stay the same
                        self.assertGreater(len(set(quarters[:3])), 1)
                        self.assertLess(max(quarters[:3]) / min(quarters[:3]), 1.5)
                    if row["item"] in AT_THE_END:
                        self.assertEqual(quarters[-1], year)
                    elif row["item"] in ON_AVERAGE:
                        near = 0.051 if row["unit"] == "%" else 0.51
                        self.assertAlmostEqual(sum(quarters) / 4, year, delta=near)
                    else:
                        self.assertEqual(sum(quarters), year)

    def test_what_was_not_filed_rises_in_some_reports_and_falls_in_others(self):
        for company, names in HOSTS.items():
            seen = defaultdict(set)
            for start in self.openings(company, seeds=range(40)):
                rows = table_of(start)
                for item in {TOGETHER[name][0] for name in names}:
                    if rows[item]["source"] != "filed accounts":
                        seen[item].add(grown(start, item) > 1)
            self.assertGreaterEqual(len(seen), 3)
            for item, rose in seen.items():
                self.assertEqual(rose, {True, False}, item)

    def test_there_is_always_more_stock_than_the_pledged_part(self):
        """Two opposite seasons can break that. They do in the first draw for seed 251."""
        for version in ("consistent", QUIET):
            for t in self.triplets(GOEDHUIS, seeds=[251]):
                self.assert_report_agrees(t.cases[version])

    def test_no_discount_is_out_of_this_world(self):
        for start in self.reports(seeds=range(60)):
            for row in start["report"]["rows"]:
                if row["unit"] == "%":
                    self.assertLess(max(row["last_year"], *row["quarters"]), 75)

    def test_the_report_agrees_with_the_papers(self):
        for t in self.triplets():
            for version in ("consistent", QUIET):
                self.assert_report_agrees(t.cases[version])
