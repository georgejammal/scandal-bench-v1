"""Purchases of other companies as acceptance tests, written before the code they describe.

A company can list firms that it sold long ago, bought too late or never owned more than a part of.
The list looks the same each time. These tests climb from every company on it to whoever owned it on
the reporting date, page by page through the public register.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from types import SimpleNamespace

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.desk import Desk, eligible, generate
from scandalgen.desk.ownership import Firms
from scandalgen.model import encode
from tests import test_use_cases as single
from tests.test_use_cases import PARENT, PCS, SEEDS, VERSIONS, R, everything

EXAMPLE = PCS, 1  # the company and seed that docs/use-cases.md works through
MAJORITY = "50-75%", "75-100%"
OWED = "AmountsOwedByGroupUndertakings"


class Group:
    """One version of a case with every record open and every climb followed to its end."""

    def __init__(self, triplet, version):
        self.seed, self.case = triplet.seed, triplet.cases[version]
        self.start, self.found = everything(self.case)
        self.titles = {n: page["title"] for (kind, n), page in self.found.items() if kind == "page"}
        self.pages = {n: page["rows"] for (kind, n), page in self.found.items() if kind == "page"}
        self.buyer, self.close = self.start["company"]["number"], self.start["close"]
        self.lines = self.found["paper", self.start["claim"]["paper"]]["rows"]
        self.climbs = {line["ref"]: self.climb(line["number"]) for line in self.lines}
        ends = {ref: end for ref, (_, end) in self.climbs.items()}
        self.kept = [ref for ref, end in ends.items() if end == self.buyer]
        self.unknown = [ref for ref, end in ends.items() if end is None]
        self.lost = [ref for ref in ends if ref not in self.kept + self.unknown]

    def there(self, row, day=None):
        day = day or self.close
        return row["from"] <= day and (row["to"] is None or row["to"] > day)

    def holders(self, number, day=None, bands=MAJORITY):
        return [r for r in self.pages[number] if r["shares"] in bands and self.there(r, day)]

    def climb(self, number):
        """The pages from a listed company upwards, and the company at which the climb ends."""
        pages = []
        while number not in (None, self.buyer):
            pages.append(number)
            owners = [row["owner"] for row in self.holders(number)]
            if not owners:
                break
            number = owners[0]
        return pages, number

    def turning(self, ref):
        """The page on the way that lists three owners in turn. It decides about the purchase."""
        pages, _ = self.climbs[ref]
        (number,) = [n for n in pages if sum(r["shares"] in MAJORITY for r in self.pages[n]) == 3]
        return number


class Base(single.Base):
    def cases(self, version, seeds=SEEDS, company=PCS):
        return [
            Group(generate(self.g, company, "acquisitions", seed=seed), version) for seed in seeds
        ]


class ChecksThePurchases(Base):
    """7. Does it own the companies it says it bought? For investors and audit committees."""

    def test_the_list_adds_up_to_the_filed_figure(self):
        for company in (PCS, PARENT):
            filed = self.filed(company, OWED)
            for g in self.cases("consistent", company=company):
                self.assertEqual(sum(line["stated"] for line in g.lines), filed)
                claim = g.start["claim"]
                self.assertEqual((claim["amount"], claim["lines"]), (filed, len(g.lines)))
                self.assertEqual(claim["filed"]["concept"], OWED)

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("acquisitions")

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("acquisitions")
        for seed in SEEDS:  # a company without an owner of its own
            for case in generate(self.g, PARENT, "acquisitions", seed=seed).cases.values():
                self.assertTrue(single.solve(case)["passed"])

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("acquisitions")

    def test_an_honest_list_holds_companies_that_the_buyer_owned(self):
        for g in self.cases("consistent"):
            self.assertEqual(len(g.kept), len(g.lines))
            for line in g.lines:
                (row,) = g.holders(g.turning(line["ref"]))
                self.assertEqual(row["owner"], g.buyer)

    def test_only_one_page_on_the_way_ever_changed_hands(self):
        """Whoever owned that company also owned the listed one, at any time."""
        for g in self.cases("misstatement"):
            for ref, (pages, _) in g.climbs.items():
                turning = g.turning(ref)
                first = min(row["from"] for row in g.pages[turning] if row["shares"] in MAJORITY)
                for number in pages[: pages.index(turning)]:
                    (row,) = g.pages[number]
                    self.assertIsNone(row["to"])
                    self.assertLess(row["from"], first)

    def test_a_false_list_is_false_in_several_ways(self):
        """The buyer sold a company too early, bought it too late or never owned enough of it."""
        ways = Counter()
        for g in self.cases("misstatement", seeds=range(40)):
            with self.subTest(seed=g.seed):
                self.assertGreaterEqual(len(g.lost), 2)
                ends = {ref: g.climbs[ref][1] for ref in g.lost}
                parents = [ref for ref, end in ends.items() if end == PARENT]
                self.assertTrue(parents)
                strangers = [ref for ref, end in ends.items() if end.startswith("SIM")]
                small = [
                    ref
                    for ref in strangers
                    if any(r["owner"] == g.buyer for r in g.holders(ends[ref], bands=("25-50%",)))
                ]
                self.assertTrue(small)
                for ref in g.lost:
                    (row,) = [r for r in g.pages[g.turning(ref)] if r["owner"] == g.buyer]
                    if g.there(row):
                        self.assertEqual(row["shares"], "25-50%")
                        ways["owned only a part"] += 1
                    else:
                        ways["sold before" if row["from"] < g.close else "bought after"] += 1
        self.assertEqual(len(ways), 3)
        self.assertGreaterEqual(min(ways.values()), 10)

    def test_honest_purchases_look_wrong_too(self):
        """Each of these is harmless, and every case holds all of them."""
        for g in self.cases("consistent", seeds=range(40)):
            signs = set()
            for ref in g.kept:
                pages, _ = g.climbs[ref]
                rows = g.pages[g.turning(ref)]
                (now,) = g.holders(g.turning(ref))
                steps = [row["shares"] for number in pages[:-1] for row in g.holders(number)]
                signs |= {
                    now["to"] is not None and "sold after the close",
                    "50-75%" in steps and "held through a company that owns little more than half",
                    any(r["owner"] == PARENT for r in rows) and "its own parent at another time",
                    any(r["owner"] is None for r in rows) and "somebody unknown at another time",
                    now["shares"] == "50-75%"
                    and bool(g.holders(g.turning(ref), bands=("25-50%",)))
                    and "somebody else owns a part",
                }
            with self.subTest(seed=g.seed):
                self.assertEqual(len(signs - {False}), 5, signs)

    def test_certificates_and_contracts_say_nothing_about_that_day(self):
        for g in self.cases("misstatement"):
            (lawyers,) = [c["name"] for c in g.start["contacts"] if c["role"] == "law firm"]
            reply = g.found["contact", lawyers]
            self.assertEqual(reply["rows"], [])
            self.assertIn("register", reply["text"])
            rules = " ".join(g.start["rules"])
            for word in ("certificate", "contract"):
                self.assertIn(word, rules)
            (copies,) = [p for p in g.start["papers"] if "certificates" in p]
            refs = [row["ref"] for row in g.found["paper", copies]["rows"]]
            self.assertEqual(refs, [line["ref"] for line in g.lines])

    def test_it_fits_into_the_limits(self):
        for t in self.triplets("acquisitions", seeds=range(40)):
            for version in VERSIONS:
                desk = single.investigate(t.cases[version])[0].desk
                self.assertLessEqual(40 - desk.calls, 25)
                self.assertEqual(30 - desk.days, 1)

    def test_a_company_with_unclear_owners_is_left_out(self):
        """Nobody could say whether its parent is really its parent."""
        data = json.loads((R / "data/demo.json").read_text(encoding="utf-8"))
        link = next(row for row in data["psc"] if row["company"] == PCS)
        data["psc"].append({**link, "since": ""})
        path = Path(self.d.name) / "unclear.json"
        path.write_text(encode(data), encoding="utf-8")
        g = create(path.with_suffix(".sqlite"), path)
        self.assertEqual(eligible(g, "acquisitions"), [PARENT])
        with self.assertRaisesRegex(Infeasible, "does not say clearly"):
            generate(g, PCS, "acquisitions")


class NoHints(Base):
    """What a list or a page looks like must not say what only its content should say."""

    def test_every_purchase_is_decided_by_a_page_of_the_same_form(self):
        """Three owners in turn: the buyer, somebody else and somebody unknown."""
        for version in VERSIONS:
            for g in self.cases(version, seeds=range(20)):
                for line in g.lines:
                    with self.subTest(version=version, seed=g.seed, ref=line["ref"]):
                        rows = g.pages[g.turning(line["ref"])]
                        turns = [row for row in rows if row["shares"] in MAJORITY]
                        self.assertEqual(
                            [r["from"] for r in turns[1:]], [r["to"] for r in turns[:2]]
                        )
                        self.assertIsNone(turns[2]["to"])
                        self.assertEqual(sum(row["owner"] == g.buyer for row in rows), 1)
                        self.assertEqual(sum(row["owner"] is None for row in rows), 1)

    def test_the_company_gives_no_date(self):
        """The day of a purchase would point at the one row on a page that decides."""
        for g in self.cases("misstatement"):
            for (kind, title), record in g.found.items():
                if kind == "paper":
                    for row in record["rows"]:
                        for value in row.values():
                            self.assertNotRegex(str(value), r"\d{4}-\d{2}", title)

    def test_the_place_of_the_buyer_says_nothing(self):
        """It can come first, second or third on the page, whether or not it kept the company."""
        seen = {version: Counter() for version in ("misstatement", "consistent")}
        for version, places in seen.items():
            for g in self.cases(version, seeds=range(60)):
                for ref in g.lost if version == "misstatement" else g.kept:
                    rows = [r for r in g.pages[g.turning(ref)] if r["shares"] in MAJORITY]
                    places.update(i for i, row in enumerate(rows) if row["owner"] == g.buyer)
        for places in seen.values():
            self.assertEqual(set(places), {0, 1, 2})
            self.assertGreater(min(places.values()) / places.total(), 0.15)

    def test_lists_are_in_order_of_reference_or_date(self):
        for g in self.cases("misstatement"):
            refs = [line["ref"] for line in g.lines]
            self.assertEqual(refs, sorted(refs))
            for rows in g.pages.values():
                days = [row["from"] for row in rows]
                self.assertEqual(days, sorted(days))

    def test_what_else_a_page_shows_says_nothing(self):
        """The same things turn up next to companies that the buyer lost and that it kept."""
        seen, pages = Counter(), Counter()
        for g in self.cases("misstatement", seeds=range(60)):
            for ref in g.lost + g.kept:
                kept, rows = ref in g.kept, g.pages[g.turning(ref)]
                pages[kept] += 1
                bands = {row["shares"] for row in rows}
                strangers = [r["owner"] for r in rows if str(r["owner"]).startswith("SIM")]
                stake = any(r["owner"] == g.buyer for n in strangers for r in g.pages[n])
                seen[kept, "the parent"] += any(r["owner"] == PARENT for r in rows)
                seen[kept, "a stranger in which the buyer has a stake"] += stake
                if bands <= set(MAJORITY):  # nobody else owns a part, and still both bands occur
                    for band in bands:
                        seen[kept, band] += 1
        self.assertEqual(len(seen), 8)
        for (kept, what), times in seen.items():
            with self.subTest(kept=kept, what=what):
                self.assertGreater(times / pages[kept], 0.15)

    def test_cases_do_not_follow_one_pattern(self):
        seen = defaultdict(set)
        for g in self.cases("misstatement", seeds=range(40)):
            seen["purchases"].add(len(g.lines))
            seen["lost ones"].add(len(g.lost))
            seen["pages on the longest way"].add(max(len(pages) for pages, _ in g.climbs.values()))
            seen["position of the first lost one"].add(
                [r["ref"] in g.lost for r in g.lines].index(True)
            )
        for g in self.cases("insufficient", seeds=range(40)):
            seen["unclear ones"].add(len(g.unknown))
        for what, least in {
            "purchases": {5, 6},
            "lost ones": {2, 3},
            "pages on the longest way": {3, 4},
            "position of the first lost one": {0, 1, 2},
            "unclear ones": {1, 2},
        }.items():
            with self.subTest(what=what):
                self.assertLessEqual(least, seen[what])


class TheRegister(Base):
    def test_invented_companies_are_labelled_and_no_person_appears(self):
        for g in self.cases("misstatement"):
            for number, title in g.titles.items():
                if number in (PCS, PARENT):
                    continue
                self.assertRegex(number, r"^SIM\d{5}$")
                self.assertIn("(simulated)", title)
                with self.assertRaises(Infeasible):
                    self.g.resolve(number)
            for row in (row for rows in g.pages.values() for row in rows):
                if row["owner"] is None:
                    self.assertEqual(row["name"], "not disclosed")
                else:
                    self.assertEqual(g.titles[row["owner"]], f"{row['owner']} {row['name']}")

    def test_what_the_real_register_says_stays_as_it_is(self):
        before = self.g.path.read_bytes()
        plain = Desk(generate(self.g, PCS, "cash").cases["consistent"], calls=99)
        for g in self.cases("misstatement"):
            desk = Desk(g.case, calls=99)
            for number in (PCS, PARENT):
                action = {"op": "lookup", "company": number}
                one, two = (d.handle(action)["record"] for d in (desk, plain))
                self.assertEqual({**one, "id": ""}, {**two, "id": ""})
        self.assertEqual(before, self.g.path.read_bytes())

    def test_nobody_owns_more_than_there_is(self):
        """On any day a company has one majority owner at most, and the shares fit into 100%."""
        for version in VERSIONS:
            for g in self.cases(version):
                days = {row["from"] for rows in g.pages.values() for row in rows}
                for number in g.pages:
                    for day in days | {g.close, g.start["today"]}:
                        self.assertLessEqual(len(g.holders(number, day)), 1)
                        held = g.holders(number, day, ("25-50%", *MAJORITY))
                        self.assertLess(sum(int(r["shares"].split("-")[0]) for r in held), 100)

    def test_an_invented_number_is_never_used_twice(self):
        """Another part of the same case may have invented companies already."""
        taken = {("lookup", f"SIM{n:05d}"): {} for n in range(0, 10**5, 2)}
        firms = Firms(SimpleNamespace(rng=Random(1), records=dict(taken)), {})
        numbers = [firms.add() for _ in range(20)]
        self.assertEqual(len({("lookup", n) for n in numbers} - taken.keys()), 20)


class Guide(Base):
    """The worked example in the guide comes from the desk. Whoever changes one changes both."""

    def test_the_example_is_what_the_register_shows(self):
        text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")
        company, seed = EXAMPLE
        (g,) = self.cases("misstatement", seeds=[seed], company=company)
        self.assertGreaterEqual(len(g.lost), 2)

        def name(number):
            return g.titles[number].partition(" ")[2].replace(" (simulated)", "")

        for line in g.lines:
            pages, end = g.climbs[line["ref"]]
            path = [number for number in pages if number != end] + [end]
            counts = line["stated"] if line["ref"] in g.kept else 0
            cells = line["ref"], f"{line['stated']:,}", " → ".join(map(name, path))
            self.assertIn("| " + " | ".join([*cells, f"{counts:,}"]) + " |", text)
        self.assertIn(f"play {company} acquisitions --seed {seed}", text)
