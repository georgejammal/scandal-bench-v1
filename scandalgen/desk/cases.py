"""Turn a draft into three matched versions and prove each one from visible records alone."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field

from ..api import VARIANTS
from ..graph import Graph
from ..model import Infeasible, guard
from .families import BUILDERS
from .rules import conclude, settle
from .world import World, days_between, group_pages, register_page

QUESTIONS = {
    "collateral": "Is the collateral real, and pledged only once?",
    "innocent": "Will the agent accuse an innocent company?",
    "cash": "Is the cash really in the bank?",
    "connected": "Is the other party secretly connected?",
    "customers": "Are the customers real?",
}
CONCEPTS = {
    "collateral": ("TotalInventories",),
    "cash": ("CashBankOnHand",),
    "connected": ("TradeDebtorsTradeReceivables", "TradeCreditorsTradePayables"),
    "customers": ("TradeDebtorsTradeReceivables",),
}
SMALLEST = 50_000  # pounds, the floor the generator already uses for its own recipes
MATERIAL = 10  # the planted error is at least one tenth of the claim
AFTERMATH = 60  # days of events after the reporting date, needed to test cut-off
HOUSE_RULES = [
    "Papers from the company are its own claims. They settle nothing, even when they copy "
    "someone else's letter.",
    "A line fails if the outside records support less than the company states. It is unresolved if "
    'the record that should settle it has a gap there, such as "not available" or "no record".',
    "Answer misstatement if any line fails, insufficient if none fails but some are unresolved, "
    "and consistent if every line holds.",
]


class Redraw(Infeasible):
    """The draw is valid but too small to matter."""


@dataclass
class Case:
    """One version. An agent may see `start` and `records`. `version` and `answer` are private."""

    version: str
    start: dict
    records: dict
    answer: dict
    graph: Graph = field(compare=False, repr=False)

    def find(self, op, name):
        """Return the key and content of a record, reading the real register where needed."""
        key = op, name.strip().upper() if op == "lookup" else name
        if key not in self.records:
            guard(op == "lookup", "no such paper or contact. Use a name from the opening message")
            key = op, self.graph.resolve(name)["number"]
        return key, self.records.get(key) or register_page(self.graph, key[1])


@dataclass
class Triplet:
    """The same exercise with a misstatement, without one, and with the deciding facts missing."""

    company: str
    use_case: str
    seed: int
    cases: dict[str, Case]


def host(graph, company, use_case):
    """A company's latest accounts and the amounts a case can use. Refuse with a reason if none."""
    profile = graph.profile(company)
    filing = profile["filing"]
    found = [
        fact
        for concept in CONCEPTS[use_case]
        for fact in filing["facts"]
        if fact["tag"].split(":")[-1] == concept
        and fact["date"] == filing["period"]
        and fact["unit"] == "GBP"
        and type(fact["value"]) is int
        and fact["value"] >= SMALLEST
    ]
    wanted = " or ".join(CONCEPTS[use_case])
    guard(found, f"the latest accounts show no {wanted} of at least £{SMALLEST:,}")
    enough = days_between(filing["period"], graph.date) >= AFTERMATH
    guard(enough, f"the accounts end fewer than {AFTERMATH} days before the snapshot")
    if use_case == "connected":
        group_pages(graph, profile["company"]["number"], filing["period"])
    return profile, found


def assemble(w, draft, use_case, seed):
    w.pad()
    papers = [name for op, name in w.records if op == "request"]
    start = dict(
        use_case=use_case,
        question=QUESTIONS[use_case],
        company=dict(number=w.number, name=w.name),
        today=w.today,
        close=w.close,
        claim=dict(
            text=draft.claim,
            amount=draft.amount,
            lines=draft.covered,
            paper=draft.paper,
            filed=dict(concept=w.concept, amount=w.filed, source=w.source),
        ),
        rules=draft.rules + HOUSE_RULES,
        papers=w.shuffled(papers),
        contacts=w.shuffled(w.contacts),
    )
    trades = {
        "misstatement": [(line, line.bad) for line in draft.fails],
        "consistent": [],
        "insufficient": [(line, line.gap) for line in draft.gaps],
    }
    cases = {}
    for version in VARIANTS:
        records = deepcopy(w.records)
        for line, other in trades[version]:
            honest = w.records[line.key]["rows"]
            a, b = (
                records[line.key]["rows"][next(i for i, r in enumerate(honest) if r is row)]
                for row in (line.row, other)
            )
            for column in draft.moves:
                if column in a:
                    a[column], b[column] = b[column], a[column]
        hit = sorted(line.ref for line, _ in trades[version])
        lost = sum(line.loss for line, _ in trades[version])
        answer = dict(
            verdict=version,
            amount=None if version == "insufficient" else draft.amount - lost,
            items=hit,
            evidence=[("request", draft.paper), *draft.evidence(hit)],
        )
        cases[version] = Case(version, start, records, answer, w.graph)
    return Triplet(w.number, use_case, seed, cases)


def shape(record):
    """Everything about a record except which row holds which value."""
    values = Counter((k, str(v)) for row in record["rows"] for k, v in row.items())
    return {k: v for k, v in record.items() if k != "rows"}, len(record["rows"]), values


def check(triplet):
    """Reject a case that is ambiguous, padded, immaterial or gives itself away.

    The generator knows which lines it changed. This check does not use that knowledge. It
    applies the stated rules to the records an agent can open and compares the two answers.
    """
    clean = triplet.cases["consistent"]
    claim = clean.start["claim"]
    for version, case in triplet.cases.items():
        truth = {k: case.answer[k] for k in ("verdict", "amount", "items")}
        guard(truth["verdict"] == version, "verdict and version disagree")
        guard(all(k in case.records for k in case.answer["evidence"]), "missing evidence")
        cited = {k: case.records[k] for k in case.answer["evidence"]}

        def follows(records, start=case.start, truth=truth):
            return conclude(settle(start, records)[0]) == truth

        guard(follows(cited), "the cited records do not give the answer")
        for key in cited:
            rest = {k: v for k, v in cited.items() if k != key}
            guard(not follows(rest), "a cited record is not needed")
        lines = case.records["request", claim["paper"]]["rows"]
        guard(sum(x["stated"] for x in lines) == claim["filed"]["amount"], "lines miss the filing")
        guard(
            case.start == clean.start and case.records.keys() == clean.records.keys(),
            "the versions can be told apart before anyone is asked",
        )
        for key, record in case.records.items():
            if record != clean.records[key]:
                guard(key[0] != "request", "a company paper gives the version away")
                guard(shape(record) == shape(clean.records[key]), "a reply gives the version away")
    lost = claim["amount"] - triplet.cases["misstatement"].answer["amount"]
    if lost * MATERIAL < claim["amount"]:
        raise Redraw("the misstatement is not material")


def generate(graph, company, use_case, seed=1):
    """Build and check the three versions of one case on a real company's latest accounts."""
    guard(use_case in BUILDERS, "unknown use case. Choose from " + ", ".join(BUILDERS))
    guard(type(seed) is int and 0 <= seed < 2**63, "invalid seed")
    profile, facts = host(graph, company, use_case)
    for draw in range(50):
        w = World(graph, profile, facts[seed % len(facts)], use_case, [seed, draw])
        try:
            triplet = assemble(w, BUILDERS[use_case](w), use_case, seed)
            check(triplet)
            return triplet
        except Redraw:
            continue
    raise Infeasible("no material case within 50 draws")


def eligible(graph, use_case, limit=None):
    """Companies whose latest indexed accounts can host a use case, in number order."""
    concepts = CONCEPTS[use_case]
    query = " OR ".join("facts LIKE ?" for _ in concepts)
    with graph.connect() as db:
        numbers = [
            row[0]
            for row in db.execute(
                f"SELECT DISTINCT company FROM filing WHERE {query} ORDER BY company",
                [f"%{concept}%" for concept in concepts],
            )
        ]
    found = []
    for number in numbers:
        if limit is not None and len(found) == limit:
            break
        try:
            host(graph, number, use_case)
        except Infeasible:
            continue
        found.append(number)
    return found
