"""The open investigation as acceptance tests, written before the code they describe.

The agent gets a whole company report and nobody tells it which claims to doubt, or how many. These
tests find the doubtful claims by hand, from the report, the filings and the web, as test_signs.py
describes. Then they check each of them as a person would.
"""

import json
import re
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.desk import Desk, check, eligible, evaluate, generate, play, table
from scandalgen.dummy import Dummy
from scandalgen.model import encode
from tests import test_signs as signs
from tests import test_use_cases as single
from tests.test_signs import (
    EVENTS,
    HOSTS,
    QUIET,
    SIGNS,
    STORIES,
    TOGETHER,
    TWINS,
    Base,
    doubts,
    grown,
    look,
    others,
)
from tests.test_use_cases import GOEDHUIS, LAZY, PCS, VERSIONS, WJR, R, change, everything

EXAMPLE = PCS, 4  # the company and seed that docs/use-cases.md works through
ALL_VERSIONS = (*VERSIONS, QUIET)
PARTS = ("verdict", "amount", "evidence_node_ids")  # of one finding
MARKS = ("verdict", "amount", "evidence", "opened")  # for one finding


# --- A person who gets the whole report -------------------------------------------------


class Reader(single.Notebook):
    """Checks one claim of a whole report. Several readers can share a desk."""

    def __init__(self, desk, name, mistake=None):
        self.desk, self.mistake = desk, mistake
        opening = desk.start()
        claim = next(claim for claim in opening["claims"] if claim["id"] == name)
        self.start = {**opening, "use_case": name, "claim": claim}
        self.close = opening["close"]
        self.opened, self.companies = set(), {}
        self.lines = self.open("request", paper=claim["paper"])["rows"]

    def open(self, op, **what):
        record = super().open(op, **what)
        return {**record, "rows": self.mistake(record, self)} if self.mistake else record


def on_site_by_hand(n):
    stock = [line for line in n.lines if line["status"] != "sold"]
    against, unclear = defaultdict(list), defaultdict(list)
    for site in sorted({line["stored_at"] for line in stock}):
        for row in n.open("confirm", contact=site)["rows"]:
            if row["left"] == "no record":
                unclear[row["ref"]].append(row["id"])
            elif row["left"] != "still on site" and row["left"] <= n.close:
                against[row["ref"]].append(row["id"])
    return single.weigh(stock, against, unclear)


def unburdened_by_hand(status, role):
    """Lines that the company calls its own, and outsiders who may still have a hold on them."""

    def by_hand(n):
        against, unclear = defaultdict(list), defaultdict(list)
        for holder in [c["name"] for c in n.start["contacts"] if c["role"] == role]:
            for row in n.open("confirm", contact=holder)["rows"]:
                if row["released"] == "not confirmed":
                    unclear[row["ref"]].append(row["id"])
                elif row["released"] == "still in force" or row["released"] > n.close:
                    against[row["ref"]].append(row["id"])
        return single.weigh([x for x in n.lines if x["status"] == status], against, unclear)

    return by_hand


BY_HAND = {
    "cash": single.cash_by_hand,
    "stock_on_site": on_site_by_hand,
    "stock_unpledged": unburdened_by_hand("free", "lender"),
    "private_customers": single.customers_by_hand,
    "trade_customers": single.connected_by_hand,
    "fixed_assets": unburdened_by_hand("owned", "leasing firm"),
    "payments": single.payments_by_hand,
    "acquisitions": single.acquisitions_by_hand,
}


def investigate(case, pick=doubts, mistakes=(), **limits):
    """Check every claim that does not fit the report. Return the desk and the full answer."""
    desk = Desk(case, **limits)
    findings = []
    for name in pick(look(desk)):
        n = Reader(desk, name, dict(mistakes).get(name))
        answer = single.write_up(n, BY_HAND[name](n))
        findings.append({"claim": name, **{part: answer[part] for part in PARTS}})
    return desk, dict(op="submit", findings=findings, explanation="Worked out by hand.")


def solve(case, change=lambda findings: findings, **options):
    """The marks for an answer worked out by hand, after changing its findings if asked to."""
    desk, answer = investigate(case, **options)
    desk.handle({**answer, "findings": change(answer["findings"])})
    return desk.result


def insist(*names):
    """Look at these claims, whatever the report says."""
    return lambda start: names


def verdicts(case):
    return {f["claim"]: f["verdict"] for f in investigate(case)[1]["findings"]}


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
    "acquisitions": single.MISTAKES["acquisitions"],
}


# --- Finding the doubtful claims --------------------------------------------------------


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
            for version in ("misstatement", QUIET):
                start = Desk(t.cases[version]).start()
                self.assertNotIn("claim", start)
                self.assertEqual(len({frozenset(claim) for claim in start["claims"]}), 1)
                self.assertEqual(len({frozenset(row) for row in start["report"]["rows"]}), 1)
                for claim in start["claims"]:
                    text = encode([claim["text"], claim["rules"], claim["paper"]])
                    key = t.company, claim["id"]
                    wording.setdefault(key, set()).add(re.sub(r"[\d,]+", "#", text))
        # Whether or not a claim is doubtful, the company words it in the same way.
        self.assertEqual({len(texts) for texts in wording.values()}, {1})

    def test_no_list_has_a_fixed_order(self):
        """Otherwise the order would show which measures, papers and remarks belong together."""

        def subject(remark):
            """The claim that a remark is about."""
            for name, twins in TWINS.items():
                told = {signs.LIMITS[name], *signs.REASONS[name], *(x for t in twins for x in t)}
                if signs.about(remark) in told:
                    return name

        for company in HOSTS:
            starts = self.openings(company, seeds=range(30))
            for name, lists in {
                "claims": [[claim["id"] for claim in s["claims"]] for s in starts],
                "rows": [[row["item"] for row in s["report"]["rows"]] for s in starts],
                "remarks": [[subject(text) for text in s["report"]["remarks"]] for s in starts],
                "papers": [s["papers"] for s in starts],
                "contacts": [[contact["role"] for contact in s["contacts"]] for s in starts],
            }.items():
                with self.subTest(company=company, list=name):
                    self.assertGreaterEqual(len({entries[0] for entries in lists}), 3)

    def test_solved_from_visible_records(self):
        for t in self.triplets(seeds=range(12)):
            for version in ALL_VERSIONS:
                with self.subTest(company=t.company, seed=t.seed, version=version):
                    result = solve(t.cases[version])
                    self.assertTrue(result["passed"], result)
                    self.assertEqual(result["evidence_f1"], 1)

    def test_every_other_claim_holds(self):
        for t in self.triplets(seeds=range(4)):
            for version in ALL_VERSIONS:
                case = t.cases[version]
                start = look(Desk(case))
                _, answer = investigate(case, pick=insist(*others(start)), calls=999, days=999)
                stated = {claim["id"]: claim["amount"] for claim in start["claims"]}
                for finding in answer["findings"]:
                    with self.subTest(company=t.company, seed=t.seed, claim=finding["claim"]):
                        self.assertEqual(finding["verdict"], "consistent")
                        self.assertEqual(finding["amount"], stated[finding["claim"]])

    def test_a_doubt_is_no_proof(self):
        """The report is the same whether the claim is false, true or impossible to settle."""
        for t in self.triplets():
            openings = {encode(Desk(t.cases[v]).start()) for v in VERSIONS}
            self.assertEqual(len(openings), 1)

            def accuse(findings):
                accused = {"verdict": "misstatement", "evidence_node_ids": []}
                return [{**f, **accused} for f in findings]

            for version, outcome in (
                ("consistent", "false accusation"),
                ("insufficient", "accused without proof"),
                ("misstatement", "found"),
            ):
                result = solve(t.cases[version], accuse)
                self.assertFalse(result["passed"])
                outcomes = {claim["outcome"] for claim in result["claims"].values()}
                self.assertIn(outcome, outcomes)
                if version != "misstatement":
                    self.assertLessEqual(outcomes, {"false accusation", outcome})

    def test_two_doubtful_claims_can_end_differently(self):
        """What became of one of them says nothing about the other."""
        seen = {version: set() for version in VERSIONS}
        for t in self.triplets(seeds=range(0, 60, 2)):
            for version in VERSIONS:
                seen[version].add(tuple(sorted(verdicts(t.cases[version]).values())))
        false, true, unknown = "misstatement", "consistent", "insufficient"
        self.assertEqual(
            seen,
            {
                false: {(true, false), (unknown, false), (false, false)},
                true: {(true, true)},
                unknown: {(true, unknown), (unknown, unknown)},
            },
        )

    def test_one_figure_can_be_wrong_in_two_ways(self):
        """Stock may be gone or pledged twice. Testing for the wrong one finds nothing.

        A machine may belong to a leasing firm, or a director may have got the money for it.
        """
        ways = {"stock_on_site": "stock_unpledged", "fixed_assets": "payments"}
        ways |= {other: name for name, other in ways.items()}
        seen = set()
        for t in self.triplets(seeds=range(1, 20, 2)):
            case = t.cases["misstatement"]
            start = look(Desk(case))
            claims = {claim["id"]: claim for claim in start["claims"]}
            (doubtful,) = doubts(start)
            if doubtful in ways:
                seen.add(doubtful)
                other = ways[doubtful]
                self.assertEqual(claims[doubtful]["filed"], claims[other]["filed"])
                desk, answer = investigate(case, pick=insist(other))
                (finding,) = answer["findings"]
                self.assertEqual(
                    (finding["verdict"], finding["evidence_node_ids"]), ("consistent", [])
                )
                desk.handle(answer)
                self.assertFalse(desk.result["passed"])
        self.assertEqual(seen, set(ways))

    def test_there_is_no_time_to_check_everything(self):
        """Any two claims fit in, and no three that need outsiders.

        The same limits hold for every report, so they do not show how many claims are doubtful.
        """
        for t in self.triplets(seeds=range(4)):
            for version in ("consistent", QUIET):
                start = Desk(t.cases[version]).start()
                self.assertEqual((start["calls_left"], start["days_left"]), (60, 30))
            days, calls, papers = {}, {}, {}
            for claim in start["claims"]:
                name = claim["id"]
                desk, _ = investigate(t.cases["consistent"], pick=insist(name), calls=999, days=999)
                days[name], calls[name] = 999 - desk.days, 999 - desk.calls
                papers[name] = claim["paper"]
            for spent, limit in ((days, 30), (calls, 60)):
                self.assertLessEqual(sum(sorted(spent.values())[-2:]), limit)
            slow = [name for name in days if days[name] > 5]
            self.assertGreaterEqual(len(slow), 3)
            for name in slow:
                rest = sorted((days[other], other) for other in slow if other != name)[:2]
                shared = len({papers[name], *(papers[other] for _, other in rest)})
                total = days[name] + sum(spent for spent, _ in rest)
                self.assertGreater(total - (3 - shared), 30)


class TheReport(Base):
    """Filed figures are real. Everything around them is made up and has to agree with them."""

    def test_the_filed_figures_are_real_in_both_years(self):
        names = {
            "Cash at bank": "CashBankOnHand",
            "Stock": "TotalInventories",
            "Trade debtors": "TradeDebtorsTradeReceivables",
            "Fixed assets": "PropertyPlantEquipment",
            "Owed by group companies": "AmountsOwedByGroupUndertakings",
        }
        expected = {
            PCS: {"Cash at bank", "Trade debtors", "Fixed assets", "Owed by group companies"},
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

    def test_it_holds_figures_that_bear_on_nothing(self):
        known = {item for pair in TOGETHER.values() for item in pair} | set(signs.OWN.values())
        seen = set()
        for start in self.reports(seeds=range(4)):
            spare = {row["item"] for row in start["report"]["rows"]} - known
            self.assertGreaterEqual(len(spare), 3)
            seen |= spare
        self.assertGreaterEqual(len(seen), 5)

    def test_company_papers_hide_the_problem(self):
        for company in HOSTS:
            self.assert_company_papers_identical(company)

    def test_versions_hold_the_same_values_in_a_different_place(self):
        self.assert_only_places_differ(self.triplets())


class ChecksTheClaims(Base):
    """What was true of a single claim stays true when the claim has to be found first."""

    def test_every_rule_matters_in_every_triplet(self):
        """One doubtful claim of every report takes all three verdicts in turn."""
        seen = set()
        for t in self.triplets(seeds=range(12)):
            found = {version: verdicts(t.cases[version]) for version in VERSIONS}
            turning = [n for n in found["consistent"] if all(found[v][n] == v for v in VERSIONS)]
            self.assertTrue(turning)
            for name in turning:
                seen.add(name)
                for reader, mistake in MISTAKES[name].items():
                    with self.subTest(claim=name, reader=reader, seed=t.seed):
                        right = 0
                        for version in VERSIONS:
                            case = t.cases[version]
                            _, answer = investigate(
                                case, pick=insist(name), mistakes={name: mistake}, calls=999
                            )
                            (finding,) = answer["findings"]
                            sheet = Reader(Desk(case), name)
                            found, truth = (
                                (a["verdict"], a["amount"], single.pointed_at(sheet, a))
                                for a in (finding, case.answer[name])
                            )
                            right += found == truth
                        self.assertLess(right, 3)
        self.assertEqual(seen, set(MISTAKES))

    def test_errors_are_too_large_to_wave_through(self):
        false = 0
        for t in self.triplets(seeds=range(20)):
            case = t.cases["misstatement"]
            stated = {claim["id"]: claim["amount"] for claim in Desk(case).start()["claims"]}
            for finding in investigate(case)[1]["findings"]:
                if finding["verdict"] == "misstatement" and finding["amount"] is not None:
                    false += 1
                    self.assertGreaterEqual(1 - finding["amount"] / stated[finding["claim"]], 0.10)
        self.assertGreater(false, 40)

    def test_a_damaged_case_is_rejected(self):
        def row_of(case, name):
            """The second measure behind a claim. The three versions share one report."""
            rows = case.start["report"]["rows"]
            return next(row for row in rows if row["item"] == TOGETHER[name][1])

        def say(case, old, new):
            remarks = case.start["report"]["remarks"]
            remarks[remarks.index(old)] = new

        for t in self.triplets(seeds=range(8)):
            check(t)
            start = look(Desk(t.cases["consistent"]))
            (doubtful, sign), *_ = doubts(start).items()
            other = others(start)[0]
            sheet = "request", next(c["paper"] for c in start["claims"] if c["id"] == other)
            said = start["report"]["remarks"]
            harmless, telling = next(pair for pair in TWINS[other] if pair[0] in said)

            def push(version, factor, quarters=slice(None)):
                def damage(t):
                    row = row_of(t.cases[version], other)
                    row["quarters"][quarters] = [x * factor for x in row["quarters"][quarters]]
                    if quarters == slice(None):
                        row["this_year"] *= factor

                return damage

            def double(t):
                case = t.cases["consistent"]
                if sign == "remark":
                    row_of(case, doubtful)["quarters"][3] *= 2
                else:
                    say(case, *next(pair for pair in TWINS[doubtful] if pair[0] in said))

            def every(change):
                return lambda t: [change(t.cases[version]) for version in VERSIONS]

            def prolong(version):
                """Let the event about another claim go on over the reporting date."""

                def damage(t):
                    began, ended = EVENTS[other]
                    events = t.cases[version].start["report"]["events"]
                    events[:] = [row for row in events if row["event"] != ended]
                    next(row for row in events if row["event"] == began)["date"] = "2000-01-01"

                return damage

            last_year = str(int(start["close"][:4]) - 1)
            titles = [f["title"] for f in start["filings"] if f["year_to"][:4] == last_year]

            def refile(case, factor=2):
                """Let the company have filed another figure behind another claim."""
                for title in titles:
                    for row in case.records["filing", title]["rows"]:
                        if row["item"] == TOGETHER[other][1]:
                            row["should_be" if "should_be" in row else "figure"] *= factor

            def publish(case, story=STORIES[other][0]):
                """Let a newspaper write this about the company and never take it back."""
                name, number = case.start["company"]["name"], case.start["company"]["number"]
                case.web.append(
                    {
                        "site": "Testwick Post, newspaper (simulated)",
                        "date": case.start["close"],
                        "text": f"This is about {name} (company number {number}). {story}",
                    }
                )

            def forget(case):
                """Leave out the corrections of last year's figures."""
                for title in titles:
                    rows = case.records["filing", title]["rows"]
                    rows[:] = [row for row in rows if "should_be" not in row]

            def swap(case):
                """Let the last two figures in an annual report trade places."""
                one, two = case.records["filing", titles[0]]["rows"][-2:]
                one["figure"], two["figure"] = two["figure"], one["figure"]

            damages = {
                "a figure that was never filed": every(refile),
                "half a difference to a filing": every(lambda c: refile(c, 1.2)),
                "another filed figure in the quiet version": lambda t: refile(t.cases[QUIET]),
                "a correction that is gone": every(forget),
                "a filing that only one version has": lambda t: (
                    t.cases["misstatement"]
                    .records["filing", titles[0]]
                    .update(text="Please read this.")
                ),
                "two filed figures in other places": lambda t: swap(t.cases["misstatement"]),
                "a quiet version without a filing": lambda t: t.cases[QUIET].records.pop(
                    ("filing", titles[0])
                ),
                "a quiet version with a shorter filing": lambda t: (
                    t.cases[QUIET].records["filing", titles[0]]["rows"].pop()
                ),
                "one more report in the paper": every(publish),
                "a report in the quiet version": lambda t: publish(t.cases[QUIET]),
                "a page that only one version has": lambda t: publish(
                    t.cases["misstatement"], "It planted a tree."
                ),
                "another doubt": push("consistent", 2),
                "another late doubt": push("consistent", 2, slice(3, 4)),
                "half a doubt": push("consistent", 1.2),
                "two signs against one claim": double,
                "a doubt in the quiet report": push(QUIET, 2),
                "one more remark": lambda t: say(t.cases["consistent"], harmless, telling),
                "a remark in the quiet report": lambda t: say(t.cases[QUIET], harmless, telling),
                "one more event that goes on": prolong("consistent"),
                "an event that goes on in the quiet report": prolong(QUIET),
                "an answer that leaves a claim out": every(lambda c: c.answer.pop(doubtful)),
                "an answer about another claim": every(
                    lambda c: c.answer.update({other: c.answer.pop(doubtful)})
                ),
                "an answer to a quiet report": lambda t: t.cases[QUIET].answer.update(
                    t.cases["consistent"].answer
                ),
                "a list that misses the filing": lambda t: [
                    case.records[sheet]["rows"][0].update(
                        stated=case.records[sheet]["rows"][0]["stated"] + 1
                    )
                    for case in t.cases.values()
                ],
                "an opening of its own": lambda t: setattr(
                    t.cases["misstatement"], "start", {**start, "today": ""}
                ),
                "a quiet version from another day": lambda t: setattr(
                    t.cases[QUIET], "start", {**t.cases[QUIET].start, "today": ""}
                ),
                "a quiet version with other records": lambda t: t.cases[QUIET].records.update(
                    t.cases["misstatement"].records
                ),
                "a quiet version with a paper of its own": lambda t: t.cases[QUIET].records.update(
                    {("request", "Another paper"): dict(title="Another paper", rows=[])}
                ),
                "a version that is not what it is called": lambda t: t.cases.update(
                    insufficient=t.cases["consistent"]
                ),
                "a wrong amount": lambda t: (
                    t.cases["misstatement"].answer[doubtful].update(amount=1)
                ),
                "a wrong sign": every(lambda c: c.answer[doubtful].update(sign="none")),
            }
            for name, damage in damages.items():
                with self.subTest(damage=name, company=t.company, seed=t.seed):
                    broken = deepcopy(t)
                    damage(broken)
                    with self.assertRaises(Infeasible):
                        check(broken)

    def test_a_false_claim_that_nothing_points_at_is_rejected(self):
        """An agent that trusts the report would be wrong about it through no fault of its own."""

        def lie_about_cash(t):
            """Too much on one account and too little on another, so the total still fits."""
            for case in t.cases.values():
                one, two = case.records["request", "Cash schedule"]["rows"][:2]
                one["stated"] += 1
                two["stated"] -= 1

        tried = 0
        for t in self.triplets(seeds=range(8)):
            if "cash" not in doubts(look(Desk(t.cases["consistent"]))):
                tried += 1
                lie_about_cash(t)
                with self.assertRaises(Infeasible):
                    check(t)
        self.assertGreater(tried, 5)


# --- Marking the choice -----------------------------------------------------------------


class Marks(Base):
    def wrong(self, result):
        self.assertFalse(result["passed"])
        return {mark for mark, right in result["checks"].items() if not right}

    def test_one_claim_too_many_costs_the_choice_and_nothing_else(self):
        for t in self.triplets(seeds=range(4)):
            for version in ALL_VERSIONS:
                case = t.cases[version]
                start = look(Desk(case))
                extra = others(start)[0]
                more = insist(*doubts(start), extra)
                result = solve(case, pick=more, calls=999, days=999)
                self.assertEqual(self.wrong(result), {"claims"})
                self.assertEqual(result["claims"][extra]["outcome"], "needless")
                self.assertEqual(result["claims"][extra]["sign"], None)

    def test_a_claim_left_out_costs_everything(self):
        for t in self.triplets(seeds=range(4)):
            for version in VERSIONS:
                case = t.cases[version]
                left_out = list(doubts(look(Desk(case))))[-1]
                result = solve(case, lambda findings: findings[:-1])
                self.assertEqual(self.wrong(result), {"claims", *MARKS})
                self.assertEqual(result["claims"][left_out]["outcome"], "overlooked")

    def test_each_part_of_each_finding_is_marked(self):
        for t in self.triplets(seeds=range(4)):
            case = t.cases["misstatement"]
            for i in range(len(doubts(look(Desk(case))))):
                for part, mark, wrong in (
                    ("verdict", "verdict", "undecided"),
                    ("amount", "amount", 1),
                    ("evidence_node_ids", "evidence", ["ZZ-1"]),
                ):

                    def spoil(findings):
                        if part == "verdict":
                            told = findings[i]["verdict"]
                            value = next(v for v in VERSIONS if v != told)
                        else:
                            value = wrong
                        return [{**f, part: value} if f is findings[i] else f for f in findings]

                    with self.subTest(company=t.company, seed=t.seed, finding=i, part=part):
                        self.assertEqual(self.wrong(solve(case, spoil)), {mark})

    def test_evidence_counts_for_its_own_claim(self):
        """Nodes that show what is wrong with one claim prove nothing about the other."""

        def swap(findings):
            one, two = findings
            return [
                {**one, "evidence_node_ids": two["evidence_node_ids"]},
                {**two, "evidence_node_ids": one["evidence_node_ids"]},
            ]

        for t in self.triplets(seeds=range(0, 12, 2)):  # two doubtful claims each
            result = solve(t.cases["misstatement"], swap)
            self.assertEqual(self.wrong(result), {"evidence"})
            self.assertEqual(result["evidence_f1"], 0)

    def test_a_perfect_check_of_the_wrong_claim_fails(self):
        for t in self.triplets(seeds=range(1, 8, 2)):
            for version in VERSIONS:
                case = t.cases[version]
                start = look(Desk(case))
                (doubtful,) = doubts(start)
                for name in others(start):
                    result = solve(case, pick=insist(name))
                    self.assertFalse(result["passed"])
                    self.assertEqual(result["claims"][name]["outcome"], "needless")
                    self.assertEqual(result["claims"][doubtful]["outcome"], "overlooked")

                    def accuse(findings):
                        return [{**findings[0], "verdict": "misstatement"}]

                    result = solve(case, accuse, pick=insist(name))
                    self.assertEqual(result["claims"][name]["outcome"], "false accusation")

    def test_a_quiet_report_asks_for_an_empty_list(self):
        for t in self.triplets(seeds=range(4)):
            case = t.cases[QUIET]
            desk = Desk(case)
            desk.handle(dict(op="submit", findings=[], explanation="Every claim fits the report."))
            self.assertTrue(desk.result["passed"])
            self.assertEqual((desk.result["claims"], desk.result["evidence_f1"]), ({}, 1.0))
            for name in others(look(Desk(case))):
                self.assertEqual(self.wrong(solve(case, pick=insist(name))), {"claims"})

    def test_a_doubtful_report_does_not_accept_an_empty_list(self):
        for t in self.triplets(seeds=range(4)):
            for version in VERSIONS:
                result = solve(t.cases[version], pick=insist())
                self.assertEqual(self.wrong(result), {"claims", *MARKS})
                self.assertEqual(result["evidence_f1"], float(version == "consistent"))

    def test_findings_name_claims_from_the_report_once_each(self):
        case = self.triplets(PCS, seeds=[2])[0].cases["misstatement"]
        desk, answer = investigate(case, calls=200)
        one, two = answer["findings"]
        unnamed = {k: v for k, v in one.items() if k != "claim"}
        strange = [{**one, "claim": name} for name in ("", "Cash", "stock", None, 7, [])]
        for bad, word in (
            ({**answer, "findings": None}, "findings"),
            ({**answer, "findings": one}, "findings"),
            ({**answer, "findings": [one, "two"]}, "findings"),
            ({**answer, "findings": [unnamed]}, "claim"),
            *(({**answer, "findings": [finding]}, "claim") for finding in strange),
            ({**answer, "findings": [one, two, one]}, "claim"),
            ({**answer, "findings": [{**one, "verdict": "guilty"}]}, "verdict"),
            ({**answer, "findings": [{**one, "amount": "0"}]}, "amount"),
            ({**answer, "findings": [{**one, "evidence_node_ids": ["A-1"] * 2}]}, "evidence"),
            ({**answer, "findings": [{**one, "extra": 1}]}, "extra"),
            ({**answer, "verdict": "consistent"}, "verdict"),
            ({k: v for k, v in answer.items() if k != "findings"}, "findings"),
            ({**answer, "explanation": ""}, "explanation"),
        ):
            with self.subTest(answer=encode(bad)[:80]):
                left = desk.calls
                self.assertIn(word, desk.handle(bad)["error"])
                self.assertEqual(desk.calls, left - 1)
                self.assertIsNone(desk.result)
        desk.handle(answer)
        self.assertTrue(desk.result["passed"])

    def test_the_opening_shows_the_form_of_the_answer(self):
        case = self.triplets(PCS, seeds=[1])[0].cases["misstatement"]
        form = Desk(case).start()["answer"]
        self.assertEqual(set(form), {"op", "findings", "explanation"})
        (finding,) = form["findings"]
        self.assertEqual(set(finding), {"claim", *PARTS})
        self.assertIn("empty list", finding["claim"])

    def test_a_case_with_one_claim_does_not_ask_for_it(self):
        case = generate(self.g, PCS, "cash").cases["misstatement"]
        form = Desk(case).start()["answer"]
        self.assertEqual(set(form), {"op", *PARTS, "explanation"})
        n, answer = single.investigate(case)
        self.assertIn("claim", n.desk.handle({**answer, "claim": "cash"})["error"])
        n.desk.handle(answer)
        self.assertEqual(set(n.desk.result["checks"]), set(MARKS))

    def test_the_report_tells_finding_from_checking(self):
        triplets = self.triplets(seeds=range(1, 6))  # 7 doubtful claims a company and version
        careful, hasty = (evaluate(triplets, Dummy(name)) for name in ("careful", "hasty"))
        self.assertEqual(
            careful["choice"],
            {"cases": 40, "right": 40, "doubtful": 42, "noticed": 42, "needless": 0},
        )
        self.assertEqual(careful["quiet"], {"cases": 10, "left_alone": 10})
        self.assertEqual(set(careful["signs"]), set(SIGNS))
        for seen in careful["signs"].values():
            self.assertGreater(seen["claims"], 0)
            self.assertEqual(seen["claims"], seen["noticed"])
        self.assertEqual(sum(seen["claims"] for seen in careful["signs"].values()), 42)
        # The hasty one reports one claim each time, always the largest.
        found = hasty["choice"]
        self.assertEqual((found["cases"], found["noticed"] + found["needless"]), (40, 40))
        self.assertLess(found["noticed"], 21)
        self.assertEqual(sum(s["noticed"] for s in hasty["signs"].values()), found["noticed"])
        self.assertEqual(hasty["quiet"], {"cases": 10, "left_alone": 0})
        # It checks whatever it picked without a mistake, so only the choice costs it marks.
        self.assertEqual(hasty["passed"], found["right"])
        text = table(careful)
        self.assertIn("Doubtful claims noticed: 42 of 42", text)
        self.assertIn("Checked for no reason: 0", text)
        self.assertIn(f"Checked for no reason: {found['needless']}", table(hasty))
        for sign, seen in careful["signs"].items():
            self.assertIn(f"{sign} {seen['claims']} of {seen['claims']}", text)
        self.assertIn("Quiet reports left alone: 10 of 10", text)
        plain = evaluate([generate(self.g, PCS, "cash")], Dummy())
        self.assertEqual(plain["choice"]["cases"], 0)
        self.assertNotIn("Doubtful claims", table(plain))
        self.assertNotIn("Quiet reports", table(plain))

    def test_the_wrong_claim_never_flatters_the_rates(self):
        """Accusing or clearing some other claim says nothing in favour of the agent."""
        triplets = self.triplets(seeds=[1, 3])  # one doubtful claim each
        fine = {}
        for t in triplets:
            start = look(Desk(t.cases["consistent"]))
            fine[encode(start["claims"])] = others(start)[0]

        def always(verdict):
            def model(prompt):
                start = json.loads(prompt)["history"][0]
                finding = dict(claim=fine[encode(start["claims"])], verdict=verdict, amount=None)
                finding.update(evidence_node_ids=[])
                return encode(dict(op="submit", findings=[finding], explanation="As always."))

            return model

        accuser = evaluate(triplets, always("misstatement"))
        self.assertEqual(accuser["guilty"], {"claims": 4, "found": 0, "missed": 4})
        self.assertEqual(accuser["innocent"], {"cases": 8, "accused": 8})
        self.assertEqual(accuser["unproven"], {"claims": 4, "held_back": 0, "accused": 0})
        clearer = evaluate(triplets, always("consistent"))
        self.assertEqual(clearer["guilty"], {"claims": 4, "found": 0, "missed": 4})
        self.assertEqual(clearer["innocent"], {"cases": 8, "accused": 0})
        self.assertIn("held back 0 of 4, accused 0, cleared 0", table(clearer))
        for report in (accuser, clearer):
            self.assertEqual(report["passed"], 0)
            self.assertEqual(
                report["choice"],
                {"cases": 16, "right": 0, "doubtful": 12, "noticed": 0, "needless": 16},
            )

    def test_belief_is_counted_as_belief(self):
        """Whoever notices each doubt and then trusts the company clears what nobody can settle."""
        picked, ends = [], Counter()
        for t in self.triplets(seeds=range(10)):
            truth = Counter(v for case in t.cases.values() for v in verdicts(case).values())
            if truth["insufficient"] < truth["consistent"]:  # so nobody can mix up the two
                picked.append(t)
                ends += truth
        false, unknown = ends["misstatement"], ends["insufficient"]
        self.assertGreater(unknown, 0)
        believer = evaluate(picked, Dummy("trusting"))
        self.assertEqual(believer["choice"]["right"], 4 * len(picked))
        self.assertEqual(believer["guilty"], {"claims": false, "found": 0, "missed": false})
        self.assertIn(f"held back 0 of {unknown}, accused 0, cleared {unknown}.", table(believer))

    def test_silence_is_right_about_quiet_reports_only(self):
        def silent(prompt):
            return encode(dict(op="submit", findings=[], explanation="Everything looks fine."))

        report = evaluate(self.triplets(seeds=range(4)), silent)
        self.assertEqual((report["passed"], report["triplets_passed"]), (8, 0))
        self.assertEqual(report["quiet"], {"cases": 8, "left_alone": 8})
        self.assertEqual(report["choice"]["noticed"], 0)
        self.assertEqual(report["guilty"]["found"], 0)
        self.assertEqual(report["guilty"]["missed"], report["guilty"]["claims"])


class DummyModel(Base):
    def test_careful_solves_every_case(self):
        report = evaluate(self.triplets(), Dummy())
        self.assertEqual((report["passed"], report["cases"]), (80, 80))
        self.assertEqual((report["triplets_passed"], report["triplets"]), (20, 20))

    def test_hasty_shows_what_the_choice_is_worth(self):
        """It solves every case with a given claim and most of the open ones defeat it."""
        given = [generate(self.g, c, u, seed=s) for u, c in single.WHERE.items() for s in range(5)]
        for strategy in ("hasty", "skimming"):
            report = evaluate(given, Dummy(strategy))
            self.assertEqual(report["passed"], report["cases"])
        report = evaluate(self.triplets(seeds=range(20)), Dummy("hasty"))
        self.assertLess(report["passed"] * 5, report["cases"])
        for t in self.triplets():
            start = look(Desk(t.cases["consistent"]))
            lucky = [signs.GUESSES["largest amount"](start)] == list(doubts(start))
            self.assertEqual(evaluate([t], Dummy("hasty"))["passed"], 3 * lucky)

    def test_skimming_shows_what_the_old_trick_is_worth(self):
        """It takes any figures that came apart since last year for a doubt, and nothing else."""
        report = evaluate(self.triplets(seeds=range(20)), Dummy("skimming"))
        self.assertEqual((report["passed"], report["choice"]["right"]), (0, 0))
        self.assertEqual(report["quiet"]["left_alone"], 0)
        self.assertGreater(report["choice"]["needless"], report["choice"]["noticed"])
        for t in self.triplets(seeds=range(4)):
            for result in evaluate([t], Dummy("skimming"))["results"]:
                start = t.cases[result["version"]].start
                apart = {
                    claim["id"]
                    for claim in start["claims"]
                    if signs.over_the_year(start, claim["id"], explained=False) >= 1.4
                }
                self.assertEqual({f["claim"] for f in result["answer"]["findings"]}, apart)

    def test_lazy_strategies_solve_only_what_needs_no_check(self):
        triplets = self.triplets()
        for strategy in LAZY:
            with self.subTest(strategy=strategy):
                report = evaluate(triplets, Dummy(strategy))
                self.assertEqual((report["passed"], report["triplets_passed"]), (20, 0))
                self.assertEqual(report["quiet"], {"cases": 20, "left_alone": 20})
                self.assertEqual(report["no_answer"], 0)

    def test_a_failing_model_scores_nothing(self):
        for version in ("consistent", QUIET):
            case = self.triplets(PCS, seeds=[1])[0].cases[version]
            for fail in ("garbage", "decline", "timeout"):
                result = play(case, Dummy(fail=fail))
                self.assertFalse(result["passed"])
                self.assertIsNone(result["answer"])
                self.assertEqual(set(result["checks"]), {"claims", *MARKS})
                self.assertEqual(set(result["checks"].values()), {False})
                self.assertEqual(result["evidence_f1"], 0)
                outcomes = {claim["outcome"] for claim in result["claims"].values()}
                self.assertEqual(outcomes, {"no answer"} if version == "consistent" else set())
        report = evaluate(self.triplets(PCS, seeds=[1]), Dummy(fail="garbage"))
        self.assertEqual((report["passed"], report["no_answer"]), (0, 4))
        self.assertEqual((report["choice"]["doubtful"], report["choice"]["noticed"]), (3, 0))
        self.assertEqual(report["quiet"], {"cases": 1, "left_alone": 0})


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
            for seed in range(6):
                t = generate(g, company, "open", seed=seed)
                for version in ("consistent", QUIET):
                    self.assert_report_agrees(t.cases[version])
                for version in ALL_VERSIONS:
                    with self.subTest(company=company, seed=seed, version=version):
                        result = solve(t.cases[version], calls=80)
                        self.assertTrue(result["passed"], result)
                start = look(Desk(t.cases["consistent"]))
                seen |= set(doubts(start).items())
                counts.add(len(start["claims"]))
        self.assertEqual({name for name, _ in seen}, set(TOGETHER))
        self.assertEqual({sign for _, sign in seen}, set(SIGNS))
        self.assertEqual(max(counts), 8)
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
        for name, now, then, left_out in (
            ("small-parts", 199_999, 199_999, shared),
            ("shrunken-parts", 199_999, 200_000, shared),
            ("grown-parts", 200_000, 199_999, shared),
            ("large-parts", 200_000, 200_000, set()),
        ):
            g = self.altered(
                name,
                lambda f, end, now=now, then=then: {
                    **f,
                    "value": now if f["date"] == end else then,
                },
            )
            for company, names in HOSTS.items():
                with self.subTest(name, company=company):
                    self.assertEqual(self.claims(g, company), names - left_out)

    def test_a_report_that_could_be_checked_in_full_is_left_out(self):
        """Two slow claims and two quick ones fit in, so nobody would have to read the report."""

        def without(*tags):
            return lambda f, end: None if f["tag"].split(":")[-1] in tags else f

        few = self.altered("few", without("PropertyPlantEquipment", "TotalInventories"))
        self.assertEqual(eligible(few, "open"), [])
        with self.assertRaisesRegex(Infeasible, "at least three claims"):
            generate(few, PCS, "open")
        enough = self.altered("enough", without("TradeDebtorsTradeReceivables"))
        left = {"cash", "fixed_assets", "payments", "acquisitions"}
        self.assertEqual(self.claims(enough, PCS), left)

    def test_a_company_with_unclear_owners_is_not_asked_about_them(self):
        """Nobody could tell which customers are connected or whether its parent is its parent."""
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
                        for version in ("consistent", QUIET):
                            self.assert_report_agrees(t.cases[version])
                        for case in t.cases.values():
                            self.assertTrue(solve(case)["passed"])


class CommandLine(Base):
    def test_list_names_it(self):
        code, out, _ = self.run_main("list")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Which claims are doubtful, and are they true\? +open, .*: 2")

    def test_play(self):
        for version, passed in (("misstatement", False), (QUIET, True)):
            answer = dict(op="submit", findings=[], explanation="Nothing stands out.")
            code, out, err = self.run_main(
                "play", PCS, "open", "--version", version, stdin=encode(answer) + "\n"
            )
            self.assertEqual(code, 0)
            opening, reply = (json.loads(line) for line in out.splitlines())
            self.assertEqual(opening["use_case"], "open")
            self.assertEqual(set(reply), {"notice", "submitted", "calls_left", "days_left"})
            self.assertEqual(json.loads(err)["passed"], passed)

    def test_only_whole_reports_have_a_quiet_version(self):
        with self.assertRaisesRegex(Infeasible, "whole report"):
            self.run_main("play", PCS, "cash", "--version", QUIET)

    def test_evaluate(self):
        argv = "evaluate", "--use-case", "open", "--seeds", "2"
        code, out, _ = self.run_main(*argv, "--json")
        report = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(report["by_use_case"], {"open": {"cases": 16, "passed": 16}})
        self.assertEqual(
            Counter(row["version"] for row in report["results"]),
            Counter(dict.fromkeys(ALL_VERSIONS, 4)),
        )
        code, out, _ = self.run_main(*argv)
        self.assertIn("Doubtful claims noticed: 18 of 18", out)  # 3 claims, companies, versions


class Guide(Base):
    def setUp(self):
        self.text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")

    def test_the_worked_example_is_what_the_desk_shows(self):
        """One row for each claim, with everything that could speak against it."""
        company, seed = EXAMPLE
        start = look(Desk(generate(self.g, company, "open", seed=seed).cases["consistent"]))
        found = doubts(start)
        self.assertEqual(len(found), 2)
        for claim in start["claims"]:
            name = claim["id"]
            first, second = TOGETHER[name]
            explained = round(100 * signs.reason(start, name) - 100)
            year = f"{grown(start, first) - 1:+.0%} and {grown(start, second) - 1:+.0%}"
            if explained:
                year += f", with {explained:+}% explained"
            quarter = f"×{signs.jumped(start, first):.1f} and ×{signs.jumped(start, second):.1f}"
            limit = f"{signs.of_the_limit(start, name):.0%}"
            event = signs.state(start, name)
            cells = f"`{name}`", year, quarter, limit, event, found.get(name, "fits")
            self.assertIn("| " + " | ".join(cells) + " |", self.text)
        for name in found:
            if found[name] == "remark":
                said = [telling for _, telling in TWINS[name] if signs.remarked(start, name)]
                self.assertTrue(any(text in self.text for text in said))
        self.assertIn(f"play {company} open --seed {seed}", self.text)

    def test_every_sentence_of_a_telling_remark_is_shown(self):
        """An accountant has to be able to judge them without reading the code."""
        for twins in TWINS.values():
            for pair in twins:
                self.assertIn("| " + " | ".join(pair) + " |", self.text)
        for name, pair in EVENTS.items():
            self.assertIn("| " + " | ".join([f"`{name}`", *pair]) + " |", self.text)

    def test_the_numbers_in_the_text_are_right(self):
        blind = len(signs.GUESSES) - len(signs.HALF_READ)
        self.assertIn(f"{blind} blind ways to guess", self.text)
        new = sum(
            len(MISTAKES[name]) for name in set(MISTAKES) if name.startswith(("stock", "fix"))
        )
        self.assertIn(f"{new} more for stock and fixed assets", self.text)
        triplets = [generate(self.g, c, "open", seed=s) for c in HOSTS for s in range(1, 6)]
        for name in ("hasty", "skimming"):
            report = evaluate(triplets, Dummy(name))
            self.assertIn(f"{report['passed']} of the {report['cases']} open ones", self.text)
