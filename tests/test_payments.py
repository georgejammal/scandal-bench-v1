"""People, addresses and payments as acceptance tests, written before the code they describe.

A director may secretly own a company that gets the money. No single record says so. These tests
follow each payment by hand, to the company that got it, to the people behind that company and
back to the board.
"""

import json
import re
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.desk import Desk, generate
from scandalgen.model import encode
from tests import test_use_cases as single
from tests.test_use_cases import GOEDHUIS, PCS, SEEDS, VERSIONS, WJR, R, everything

PARENT = "06457092"  # the real owner of PCS
FIRM, OWNER = "PCS BUSINESS SYSTEMS LIMITED", "PCS BUSINESS SYSTEMS HOLDINGS LIMITED"
EXAMPLE = PCS, 1  # the company and seed that docs/use-cases.md works through
MAJORITY = "50-75%", "75-100%"
INVENTED = re.compile(r"^\d{1,3} [A-Z][A-Za-z' ]+, (Sampleford|Mockbury|Testwick|Fableton)$")


def there(row, day):
    """Whether a director served or an owner held the shares on this day."""
    return row["from"] <= day and (row["to"] is None or row["to"] > day)


def name_of(page):
    return page["title"].partition(" ")[2]


def bare(name):
    return name.replace(" (simulated)", "")


def person_in(row):
    """The person that a row of a register page is about, if it is about one."""
    return (row.get("director") or row["owner"], row["born"]) if row.get("born") else None


class Trail(NamedTuple):
    """One payment and where it leads."""

    line: dict  # on the company's list
    payment: dict  # in the payment service's reply
    pages: list  # register numbers, from the company that got the money up to the last one
    owner: tuple | None  # name and month of birth of the person at the top, if disclosed

    @property
    def elsewhere(self):
        """The money went to another company than the supplier on the list."""
        return self.payment["paid_to"] not in (self.line["supplier"], "not available")


class Money:
    """One version of a case with every record open and every payment followed to its end."""

    def __init__(self, triplet, version):
        self.seed, self.case = triplet.seed, triplet.cases[version]
        self.start, self.found = everything(self.case)
        self.pages = {name: page for (kind, name), page in self.found.items() if kind == "page"}
        self.places = {(name_of(p), p.get("address")): number for number, p in self.pages.items()}
        self.number = self.start["company"]["number"]
        self.board = [row for row in self.pages[self.number]["rows"] if "director" in row]
        lines = self.found["paper", self.start["claim"]["paper"]]["rows"]
        self.paid, self.returned = (
            [self.follow(line) for line in lines if line["status"] == status]
            for status in ("paid", "returned")
        )

    def follow(self, line):
        rows = self.found["contact", line["through"]]["rows"]
        payment = next(row for row in rows if row["ref"] == line["ref"])
        pages, owner = [], None
        number = self.places.get((payment["paid_to"], payment["address"]))
        while number:
            pages.append(number)
            (row,) = self.holders(number, payment["date"], MAJORITY)
            number, owner = (None, person_in(row)) if "born" in row else (row["owner"], None)
        return Trail(line, payment, pages, owner)

    def holders(self, number, day, bands):
        rows = self.pages[number]["rows"]
        return [row for row in rows if row.get("shares") in bands and there(row, day)]

    def in_office(self, person, day):
        return any(person_in(row) == person and there(row, day) for row in self.board)

    def guilty(self, trail):
        return self.in_office(trail.owner, trail.payment["date"])

    def search(self, name):
        return Desk(self.case).handle({"op": "search", "name": name})["found"]


class Base(single.Base):
    def cases(self, version, seeds=SEEDS):
        return [Money(t, version) for t in self.triplets("payments", seeds=seeds)]


# --- The sixth use case -----------------------------------------------------------------


class FollowsTheMoney(Base):
    """6. Did the money go to a director's own company? For audit committees and examiners."""

    def test_payments_add_up_to_the_filed_figure(self):
        seen = set()
        for company in (PCS, GOEDHUIS):
            for seed in SEEDS:
                case = generate(self.g, company, "payments", seed=seed).cases["consistent"]
                n = single.Notebook(case)
                concept = n.start["claim"]["filed"]["concept"]
                seen.add((company, concept))
                paid = [line["stated"] for line in n.lines if line["status"] == "paid"]
                self.assertEqual(sum(paid), self.filed(company, concept))
                self.assertEqual(n.start["claim"]["amount"], sum(paid))
                self.assertEqual(n.start["claim"]["lines"], len(paid))
                self.assertEqual(sum(line["stated"] for line in n.lines), sum(paid))
        assets, stock = "PropertyPlantEquipment", "TotalInventories"
        self.assertEqual(seen, {(PCS, assets), (GOEDHUIS, assets), (GOEDHUIS, stock)})

    def test_company_papers_hide_the_problem(self):
        self.assert_company_papers_identical("payments")

    def test_solved_from_visible_records(self):
        self.assert_solved_by_hand("payments")
        for seed in SEEDS:
            for case in generate(self.g, GOEDHUIS, "payments", seed=seed).cases.values():
                self.assertTrue(single.solve(case)["passed"])

    def test_trusting_the_company_misses_it(self):
        self.assert_trusting_the_company_misses_it("payments")

    def test_no_single_record_shows_the_link(self):
        """The payment, the company that got it, its owner and the board are in four places."""
        for m in self.cases("misstatement"):
            with self.subTest(seed=m.seed):
                fails = [trail for trail in m.paid if m.guilty(trail)]
                self.assertGreaterEqual(len(fails), 2)
                for trail in fails:
                    reply = encode(m.found["contact", trail.line["through"]])
                    self.assertNotIn(trail.owner[0], reply)
                    self.assertNotIn(trail.payment["paid_to"], encode(m.pages[m.number]))
                    for number in trail.pages:
                        self.assertNotIn(trail.line["ref"], encode(m.pages[number]))

    def test_a_director_hides_in_two_ways(self):
        """Behind another company, and behind a name that an honest company has as well."""
        for m in self.cases("misstatement"):
            with self.subTest(seed=m.seed):
                fails = [trail for trail in m.paid if m.guilty(trail)]
                behind = [x for x in fails if x.owner[0] not in encode(m.pages[x.pages[0]])]
                self.assertTrue(behind)
                names = Counter(map(name_of, m.pages.values()))
                doubles = [x for x in fails if names[x.payment["paid_to"]] == 2]
                self.assertTrue(doubles)
                self.assertTrue(all(trail.elsewhere for trail in doubles))

    def test_honest_payments_look_guilty_too(self):
        """Each of these is harmless, and every case holds all of them."""
        for m in self.cases("consistent", seeds=range(40)):
            board = set(map(person_in, m.board))
            homes = {row["address"] for row in m.board}
            signs = set()
            for trail in m.paid:
                self.assertFalse(m.guilty(trail))
                day = trail.payment["date"]
                small, later = (
                    {person_in(row) for n in trail.pages for row in m.holders(n, when, bands)}
                    for when, bands in ((day, ["25-50%"]), (m.start["close"], MAJORITY))
                )
                signs |= {
                    trail.owner in board and "a director at another time",
                    trail.owner not in board
                    and trail.owner[0] in {name for name, _ in board}
                    and "a namesake of a director",
                    m.pages[trail.pages[0]]["address"] in homes and "a director's address",
                    any(m.in_office(x, day) for x in small) and "a director with a small stake",
                    any(m.in_office(x, day) for x in later) and "a director who bought it later",
                    trail.elsewhere and "a payment to someone else",
                }
            signs.add(any(map(m.guilty, m.returned)) and "a payment that came back")
            with self.subTest(seed=m.seed):
                self.assertEqual(len(signs - {False}), 7, signs)

    def test_the_gap_can_be_in_the_payment_or_in_the_ownership(self):
        seen = Counter()
        for m in self.cases("insufficient", seeds=range(30)):
            gaps = [trail for trail in m.paid if trail.owner is None]
            self.assertIn(len(gaps), (1, 2))
            seen.update(trail.payment["paid_to"] == "not available" for trail in gaps)
        self.assertGreaterEqual(min(seen[True], seen[False]), 8)

    def test_only_a_search_leads_from_the_payment_to_the_register(self):
        """Papers and replies give names and addresses, as real ones do, and no numbers."""
        for m in self.cases("misstatement"):
            for (kind, _), record in m.found.items():
                if kind != "page":
                    self.assertNotIn("SIM", encode(record))

    def test_it_fits_into_the_limits(self):
        for t in self.triplets("payments", seeds=range(20)):
            for version in VERSIONS:
                desk = single.investigate(t.cases[version])[0].desk
                self.assertLessEqual(40 - desk.calls, 30)
                self.assertEqual(30 - desk.days, 11)


class People(Base):
    """Directors, owners and addresses are made up. The register leaves real people out."""

    def test_everyone_is_marked_as_simulated(self):
        for m in self.cases("misstatement"):
            self.assertGreaterEqual(len(m.board), 3)
            for (kind, number), record in m.found.items():
                if kind == "page" and number.startswith("SIM"):
                    self.assertTrue(record["title"].endswith(" (simulated)"))
                    self.assertRegex(record["address"], INVENTED)
                for row in record["rows"]:
                    person = row.get("director") or ("born" in row and row["owner"]) or None
                    if person and person != "not disclosed":
                        self.assertRegex(person, r"^[A-Z]\. [A-Z][a-z]+ \(simulated\)$")
                    if row.get("born"):  # a month, as on the real register, and never a day
                        self.assertRegex(row["born"], r"^19\d\d-(0[1-9]|1[0-2])$")
                    if row.get("address"):
                        self.assertRegex(row["address"], INVENTED)
                    for name in (row.get("supplier"), row.get("paid_to")):
                        if name and name != "not available":
                            self.assertTrue(name.endswith(" (simulated)"), name)

    def test_only_the_company_under_check_gets_directors(self):
        """What the real register says about owners stays as it is, on every page."""
        before = self.g.path.read_bytes()
        real = Desk(generate(self.g, WJR, "cash").cases["consistent"], calls=99)
        for t in self.triplets("payments"):
            desk = Desk(t.cases["misstatement"], calls=99)
            for number in (PCS, PARENT, GOEDHUIS):
                action = {"op": "lookup", "company": number}
                shown, plain = (d.handle(action)["record"] for d in (desk, real))
                owners = [row for row in shown["rows"] if "director" not in row]
                self.assertEqual(owners, plain["rows"])
                if number == PCS:
                    self.assertTrue(shown["text"].startswith(plain["text"]))
                    self.assertIn("invented", shown["text"])
                else:
                    self.assertEqual({**shown, "id": ""}, {**plain, "id": ""})
        self.assertEqual(before, self.g.path.read_bytes())

    def test_a_person_is_the_same_everywhere(self):
        """One address for each person, and one month of birth for each name but the namesake's."""
        for m in self.cases("misstatement"):
            homes, months = {}, {}
            for row in (row for page in m.pages.values() for row in page["rows"]):
                if person := person_in(row):
                    homes.setdefault(person, set()).add(row["address"])
                    months.setdefault(person[0], set()).add(person[1])
            self.assertEqual({len(places) for places in homes.values()}, {1})
            (twice,) = [name for name, born in months.items() if len(born) > 1]
            self.assertIn(twice, {row["director"] for row in m.board})

    def test_nobody_owns_more_than_there_is(self):
        """On any day a company has one majority owner at most, and the shares fit into 100%."""
        for m in self.cases("misstatement"):
            days = {x.payment["date"] for x in m.paid} | {m.start["close"], m.start["today"]}
            for number in m.pages:
                for day in days:
                    self.assertLessEqual(len(m.holders(number, day, MAJORITY)), 1)
                    held = m.holders(number, day, ("25-50%", *MAJORITY))
                    self.assertLess(sum(int(r["shares"].split("-")[0]) for r in held), 100)

    def test_every_name_leads_to_the_register(self):
        for m in self.cases("consistent"):
            known = {name_of(page) for page in m.pages.values()}
            for trail in m.paid + m.returned:
                self.assertIn(trail.line["supplier"], known)
                self.assertIn(trail.payment["paid_to"], known | {"not available"})

    def test_payments_were_made_before_the_accounts_ended(self):
        for m in self.cases("consistent"):
            days = [trail.payment["date"] for trail in m.paid + m.returned]
            self.assertLess(max(days), m.start["close"])
            self.assertGreater(len(set(days)), 3)


# --- Searching the register by name -----------------------------------------------------


class Search(Base):
    def test_a_person_is_found_on_every_page_that_names_them(self):
        for m in self.cases("misstatement", seeds=range(4)):
            for name in sorted({row["director"] for row in m.board}):
                expected = {
                    (number, "director" if "director" in row else "owner", row["born"])
                    for number, page in m.pages.items()
                    for row in page["rows"]
                    if row.get("born") and name == person_in(row)[0]
                }
                for spelling in (name, bare(name), f"  {bare(name).upper()} "):
                    hits = m.search(spelling)
                    self.assertEqual({(h["page"], h["role"], h["born"]) for h in hits}, expected)
                    self.assertEqual(len(hits), len(expected))
                    self.assertEqual({hit["name"] for hit in hits}, {name})

    def test_two_companies_of_one_name_differ_by_their_address(self):
        for m in self.cases("consistent"):
            names = Counter(map(name_of, m.pages.values()))
            (trail,) = [x for x in m.paid if names[x.payment["paid_to"]] == 2]
            hits = [h for h in m.search(trail.payment["paid_to"]) if h["role"] == "company"]
            self.assertEqual(len({hit["address"] for hit in hits}), 2)
            self.assertIn(trail.payment["address"], {hit["address"] for hit in hits})
            for hit in hits:
                self.assertEqual(hit["company"], trail.payment["paid_to"])
                self.assertEqual(hit["address"], m.pages[hit["page"]]["address"])

    def test_a_company_is_found_where_it_owns_another(self):
        for m in self.cases("misstatement"):
            chain = max((trail.pages for trail in m.paid), key=len)
            self.assertGreater(len(chain), 1)
            for owned, holding in zip(chain, chain[1:]):
                hits = {(h["page"], h["role"]) for h in m.search(name_of(m.pages[holding]))}
                self.assertLessEqual({(owned, "owner"), (holding, "company")}, hits)

    def test_an_address_leads_to_everyone_there(self):
        for m in self.cases("consistent"):
            homes = {row["address"]: row["director"] for row in m.board}
            shared = [n for n, p in m.pages.items() if n != m.number and p.get("address") in homes]
            self.assertTrue(shared)
            for number in shared:
                page = m.pages[number]
                hits = {(h["page"], h["role"], h["name"]) for h in m.search(page["address"])}
                self.assertIn((number, "company", name_of(page)), hits)
                self.assertIn((m.number, "director", homes[page["address"]]), hits)

    def test_real_companies_are_found_in_every_kind_of_case(self):
        expected = [(PCS, FIRM, "owner", OWNER), (PARENT, OWNER, "company", OWNER)]
        for t in self.triplets(seeds=[1]):
            desk = Desk(t.cases["consistent"])
            for name in (OWNER, OWNER.lower()):
                with self.subTest(use_case=t.use_case, name=name):
                    hits = desk.handle({"op": "search", "name": name})["found"]
                    found = [(h["page"], h["company"], h["role"], h["name"]) for h in hits]
                    self.assertEqual(found, expected)

    def test_it_is_the_same_in_every_version(self):
        """Otherwise a search would tell what only the dates on the pages should tell."""
        for t in self.triplets("payments", "connected", seeds=range(4)):
            _, found = everything(t.cases["consistent"])
            pages = [page for (kind, _), page in found.items() if kind == "page"]
            names = {text for page in pages for text in (name_of(page), page.get("address"))}
            for row in (row for page in pages for row in page["rows"]):
                names |= {row.get(part) for part in ("owner", "name", "director", "address")}
            desks = [Desk(t.cases[version], calls=9999) for version in VERSIONS]
            for name in sorted(names - {None, "not disclosed"}):
                action = {"op": "search", "name": name}
                one, two, three = (desk.handle(action)["found"] for desk in desks)
                self.assertEqual(one, two)
                self.assertEqual(one, three)

    def test_it_proves_nothing(self):
        """It has no id to cite and holds back what settles a payment, the dates and the shares."""
        (m,) = self.cases("misstatement", seeds=[1])
        desk = Desk(m.case)
        self.assertIn("proves nothing", desk.start()["actions"]["search"])
        reply = desk.handle({"op": "search", "name": m.board[0]["director"]})
        self.assertEqual(set(reply), {"notice", "found", "calls_left", "days_left"})
        self.assertTrue(reply["found"])
        for hit in reply["found"]:
            self.assertEqual(set(hit), {"page", "company", "role", "name", "born", "address"})

    def test_it_takes_a_call_and_no_days(self):
        (m,) = self.cases("misstatement", seeds=[1])
        desk = Desk(m.case)
        for i, name in enumerate(("Nobody Of That Name", FIRM), 1):
            reply = desk.handle({"op": "search", "name": name})
            self.assertEqual((reply["calls_left"], reply["days_left"]), (40 - i, 30))
            self.assertEqual(len(reply["found"]), i - 1)

    def test_part_of_a_name_or_a_trick_finds_nothing(self):
        (m,) = self.cases("misstatement", seeds=[1])
        tricks = "not disclosed", "not available", "%", "_", "' OR 1=1 --", "\0"
        for text in (*bare(m.board[0]["director"]).split(), *tricks):
            with self.subTest(text=text):
                self.assertEqual(m.search(text), [])
        for text in ("(simulated)", "   ", "\ud800"):
            with self.subTest(text=ascii(text)):
                desk = Desk(m.case)
                reply = desk.handle({"op": "search", "name": text})
                self.assertFalse(reply.get("found"))
                self.assertEqual(reply["calls_left"], 39)
                self.assertIsNone(desk.result)

    def test_a_name_on_countless_pages_is_refused(self):
        """A holding company may own thousands. That would drown the agent and the bill."""
        data = json.loads((R / "data/demo.json").read_text(encoding="utf-8"))
        firm = next(c for c in data["company"] if c["number"] == PCS)
        link = next(p for p in data["psc"] if p["company"] == PCS)
        for i in range(150):
            number = f"98{i:06d}"
            data["company"].append({**firm, "number": number, "name": f"TEST FIRM {i}"})
            data["psc"].append({**link, "company": number, "origin": f"test#{i}"})
        path = Path(self.d.name) / "large-group.json"
        path.write_text(encode(data), encoding="utf-8")
        case = generate(create(path.with_suffix(".sqlite"), path), WJR, "cash").cases["consistent"]
        reply = Desk(case).handle({"op": "search", "name": OWNER})
        self.assertIn("too many", reply["error"])
        self.assertLess(len(encode(reply)), 1000)

    def test_a_lookup_by_an_invented_name_asks_for_the_number(self):
        (m,) = self.cases("misstatement", seeds=[1])
        action = {"op": "lookup", "company": m.paid[0].payment["paid_to"]}
        self.assertIn("Use the registered number", Desk(m.case).handle(action)["error"])
        with self.assertRaises(Infeasible):
            self.g.resolve(m.paid[0].pages[0])


# --- What the guide says ----------------------------------------------------------------


class Guide(Base):
    def test_the_worked_example_is_what_the_desk_shows(self):
        company, seed = EXAMPLE
        text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")
        self.assertIn(f"play {company} payments --seed {seed}", text)
        t = generate(self.g, company, "payments", seed=seed)
        m, honest = Money(t, "misstatement"), Money(t, "consistent")
        trail = max((x for x in m.paid if m.guilty(x)), key=lambda x: len(x.pages))
        day = trail.payment["date"]
        name, born = trail.owner

        def held(row):
            who = f"{bare(name)}, born {born}" if "born" in row else bare(row["name"])
            return f"{who}: {row['shares']} {since(row)}"

        def since(row):
            return f"since {row['from']}" if row["to"] is None else f"{row['from']} to {row['to']}"

        got_it = f"{bare(trail.payment['paid_to'])}, {trail.payment['address']}"
        steps = [(trail.line["through"], f"{trail.line['ref']}, paid on {day} to {got_it}")]
        for number in trail.pages:
            (row,) = m.holders(number, day, MAJORITY)
            steps.append((f"Register, {bare(name_of(m.pages[number]))}", held(row)))
        (row,) = [row for row in m.board if person_in(row) == trail.owner]
        steps.append((f"Register, {FIRM}", f"{bare(name)}, born {born}: director {since(row)}"))
        for i, step in enumerate(steps, 1):
            self.assertIn("| " + " | ".join((str(i), *step)) + " |", text)
        (other,) = [x for x in honest.paid if x.line["ref"] == trail.line["ref"]]
        self.assertEqual(other.pages, trail.pages)
        self.assertIn(f"{bare(other.owner[0])} held those shares", text)
