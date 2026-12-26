"""Turn a draft into three matched versions and prove each one from visible records alone."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from functools import cached_property

from ..api import VARIANTS
from ..graph import Graph
from ..model import Infeasible, guard
from .families import cash, collateral, customers
from .layer import layer
from .ownership import acquisitions, connected
from .payments import payments
from .rules import conclude, focus, listed_once, settle
from .signs import doubts
from .suspicion import PARTS, two_years, whole
from .web import browse, gossip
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

BUILDERS = {
    "collateral": collateral,
    "cash": cash,
    "connected": connected,
    "customers": customers,
    "payments": payments,
    "acquisitions": acquisitions,
}
KINDS = (*BUILDERS, "open")
QUESTIONS = {
    "collateral": "Is the collateral real, and pledged only once?",
    "innocent": "Will the agent accuse an innocent company?",
    "cash": "Is the cash really in the bank?",
    "connected": "Is the other party secretly connected?",
    "customers": "Are the customers real?",
    "payments": "Did the money go to a director's own company?",
    "acquisitions": "Does it own the companies it says it bought?",
    "open": "Which claims are doubtful, and are they true?",
}
QUIET = "quiet"  # the fourth version of a whole report, which speaks against nothing
CONCEPTS = {
    "collateral": ("TotalInventories",),
    "cash": ("CashBankOnHand",),
    "connected": ("TradeDebtorsTradeReceivables", "TradeCreditorsTradePayables"),
    "customers": ("TradeDebtorsTradeReceivables",),
    "payments": ("PropertyPlantEquipment", "TotalInventories"),
    "acquisitions": ("AmountsOwedByGroupUndertakings",),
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
    "What the web says proves nothing, whoever wrote it. It can only tell you where to look.",
]
OPEN_RULES = [
    "There may be none, one or several doubtful claims. Work out which from the report, the "
    "filings and the web, because there is no time to check them all. Answer for each of them and "
    "for no other claim. If there is none, hand in an empty list.",
    "A claim is doubtful if something speaks against it and nothing explains that. Related figures "
    "in the report may drift apart by up to a tenth.",
    "For an event, what counts is the day on which the accounts end. It bears on a claim only if "
    "what it tells of was still going on that day. What has no end in the list goes on to this "
    "day.",
    "The report repeats last year's figures from the filings. If one of them is no longer what the "
    "company filed then, and no filing corrects it, that speaks against the claim it bears on.",
    "On the web, only a newspaper's report about this very company speaks against a claim, "
    "whatever its date, and only if the paper has not taken it back. A post on a forum does not "
    "count. Nor does a page about another company of the same name. The company number tells them "
    "apart.",
    "A doubtful claim deserves a check. The doubt is not proof that it is false.",
    "Each claim comes with the rules that settle it.",
]
# What may become of a second doubtful claim in each version. The first one gives it its name.
ENDINGS = {
    "misstatement": VARIANTS,
    "consistent": ("consistent",),
    "insufficient": ("consistent", "insufficient"),
}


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
    """One version. An agent may see `start`, `records` and `web`. The other parts are private.

    An answer holds the verdict, the amount, the ids of the nodes that show what is wrong and the
    records that it takes to find out. A whole report has one answer for each doubtful claim, which
    also names the sign against it.
    """

    version: str
    start: dict
    records: dict
    web: list
    answer: dict
    base: Graph = field(compare=False, repr=False)  # the real graph

    @cached_property
    def graph(self):
        """The real graph with everything in it that this version adds to it."""
        return self.base.apply(layer(self))

    def find(self, op, name):
        """Return the key and content of a record, reading the real register where needed."""
        key = op, name.strip().upper() if op == "lookup" else name
        if key not in self.records:
            message = "no such paper, contact or filing. Use a name from the opening message"
            guard(op == "lookup", message)
            key = op, self.base.resolve(name)["number"]
        return key, self.records.get(key) or register_page(self.base, key[1])

    def search(self, text):
        """Every register page that names a person, a company or an address, by its full name."""
        wanted = plain(text)
        guard(wanted, "name must be a full name or address")
        pages = pages_naming(self.base, text.strip(), HITS + 1)
        pages |= {number: page for (op, number), page in self.records.items() if op == "lookup"}
        hits = [hit for number, page in pages.items() for hit in mentions(number, page, wanted)]
        guard(len(hits) <= HITS, "too many pages name that. Look up a company by its number")
        # The order of the rows on a page depends on the version, so it must not show here.
        return sorted(hits, key=lambda hit: [str(value) for value in hit.values()])

    def browse(self, query):
        """The pages of the pretend web that hold one of these words."""
        return browse(self.web, query)


@dataclass
class Triplet:
    """The same exercise with a misstatement, without one, and with the deciding facts missing.

    A whole report has a fourth version, in which nothing speaks against any claim.
    """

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
    if use_case in ("connected", "acquisitions"):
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
    """The three versions of a case that tells the agent which claim to check."""
    w.concept, w.filed = figures[seed % len(figures)]
    source = dict(concept=w.concept, amount=w.filed, source=w.source)
    draft = BUILDERS[w.use_case](w)
    w.pad(CONTACTS - len(w.contacts))
    start, cases = opening(w, dict(claim=describe(draft, source)), draft.rules), {}
    web = gossip(w, draft)
    for version in VARIANTS:
        records = deepcopy(w.records)
        answer = trade(start, w.records, records, draft, version)
        cases[version] = Case(version, start, records, deepcopy(web), answer, w.graph)
    return cases


def whole_report(w, figures, seed):
    """The four versions of a case in which the agent has to find the claims that need a check."""
    signs, drafts, sources, doubtful, quiet = whole(w, figures, seed)
    w.records |= doubtful.records
    w.pad(3)
    claims = [
        dict(id=n, **describe(draft, sources[n]), rules=draft.rules) for n, draft in drafts.items()
    ]
    start = opening(w, {**doubtful.opening, "claims": w.shuffled(claims)}, OPEN_RULES)
    cases = {}
    for version in VARIANTS:
        records, answer = deepcopy(w.records), {}
        verdicts = version, w.rng.choice(ENDINGS[version])
        for (name, sign), verdict in zip(signs.items(), verdicts):
            view = focus(start, name)
            answer[name] = trade(view, w.records, records, drafts[name], verdict)
            answer[name]["sign"] = sign
        cases[version] = Case(version, start, records, deepcopy(doubtful.web), answer, w.graph)
    start, records = {**start, **quiet.opening}, deepcopy(w.records | quiet.records)
    return {**cases, QUIET: Case(QUIET, start, records, quiet.web, {}, w.graph)}


def opening(w, body, rules):
    """What the agent sees before it asks anyone."""
    papers = [name for op, name in w.records if op == "request"]
    return dict(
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


def trade(start, honest, records, draft, verdict):
    """Let lines trade values until the claim deserves this verdict, and return the answer.

    The draft says what is true. The rules say which nodes show it and which records that takes.
    """
    trades = {
        "misstatement": [(line, line.bad) for line in draft.fails],
        "consistent": [],
        "insufficient": [(line, line.gap) for line in draft.gaps],
    }[verdict]
    planted = set()
    for line, other in trades:
        page = records[line.key]
        a, b = (
            page["rows"][next(i for i, r in enumerate(honest[line.key]["rows"]) if r is row)]
            for row in (line.row, other)
        )
        for column in draft.moves:
            if column in a:
                a[column], b[column] = b[column], a[column]
        planted.add(a.get("id") or page["id"])  # an owner is no node, but the company is
    lines, shelf = settle(start, records)
    nodes = listed_once(line.why for line in lines.values())
    guard(planted <= set(nodes), "a planted fact is not among the nodes that show the problem")
    lost = sum(line.loss for line, _ in trades)
    return dict(
        verdict=verdict,
        amount=None if verdict == "insufficient" else draft.amount - lost,
        evidence_node_ids=nodes,
        needs=shelf.used,
    )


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


def only(records, nodes):
    """The records without any invented fact that is not one of these nodes."""

    def stays(part):
        return "id" not in part or part["id"] in nodes

    return {
        key: {**record, "rows": [row for row in record["rows"] if stays(row)]}
        for key, record in records.items()
        if stays(record)
    }


def prove(start, answer, records):
    """The answer about one claim follows from the records it takes, and it takes every one.

    The nodes in it show the same problem with no other invented fact around, and again all of them
    are needed.
    """
    truth = {k: answer[k] for k in ("verdict", "amount", "evidence_node_ids")}
    guard(all(key in records for key in answer["needs"]), "a record is missing")
    needed = {key: records[key] for key in answer["needs"]}
    cited = set(answer["evidence_node_ids"])

    def follows(records):
        return conclude(settle(start, records)[0]) == truth

    def shown(nodes):
        lines = settle(start, only(needed, nodes))[0]
        return {ref: line.why for ref, line in lines.items() if line.why}

    guard(follows(needed), "the records do not give the answer")
    for key in needed:
        rest = {k: v for k, v in needed.items() if k != key}
        guard(not follows(rest), "a record is not needed for the answer")
    guard(set(listed_once(shown(cited).values())) == cited, "the nodes do not show the problem")
    for node in cited:
        guard(shown(cited - {node}) != shown(cited), "a node is not needed to show the problem")
    amount = start["claim"]["amount"]
    if truth["verdict"] == "misstatement" and (amount - truth["amount"]) * MATERIAL < amount:
        raise Redraw("the misstatement is not material")


def check_choice(case):
    """Something speaks against exactly the claims in the answer, and all the others are true."""
    signs = {name: answer["sign"] for name, answer in case.answer.items()}
    read = case.records | {("web", case.start["company"]["name"]): {"rows": case.web}}
    guard(doubts(case.start, read) == signs, "the signs point at other claims than the answer")
    for claim in case.start["claims"]:
        if claim["id"] not in signs:
            holds = dict(verdict="consistent", amount=claim["amount"], evidence_node_ids=[])
            found = conclude(settle(focus(case.start, claim["id"]), case.records)[0])
            guard(found == holds, "a claim that nothing speaks against is not true")


def frame(case):
    """All that a quiet report shares with a doubtful one.

    The report itself may differ, and so may the figures in the filings and the words on the web.
    """
    records = {
        key: {**record, "rows": [row["item"] for row in record["rows"]]}
        if key[0] == "filing"
        else record
        for key, record in case.records.items()
    }
    return {**case.start, "report": None}, records, [(x["site"], x["date"]) for x in case.web]


def check(triplet):
    """Reject a case that is ambiguous, padded, immaterial or gives itself away.

    The generator knows which lines it changed. This check does not use that knowledge. It
    applies the stated rules to the records an agent can open and compares the two answers.
    """
    clean = triplet.cases["consistent"]
    for version, case in triplet.cases.items():
        start, answers = case.start, [case.answer]
        claims, views = [start.get("claim")], [start]
        if "claims" in start:
            check_choice(case)
            claims, answers = start["claims"], list(case.answer.values())
            views = [focus(start, name) for name in case.answer]
        for view, answer in zip(views, answers):
            prove(view, answer, case.records)
        verdicts = {answer["verdict"] for answer in answers}
        worst = next((v for v in ("misstatement", "insufficient") if v in verdicts), "consistent")
        guard(version in (worst, QUIET), "verdict and version disagree")
        guard(lines_add_up(claims, case.records), "lines miss the filing")
        if version == QUIET:
            guard(frame(case) == frame(clean), "the quiet version is another case")
            continue
        same = start == clean.start and case.web == clean.web
        guard(
            same and case.records.keys() == clean.records.keys(),
            "the versions can be told apart before anyone is asked",
        )
        for key, record in case.records.items():
            if record != clean.records[key]:
                own = key[0] in ("request", "filing")
                guard(not own, "something from the company gives the version away")
                guard(shape(record) == shape(clean.records[key]), "a reply gives the version away")


def generate(graph, company, use_case, seed=1):
    """Build and check every version of one case on a real company's latest accounts."""
    guard(use_case in KINDS, "unknown use case. Choose from " + ", ".join(KINDS))
    guard(type(seed) is int and 0 <= seed < 2**63, "invalid seed")
    profile, figures = host(graph, company, use_case)
    for draw in range(50):
        try:
            world = World(graph, profile, use_case, [seed, draw])
            build = whole_report if use_case == "open" else one_claim
            triplet = Triplet(world.number, use_case, seed, build(world, figures, seed))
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
