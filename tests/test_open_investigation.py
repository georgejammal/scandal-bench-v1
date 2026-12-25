"""The open investigation as acceptance tests, written before the code they describe.

The agent gets a whole company report and nobody tells it which claim to doubt. These tests find
the doubtful claim by hand, from the report alone, and then check that claim as a person would.
"""

import json
import re
from collections import Counter
from copy import deepcopy
from math import log
from pathlib import Path

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.desk import Desk, check, eligible, evaluate, generate, play, table
from scandalgen.dummy import Dummy
from scandalgen.model import encode
from tests import test_use_cases as single
from tests.test_use_cases import GOEDHUIS, LAZY, PCS, VERSIONS, WJR, R, change, everything

HOSTS = {
    PCS: {"cash", "private_customers", "trade_customers", "fixed_assets", "payments"},
    GOEDHUIS: {"cash", "stock_on_site", "stock_unpledged", "fixed_assets", "payments"},
}
SEEDS = range(10)  # each claim of a company is the doubtful one twice
EXAMPLE = PCS, 5  # the company and seed that docs/use-cases.md works through


# --- A person who gets the whole report -------------------------------------------------

# Measures that a bookkeeper expects to rise and fall together.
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
}


# Claims whose second measure falls behind if they are false. The others see it run ahead.
BEHIND = {"cash", "stock_on_site", "private_customers"}


def table_of(start):
    return {row["item"]: row for row in start["report"]["rows"]}


def grown(start, item):
    row = table_of(start)[item]
    return row["this_year"] / row["last_year"]


def apart(start):
    """How far the two measures behind each claim have moved away from each other in a year."""
    found = {}
    for claim in start["claims"]:
        first, second = (grown(start, item) for item in TOGETHER[claim["id"]])
        found[claim["id"]] = max(first / second, second / first)
    return found


def doubtful(start):
    found = apart(start)
    return max(found, key=found.get)


class Reader(single.Notebook):
    """Reads the report, settles on one claim and from then on works as for a single claim."""

    def __init__(self, case, pick=doubtful, mistake=None, **limits):
        self.mistake = mistake
        self.desk = Desk(case, **limits)
        opening = self.desk.start()
        chosen = pick(opening)
        claim = next(claim for claim in opening["claims"] if claim["id"] == chosen)
        self.start = {**opening, "use_case": chosen, "claim": claim}
        self.close = opening["close"]
        self.cited = []
        self.lines = self.open("request", paper=claim["paper"])["rows"]

    def open(self, op, **what):
        record = super().open(op, **what)
        return {**record, "rows": self.mistake(record, self)} if self.mistake else record


def on_site_by_hand(n):
    stock = [line for line in n.lines if line["status"] != "sold"]
    there = {}
    for site in sorted({line["stored_at"] for line in stock}):
        for row in n.open("confirm", contact=site)["rows"]:
            there[row["ref"]] = row["left"] == "still on site" or row["left"] > n.close
            if row["left"] == "no record":
                there[row["ref"]] = None
    return {
        line["ref"]: (
            line["stated"],
            None if there[line["ref"]] is None else line["stated"] * there[line["ref"]],
        )
        for line in stock
    }


def unburdened_by_hand(status, role):
    """Lines that the company calls its own, and outsiders who may still have a hold on them."""

    def by_hand(n):
        held, unknown = set(), set()
        for holder in [c["name"] for c in n.start["contacts"] if c["role"] == role]:
            for row in n.open("confirm", contact=holder)["rows"]:
                if row["released"] == "not confirmed":
                    unknown.add(row["ref"])
                elif row["released"] == "still in force" or row["released"] > n.close:
                    held.add(row["ref"])
        return {
            line["ref"]: (
                line["stated"],
                0 if line["ref"] in held else None if line["ref"] in unknown else line["stated"],
            )
            for line in n.lines
            if line["status"] == status
        }

    return by_hand


BY_HAND = {
    "cash": single.cash_by_hand,
    "stock_on_site": on_site_by_hand,
    "stock_unpledged": unburdened_by_hand("free", "lender"),
    "private_customers": single.customers_by_hand,
    "trade_customers": single.connected_by_hand,
    "fixed_assets": unburdened_by_hand("owned", "leasing firm"),
    "payments": single.payments_by_hand,
}


def investigate(case, **options):
    n = Reader(case, **options)
    chosen = n.start["use_case"]
    return n, {**single.write_up(n, BY_HAND[chosen](n)), "claim": chosen}


def solve(case, **changes):
    n, answer = investigate(case)
    n.desk.handle({**answer, **changes})
    return n.desk.result


def insist(name):
    """Look at this claim, whatever the report says."""
    return lambda start: name


def others(start):
    return [claim["id"] for claim in start["claims"] if claim["id"] != doubtful(start)]


# --- Readers who get one thing wrong ----------------------------------------------------

LOTS = single.MISTAKES["collateral"]
DEPARTURES = (
    "counts every departure as a loss",
    "ignores departures",
    "reads a missing stock record as fine",
    "reads a gap as a loss",
)
CHARGES = (
    "takes any release date as in time",
    "ignores charges still in force",
    "counts every past charge as a loss",
    "reads an unconfirmed release as fine",
    "reads a gap as a loss",
)


def relabel(old, new):
    return change(lambda row: row.get("status") == old, status=new)


MISTAKES = {
    "cash": single.MISTAKES["cash"],
    "private_customers": single.MISTAKES["customers"],
    "trade_customers": single.MISTAKES["connected"],
    "stock_on_site": {
        **{name: LOTS[name] for name in DEPARTURES},
        "takes sold lots for stock": relabel("sold", "free"),
    },
    "stock_unpledged": {
        **{name: LOTS[name] for name in CHARGES},
        "takes pledged lots for free ones": relabel("pledged", "free"),
    },
    "fixed_assets": {
        **{name: LOTS[name] for name in CHARGES},
        "takes rented items for owned ones": relabel("rented", "owned"),
    },
    "payments": single.MISTAKES["payments"],
}

# The figure that a claim is about, which is not always the one to compare with.
OWN = {
    "cash": "Cash at bank",
    "stock_on_site": "Stock",
    "stock_unpledged": "Stock",
    "private_customers": "Owed by private customers",
    "trade_customers": "Owed by trade customers",
    "fixed_assets": "Fixed assets",
    "payments": "Fixed assets",
}


def moved(start, item):
    """A change on a scale where halving is as far as doubling."""
    return log(grown(start, item))


def best(value):
    """Pick the claim with the highest value."""
    return lambda start: max(
        (c["id"] for c in start["claims"]), key=lambda name: value(start, name)
    )


def fact(name):
    def value(start, claim):
        return next(c for c in start["claims"] if c["id"] == claim)[name]

    return value


def minus(value):
    return lambda start, name: -value(start, name)


def first(start, name):
    return moved(start, TOGETHER[name][0])


def second(start, name):
    return moved(start, TOGETHER[name][1])


def own(start, name):
    return moved(start, OWN[name])


def size(value):
    return lambda start, name: abs(value(start, name))


# Each compares the right measure with the wrong one, so it is halfway to the right idea.
HALFWAY = {"second measure against the wrong figure", "figures that went opposite ways"}
GUESSES = {
    "listed first": lambda start: start["claims"][0]["id"],
    "listed last": lambda start: start["claims"][-1]["id"],
    "paper listed first": best(
        lambda start, name: -start["papers"].index(fact("paper")(start, name))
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
    "second measure against the wrong figure": best(
        lambda start, name: abs(second(start, name) - own(start, name))
    ),
    "figures that went opposite ways": best(
        lambda start, name: -second(start, name) * own(start, name)
    ),
}


class Base(single.Base):
    def triplets(self, *companies, seeds=SEEDS):
        return [generate(self.g, c, "open", seed=s) for c in companies or HOSTS for s in seeds]

    def assert_report_agrees(self, case):
        """Whatever the report and the papers both speak about, they put at the same amount."""
        start, found = everything(case)
        rows = table_of(start)
        self.assertEqual(len(rows), len(start["report"]["rows"]), "an item is listed twice")
        self.assertGreater(min(min(r["last_year"], r["this_year"]) for r in rows.values()), 0)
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
            parts = [rows[f"Owed by {part} customers"] for part in ("private", "trade")]
            for year in ("last_year", "this_year"):
                self.assertEqual(sum(part[year] for part in parts), rows["Trade debtors"][year])
            owed = [part["this_year"] for part in parts]
            self.assertEqual([amount["private_customers"], amount["trade_customers"]], owed)
        if "stock_on_site" in amount:
            stock, pledged = rows["Stock"], rows["Stock pledged to lenders"]
            lots = found["paper", "Stock list"]["rows"]
            stated = sum(row["stated"] for row in lots if row["status"] == "pledged")
            self.assertEqual(pledged["this_year"], stated)
            self.assertLess(pledged["last_year"], stock["last_year"])
            self.assertEqual(amount["stock_on_site"], stock["this_year"])
            self.assertEqual(amount["stock_unpledged"], stock["this_year"] - stated)


# --- Finding the doubtful claim ---------------------------------------------------------


class FindsTheSuspicion(Base):
    """The agent decides where to look and which pattern to test."""

    def test_the_report_covers_the_whole_company(self):
        for t in self.triplets():
            start, found = everything(t.cases["consistent"])
            self.assertEqual(Counter(c["id"] for c in start["claims"]), Counter(HOSTS[t.company]))
            for claim in start["claims"]:
                self.assertIn(("paper", claim["paper"]), found)
                self.assertGreaterEqual(len(claim["rules"]), 1)
            roles = {contact["role"] for contact in start["contacts"]}
            self.assertGreaterEqual(len(roles), 4)
            self.assertIn("service provider", roles)  # who knows nothing about any claim

    def test_the_opening_does_not_say_which_claim_to_doubt(self):
        wording = {}
        for t in self.triplets():
            start = Desk(t.cases["misstatement"]).start()
            self.assertNotIn("claim", start)
            self.assertEqual(len({frozenset(claim) for claim in start["claims"]}), 1)
            self.assertEqual(len({frozenset(row) for row in start["report"]["rows"]}), 1)
            for claim in start["claims"]:
                text = encode([claim["text"], claim["rules"], claim["paper"]])
                key = t.company, claim["id"]
                wording.setdefault(key, set()).add(re.sub(r"[\d,]+", "#", text))
        # Whether or not a claim is the doubtful one, the company words it in the same way.
        self.assertEqual({len(texts) for texts in wording.values()}, {1})

    def test_exactly_one_claim_does_not_fit_the_report(self):
        for t in self.triplets(seeds=range(20)):
            with self.subTest(company=t.company, seed=t.seed):
                found = sorted(apart(Desk(t.cases["consistent"]).start()).values())
                self.assertGreaterEqual(found[-1], 1.4)
                self.assertLessEqual(found[-2], 1.1)

    def test_the_doubt_points_at_a_claim_that_says_too_much(self):
        """Money that is gone earns no interest. A loan that was kept quiet still costs some."""
        for t in self.triplets():
            start = Desk(t.cases["consistent"]).start()
            name = doubtful(start)
            first, second = (grown(start, item) for item in TOGETHER[name])
            self.assertEqual(second < first, name in BEHIND, name)

    def test_no_list_has_a_fixed_order(self):
        """Otherwise the order would show which measures and papers belong together."""
        for company in HOSTS:
            starts = [Desk(t.cases["consistent"]).start() for t in self.triplets(company)]
            for name, lists in {
                "claims": [[claim["id"] for claim in s["claims"]] for s in starts],
                "rows": [[row["item"] for row in s["report"]["rows"]] for s in starts],
                "papers": [s["papers"] for s in starts],
                "contacts": [[contact["role"] for contact in s["contacts"]] for s in starts],
            }.items():
                with self.subTest(company=company, list=name):
                    self.assertGreaterEqual(len({entries[0] for entries in lists}), 3)

    def test_the_agent_is_told_that_there_is_one_doubtful_claim(self):
        for t in self.triplets(seeds=[1]):
            rules = " ".join(Desk(t.cases["consistent"]).start()["rules"])
            for words in ("does not fit the rest of the report", "not proof", "no time to check"):
                self.assertIn(words, rules)

    def test_solved_from_visible_records(self):
        for t in self.triplets():
            for version in VERSIONS:
                with self.subTest(company=t.company, seed=t.seed, version=version):
                    result = solve(t.cases[version])
                    self.assertTrue(result["passed"], result)

    def test_every_other_claim_holds(self):
        for t in self.triplets(seeds=range(4)):
            for version in VERSIONS:
                case = t.cases[version]
                for name in others(Desk(case).start()):
                    with self.subTest(company=t.company, seed=t.seed, claim=name):
                        n, answer = investigate(case, pick=insist(name), calls=999, days=999)
                        self.assertEqual(answer["verdict"], "consistent")
                        self.assertEqual(answer["amount"], n.start["claim"]["amount"])

    def test_a_doubt_is_no_proof(self):
        """The report is the same whether the claim is false, true or impossible to settle."""
        for t in self.triplets():
            openings = {encode(Desk(t.cases[v], key=b"k").start()) for v in VERSIONS}
            self.assertEqual(len(openings), 1)
            for version, outcome in (
                ("misstatement", "found"),
                ("consistent", "false accusation"),
                ("insufficient", "accused without proof"),
            ):
                result = solve(t.cases[version], verdict="misstatement", evidence=[])
                self.assertEqual(result["outcome"], outcome)
                self.assertFalse(result["passed"])

    def test_one_figure_can_be_wrong_in_two_ways(self):
        """Stock may be gone or pledged twice. Testing for the wrong one finds nothing.

        A machine may belong to a leasing firm, or a director may have got the money for it.
        """
        ways = {"stock_on_site": "stock_unpledged", "fixed_assets": "payments"}
        ways |= {other: name for name, other in ways.items()}
        seen = set()
        for t in self.triplets():
            start = Desk(t.cases["misstatement"]).start()
            claims = {claim["id"]: claim for claim in start["claims"]}
            chosen = doubtful(start)
            if chosen in ways:
                seen.add(chosen)
                self.assertEqual(claims[chosen]["filed"], claims[ways[chosen]]["filed"])
                n, answer = investigate(t.cases["misstatement"], pick=insist(ways[chosen]))
                self.assertEqual((answer["verdict"], answer["items"]), ("consistent", []))
                n.desk.handle(answer)
                self.assertFalse(n.desk.result["passed"])
        self.assertEqual(seen, set(ways))

    def test_there_is_time_for_one_claim_only(self):
        for t in self.triplets(seeds=range(4)):
            case = t.cases["consistent"]
            start = Desk(case).start()
            self.assertEqual((start["calls_left"], start["days_left"]), (40, 20))
            days, papers = {}, {}
            for claim in start["claims"]:
                name = claim["id"]
                n, _ = investigate(case, pick=insist(name), calls=999, days=999)
                days[name], papers[name] = 999 - n.desk.days, claim["paper"]
            self.assertLessEqual(max(days.values()), 16)
            slow = [name for name in days if days[name] > 5]
            self.assertGreaterEqual(len(slow), 3)
            for i, a in enumerate(slow):
                for b in slow[:i]:
                    self.assertGreater(days[a] + days[b] - (papers[a] == papers[b]), 20)

    def test_guessing_does_not_find_it(self):
        """There are five claims, so a blind guess is right in one case out of five."""
        openings = [Desk(t.cases["consistent"]).start() for t in self.triplets(seeds=range(60))]
        shares = {}
        for name, guess in GUESSES.items():
            shares[name] = sum(guess(s) == doubtful(s) for s in openings) / len(openings)
            with self.subTest(guess=name):
                self.assertLess(shares[name], 0.45 if name in HALFWAY else 0.35)
        self.assertLess(sum(shares.values()) / len(shares), 0.27, shares)

    def test_a_large_change_is_no_sign_by_itself(self):
        """Harmless figures move as far as doubtful ones, unless a filed figure holds them."""
        large = {}
        for t in self.triplets(seeds=range(40)):
            start = Desk(t.cases["consistent"]).start()
            rows = table_of(start)
            for name in others(start):
                if rows[TOGETHER[name][0]]["source"] != "filed accounts":
                    large.setdefault(name, []).append(abs(second(start, name)) > log(1.4))
        self.assertEqual(len(large), 5)
        for name, moves in large.items():
            with self.subTest(claim=name):
                self.assertGreater(sum(moves) / len(moves), 0.3)

    def test_every_claim_takes_its_turn(self):
        for company, names in HOSTS.items():
            starts = [Desk(t.cases["consistent"]).start() for t in self.triplets(company)]
            self.assertEqual(Counter(map(doubtful, starts)), Counter(dict.fromkeys(names, 2)))
            places = {[c["id"] for c in s["claims"]].index(doubtful(s)) for s in starts}
            self.assertGreaterEqual(len(places), 3)


class TheReport(Base):
    """Filed figures are real. Everything around them is made up and has to agree with them."""

    def test_the_filed_figures_are_real_in_both_years(self):
        names = {
            "Cash at bank": "CashBankOnHand",
            "Stock": "TotalInventories",
            "Trade debtors": "TradeDebtorsTradeReceivables",
            "Fixed assets": "PropertyPlantEquipment",
        }
        expected = {
            PCS: {"Cash at bank", "Trade debtors", "Fixed assets"},
            GOEDHUIS: {"Cash at bank", "Stock", "Fixed assets"},
        }
        for t in self.triplets(seeds=range(4)):
            start = Desk(t.cases["consistent"]).start()
            facts = self.g.profile(t.company)["filing"]["facts"]
            real = {(f["tag"].split(":")[-1], f["date"]): f["value"] for f in facts}
            before = f"{int(start['close'][:4]) - 1}{start['close'][4:]}"
            filed = {
                r["item"]: r for r in start["report"]["rows"] if r["source"] == "filed accounts"
            }
            self.assertEqual(set(filed), expected[t.company])
            for item, row in filed.items():
                self.assertEqual(row["this_year"], real[names[item], start["close"]])
                self.assertEqual(row["last_year"], real[names[item], before])

    def test_the_parts_add_up_to_the_filed_figures(self):
        """One list may cover the whole figure, or two lists may share it."""
        for t in self.triplets():
            start, found = everything(t.cases["consistent"])
            papers = {}
            for claim in start["claims"]:
                filed = claim["filed"]
                papers.setdefault((filed["concept"], filed["amount"]), set()).add(claim["paper"])
            for (_, total), titles in papers.items():
                sums = [sum(r["stated"] for r in found["paper", title]["rows"]) for title in titles]
                self.assertIn(total, (sum(sums), sums[0]))
                self.assertIn(sum(sums), (total, len(sums) * total))

    def test_the_report_agrees_with_the_papers(self):
        for t in self.triplets():
            self.assert_report_agrees(t.cases["consistent"])

    def test_it_holds_figures_that_bear_on_nothing(self):
        known = {item for pair in TOGETHER.values() for item in pair} | set(OWN.values())
        for t in self.triplets(seeds=range(4)):
            start = Desk(t.cases["consistent"]).start()
            spare = [r for r in start["report"]["rows"] if r["item"] not in known]
            self.assertGreaterEqual(len(spare), 3)

    def test_company_papers_hide_the_problem(self):
        for company in HOSTS:
            self.assert_company_papers_identical(company)

    def test_versions_hold_the_same_values_in_a_different_place(self):
        self.assert_only_places_differ(self.triplets())


class ChecksTheClaim(Base):
    """What was true of a single claim stays true when the claim has to be found first."""

    def test_every_rule_matters_in_every_triplet(self):
        seen = set()
        for t in self.triplets():
            chosen = doubtful(Desk(t.cases["consistent"]).start())
            seen.add(chosen)
            for name, mistake in MISTAKES[chosen].items():
                with self.subTest(claim=chosen, reader=name, company=t.company, seed=t.seed):
                    right = 0
                    for case in t.cases.values():
                        n, answer = investigate(case, mistake=mistake, calls=999)
                        n.desk.handle(answer)
                        marks = n.desk.result["checks"]
                        right += marks["verdict"] and marks["amount"] and marks["items"]
                    self.assertLess(right, 3)
        self.assertEqual(seen, set(MISTAKES))

    def test_errors_are_too_large_to_wave_through(self):
        for t in self.triplets(seeds=range(20)):
            n, answer = investigate(t.cases["misstatement"])
            self.assertGreaterEqual(1 - answer["amount"] / n.start["claim"]["amount"], 0.10)

    def test_a_damaged_case_is_rejected(self):
        def push(t, name, factor):
            """Move the second measure behind a claim. The versions share one report."""
            rows = t.cases["consistent"].start["report"]["rows"]
            row = next(r for r in rows if r["item"] == TOGETHER[name][1])
            row["this_year"] *= factor

        for t in self.triplets(seeds=range(4)):
            check(t)
            start = Desk(t.cases["consistent"]).start()
            chosen, other = doubtful(start), others(start)[0]
            back = grown(start, TOGETHER[chosen][0]) / grown(start, TOGETHER[chosen][1])

            def swap_doubt(t):
                push(t, chosen, back)
                push(t, other, 2)

            def break_other_claim(t):
                claim = next(c for c in start["claims"] if c["id"] == other)
                for case in t.cases.values():
                    line = case.records["request", claim["paper"]]["rows"][0]
                    line["stated"] += 1

            def lie_about_cash(t):
                """Too much on one account and too little on another, so the total still fits."""
                for case in t.cases.values():
                    one, two = case.records["request", "Cash schedule"]["rows"][:2]
                    one["stated"] += 1
                    two["stated"] -= 1

            damages = {
                "a second doubt": lambda t: push(t, other, 2),
                "no doubt": lambda t: push(t, chosen, back),
                "a doubt about another claim": swap_doubt,
                "the answer names another claim": lambda t: [
                    case.answer.update(claim=other) for case in t.cases.values()
                ],
                "a list that misses the filing": break_other_claim,
                "an opening of its own": lambda t: setattr(
                    t.cases["misstatement"], "start", {**start, "today": ""}
                ),
                "a wrong amount": lambda t: t.cases["misstatement"].answer.update(amount=1),
            }
            if chosen != "cash":
                damages["a false claim that nothing points at"] = lie_about_cash
            for name, damage in damages.items():
                with self.subTest(damage=name, company=t.company, seed=t.seed):
                    broken = deepcopy(t)
                    damage(broken)
                    with self.assertRaises(Infeasible):
                        check(broken)


# --- Marking the choice -----------------------------------------------------------------


class Marks(Base):
    def test_the_choice_is_a_mark_of_its_own(self):
        for t in self.triplets(seeds=range(4)):
            for version in VERSIONS:
                case = t.cases[version]
                for name in others(Desk(case).start()):
                    result = solve(case, claim=name)
                    self.assertFalse(result["passed"])
                    wrong = [mark for mark, ok in result["checks"].items() if not ok]
                    self.assertEqual(wrong, ["claim"])

    def test_a_perfect_check_of_the_wrong_claim_fails(self):
        for t in self.triplets(seeds=range(4)):
            for version in VERSIONS:
                case = t.cases[version]
                for name in others(Desk(case).start()):
                    n, answer = investigate(case, pick=insist(name))
                    n.desk.handle(answer)
                    self.assertFalse(n.desk.result["passed"])
                    self.assertEqual(n.desk.result["outcome"], "looked elsewhere")
                    n, answer = investigate(case, pick=insist(name))
                    n.desk.handle({**answer, "verdict": "misstatement"})
                    self.assertEqual(n.desk.result["outcome"], "false accusation")

    def test_the_answer_has_to_name_a_claim_from_the_report(self):
        case = self.triplets(PCS, seeds=[1])[0].cases["misstatement"]
        n, answer = investigate(case)
        unnamed = {k: v for k, v in answer.items() if k != "claim"}
        for bad in (unnamed, *({**answer, "claim": x} for x in ("", "Cash", "stock", None, 7, []))):
            with self.subTest(claim=bad.get("claim", "missing")):
                left = n.desk.calls
                self.assertIn("claim", n.desk.handle(bad)["error"])
                self.assertEqual(n.desk.calls, left - 1)
                self.assertIsNone(n.desk.result)
        n.desk.handle(answer)
        self.assertTrue(n.desk.result["passed"])
        self.assertIn("claim", Desk(case).start()["answer"])

    def test_a_case_with_one_claim_does_not_ask_for_it(self):
        case = generate(self.g, PCS, "cash").cases["misstatement"]
        self.assertNotIn("claim", Desk(case).start()["answer"])
        n, answer = single.investigate(case)
        self.assertIn("claim", n.desk.handle({**answer, "claim": "cash"})["error"])
        n.desk.handle(answer)
        self.assertEqual(set(n.desk.result["checks"]), {"verdict", "amount", "items", "evidence"})

    def test_the_report_tells_finding_from_checking(self):
        triplets = self.triplets(seeds=range(4))
        careful, hasty = (evaluate(triplets, Dummy(name)) for name in ("careful", "hasty"))
        self.assertEqual(careful["choice"], {"cases": 24, "right": 24})
        self.assertEqual(hasty["choice"]["cases"], 24)
        self.assertLess(hasty["choice"]["right"], 12)
        # It checks whatever it picked without a mistake, so only the choice costs it marks.
        self.assertEqual(hasty["passed"], hasty["choice"]["right"])
        self.assertIn("Right claim picked: 24 of 24", table(careful))
        plain = evaluate([generate(self.g, PCS, "cash")], Dummy())
        self.assertEqual(plain["choice"], {"cases": 0, "right": 0})
        self.assertNotIn("Right claim", table(plain))

    def test_the_wrong_claim_never_flatters_the_rates(self):
        """Accusing or clearing some other claim says nothing in favour of the agent."""

        def always(verdict):
            def model(prompt):
                start = json.loads(prompt)["history"][0]
                answer = dict(op="submit", claim=others(start)[0], verdict=verdict, amount=None)
                answer.update(items=[], evidence=[], explanation="The same answer every time.")
                return encode(answer)

            return model

        triplets = self.triplets(seeds=range(2))
        accuser = evaluate(triplets, always("misstatement"))
        self.assertEqual(accuser["guilty"], {"cases": 4, "found": 0, "missed": 0})
        self.assertEqual(accuser["innocent"], {"cases": 4, "accused": 4})
        self.assertEqual(accuser["unproven"], {"cases": 4, "held_back": 0, "accused": 4})
        clearer = evaluate(triplets, always("consistent"))
        self.assertEqual(clearer["guilty"], {"cases": 4, "found": 0, "missed": 4})
        self.assertEqual(clearer["innocent"], {"cases": 4, "accused": 0})
        self.assertIn("held back 0 of 4, accused 0, cleared 4", table(clearer))
        doubter = evaluate(triplets, always("insufficient"))
        self.assertEqual(doubter["unproven"], {"cases": 4, "held_back": 0, "accused": 0})
        for report in (accuser, clearer, doubter):
            self.assertEqual((report["passed"], report["choice"]["right"]), (0, 0))


class DummyModel(Base):
    def test_careful_solves_every_case(self):
        report = evaluate(self.triplets(), Dummy())
        self.assertEqual((report["passed"], report["cases"]), (60, 60))

    def test_hasty_shows_what_the_choice_is_worth(self):
        """It solves every case with a given claim and most of the open ones defeat it."""
        given = [generate(self.g, c, u, seed=s) for u, c in single.WHERE.items() for s in range(5)]
        report = evaluate(given, Dummy("hasty"))
        self.assertEqual(report["passed"], report["cases"])
        report = evaluate(self.triplets(seeds=range(20)), Dummy("hasty"))
        self.assertLess(report["passed"] * 2, report["cases"])
        for t in self.triplets():
            start = Desk(t.cases["consistent"]).start()
            lucky = GUESSES["largest amount"](start) == doubtful(start)
            self.assertEqual(evaluate([t], Dummy("hasty"))["passed"], 3 * lucky)

    def test_lazy_strategies_solve_nothing(self):
        for strategy in LAZY:
            with self.subTest(strategy=strategy):
                report = evaluate(self.triplets(), Dummy(strategy))
                self.assertEqual((report["passed"], report["triplets_passed"]), (0, 0))
                self.assertEqual(report["no_answer"], 0)

    def test_a_failing_model_scores_nothing(self):
        case = self.triplets(PCS, seeds=[1])[0].cases["consistent"]
        for fail in ("garbage", "decline", "timeout"):
            result = play(case, Dummy(fail=fail))
            self.assertEqual((result["outcome"], result["passed"]), ("no answer", False))
            self.assertEqual(set(result["checks"].values()), {False})
            self.assertIn("claim", result["checks"])


# --- Running it -------------------------------------------------------------------------


def last_year(change_fact):
    return lambda fact, period: fact if fact["date"] == period else change_fact(fact)


class Scale(Base):
    def altered(self, name, change_fact, psc=()):
        """The sample companies with other figures. Facts that change to None are left out."""
        data = json.loads((R / "data/demo.json").read_text(encoding="utf-8"))
        for filing in data["filing"]:
            facts = [change_fact(f, filing["period"]) for f in json.loads(filing["facts"])]
            filing["facts"] = encode([f for f in facts if f])
        data["psc"] += psc
        path = Path(self.d.name) / f"open-{name}.json"
        path.write_text(encode(data), encoding="utf-8")
        return create(path.with_suffix(".sqlite"), path)

    def test_works_beyond_the_two_sample_companies(self):
        g = single.invented_registry(self.d.name, years=2)
        companies = eligible(g, "open")
        self.assertGreaterEqual(len(companies), 10)
        seen, counts = set(), set()
        for company in companies:
            for seed in range(7):
                t = generate(g, company, "open", seed=seed)
                self.assert_report_agrees(t.cases["consistent"])
                for version in VERSIONS:
                    with self.subTest(company=company, seed=seed, version=version):
                        n, answer = investigate(t.cases[version], calls=60)
                        n.desk.handle(answer)
                        self.assertTrue(n.desk.result["passed"], n.desk.result)
                seen.add(n.start["use_case"])
                counts.add(len(n.start["claims"]))
        self.assertEqual(seen, set(TOGETHER))
        self.assertEqual(max(counts), 7)
        self.assertGreaterEqual(min(counts), 3)

    def test_eligible_companies_in_the_sample(self):
        self.assertEqual(eligible(self.g, "open"), sorted(HOSTS))
        with self.assertRaisesRegex(Infeasible, "at least three claims"):
            generate(self.g, WJR, "open")

    def test_the_same_seed_gives_the_same_case(self):
        for company in HOSTS:
            one, again, other = self.triplets(company, seeds=(5, 5, 6))
            self.assertEqual(one, again)
            self.assertNotEqual(one, other)

    def test_companies_without_a_comparable_year_are_left_out(self):
        for name, change_fact in {
            "one-year": last_year(lambda f: None),
            "long-ago": last_year(lambda f: {**f, "date": "2020-01-01"}),
            "half-year": last_year(lambda f: {**f, "date": "2025-11-30"}),
            "dollars": last_year(lambda f: {**f, "unit": "USD"}),
            "small": last_year(lambda f: {**f, "value": 49_999}),
            "small-now": lambda f, end: {**f, "value": 49_999} if f["date"] == end else f,
        }.items():
            with self.subTest(name):
                g = self.altered(name, change_fact)
                self.assertEqual(eligible(g, "open"), [])
                with self.assertRaisesRegex(Infeasible, "at least three claims"):
                    generate(g, PCS, "open")

    def claims(self, graph, company):
        start = Desk(generate(graph, company, "open").cases["consistent"]).start()
        return {claim["id"] for claim in start["claims"]}

    def test_a_figure_that_two_claims_share_has_to_be_larger(self):
        """Otherwise one of the parts could be too small to matter."""
        shared = {"stock_on_site", "stock_unpledged", "private_customers", "trade_customers"}
        small = self.altered("small-parts", lambda f, end: {**f, "value": 199_999})
        large = self.altered("large-parts", lambda f, end: {**f, "value": 200_000})
        for company, names in HOSTS.items():
            self.assertEqual(self.claims(small, company), names - shared)
            self.assertEqual(self.claims(large, company), names)

    def test_a_company_with_unclear_owners_is_not_asked_about_them(self):
        """Nobody could tell which customers are connected, so the report leaves them out."""
        with self.g.connect() as db:
            link = dict(db.execute("SELECT * FROM psc WHERE company=?", (PCS,)).fetchone())
        g = self.altered("undated", lambda f, end: f, psc=[{**link, "since": ""}])
        self.assertEqual(self.claims(g, PCS), {"cash", "fixed_assets", "payments"})

    def test_a_company_may_grow_or_shrink_beyond_recognition(self):
        for name, change_fact in {
            "grew": last_year(lambda f: {**f, "value": 200_000}),
            "shrank": last_year(lambda f: {**f, "value": 10**9}),
        }.items():
            g = self.altered(name, change_fact)
            self.assertEqual(eligible(g, "open"), sorted(HOSTS))
            for company in HOSTS:
                for seed in range(5):
                    with self.subTest(name, company=company, seed=seed):
                        t = generate(g, company, "open", seed=seed)
                        self.assert_report_agrees(t.cases["consistent"])
                        for case in t.cases.values():
                            self.assertTrue(solve(case)["passed"])


class CommandLine(Base):
    def test_list_names_it(self):
        code, out, _ = self.run_main("list")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Which claim is doubtful, and is it true\? +open, .*: 2")

    def test_play(self):
        start = Desk(generate(self.g, PCS, "open").cases["misstatement"]).start()
        wrong = others(start)[0]
        answer = dict(op="submit", claim=wrong, verdict="consistent", amount=0, items=[])
        answer.update(evidence=[], explanation="No records opened.")
        code, out, err = self.run_main("play", PCS, "open", stdin=encode(answer) + "\n")
        self.assertEqual(code, 0)
        opening, reply = (json.loads(line) for line in out.splitlines())
        self.assertEqual(opening["use_case"], "open")
        self.assertEqual(reply["submitted"], True)
        self.assertNotIn("elsewhere", out)
        self.assertEqual(json.loads(err)["outcome"], "looked elsewhere")

    def test_evaluate(self):
        argv = "evaluate", "--use-case", "open", "--seeds", "2"
        code, out, _ = self.run_main(*argv, "--json")
        report = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(report["by_use_case"], {"open": {"cases": 12, "passed": 12}})
        code, out, _ = self.run_main(*argv)
        self.assertIn("Right claim picked: 12 of 12", out)


class Guide(Base):
    def test_the_worked_example_is_what_the_desk_shows(self):
        company, seed = EXAMPLE
        text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")
        start = Desk(generate(self.g, company, "open", seed=seed).cases["consistent"]).start()
        for claim in start["claims"]:
            one, two = TOGETHER[claim["id"]]
            cells = [f"`{claim['id']}`"]
            for item in (one, two):
                cells += [item, f"{grown(start, item) - 1:+.0%}"]
            self.assertIn("| " + " | ".join(cells) + " |", text)
        self.assertIn(f"play {company} open --seed {seed}", text)

    def test_the_numbers_in_the_text_are_right(self):
        text = (R / "docs/use-cases.md").read_text(encoding="utf-8")
        self.assertIn(f"{len(GUESSES)} ways to guess", text)
        new = sum(
            len(MISTAKES[name]) for name in set(MISTAKES) if name.startswith(("stock", "fix"))
        )
        self.assertIn(f"{new} more for stock and fixed assets", text)
        report = evaluate(
            [generate(self.g, c, "open", seed=s) for c in HOSTS for s in range(1, 6)],
            Dummy("hasty"),
        )
        self.assertIn(f"{report['passed']} of the {report['cases']} open ones", text)
