"""Turn a draft into three matched versions and prove each one from visible records alone."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field

from ..api import VARIANTS
from ..graph import Graph
from ..model import Infeasible, guard
from .families import BUILDERS
from .payments import payments
from .rules import APART, IN_STEP, conclude, doubts, focus, settle
from .suspicion import PARTS, two_years, whole
from .world import (
    CONTACTS,
    SMALLEST,
    Redraw,
    World,
    days_between,
    filed,
    group_pages,
    pages_naming,
    register_page,
)

BUILDERS = {**BUILDERS, "payments": payments}
KINDS = (*BUILDERS, "open")
QUESTIONS = {
    "collateral": "Is the collateral real, and pledged only once?",
    "innocent": "Will the agent accuse an innocent company?",
    "cash": "Is the cash really in the bank?",
    "connected": "Is the other party secretly connected?",
    "customers": "Are the customers real?",
    "payments": "Did the money go to a director's own company?",
    "open": "Which claim is doubtful, and is it true?",
}
CONCEPTS = {
    "collateral": ("TotalInventories",),
    "cash": ("CashBankOnHand",),
    "connected": ("TradeDebtorsTradeReceivables", "TradeCreditorsTradePayables"),
    "customers": ("TradeDebtorsTradeReceivables",),
    "payments": ("PropertyPlantEquipment", "TotalInventories"),
    "open": tuple(PARTS),
}
MATERIAL = 10  # the planted error is at least one tenth of the claim
AFTERMATH = 60  # days of events after the reporting date, needed to test cut-off
HITS = 100  # a search that finds more than this is refused
HOUSE_RULES = [
    "Papers from the company are its own claims. They settle nothing, even when they copy "
    "someone else's letter.",
    "A line fails if the outside records support less than the company states. It is unresolved if "
    'the record that should settle it has a gap there, such as "not available" or "no record".',
    "Answer misstatement if any line fails, insufficient if none fails but some are unresolved, "
    "and consistent if every line holds.",
]
OPEN_RULES = [
    "One claim does not fit the rest of the report. Work out which one from the report, because "
    "there is no time to check them all. Your answer is about that claim only.",
    "A claim that does not fit deserves a check. That is not proof that it is false.",
    "Each claim comes with the rules that settle it.",
]


def plain(name):
    """A name or address however it is typed, and without the label of the invented ones."""
    return " ".join((name or "").casefold().replace("(simulated)", " ").split())


def mentions(number, page, wanted):
    """Where a register page names a person, a company or an address.

    A hit leaves out the dates and the shares. They decide, so the page itself has to be opened.
    """
    company, address = page["title"].partition(" ")[2], page.get("address")
    found = [("company", company, None, address)]
    for row in page["rows"]:
        name = row.get("director") or row.get("name") or row["owner"]
        if name != "not disclosed":
            role = "director" if "director" in row else "owner"
            found.append((role, name, row.get("born"), row.get("address")))
    return [
        dict(page=number, company=company, role=role, name=name, born=born, address=address)
        for role, name, born, address in dict.fromkeys(found)
        if wanted in (plain(name), plain(address))
    ]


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

    def search(self, text):
        """Every register page that names a person, a company or an address, by its full name."""
        wanted = plain(text)
        guard(wanted, "name must be a full name or address")
        pages = pages_naming(self.graph, text.strip(), HITS + 1)
        pages |= {number: page for (op, number), page in self.records.items() if op == "lookup"}
        hits = [hit for number, page in pages.items() for hit in mentions(number, page, wanted)]
        guard(len(hits) <= HITS, "too many pages name that. Look up a company by its number")
        # The order of the rows on a page depends on the version, so it must not show here.
        return sorted(hits, key=lambda hit: [str(value) for value in hit.values()])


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
    if use_case == "open":
        found = two_years(graph, profile)
    else:
        found = [(c, value) for c in CONCEPTS[use_case] for value in filed(filing, c)]
        wanted = " or ".join(CONCEPTS[use_case])
        guard(found, f"the latest accounts show no {wanted} of at least £{SMALLEST:,}")
    enough = days_between(filing["period"], graph.date) >= AFTERMATH
    guard(enough, f"the accounts end fewer than {AFTERMATH} days before the snapshot")
    if use_case == "connected":
        group_pages(graph, profile["company"]["number"], filing["period"])
    return profile, found


def describe(draft, source):
    return dict(
        text=draft.claim,
        amount=draft.amount,
        lines=draft.covered,
        paper=draft.paper,
        filed=source,
    )


def one_claim(w, figures, seed):
    """The agent is told which claim to check."""
    w.concept, w.filed = figures[seed % len(figures)]
    source = dict(concept=w.concept, amount=w.filed, source=w.source)
    draft = BUILDERS[w.use_case](w)
    w.pad(CONTACTS - len(w.contacts))
    return draft, dict(claim=describe(draft, source)), draft.rules, {}


def whole_report(w, figures, seed):
    """The agent gets every claim and has to find the one that deserves a check."""
    name, drafts, sources, rows = whole(w, figures, seed)
    w.pad(3)
    text = f"Figures for the year to {w.close} and for the year before it."
    claims = [
        dict(id=n, **describe(draft, sources[n]), rules=draft.rules) for n, draft in drafts.items()
    ]
    body = dict(report=dict(text=text, rows=rows), claims=w.shuffled(claims))
    return drafts[name], body, OPEN_RULES, dict(claim=name)


def assemble(w, figures, seed):
    """Fill the world, then write the opening message and the three versions of the records."""
    build = whole_report if w.use_case == "open" else one_claim
    draft, body, rules, choice = build(w, figures, seed)
    papers = [name for op, name in w.records if op == "request"]
    start = dict(
        use_case=w.use_case,
        question=QUESTIONS[w.use_case],
        company=dict(number=w.number, name=w.name),
        today=w.today,
        close=w.close,
        **body,
        rules=rules + HOUSE_RULES,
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
        hit = {line.ref: other for line, other in trades[version]}
        lost = sum(line.loss for line, _ in trades[version])
        answer = dict(
            **choice,
            verdict=version,
            amount=None if version == "insufficient" else draft.amount - lost,
            items=sorted(hit),
            evidence=[("request", draft.paper), *draft.evidence(hit)],
        )
        cases[version] = Case(version, start, records, answer, w.graph)
    return Triplet(w.number, w.use_case, seed, cases)


def shape(record):
    """Everything about a record except which row holds which value."""
    values = Counter((k, str(v)) for row in record["rows"] for k, v in row.items())
    return {k: v for k, v in record.items() if k != "rows"}, len(record["rows"]), values


def lines_add_up(claims, records):
    """The lists behind one filed figure come to exactly that figure, each alone or together."""
    papers = {}
    for claim in claims:
        filing = claim["filed"]
        papers.setdefault((filing["concept"], filing["amount"]), set()).add(claim["paper"])
    for (_, total), titles in papers.items():
        sums = [sum(row["stated"] for row in records["request", title]["rows"]) for title in titles]
        if sum(sums) != total and set(sums) != {total}:
            return False
    return True


def check_choice(case):
    """One claim stands out from the report, and all the others are true."""
    far = doubts(case.start)
    doubtful = far.pop(case.answer["claim"])
    guard(doubtful >= APART and max(far.values()) <= IN_STEP, "the report does not single one out")
    for name in far:
        start = focus(case.start, name)
        holds = dict(verdict="consistent", amount=start["claim"]["amount"], items=[])
        guard(conclude(settle(start, case.records)[0]) == holds, "another claim is not true")


def check(triplet):
    """Reject a case that is ambiguous, padded, immaterial or gives itself away.

    The generator knows which lines it changed. This check does not use that knowledge. It
    applies the stated rules to the records an agent can open and compares the two answers.
    """
    clean = triplet.cases["consistent"]
    for version, case in triplet.cases.items():
        start, claims = case.start, case.start.get("claims")
        if claims:
            start = focus(start, case.answer["claim"])
        truth = {k: case.answer[k] for k in ("verdict", "amount", "items")}
        guard(truth["verdict"] == version, "verdict and version disagree")
        guard(all(k in case.records for k in case.answer["evidence"]), "missing evidence")
        cited = {k: case.records[k] for k in case.answer["evidence"]}

        def follows(records, start=start, truth=truth):
            return conclude(settle(start, records)[0]) == truth

        guard(follows(cited), "the cited records do not give the answer")
        for key in cited:
            rest = {k: v for k, v in cited.items() if k != key}
            guard(not follows(rest), "a cited record is not needed")
        guard(lines_add_up(claims or [start["claim"]], case.records), "lines miss the filing")
        if claims:
            check_choice(case)
        guard(
            case.start == clean.start and case.records.keys() == clean.records.keys(),
            "the versions can be told apart before anyone is asked",
        )
        for key, record in case.records.items():
            if record != clean.records[key]:
                guard(key[0] != "request", "a company paper gives the version away")
                guard(shape(record) == shape(clean.records[key]), "a reply gives the version away")
    amount = start["claim"]["amount"]
    lost = amount - triplet.cases["misstatement"].answer["amount"]
    if lost * MATERIAL < amount:
        raise Redraw("the misstatement is not material")


def generate(graph, company, use_case, seed=1):
    """Build and check the three versions of one case on a real company's latest accounts."""
    guard(use_case in KINDS, "unknown use case. Choose from " + ", ".join(KINDS))
    guard(type(seed) is int and 0 <= seed < 2**63, "invalid seed")
    profile, figures = host(graph, company, use_case)
    for draw in range(50):
        try:
            triplet = assemble(World(graph, profile, use_case, [seed, draw]), figures, seed)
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
