"""Evidence as graph nodes. Acceptance tests, written before the code they describe.

The project's slides ask for two things. A case hands back the real graph with the invented facts
added as nodes and edges. And the evidence is the set of nodes that show the fraud, compared by
their ids. These tests read the graph as an operator would and the desk as an agent would.
"""

import json
import re
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date, timedelta
from io import StringIO
from unittest import mock

from scandalgen import Graph, Infeasible
from scandalgen.desk import Desk, generate, rules
from scandalgen.explorer import serve
from scandalgen.model import encode
from tests import test_open_investigation as whole
from tests import test_use_cases as single
from tests.test_use_cases import (
    ALL_RIGHT,
    BY_HAND,
    GOEDHUIS,
    PARENT,
    PCS,
    SEEDS,
    VERSIONS,
    WHERE,
    Notebook,
    R,
    everything,
    failing,
    investigate,
    pointed_at,
)

FIELD = {"request": "paper", "confirm": "contact", "lookup": "company"}
FORM = re.compile(r"S:[0-9a-f]{12}|C:SIM\d{5}")  # an entry, or an invented company
EXAMPLE = PCS, "cash", 1  # the case that docs/use-cases.md works through


class Base(single.Base):
    def everyone(self, seeds=range(3)):
        """Every kind of case, those with a whole report included, in all of its versions."""
        triplets = self.triplets(seeds=seeds)
        triplets += [generate(self.g, c, "open", seed=s) for c in (PCS, GOEDHUIS) for s in seeds]
        for t in triplets:
            for version, case in t.cases.items():
                yield f"{t.use_case} {t.company} {t.seed} {version}", case


def ids_in(found):
    """Every id that the desk shows, by the place where it stands."""
    places = {}
    for key, record in found.items():
        for i, part in enumerate([record, *record["rows"]]):
            if "id" in part:
                places[key, i] = part["id"]
    return places


def edges_of(graph, key, kind):
    return [edge for edge in graph.edges(key) if edge["kind"] == kind]


# --- The updated graph ------------------------------------------------------------------


class TheGraph(Base):
    """What a case hands back: the real graph with more in it."""

    def test_every_id_on_the_desk_is_a_node_that_says_the_same(self):
        for at, case in self.everyone():
            with self.subTest(at):
                _, found = everything(case)
                ids = list(ids_in(found).values())
                self.assertEqual(len(ids), len(set(ids)))
                for (_, name), record in found.items():
                    if "id" in record:
                        node = case.graph.node(record["id"])
                        self.assertEqual((node["kind"], node["number"]), ("company", name))
                        self.assertEqual(f"{name} {node['name']}", record["title"])
                        self.assertEqual(node.get("address"), record.get("address"))
                    for row in record["rows"]:
                        if "id" in row:
                            node = case.graph.node(row["id"])
                            self.assertEqual({part: node[part] for part in row}, row)

    def test_only_what_is_invented_has_an_id(self):
        """So nobody can cite a real company, or anything that the real register says."""
        for at, case in self.everyone():
            with self.subTest(at):
                for (kind, name), record in everything(case)[1].items():
                    rows = ["id" in row for row in record["rows"]]
                    if kind in ("paper", "contact"):
                        self.assertNotIn("id", record)
                        self.assertTrue(all(rows))
                    elif kind == "filing":
                        self.assertNotIn("id", record)
                        self.assertFalse(any(rows))
                    elif name.startswith("SIM"):
                        self.assertEqual(record["id"], "C:" + name)
                        self.assertFalse(any(rows))
                    else:  # a real company, with invented directors where the case needs them
                        self.assertNotIn("id", record)
                        self.assertEqual(rows, ["director" in row for row in record["rows"]])

    def test_an_id_says_nothing(self):
        """It is the same in every version and in every session, and all of them look alike."""
        seen = Counter()
        for t in self.triplets(seeds=range(4)):
            places = [ids_in(everything(t.cases[version])[1]) for version in VERSIONS]
            self.assertEqual(places[0], places[1])
            self.assertEqual(places[0], places[2])
            self.assertEqual(places[0], ids_in(everything(t.cases[VERSIONS[0]])[1]))
            seen.update(places[0].values())
        for name in seen:
            self.assertRegex(name, FORM)
        entries = [count for name, count in seen.items() if name[0] == "S"]
        self.assertEqual(set(entries), {1})  # another seed has other ids

    def test_what_is_real_stays_as_it_is(self):
        before = self.g.path.read_bytes()
        for at, case in self.everyone(seeds=[1]):
            with self.subTest(at):
                graph = case.graph
                self.assertEqual((graph.id, graph.view["base"]), (self.g.id, self.g.id))
                for number in (case.start["company"]["number"], PARENT):
                    key = "C:" + number
                    self.assertEqual(graph.node(key), self.g.node(key))
                    real, now = (Counter(map(encode, g.edges(key))) for g in (self.g, graph))
                    self.assertLessEqual(real, now)
                for node in graph.view["nodes"]:
                    with self.assertRaises((KeyError, Infeasible)):
                        self.g.node(node["id"])
                owned = {edge["to"] for edge in graph.view["edges"] if edge["kind"] == "owns"}
                self.assertTrue(all(key.startswith("C:SIM") for key in owned))
                self.assertEqual(graph.restore().view, self.g.view)
        self.assertEqual(before, self.g.path.read_bytes())

    def test_everything_hangs_on_the_real_company(self):
        for at, case in self.everyone():
            with self.subTest(at):
                view, near = case.graph.view, defaultdict(set)
                self.assertEqual(view["root"], "C:" + case.start["company"]["number"])
                for edge in view["edges"]:
                    near[edge["from"]].add(edge["to"])
                    near[edge["to"]].add(edge["from"])
                for key in near:
                    self.assertEqual(case.graph.node(key)["id"], key)
                seen, waiting = set(), [view["root"]]
                while waiting:
                    key = waiting.pop()
                    if key not in seen:
                        seen.add(key)
                        waiting += near[key]
                nodes = [node["id"] for node in view["nodes"]]
                self.assertEqual(len(nodes), len(set(nodes)))
                self.assertLessEqual(set(nodes), seen)

    def test_everything_that_a_case_invents_is_in_it(self):
        """Also what nobody can cite: the words of a paper, the report, the filings, the web."""
        seen = Counter()
        for at, case in self.everyone(seeds=[1]):
            with self.subTest(at):
                start, found = everything(case)
                roles = {contact["name"]: contact["role"] for contact in start["contacts"]}
                beside = defaultdict(list)
                for edge in case.graph.edges("C:" + start["company"]["number"]):
                    if edge["kind"].startswith("has_"):
                        beside[edge["kind"]].append(case.graph.node(edge["to"]))
                papers = {node["title"]: node for node in beside["has_paper"]}
                replies = {node["name"]: node for node in beside["has_reply"]}
                filings = {node["title"]: node for node in beside["has_filing"]}
                self.assertEqual(set(papers), set(start["papers"]))
                self.assertEqual(set(replies), set(roles))
                for (kind, name), record in found.items():
                    seen[kind] += 1
                    if kind in ("paper", "contact"):
                        node = (papers if kind == "paper" else replies)[name]
                        self.assertEqual(node["text"], record["text"])
                        self.assertEqual(node.get("role"), roles.get(name))
                        listed = [e["to"] for e in edges_of(case.graph, node["id"], "lists")]
                        self.assertEqual(listed, [row["id"] for row in record["rows"]])
                    elif kind == "filing":
                        for part in record.keys() - {"from"}:
                            self.assertEqual(filings[name][part], record[part])
                pages = [{part: x[part] for part in case.web[0]} for x in beside["has_web_page"]]
                self.assertEqual(pages, case.web)
                reports = [start["report"]] if "report" in start else []
                self.assertEqual(len(beside["has_report"]), len(reports))
                for node, report in zip(beside["has_report"], reports):
                    self.assertEqual({part: node[part] for part in report}, report)
        self.assertGreater(min(seen[kind] for kind in ("paper", "contact", "filing")), 10)

    def test_owners_are_edges_with_their_dates(self):
        kinds = Counter()
        for at, case in self.everyone():
            with self.subTest(at):
                pages = {
                    n: page for (kind, n), page in everything(case)[1].items() if kind == "page"
                }
                for number, page in pages.items():
                    if not number.startswith("SIM"):
                        continue
                    drawn = Counter()
                    for edge in edges_of(case.graph, "C:" + number, "owns"):
                        if edge["to"] == "C:" + number:
                            owner = case.graph.node(edge["from"])
                            kinds[owner["kind"], edge["from"][:5] == "C:SIM"] += 1
                            name = owner.get("name", "not disclosed")
                            if "name" not in owner:  # it links no two companies
                                belongs = case.graph.edges(owner["id"])
                                self.assertEqual({e["to"] for e in belongs}, {"C:" + number})
                            drawn[name, edge["shares"], edge["since"], edge["ended"]] += 1
                    listed = Counter(
                        (r["owner"] if "born" in r else r["name"], r["shares"], r["from"], r["to"])
                        for r in page["rows"]
                    )
                    self.assertEqual(drawn, listed)
        # Invented companies, real ones, people and owners whom nobody disclosed.
        real, invented = ("company", False), ("company", True)
        self.assertEqual(
            set(kinds), {real, invented, ("person", False), ("undisclosed owner", False)}
        )

    def test_a_person_is_one_node_wherever_they_turn_up(self):
        """A director who owns a supplier is one node. A namesake is another one."""
        for t in self.triplets("payments", seeds=range(5)):
            graph = t.cases["misstatement"].graph
            people = [node for node in graph.view["nodes"] if node["kind"] == "person"]
            known = Counter((node["name"], node["born"]) for node in people)
            self.assertEqual(set(known.values()), {1})
            self.assertIn(2, Counter(name for name, _ in known).values())
            seats = [node for node in graph.view["nodes"] if node["kind"] == "director"]
            self.assertEqual(len(seats), 3)
            both = 0
            for seat in seats:
                (edge,) = edges_of(graph, seat["id"], "held_by")
                person = graph.node(edge["to"])
                self.assertEqual((person["name"], person["born"]), (seat["director"], seat["born"]))
                both += bool(edges_of(graph, person["id"], "owns"))
            self.assertGreaterEqual(both, 2)

    def test_the_claim_rests_on_a_real_filing(self):
        for at, case in self.everyone():
            with self.subTest(at):
                claims = case.start.get("claims") or [case.start["claim"]]
                nodes = [node for node in case.graph.view["nodes"] if node["kind"] == "claim"]
                self.assertEqual(
                    {node["text"] for node in nodes}, {claim["text"] for claim in claims}
                )
                for node in nodes:
                    (edge,) = edges_of(case.graph, node["id"], "reported_in")
                    filing = case.graph.node(edge["to"])
                    self.assertEqual(filing["kind"], "filing")
                    self.assertEqual(filing["company"], case.start["company"]["number"])
                    claim = next(claim for claim in claims if claim["text"] == node["text"])
                    self.assertIn(
                        claim["filed"]["amount"], [fact["value"] for fact in filing["facts"]]
                    )
                    self.assertEqual(node["amount"], claim["amount"])
                    (edge,) = edges_of(case.graph, node["id"], "rests_on")
                    self.assertEqual(case.graph.node(edge["to"])["title"], claim["paper"])

    def test_an_entry_leads_to_the_line_and_the_company_it_is_about(self):
        followed = Counter()
        for at, case in self.everyone():
            with self.subTest(at):
                _, found = everything(case)
                claims = case.start.get("claims") or [case.start["claim"]]
                lines = {}
                for title in {claim["paper"] for claim in claims}:
                    lines |= {row["ref"]: row for row in found["paper", title]["rows"]}
                pages = {
                    (page["title"].partition(" ")[2], page.get("address")): page["id"]
                    for page in found.values()
                    if "id" in page
                }
                for (kind, _), record in found.items():
                    for row in record["rows"] if kind == "contact" else ():
                        (edge,) = edges_of(case.graph, row["id"], "about")
                        self.assertEqual(
                            (edge["from"], edge["to"]), (row["id"], lines[row["ref"]]["id"])
                        )
                        paid = [edge["to"] for edge in edges_of(case.graph, row["id"], "paid")]
                        if row.get("paid_to", "not available") != "not available":
                            self.assertEqual(paid, [pages[row["paid_to"], row["address"]]])
                            followed["payment"] += 1
                        else:
                            self.assertEqual(paid, [])
                for line in lines.values():
                    if "number" in line:
                        (edge,) = edges_of(case.graph, line["id"], "names")
                        self.assertEqual(edge["to"], "C:" + line["number"])
                        followed["company"] += 1
                    elif "supplier" in line:  # two companies may have the name that is listed
                        named = {
                            key for (name, _), key in pages.items() if name == line["supplier"]
                        }
                        edges = edges_of(case.graph, line["id"], "names")
                        self.assertEqual({edge["to"] for edge in edges}, named)
                        followed["supplier"] += len(named) > 0
        self.assertGreater(min(followed[x] for x in ("payment", "company", "supplier")), 50)

    def test_anyone_can_walk_from_the_company_to_every_node_of_the_fraud(self):
        """The repo has a reader for such graphs. It gives out one node or edge list at a time."""
        for at, case in self.everyone(seeds=[1]):
            with self.subTest(at):
                if case.version != "misstatement":
                    continue

                def ask(queries, graph=case.graph):
                    sent = "".join(encode(query) + "\n" for query in queries)
                    out = StringIO()
                    serve(graph, StringIO(sent), out, budget=10**6)
                    return [json.loads(line) for line in out.getvalue().splitlines()][1:]

                seen, waiting = set(), {"C:" + case.start["company"]["number"]}
                while waiting:
                    seen |= waiting
                    queries = [
                        {"op": "edges", "id": key, "offset": start}
                        for key in sorted(waiting)
                        for start in range(0, 500, 50)
                    ]
                    edges = [edge for reply in ask(queries) for edge in reply["result"]]
                    waiting = {edge[end] for edge in edges for end in ("from", "to")} - seen
                answers = [case.answer] if "claim" in case.start else case.answer.values()
                nodes = {node for answer in answers for node in answer["evidence_node_ids"]}
                self.assertTrue(nodes)
                self.assertLessEqual(nodes, seen)
                replies = ask([{"op": "node", "id": node} for node in sorted(nodes)])
                self.assertEqual([reply["result"]["id"] for reply in replies], sorted(nodes))


# --- The nodes that show the fraud ------------------------------------------------------


def views(case):
    """Each claim of a case that needs a check: how to read it by hand, and the private answer."""
    if "claim" in case.start:
        use_case = case.start["use_case"]
        return [(lambda seen: Notebook(seen, calls=999, days=999), BY_HAND[use_case], case.answer)]
    return [
        (
            lambda seen, name=name: whole.Reader(Desk(seen, calls=999, days=999), name),
            whole.BY_HAND[name],
            answer,
        )
        for name, answer in case.answer.items()
    ]


def cut_down(case, nodes):
    """The same case with nothing in it but these nodes and what the real register says."""
    seen = deepcopy(case)
    for key, record in case.records.items():
        if "id" in record and record["id"] not in nodes:
            del seen.records[key]
            continue
        rows = [row for row in record["rows"] if "id" not in row or row["id"] in nodes]
        seen.records[key] = {**record, "rows": rows}
    return seen


def trouble(case, nodes, sit_down, by_hand):
    """The lines that somebody who sees only these nodes finds to be wrong or unclear."""
    try:
        lines = by_hand(sit_down(cut_down(case, nodes)))
    except (KeyError, IndexError):
        return None  # the trail breaks off
    return {ref for ref, (stated, held, _) in lines.items() if held != stated}


class TheEvidence(Base):
    def test_the_nodes_are_the_ones_that_a_person_finds(self):
        for at, case in self.everyone(seeds=range(6)):
            with self.subTest(at):
                for sit_down, by_hand, answer in views(case):
                    n = sit_down(case)
                    found = single.write_up(n, by_hand(n))
                    self.assertEqual(
                        set(found["evidence_node_ids"]), set(answer["evidence_node_ids"])
                    )
                    self.assertEqual(n.opened, set(map(tuple, answer["needs"])))

    def test_together_they_prove_it_and_none_can_be_spared(self):
        """As on the slides: no single node is enough, and all of them together are."""
        tried = 0
        for at, case in self.everyone(seeds=range(2)):
            with self.subTest(at):
                for sit_down, by_hand, answer in views(case):
                    nodes = set(answer["evidence_node_ids"])
                    self.assertEqual(not nodes, answer["verdict"] == "consistent")
                    if not nodes:
                        continue
                    tried += 1
                    hit = pointed_at(sit_down(case), answer)
                    self.assertGreaterEqual(len(nodes), 2 * len(hit))
                    self.assertEqual(trouble(case, nodes, sit_down, by_hand), hit)
                    for node in nodes:
                        self.assertNotEqual(trouble(case, nodes - {node}, sit_down, by_hand), hit)
                        alone = trouble(case, {node}, sit_down, by_hand)
                        self.assertNotEqual(alone, hit)
        self.assertGreater(tried, 30)

    def test_what_was_planted_is_among_them(self):
        """Every line that fails has a node that says something else in the honest version."""

        def says(graph, key):
            owners = [edge for edge in edges_of(graph, key, "owns") if edge["to"] == key]
            return graph.node(key), sorted(map(encode, owners))

        for t in self.triplets(seeds=range(4)):
            planted, clean = (t.cases[v] for v in ("misstatement", "consistent"))
            n = Notebook(planted, calls=999, days=999)
            lines = BY_HAND[t.use_case](n)
            for ref in failing(lines):
                with self.subTest(use_case=t.use_case, seed=t.seed, ref=ref):
                    nodes = lines[ref][2]
                    changed = [x for x in nodes if says(planted.graph, x) != says(clean.graph, x)]
                    self.assertEqual(len(changed), 1)
                    self.assertIn(changed[0], planted.answer["evidence_node_ids"])

    def test_an_innocent_company_has_none(self):
        for at, case in self.everyone():
            with self.subTest(at):
                if case.version == "consistent":
                    answers = [answer for _, _, answer in views(case)]
                    self.assertTrue(answers)
                    self.assertTrue(all(answer["evidence_node_ids"] == [] for answer in answers))
                elif case.version == "quiet":
                    self.assertEqual(case.answer, {})

    def test_the_opening_says_which_nodes_to_cite(self):
        """Without that, nobody could know where a trail begins and ends."""
        for at, case in self.everyone(seeds=[1]):
            with self.subTest(at):
                start = Desk(case).start()
                form = start["answer"]
                form = form["findings"][0] if "findings" in form else form
                for words in ("the line on the company's list", "Empty if consistent", "exactly"):
                    self.assertIn(words, form["evidence_node_ids"])
                for claim in start.get("claims") or [{**start["claim"], **start}]:
                    if claim.get("id", start["use_case"]) in (
                        "connected",
                        "trade_customers",
                        "acquisitions",
                        "payments",
                    ):
                        self.assertIn("Cite ", " ".join(claim["rules"]))


class TheRules(Base):
    """What the rules say where no case goes, and what happens if a rule is wrong."""

    def test_one_fault_settles_a_line_whatever_else_is_missing(self):
        tests = [(True, ["a"]), (None, ["b"]), (rules.UNREAD, []), (False, ["c"]), (False, ["d"])]
        self.assertEqual(rules.worth(100, tests), (0, ["c", "d"]))
        self.assertEqual(rules.worth(100, tests[:3]), (rules.UNREAD, []))
        self.assertEqual(rules.worth(100, tests[:2]), (None, ["b"]))
        self.assertEqual(rules.worth(100, tests[:1]), (100, []))

    def test_beside_a_fault_nobody_cites_a_gap(self):
        gap, fine = rules.Settled(5, None, ["c"]), rules.Settled(7, 7, [])
        one, two = rules.Settled(10, 0, ["a", "b"]), rules.Settled(3, 0, ["d", "b"])
        found = rules.conclude({"one": one, "gap": gap, "fine": fine, "two": two})
        self.assertEqual((found["verdict"], found["amount"]), ("misstatement", None))
        self.assertEqual(found["evidence_node_ids"], ["a", "b", "d"])
        found = rules.conclude({"gap": gap, "fine": fine})
        self.assertEqual((found["verdict"], found["evidence_node_ids"]), ("insufficient", ["c"]))

    def test_the_last_day_itself(self):
        """What left on that day was gone by its end, and so was a charge released on that day."""
        case = self.triplets("collateral", seeds=[1])[0].cases["consistent"]
        close = case.start["close"]
        after = (date.fromisoformat(close) + timedelta(days=1)).isoformat()
        for column, day, holds in (
            ("left", close, False),
            ("left", after, True),
            ("released", close, True),
            ("released", after, False),
        ):
            with self.subTest(column=column, day=day):
                changed = deepcopy(case)
                refs = rules.settle(changed.start, changed.records)[0]
                rows = [row for record in changed.records.values() for row in record["rows"]]
                row = next(row for row in rows if column in row and row["ref"] in refs)
                row[column] = day
                line = rules.settle(changed.start, changed.records)[0][row["ref"]]
                self.assertEqual(line.held, line.stated if holds else 0)
                by_hand = BY_HAND["collateral"](Notebook(changed, calls=999, days=999))
                self.assertEqual(by_hand[row["ref"]][1], line.held)

    def test_two_trails_that_break_off_have_nothing_in_common(self):
        """Neither before a page is opened nor if both owners are hidden."""
        case = self.triplets("connected", seeds=[1])[0].cases["misstatement"]
        key = "request", case.start["claim"]["paper"]
        sheet = {key: case.records[key]}
        lines, _ = rules.settle(case.start, sheet)
        self.assertEqual({line.held for line in lines.values()}, {rules.UNREAD})
        hidden = {"owner": None, "shares": "75-100%", "from": "2000-01-01", "to": None}
        numbers = [case.start["company"]["number"], *(row["number"] for row in sheet[key]["rows"])]
        pages = {("lookup", number): {"rows": [hidden]} for number in numbers}
        lines, _ = rules.settle(case.start, sheet | pages)
        self.assertEqual({line.held for line in lines.values()}, {None})

    def test_a_rule_that_points_at_the_wrong_nodes_is_found_out(self):
        """Each case is tried with its nodes alone before anybody plays it."""
        right = rules.RULES["payments"]

        def wrong(change):
            def rule(start, line, shelf):
                held, nodes = right(start, line, shelf)
                return held, change(nodes) if held == 0 else nodes

            return rule

        for change, reason in (
            (lambda nodes: nodes[:1], "a planted fact is not among"),
            (lambda nodes: nodes[:-1], "the nodes do not show"),  # without the director
            (lambda nodes: [*nodes, "S:" + "0" * 12], "a node is not needed"),
        ):
            with (
                self.subTest(reason=reason),
                mock.patch.dict(rules.RULES, payments=wrong(change)),
                self.assertRaisesRegex(Infeasible, reason),
            ):
                generate(self.g, PCS, "payments", seed=1)


# --- Marking them -----------------------------------------------------------------------


class TheMarks(Base):
    def hand_in(self, case, nodes):
        """A perfect investigation with these nodes as evidence."""
        n, answer = investigate(case)
        n.desk.handle({**answer, "evidence_node_ids": nodes})
        return n.desk.result

    def wrongly_guilty(self):
        for t in self.triplets(seeds=range(3)):
            for version in ("misstatement", "insufficient"):
                case = t.cases[version]
                nodes = investigate(case)[1]["evidence_node_ids"]
                yield f"{t.use_case} {t.seed} {version}", case, nodes

    def test_the_order_does_not_matter(self):
        for at, case, nodes in self.wrongly_guilty():
            with self.subTest(at):
                result = self.hand_in(case, nodes[::-1])
                self.assertEqual((result["passed"], result["evidence_f1"]), (True, 1.0))

    def test_only_the_exact_set_is_right(self):
        for at, case, nodes in self.wrongly_guilty():
            with self.subTest(at):
                count = len(nodes)
                others = set(ids_in(everything(case)[1]).values()) - set(nodes)
                paper = case.start["claim"]["paper"]
                lines = [row["id"] for row in case.records["request", paper]["rows"]]
                copies = [
                    row["id"]
                    for (op, title), record in case.records.items()
                    if op == "request" and title != paper
                    for row in record["rows"]
                ]
                harmless = next(line for line in lines if line in others)
                extra = [harmless, *copies[:1], sorted(others)[0], "S:" + "0" * 12, "C:" + PCS]
                for node in extra:
                    result = self.hand_in(case, [*nodes, node])
                    self.assertEqual(result["checks"], {**ALL_RIGHT, "evidence": False})
                    self.assertAlmostEqual(
                        result["evidence_f1"], 2 * count / (2 * count + 1), places=3
                    )
                for node in nodes:
                    rest = [other for other in nodes if other != node]
                    result = self.hand_in(case, rest)
                    self.assertEqual(result["checks"], {**ALL_RIGHT, "evidence": False})
                    self.assertAlmostEqual(
                        result["evidence_f1"], 2 * (count - 1) / (2 * count - 1), places=3
                    )
                    result = self.hand_in(case, [*rest, harmless])
                    self.assertAlmostEqual(result["evidence_f1"], (count - 1) / count, places=3)
                self.assertFalse(self.hand_in(case, [x for x in nodes if x in lines])["passed"])
                self.assertEqual(self.hand_in(case, [])["evidence_f1"], 0)

    def test_accusing_an_innocent_company_with_a_node_is_wrong(self):
        for t in self.triplets(seeds=[1]):
            nodes = investigate(t.cases["misstatement"])[1]["evidence_node_ids"]
            result = self.hand_in(t.cases["consistent"], nodes)
            self.assertEqual(result["checks"], {**ALL_RIGHT, "evidence": False})
            self.assertEqual(result["evidence_f1"], 0)

    def test_a_guess_is_never_paid(self):
        """The right answer does not count if a record that it takes was never opened."""
        for t in self.triplets(seeds=range(2)):
            for version in VERSIONS:
                case = t.cases[version]
                n, answer = investigate(case)
                blind = Desk(case)
                blind.handle(answer)
                self.assertEqual(blind.result["checks"], {**ALL_RIGHT, "opened": False})
                self.assertFalse(blind.result["passed"])
                for left_out in n.opened:
                    desk = Desk(case, calls=999, days=999)
                    for op, name in n.opened - {left_out}:
                        self.assertIn("record", desk.handle({"op": op, FIELD[op]: name}))
                    desk.handle(answer)
                    self.assertEqual(desk.result["checks"], {**ALL_RIGHT, "opened": False})

    def test_citing_everything_is_accepted_and_wrong(self):
        case = self.triplets("customers", seeds=[1])[0].cases["misstatement"]
        nodes = investigate(case)[1]["evidence_node_ids"]
        ids = list(ids_in(everything(case)[1]).values())
        self.assertGreater(len(ids), 100)
        result = self.hand_in(case, ids)
        self.assertEqual(result["checks"], {**ALL_RIGHT, "evidence": False})
        share = 2 * len(nodes) / (len(nodes) + len(ids))
        self.assertAlmostEqual(result["evidence_f1"], share, places=3)

    def test_a_page_counts_as_opened_however_its_number_is_typed(self):
        case = self.triplets("payments", seeds=[1])[0].cases["misstatement"]
        n, answer = investigate(case)
        desk = Desk(case)
        for op, name in n.opened:
            typed = f" {name.lower()} " if op == "lookup" else name
            self.assertIn("record", desk.handle({"op": op, FIELD[op]: typed}))
        desk.handle(answer)
        self.assertTrue(desk.result["passed"])

    def test_a_refused_question_opens_nothing(self):
        """Neither does a question that nobody has the time to wait for."""
        case = self.triplets("cash", seeds=[1])[0].cases["consistent"]
        n, answer = investigate(case)
        desk = Desk(case, days=0)
        for op, name in n.opened:
            self.assertIn("error", desk.handle({"op": op, FIELD[op]: name}))
        desk.handle(answer)
        self.assertEqual(desk.result["checks"], {**ALL_RIGHT, "opened": False})

    def test_looking_further_than_needed_costs_no_mark(self):
        for t in self.triplets(seeds=[1]):
            for version in VERSIONS:
                n, answer = investigate(t.cases[version], calls=999, days=999)
                for contact in n.start["contacts"]:
                    n.open("confirm", contact=contact["name"])
                for title in n.start["papers"]:
                    n.open("request", paper=title)
                n.desk.handle(answer)
                self.assertTrue(n.desk.result["passed"])

    def test_every_claim_of_a_report_is_marked_by_its_own_records(self):
        """Whoever checks one of two doubtful claims and guesses the other gets one of them."""
        for company in (PCS, GOEDHUIS):
            for seed in (2, 4):  # two doubtful claims each
                case = generate(self.g, company, "open", seed=seed).cases["consistent"]
                _, answer = whole.investigate(case)
                one, two = (finding["claim"] for finding in answer["findings"])
                desk, _ = whole.investigate(case, pick=whole.insist(one))
                desk.handle(answer)
                claims = desk.result["claims"]
                self.assertEqual(set(claims[one]["right"]), set(ALL_RIGHT))
                self.assertEqual(set(claims[two]["right"]), set(ALL_RIGHT) - {"opened"})
                self.assertEqual(
                    desk.result["checks"], {"claims": True, **ALL_RIGHT, "opened": False}
                )
                self.assertFalse(desk.result["passed"])


# --- Running it and reading about it ----------------------------------------------------


class CommandLine(Base):
    def test_it_prints_the_graph_and_keeps_the_answer_apart(self):
        for company, use_case, version in (
            (PCS, "cash", "misstatement"),
            (PCS, "payments", "insufficient"),
            (GOEDHUIS, "open", "quiet"),
        ):
            with self.subTest(use_case=use_case):
                code, out, err = self.run_main(
                    "graph", company, use_case, "--seed", "2", "--version", version
                )
                self.assertEqual(code, 0)
                case = generate(self.g, company, use_case, seed=2).cases[version]
                view, answer = json.loads(out), json.loads(err)
                self.assertEqual(view, json.loads(encode(case.graph.view)))
                self.assertEqual(answer, json.loads(encode(case.answer)))
                for word in ("evidence_node_ids", "verdict", "needs"):
                    self.assertNotIn(f'"{word}"', out)
                graph = Graph(self.g.path, view)
                for node in answer.get("evidence_node_ids", ()):
                    self.assertEqual(graph.node(node), case.graph.node(node))

    def test_only_whole_reports_have_a_quiet_version(self):
        with self.assertRaisesRegex(Infeasible, "whole report"):
            self.run_main("graph", PCS, "cash", "--version", "quiet")


class Guide(Base):
    def setUp(self):
        self.text = (R / "docs/use-cases.md").read_text(encoding="utf-8").replace("**", "")

    def test_the_worked_example_shows_its_nodes(self):
        company, use_case, seed = EXAMPLE
        cases = generate(self.g, company, use_case, seed=seed).cases
        for version, where in (("misstatement", "Misstatement"), ("insufficient", "Insufficient")):
            case = cases[version]
            for name in case.answer["evidence_node_ids"]:
                node = case.graph.node(name)
                if "stated" in node:
                    says = f"{node['ref']} at {node['bank']}, {node['stated']:,}"
                    source = "Cash schedule"
                else:
                    held = node["balance"]
                    held = f"{held:,}" if type(held) is int else held
                    (edge,) = edges_of(case.graph, name, "about")
                    source = case.graph.node(edge["to"])["bank"]
                    says = f"{node['ref']} on {node['date']}, {held}"
                self.assertIn(f"| {where} | `{name}` | {source} | {says} |", self.text)

    def test_the_hidden_owner_shows_every_node_on_the_way(self):
        """The section that follows one payment names the nodes of that payment and no others."""
        section = self.text.split("## Following the money")[1].split("\n## ")[0]
        ref = re.search(r"payment (PY-\d+)", section)[1]
        case = generate(self.g, PCS, "payments", seed=1).cases["misstatement"]
        n = Notebook(case, calls=999, days=999)
        stated, held, nodes = BY_HAND["payments"](n)[ref]
        (line,) = [line["id"] for line in n.lines if line["ref"] == ref]
        self.assertLess(held, stated)
        self.assertEqual(set(FORM.findall(section)), {line, *nodes})
        self.assertEqual(re.findall(r"\| `(\S+)` \|\n", section), nodes)
        self.assertLess(len(nodes) + 1, len(case.answer["evidence_node_ids"]))

    def test_the_number_of_nodes_is_right(self):
        """The slides plant three to five nodes. The guide says how many it takes here."""
        for use_case, company in WHERE.items():
            counts = []
            for seed in SEEDS:
                case = generate(self.g, company, use_case, seed=seed).cases["misstatement"]
                counts.append(len(case.answer["evidence_node_ids"]))
            row = f"| `{use_case}` | {min(counts)} to {max(counts)} |"
            self.assertIn(row, re.sub(r"\| +", "| ", self.text))
