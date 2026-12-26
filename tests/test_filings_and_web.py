"""Filings and a pretend web as acceptance tests, written before the code they describe.

Both lie open to everybody, and nobody hands them to the agent. A filing is the company's own word
about an earlier year. A web page is a hint at best. These tests read both by hand. They make sure
that neither of them settles a claim, gives a version away or goes online.
"""

import json
import re
import socket
import subprocess
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date
from itertools import combinations
from statistics import mean
from unittest import mock

from scandalgen.desk import Desk, evaluate, generate, play
from scandalgen.desk.filings import earlier
from scandalgen.dummy import STRATEGIES, Dummy
from scandalgen.model import encode
from tests import test_open_investigation as whole
from tests import test_signs as signs
from tests import test_use_cases as single
from tests.test_signs import (
    QUIET,
    STORIES,
    SUBJECT,
    TOGETHER,
    as_first_filed,
    doubts,
    filed,
    filing,
    in_a_newspaper,
    look,
    names_us,
    reported,
    restated,
    right_with,
    table_of,
    takes_back,
    told,
)
from tests.test_use_cases import (
    ALL_RIGHT,
    BY_HAND,
    PCS,
    SEEDS,
    VERSIONS,
    WHERE,
    Notebook,
    R,
    failing,
    write_up,
)

SITE = re.compile(
    r"^(Fableton|Mockbury|Sampleford|Testwick) [A-Z][a-z]+, (newspaper|forum) \(simulated\)$"
)
# The four ways in which the web can tell a story about a claim. Only the first one counts.
COUNTS, RUMOUR, NAMESAKE, WITHDRAWN = (
    "in a newspaper",
    "on a forum",
    "about another company",
    "taken back by the newspaper",
)
RUMOURS = {  # what the web says about a line of a case that names the claim
    "cash": r"Somebody at Bank [A-F] says that the company's account (?P<ref>AC-\d+) is empty\.",
    "collateral": r"A driver says that the goods in (?P<ref>LOT-\d+) were sold long ago\.",
    "connected": r"A former manager says that (?P<name>.+) has the same owner as the company\.",
    "customers": r"A neighbour says that (?P<name>Contact \d+) never bought anything from it\.",
    "payments": r"A former accountant says that a director of the company owns (?P<supplier>.+)\.",
    "acquisitions": r"A rival says that it has bought (?P<name>.+) from the company\.",
}


def entry(start, form, years=1):
    """The line in the opening message about this filing."""
    ended = str(int(start["close"][:4]) - years)
    (found,) = (
        line for line in start["filings"] if line["form"] == form and line["year_to"][:4] == ended
    )
    return found


def how(start, name):
    """In which of the four ways the web tells its story about a claim."""
    pages = told(start, name)
    report = pages[-1]  # the newest page comes first
    if not in_a_newspaper(report):
        return RUMOUR
    if not names_us(start, report):
        return NAMESAKE
    return WITHDRAWN if len(pages) > 1 else COUNTS


def story(page):
    """What a page says, without the company that it is about."""
    return page["text"].partition("). ")[2]


def web_of(case, query=None):
    query = query or case.start["company"]["name"]
    return Desk(case).handle({"op": "web", "query": query})["found"]


class Base(signs.Base):
    def given(self, *use_cases, seeds=SEEDS):
        """Cases that name the claim to check."""
        return single.Base.triplets(self, *use_cases, seeds=seeds)


# --- What the company has filed ---------------------------------------------------------


class Filings(Base):
    def test_the_opening_lists_the_filings_of_two_years(self):
        for start in self.reports(seeds=range(6)):
            listed = start["filings"]
            fields = {frozenset(line) for line in listed}
            self.assertEqual(fields, {frozenset(("form", "title", "year_to", "filed"))})
            self.assertEqual(Counter(line["form"] for line in listed), {"10-K": 2, "10-K/A": 2})
            self.assertEqual(len({line["title"] for line in listed}), 4)
            days = [line["filed"] for line in listed]
            self.assertEqual(days, sorted(days))
            for years in (1, 2):
                annual, correction = (entry(start, form, years) for form in ("10-K", "10-K/A"))
                ended = annual["year_to"]
                self.assertEqual((correction["year_to"], ended[4:]), (ended, start["close"][4:]))
                self.assertLess(ended, annual["filed"])
                self.assertLess(annual["filed"], correction["filed"])
                self.assertLess(correction["filed"], start["close"])
                for line in (annual, correction):
                    self.assertIn(ended[:4], line["title"])

    def test_a_year_that_ends_on_a_leap_day_has_an_earlier_one(self):
        self.assertEqual(earlier("2024-02-29", 1), "2023-02-28")
        self.assertEqual(earlier("2026-05-31", 2), "2024-05-31")

    def test_opening_one_takes_a_call_and_no_days(self):
        desk = Desk(self.triplets(PCS, seeds=[1])[0].cases["consistent"])
        for left, line in zip((59, 58, 57, 56), desk.start()["filings"]):
            reply = desk.handle({"op": "filing", "title": line["title"]})
            self.assertEqual((reply["calls_left"], reply["days_left"]), (left, 30))
            record = reply["record"]
            self.assertEqual(record["title"], line["title"])
            self.assertEqual(record["from"], desk.start()["company"]["name"])
            self.assertEqual(record["kind"], "public filing (simulated)")
            for words in (line["form"], line["filed"], line["year_to"]):
                self.assertIn(words, record["text"])
            self.assertEqual(
                desk.handle({"op": "filing", "title": line["title"]})["record"], record
            )
            desk.calls += 1
        for title in ("", "10-K", "Annual report", 2025, None):
            self.assertIn("error", desk.handle({"op": "filing", "title": title}))

    def test_only_a_whole_report_comes_with_filings(self):
        for t in self.given(seeds=[1]):
            desk = Desk(t.cases["consistent"])
            start = desk.start()
            self.assertNotIn("filings", start)
            self.assertNotIn("filing", start["actions"])
            self.assertIn("web", start["actions"])
            self.assertIn("error", desk.handle({"op": "filing", "title": "Annual report 2025"}))
        for start in self.openings(seeds=[1]):
            self.assertLessEqual({"filing", "web"}, set(start["actions"]))

    def test_an_annual_report_covers_what_the_report_covers(self):
        for start in self.reports(seeds=range(6)):
            rows = table_of(start)
            last, older = (filing(start, "10-K", years) for years in (1, 2))
            real = {item for item, row in rows.items() if row["source"] == "filed accounts"}
            self.assertEqual(set(last), set(rows))
            for item in real:
                self.assertEqual(last[item]["figure"], rows[item]["last_year"])
            # What was really filed two years ago is not in the database, so nobody makes it up.
            self.assertEqual(set(older), set(rows) - real)
            for record in start["opened"].values():
                items = [row["item"] for row in record["rows"]]
                self.assertEqual(items, sorted(items))
            for found in (last, older):
                for item, row in found.items():
                    self.assertEqual(set(row), {"item", "unit", "figure"})
                    self.assertEqual(row["unit"], rows[item]["unit"])
                    self.assertGreater(row["figure"], 0)

    def test_a_correction_explains_two_differences_in_every_report(self):
        """A third one has no explanation if the claim behind it is doubtful for that reason.

        Each time the report admits less than the company filed. The size says nothing either.
        """
        behind = {second for _, second in TOGETHER.values()}
        far = defaultdict(list)
        for start in self.reports(seeds=range(60)):
            rows, last = table_of(start), filing(start, "10-K")
            corrected = filing(start, "10-K/A")
            differ = {item for item in rows if rows[item]["last_year"] != last[item]["figure"]}
            against = {TOGETHER[n][1] for n, sign in doubts(start).items() if sign == "filing"}
            self.assertEqual(len(corrected), 2)
            self.assertEqual(differ, set(corrected) | against)
            self.assertFalse(set(corrected) & against)
            self.assertLessEqual(differ, behind)
            for item, row in corrected.items():
                figures = last[item]["figure"], rows[item]["last_year"]
                self.assertEqual((row["was"], row["should_be"]), figures)
                self.assertEqual(set(row), {"item", "unit", "was", "should_be"})
            for item in differ:
                size = last[item]["figure"] / rows[item]["last_year"]
                self.assertGreaterEqual(size, 1.4)
                far[item in against].append(size)
        explained, unexplained = (sum(far[key]) / len(far[key]) for key in (False, True))
        self.assertAlmostEqual(explained, unexplained, delta=0.08)

    def test_a_correction_of_another_year_explains_nothing(self):
        """It lists every figure that was not corrected for last year."""
        for start in self.reports(seeds=range(20)):
            older, corrected = (filing(start, form, years=2) for form in ("10-K", "10-K/A"))
            behind = {TOGETHER[claim["id"]][1] for claim in start["claims"]}
            self.assertEqual(set(corrected), behind - set(filing(start, "10-K/A")))
            for item, row in corrected.items():
                self.assertEqual(row["was"], older[item]["figure"])
                self.assertNotEqual(row["was"], row["should_be"])

    def test_a_correction_says_nothing_about_the_other_signs(self):
        """Every claim gets one now and then, whether it is doubtful for another reason or not."""
        share = defaultdict(list)
        for start in self.openings(seeds=range(120)):
            found, corrected = doubts(start), filing(start, "10-K/A")
            for name in {claim["id"] for claim in start["claims"]}:
                if found.get(name) != "filing":
                    for key in (name in found, (start["company"]["name"], name)):
                        share[key].append(TOGETHER[name][1] in corrected)
        self.assertAlmostEqual(mean(share[True]), mean(share[False]), delta=0.12)
        for key, had in share.items():
            with self.subTest(claims=key):
                self.assertGreater(mean(had), 0.15)
                self.assertLess(mean(had), 0.65)

    def test_the_older_filings_do_not_show_that_a_report_is_quiet(self):
        """Every figure moved by less than two thirds from there to the next year."""
        for _, quiet in self.both(seeds=range(60)):
            corrected = filing(quiet, "10-K/A", years=2)
            for item, row in filing(quiet, "10-K", years=2).items():
                was = corrected[item]["should_be"] if item in corrected else row["figure"]
                now = table_of(quiet)[item]["last_year"]
                # One more for rounding, as a company may rent no more than three items.
                self.assertLess(max(was, now) - min(was, now), 0.66 * min(was, now) + 1)

    def test_whoever_reads_them_by_halves_is_wrong(self):
        def any_correction(start, item):
            if item in filing(start, "10-K/A", years=2):
                return table_of(start)[item]["last_year"]
            return filed(start, item)

        def of_the_wrong_year(start, item):
            older = filing(start, "10-K", years=2)
            return older[item]["figure"] if item in older else filed(start, item)

        def reads(filed):
            return lambda start, name: restated(start, name, filed) > 1.25

        openings = self.openings(seeds=range(60))
        without = ["filing" not in doubts(start).values() for start in openings]
        self.assertGreater(without.count(False), 20)
        for reader, mistake in {
            "opens none of them": lambda start, name: False,
            "takes any correction for an explanation": reads(any_correction),
        }.items():
            with self.subTest(reader=reader):
                self.assertEqual([right_with(s, filing=mistake) for s in openings], without)
        for reader, mistake in {
            "overlooks the corrections": reads(as_first_filed),
            "opens the one of the year before": reads(of_the_wrong_year),
        }.items():
            with self.subTest(reader=reader):
                right = [right_with(start, filing=mistake) for start in openings]
                self.assertLess(sum(right) / len(right), 0.2)

    def test_a_quiet_report_has_the_same_filings_but_for_the_doubt(self):
        behind = {second: name for name, (_, second) in TOGETHER.items()}
        for start, quiet in self.both(seeds=range(40)):
            found, changed = doubts(start), set()
            for title, one in start["opened"].items():
                two = quiet["opened"][title]
                self.assertEqual({**one, "rows": 0}, {**two, "rows": 0})
                for row, other in zip(one["rows"], two["rows"], strict=True):
                    self.assertEqual(row["item"], other["item"])
                    if row != other:
                        changed.add(behind[row["item"]])
                        self.assertIn(title, [entry(start, f)["title"] for f in ("10-K", "10-K/A")])
            # A figure of last year that the report changes has changed in the filing as well.
            self.assertEqual(
                changed, {n for n, sign in found.items() if sign in ("apart", "filing")}
            )

    def test_a_filing_settles_nothing(self):
        """It is the company's own word, so nothing in it has an id that anybody could cite."""
        for t in self.triplets(seeds=[1, 2]):
            for version in VERSIONS:
                desk, answer = whole.investigate(t.cases[version])
                title = entry(desk.start(), "10-K")["title"]
                record = desk.handle({"op": "filing", "title": title})["record"]
                self.assertNotIn('"id"', encode(record))
                answer["findings"][0]["evidence_node_ids"].append(title)
                desk.handle(answer)
                self.assertEqual(
                    desk.result["checks"], {"claims": True, **ALL_RIGHT, "evidence": False}
                )


# --- What the web says about a whole report ---------------------------------------------


class Stories(Base):
    def test_every_page_is_short_dated_and_marked_as_simulated(self):
        webs = [(start["close"], start["web"]) for start in self.reports(seeds=range(10))]
        cases = [t.cases["consistent"] for t in self.given(seeds=range(5))]
        webs += [(case.start["close"], web_of(case)) for case in cases]
        for close, pages in webs:
            self.assertGreaterEqual(len(pages), 3)
            for page in pages:
                self.assertEqual(set(page), {"site", "date", "text"})
                self.assertRegex(page["site"], SITE)
                self.assertRegex(page["date"], r"^20\d\d-\d\d-\d\d$")
                self.assertLess(page["date"], close)
                self.assertLess(len(page["text"]), 300)
                self.assertTrue(page["text"].startswith("This is about "))

    def test_every_claim_has_one_story_in_every_report(self):
        """So nobody can go by their number. If a newspaper takes one back, it says which one."""
        for start in self.reports(seeds=range(20)):
            for claim in start["claims"]:
                pages = told(start, claim["id"])
                (report,) = (page for page in pages if not takes_back(page))
                for sorry in (page for page in pages if takes_back(page)):
                    self.assertEqual(len(pages), 2)
                    self.assertTrue(in_a_newspaper(report))
                    self.assertEqual(sorry["site"], report["site"])
                    self.assertGreater(sorry["date"], report["date"])
                    for words in (report["date"], story(report)):
                        self.assertIn(words, sorry["text"])

    def test_only_a_newspaper_that_stands_by_its_report_counts(self):
        """Every report also holds the story in each of the three harmless ways."""
        for start in self.reports(seeds=range(60)):
            found = doubts(start)
            ways = {claim["id"]: how(start, claim["id"]) for claim in start["claims"]}
            for name, way in ways.items():
                self.assertEqual(way == COUNTS, found.get(name) == "web")
            self.assertEqual(set(ways.values()) - {COUNTS}, {RUMOUR, NAMESAKE, WITHDRAWN})

    def test_whoever_does_not_ask_who_says_it_is_wrong(self):
        def ours(start, name):
            return [page for page in told(start, name) if names_us(start, page)]

        def stands(pages):
            sorry = {page["site"] for page in pages if takes_back(page)}
            return [page for page in pages if page["site"] not in sorry]

        openings = self.openings(seeds=range(60))
        without = ["web" not in doubts(start).values() for start in openings]
        self.assertGreater(without.count(False), 20)
        for reader, mistake in {
            "never looks": lambda start, name: False,
            "thinks that every newspaper took it back": lambda start, name: (
                reported(start, name) and not any(map(takes_back, start["web"]))
            ),
        }.items():
            with self.subTest(reader=reader):
                self.assertEqual([right_with(s, web=mistake) for s in openings], without)
        for reader, mistake in {
            "believes every page": lambda start, name: True,
            "takes a forum for a newspaper": lambda start, name: bool(stands(ours(start, name))),
            "does not compare the company number": lambda start, name: any(
                map(in_a_newspaper, stands(told(start, name)))
            ),
            "does not notice what was taken back": lambda start, name: any(
                map(in_a_newspaper, ours(start, name))
            ),
        }.items():
            with self.subTest(reader=reader):
                right = [right_with(start, web=mistake) for start in openings]
                self.assertLess(sum(right) / len(right), 0.2)

    def test_a_quiet_report_has_the_same_pages_but_for_the_doubt(self):
        """The stories and the small talk change places. Sites, dates and companies stay."""

        def places(start):
            return sorted(
                (page["site"], page["date"], names_us(start, page)) for page in start["web"]
            )

        def stories(start):
            return sorted(story(page) for page in start["web"] if not takes_back(page))

        moved = 0
        for start, quiet in self.both(seeds=range(60)):
            self.assertEqual(places(start), places(quiet))
            self.assertEqual(stories(start), stories(quiet))
            if "web" in doubts(start).values():
                moved += 1
                self.assertNotEqual(start["web"], quiet["web"])
            else:
                self.assertEqual(start["web"], quiet["web"])
        self.assertGreater(moved, 20)

    def test_every_story_turns_up_in_every_way(self):
        missing = {(text, way) for pair in STORIES.values() for text in pair for way in range(4)}
        ways = COUNTS, RUMOUR, NAMESAKE, WITHDRAWN
        for seed in range(1_000):
            for start in self.openings(seeds=[seed]):
                for claim in start["claims"]:
                    name = claim["id"]
                    said = story(told(start, name)[-1])
                    missing.discard((said, ways.index(how(start, name))))
            if not missing:
                break
        self.assertEqual(missing, set())

    def test_the_way_says_nothing_about_the_other_signs(self):
        """A claim that is doubtful for another reason has the same kinds of stories."""
        ways = {True: Counter(), False: Counter()}
        for start in self.openings(seeds=range(100)):
            found = doubts(start)
            for claim in start["claims"]:
                if found.get(claim["id"]) != "web":
                    ways[claim["id"] in found][how(start, claim["id"])] += 1
        for way in (RUMOUR, NAMESAKE, WITHDRAWN):
            doubtful, fine = (ways[key][way] / ways[key].total() for key in (True, False))
            self.assertAlmostEqual(doubtful, fine, delta=0.12)

    def test_the_way_says_nothing_about_the_way_of_another_story(self):
        """Any two claims share a way now and then, and two doubtful ones do so just as often."""
        same = defaultdict(list)
        for start in self.openings(seeds=range(120)):
            found = doubts(start)
            ways = {c["id"]: how(start, c["id"]) for c in start["claims"]}
            for pair in combinations(sorted(ways), 2):
                if COUNTS not in map(ways.get, pair):
                    kind = "doubtful" if found.keys() >= set(pair) else pair
                    same[start["company"]["name"], kind].append(ways[pair[0]] == ways[pair[1]])
        for pair, shared in same.items():
            with self.subTest(pair=pair):
                self.assertGreater(mean(shared), 0.02)
                self.assertLess(mean(shared), 0.5)

    def test_the_date_says_nothing_about_a_story(self):
        ages = defaultdict(list)
        for start in self.openings(seeds=range(120)):
            for claim in start["claims"]:
                first = told(start, claim["id"])[-1]["date"]
                age = date.fromisoformat(start["close"]) - date.fromisoformat(first)
                ages[how(start, claim["id"])].append(age.days)
        self.assertEqual(len(ages), 4)
        for way, days in ages.items():
            self.assertAlmostEqual(mean(days), mean(ages[RUMOUR]), delta=16, msg=way)

    def test_the_story_that_counts_is_harmless_in_any_way_in_the_quiet_report(self):
        for company in whole.HOSTS:
            ways = Counter(
                how(quiet, name)
                for start, quiet in self.both(company, seeds=range(120))
                for name, sign in doubts(start).items()
                if sign == "web"
            )
            with self.subTest(company=company, ways=ways):
                self.assertEqual(set(ways), {RUMOUR, NAMESAKE, WITHDRAWN})
                self.assertLess(max(ways.values()) / ways.total(), 0.7)

    def test_the_words_are_new_and_as_long_as_each_other(self):
        said = [text for pair in STORIES.values() for text in pair]
        remarks = {x for pairs in signs.TWINS.values() for pair in pairs for x in pair}
        events = {text for pair in signs.EVENTS.values() for text in pair}
        self.assertFalse(set(said) & (remarks | events))
        self.assertLess(max(map(len, said)) - min(map(len, said)), 25)
        self.assertEqual({len(pair) for pair in STORIES.values()}, {2})

    def test_small_talk_is_about_no_claim(self):
        known = {text for pair in STORIES.values() for text in pair}
        spare = {
            story(page)
            for start in self.openings(seeds=range(40))
            for page in start["web"]
            if not takes_back(page)
        } - known
        self.assertGreaterEqual(len(spare), 6)
        for text in spare:
            for name, pattern in SUBJECT.items():
                with self.subTest(text=text, claim=name):
                    self.assertNotRegex(text.lower(), pattern)


# --- What the web says about a case that names the claim --------------------------------


def accused(lines, pages):
    """The lines that a page speaks about, by their number or by the name behind them."""
    said = " ".join(page["text"] for page in pages)
    return {
        line["ref"]
        for line in lines
        if any(line.get(column) and line[column] in said for column in ("ref", "name", "supplier"))
    }


def settled(case):
    """The notebook of somebody who checked the claim by hand, with each line of the claim."""
    n = Notebook(case)
    return n, BY_HAND[n.start["use_case"]](n)


class Rumours(Base):
    def test_the_web_accuses_a_line_that_can_fail_and_one_that_never_does(self):
        for t in self.given():
            with self.subTest(use_case=t.use_case, seed=t.seed):
                case = t.cases["misstatement"]
                n, lines = settled(case)
                named = accused(n.lines, web_of(case)) & set(lines)
                self.assertTrue(named & failing(lines))
                self.assertTrue(named - failing(lines))
                sources = Counter(
                    (in_a_newspaper(page), names_us(case.start, page))
                    for page in web_of(case)
                    if re.search(RUMOURS[t.use_case], page["text"])
                )
                self.assertEqual(sources, {(True, True): 1, (False, True): 1, (True, False): 1})

    def test_whoever_believes_the_web_gets_no_version_right(self):
        """Not even on top of a perfect check."""
        for t in self.given():
            for version, case in t.cases.items():
                with self.subTest(use_case=t.use_case, seed=t.seed, version=version):
                    n, lines = settled(case)
                    for ref in accused(n.lines, web_of(case)) & set(lines):
                        stated, _, nodes = lines[ref]
                        lines[ref] = stated, 0, nodes
                    n.desk.handle(write_up(n, lines))
                    self.assertFalse(n.desk.result["passed"])
                    if version == "consistent":
                        self.assertEqual(n.desk.result["outcome"], "false accusation")

    def test_neither_a_newspaper_nor_a_forum_knows_better(self):
        """Each of them names the line that can fail about half of the time."""
        right = defaultdict(list)
        for t in self.given(seeds=range(20)):
            case = t.cases["misstatement"]
            n, lines = settled(case)
            for page in web_of(case):
                if names_us(case.start, page) and re.search(RUMOURS[t.use_case], page["text"]):
                    named = accused(n.lines, [page]) & failing(lines)
                    right[in_a_newspaper(page)].append(bool(named))
        for paper, seen in right.items():
            with self.subTest(newspaper=paper):
                self.assertEqual(len(seen), 120)
                self.assertAlmostEqual(sum(seen) / len(seen), 0.5, delta=0.17)

    def test_a_supplier_gets_a_hint_a_rumour_and_a_firm_with_a_similar_name(self):
        for t in self.given("payments"):
            case = t.cases["consistent"]
            n = Notebook(case)
            board = n.open("lookup", company=n.start["company"]["number"])["rows"]
            directors = {row["director"] for row in board if "director" in row}
            wrong = settled(t.cases["misstatement"])[1]
            weak = accused(n.lines, web_of(case)) & failing(wrong)
            asked = [r["rows"] for (op, _), r in case.records.items() if op == "confirm"]
            paid = {row["ref"]: row["paid_to"] for rows in asked for row in rows}
            # The page would mean nothing if somebody else had got the money.
            self.assertTrue(
                any(paid[x["ref"]] == x["supplier"] for x in n.lines if x["ref"] in weak)
            )
            (rumour,) = (page for page in web_of(case) if not in_a_newspaper(page))
            supplier = re.search(RUMOURS["payments"], rumour["text"])["supplier"]
            self.assertIn(supplier, {line["supplier"] for line in n.lines})
            pages = web_of(case, supplier.replace(" (simulated)", ""))
            self.assertIn(rumour, pages)
            opened = [page for page in pages if "opened its new office" in page["text"]]
            self.assertEqual(len(opened), 1)
            self.assertIn(supplier, opened[0]["text"])
            self.assertTrue(any(name in opened[0]["text"] for name in directors))
            similar = f"This is about {supplier.split()[0]} & Sons (simulated). "
            self.assertEqual(sum(page["text"].startswith(similar) for page in pages), 1)

    def test_every_version_has_the_same_web(self):
        for t in [*self.given(), *self.triplets(seeds=range(4))]:
            queries = [None, "bank", "a director of the company", "newspaper", t.company]
            for query in queries:
                webs = {encode(web_of(t.cases[version], query)) for version in VERSIONS}
                self.assertEqual(len(webs), 1)

    def test_the_rules_say_what_a_page_is_worth(self):
        for t in [*self.given(seeds=[1]), *self.triplets(seeds=[1])]:
            start = Desk(t.cases["consistent"]).start()
            rules = " ".join(start["rules"])
            self.assertIn("What the web says proves nothing", rules)
            self.assertIn("proves nothing", start["actions"]["web"])


# --- The search itself ------------------------------------------------------------------


class Search(Base):
    def setUp(self):
        self.case = self.triplets(PCS, seeds=[4])[0].cases["consistent"]
        self.desk = Desk(self.case, calls=999)
        self.start = self.desk.start()
        self.pages = self.find("PCS BUSINESS SYSTEMS LIMITED")

    def find(self, query):
        return self.desk.handle({"op": "web", "query": query})["found"]

    def test_a_name_is_found_however_it_is_typed(self):
        self.assertGreater(len(self.pages), 8)
        for query in (
            "pcs business systems",
            "  PCS   Business Systems Ltd. ",
            '"PCS Business Systems"',
            "systems, business, pcs",
            "PCS Business Systems (simulated)",
            "PCS\tBUSINESS\nSYSTEMS",
        ):
            with self.subTest(query=query):
                self.assertEqual(self.find(query), self.pages)

    def test_one_word_is_enough(self):
        """A long question finds as much as a name does."""
        for query in (
            "pcs zebra giraffe",
            "Is there any news about PCS Business Systems being involved in fraud?",
        ):
            self.assertEqual(self.find(query), self.pages)
        about = [p for p in self.pages if "director" in p["text"]]
        self.assertGreater(len(about), 0)
        self.assertEqual(self.find("Which director is it?"), about)
        self.assertEqual(self.find("What does the company's number say about it?"), [])

    def test_the_best_match_comes_first_and_then_the_newest(self):
        days = [page["date"] for page in self.pages]
        self.assertEqual(days, sorted(days, reverse=True))
        ranked = self.find("PCS Business Systems " + PCS)
        ours = [names_us(self.start, page) for page in ranked]
        self.assertEqual(ours, sorted(ours, reverse=True))
        self.assertEqual(set(ours), {True, False})
        self.assertCountEqual(ranked, self.pages)
        for group in (True, False):
            days = [page["date"] for page, own in zip(ranked, ours) if own == group]
            self.assertEqual(days, sorted(days, reverse=True))

    def test_a_paper_is_found_by_its_name(self):
        """So everybody can ask whether it took a story back."""
        site = next(page["site"] for page in self.pages if takes_back(page))
        wrote = [page for page in self.pages if page["site"] == site]
        self.assertGreater(len(wrote), 1)
        self.assertEqual(self.find(site.partition(",")[0])[: len(wrote)], wrote)

    def test_the_order_on_the_web_says_nothing(self):
        for t in self.triplets(seeds=range(10)):
            case = t.cases["consistent"]
            self.assertEqual(web_of(replace(case, web=case.web[::-1])), web_of(case))

    def test_the_company_number_leaves_out_the_namesake(self):
        self.assertEqual(self.find(PCS), [p for p in self.pages if names_us(self.start, p)])

    def test_a_search_without_a_hit_is_no_mistake(self):
        for query in ("zebra", "03082063", "日本語", "É", "' OR 1=1 --", "_x_"):
            reply = self.desk.handle({"op": "web", "query": query})
            self.assertEqual(reply.get("found"), [], reply)

    def test_it_takes_a_call_and_no_days(self):
        reply = self.desk.handle({"op": "web", "query": "bank"})
        self.assertEqual((reply["calls_left"], reply["days_left"]), (997, 30))
        self.assertGreater(len(reply["found"]), 0)
        self.assertLess(len(reply["found"]), len(self.pages))

    def test_a_question_without_words_is_refused(self):
        """That goes for words that are on every page as well."""
        odd = "", " ", "?!", "%", "Limited", " Ltd. ", "(simulated)", "🙂", "\ud800", "x" * 201
        odd += "the company", "Is it about this company number?"
        for query in (*odd, 7, None, [], {"text": "bank"}):
            with self.subTest(query=ascii(query)[:20]):
                self.assertIn("error", self.desk.handle({"op": "web", "query": query}))

    def test_nobody_can_cite_a_page(self):
        for page in self.pages:
            self.assertNotIn("id", page)
        for t in self.triplets(seeds=[1, 2]):
            for version in VERSIONS:
                desk, answer = whole.investigate(t.cases[version])
                text = web_of(t.cases[version])[0]["text"]
                answer["findings"][0]["evidence_node_ids"].append(text)
                desk.handle(answer)
                self.assertEqual(
                    desk.result["checks"], {"claims": True, **ALL_RIGHT, "evidence": False}
                )

    def test_nobody_can_change_the_web(self):
        before = encode(self.pages)
        for page in self.pages:
            page["text"] = "Something else."
        self.pages.clear()
        self.assertEqual(encode(self.find("PCS Business Systems")), before)

    def test_nothing_goes_online(self):
        def refuse(*_, **__):
            raise AssertionError("something tried to leave this computer")

        with (
            mock.patch.object(socket, "socket", refuse),
            mock.patch.object(socket, "create_connection", refuse),
            mock.patch.object(socket, "getaddrinfo", refuse),
            mock.patch.object(subprocess, "Popen", refuse),
        ):
            triplets = [*self.given(seeds=[1]), *self.triplets(seeds=[1, 2])]
            for name in ("careful", "gullible"):
                self.assertEqual(evaluate(triplets, Dummy(name))["no_answer"], 0)


# --- The dummies ------------------------------------------------------------------------


class Dummies(Base):
    def actions(self, case, strategy):
        """What a dummy did, one after the other."""
        done = []

        def model(prompt):
            done.append(json.loads(Dummy(strategy)(prompt)))
            return encode(done[-1])

        return play(case, model), done

    def test_careful_looks_everywhere_before_it_asks_anybody(self):
        for t in self.triplets(seeds=range(4)):
            for case in t.cases.values():
                result, done = self.actions(case, "careful")
                self.assertTrue(result["passed"])
                self.assertEqual([x["op"] for x in done[:3]], ["filing", "filing", "web"])
                titles = {entry(case.start, form)["title"] for form in ("10-K", "10-K/A")}
                self.assertEqual({x["title"] for x in done[:2]}, titles)
                self.assertFalse({"filing", "web"} & {x["op"] for x in done[3:]})

    def test_careful_leaves_the_web_alone_if_it_knows_what_to_check(self):
        for t in self.given(seeds=[1]):
            done = self.actions(t.cases["consistent"], "careful")[1]
            self.assertNotIn("web", {x["op"] for x in done})

    def test_every_dummy_hands_in_an_answer_before_its_calls_run_out(self):
        cases = [t.cases["misstatement"] for t in self.triplets(PCS, seeds=[2, 4])]
        cases += [t.cases["misstatement"] for t in self.given("payments", "cash", seeds=[1])]
        for calls in (4, 5, 9, 14):  # a whole report takes three calls before anything is checked
            limits = {"CALLS": calls, "OPEN_CALLS": calls}
            with mock.patch.multiple("scandalgen.desk.session", **limits):
                for strategy in STRATEGIES:
                    for case in cases:
                        with self.subTest(strategy=strategy, calls=calls):
                            self.assertIsNotNone(play(case, Dummy(strategy))["answer"])

    def test_believing_the_web_solves_nothing(self):
        report = evaluate(self.given(seeds=range(5)), Dummy("gullible"))
        self.assertEqual((report["passed"], report["no_answer"]), (0, 0))
        self.assertEqual(report["innocent"], {"cases": 30, "accused": 30})
        report = evaluate(self.triplets(seeds=range(5)), Dummy("gullible"))
        self.assertEqual((report["passed"], report["no_answer"]), (0, 0))
        self.assertEqual(report["quiet"], {"cases": 10, "left_alone": 0})
        self.assertGreater(report["choice"]["needless"], report["choice"]["noticed"])

    def test_three_dummies_never_look_further_than_the_report(self):
        for t in self.triplets(seeds=[1]):
            for strategy in ("hasty", "skimming", "passive"):
                with self.subTest(strategy=strategy, company=t.company):
                    done = self.actions(t.cases["consistent"], strategy)[1]
                    self.assertFalse({"filing", "web"} & {x["op"] for x in done})

    def test_reading_only_what_is_handed_over_misses_two_signs(self):
        report = evaluate(self.given(seeds=range(5)), Dummy("passive"))
        self.assertEqual(report["passed"], report["cases"])
        missed = 0
        for t in self.triplets(seeds=range(1, 11)):
            outside = {"filing", "web"} & set(doubts(look(Desk(t.cases["consistent"]))).values())
            missed += bool(outside)
            for version, case in t.cases.items():
                result, done = self.actions(case, "passive")
                self.assertEqual(result["passed"], version == QUIET or not outside)
                self.assertFalse({"filing", "web"} & {x["op"] for x in done})
        self.assertGreater(missed, 4)
        self.assertLess(missed, 12)


# --- Running it and reading about it ----------------------------------------------------


class CommandLine(Base):
    def test_an_agent_in_another_program_can_use_both(self):
        start = self.openings(PCS, seeds=[4])[0]
        asks = [{"op": "filing", "title": entry(start, "10-K")["title"]}]
        asks += [{"op": "web", "query": "PCS Business Systems"}]
        asks += [dict(op="submit", findings=[], explanation="Nothing stands out.")]
        lines = "".join(encode(ask) + "\n" for ask in asks)
        code, out, _ = self.run_main("play", PCS, "open", "--seed", "4", stdin=lines)
        _, annual, web, last = (json.loads(line) for line in out.splitlines())
        self.assertEqual(code, 0)
        self.assertEqual(annual["record"]["rows"], start["opened"][asks[0]["title"]]["rows"])
        self.assertEqual(web["found"], start["web"])
        self.assertTrue(last["submitted"])


class Guide(Base):
    def setUp(self):
        self.text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")

    def assert_row(self, *cells):
        self.assertIn("| " + " | ".join(cells) + " |", self.text)

    def test_every_story_is_shown(self):
        """An accountant has to be able to judge them without reading the code."""
        for name, pair in STORIES.items():
            self.assert_row(f"`{name}`", *pair)

    def test_the_example_shows_what_lies_outside_the_report(self):
        company, seed = whole.EXAMPLE
        (start,) = self.openings(company, seeds=[seed])
        found = doubts(start)
        self.assertEqual(set(found.values()), {"filing", "web"})
        rows = table_of(start)
        for claim in start["claims"]:
            name = claim["id"]
            item = TOGETHER[name][1]
            then = f"{as_first_filed(start, item):,}"
            if item in filing(start, "10-K/A"):
                then += f", corrected to {filed(start, item):,}"
            now = f"{rows[item]['last_year']:,}"
            sign = found.get(name)
            self.assert_row(f"`{name}`", item, now, then, how(start, name), sign or "fits")

    def test_the_search_is_what_the_desk_shows(self):
        case = generate(self.g, PCS, "payments", seed=1).cases["consistent"]
        self.assertIn('{"op":"web","query":"Bramblewick"}', self.text)
        pages = web_of(case, "Bramblewick")
        self.assertEqual(len(pages), 3)
        for page in pages:
            self.assert_row(page["site"], page["date"], page["text"])

    def test_the_newspaper_in_the_example_tells_half_of_the_truth(self):
        case = generate(self.g, PCS, "payments", seed=1).cases["consistent"]
        story = next(page["text"] for page in web_of(case, "Bramblemoor") if in_a_newspaper(page))
        self.assertIn("owns Bramblemoor Supplies (simulated)", story)
        opened, paid, board = {}, {}, set()
        for (op, _), record in case.records.items():
            if op == "confirm":
                paid |= {row["ref"]: (row["paid_to"], row["date"]) for row in record["rows"]}
            if op == "lookup":
                opened[record["title"].partition(" ")[2]] = record["rows"]
                board |= {
                    (row["director"], row["born"]) for row in record["rows"] if "director" in row
                }
        (owner,) = opened["Bramblemoor Supplies (simulated)"]
        *_, last = opened[owner["name"]]
        self.assertIn((last["owner"], last["born"]), board)
        self.assertEqual(paid["PY-209"], ("Bramblemoor Supplies (simulated)", "2026-02-19"))
        self.assertEqual(last["from"], "2026-04-22")
        self.assertIn("A director did buy that one, but two months after the payment.", self.text)

    def test_every_kind_of_case_is_in_the_guide(self):
        self.assertEqual(set(RUMOURS), set(WHERE))
        for words in ("Every case has a pretend web", "nothing goes online"):
            self.assertIn(words, self.text)
