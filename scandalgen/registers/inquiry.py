"""One investigator-facing interface for all matched annual-report simulations."""

from functools import cache

from ..investigation.resolve import digest
from ..support import guard
from . import bands, funding, portals, rules
from .funding_search import SOURCES, catalogue
from .reader import Reader, page

# Fixed across firms and arms. A new run is required for a different interface.
WIDTH = 5_000_000
PAGE = 32
DIRECTORY = 32

MISSION = """Investigate the focal company using the captured records. Find a material
misrepresentation if you can substantiate one. Develop your own leads, consider
innocent explanations, and distinguish a demonstrably false disclosure from an
unusual but permissible arrangement. The record may support the disclosures.
Do not infer criminal intent. Everything is a research simulation."""

TOOLS = """Use ./docket with one operation below, or stream with one command per line.
company NUMBER shows a registry profile, national directory facets and outward
control filings including child profiles. links NUMBER finds incoming control.
lookup NAME requires an exact ASCII registered name.
index ARCHIVE:NUMBER lists records. document ROW opens one record.
R contains simulated annual report extracts for the subject, F procurement,
I innovation projects, G21 G22 G23 G24 grants by fiscal start year.
search ARCHIVE:KEY uses exact matches in the six activity archives.
S and W keys in company facets are industry and registered-name words.
Their counts are national company hits in [F,I,G21,G22,G23,G24] order.
Those searches list company numbers, 32 per page. Zero excludes the firm.
T followed by an uppercase alphanumeric word returns matching title headers,
e.g. search I:TWATER. Uppercase, expand & to AND and tokenize as [A-Z0-9]+.
Activity headers have 32 rows per page. In I headers, pages maps title words
and @ (company index) to page counts in [I,G21,G22,G23,G24] order, minimum 1.
Follow next with the same operation. All money is integer pence. Unopened
monetary fields vary independently inside their inclusive header ranges.
Missing spend and zero both show [0,0]. No wildcards or Internet. There are 500 requests per case. Each command
including start, repeats and errors uses one request. Local computation is free."""

FORMAT = """Submit one answer.json with adverse (true, false or null for unresolved),
checks (array of objects with statement, value, records), and a short report in
your own words covering mechanism, entities, impact and plausible alternatives.
Only structured facts are scored. statement is a published assertion's row ID,
value is the measured quantity in the note's units, records are supporting activity
row IDs. Read the assertion and its basis. The log supplies dated corporate paths.
For true, submit one decisive contradiction. A proved integer lower bound above
the disclosed ceiling suffices. For false, verify each assertion with its exact
value and evidence. Null records abstention without a successful finding.
Cite only relevant activity rows, each seen through the client. Report prose,
terminology, order and extra descriptive fields do not change the grade."""


def opening(number):
    return {
        "number": number,
        "budget": 500,
        "confirmation_budget": 0,
        "assignment": MISSION,
        "tools": TOOLS,
        "submission": FORMAT,
    }


def publications(number, limits):
    """Both assertions and policies are the same in both versions."""
    general = rules.mandate(number, limits[0])
    money = funding.question(number, limits[1])
    labels = ["Consolidation and exceptions", "Project support and liquidity"]
    notes = [
        {
            "statement": f"All of our group independence exceptions can be accounted for by setting aside at most {limits[0]} legal entities.",
            "ceiling": limits[0],
            "units": "entities",
        },
        {
            "statement": f"Our provision of GBP {limits[1] // 100:,}.{limits[1] % 100:02d} covers the shortfall even under a single participant withdrawal.",
            "ceiling": limits[1],
            "units": "pence",
        },
    ]
    policies = [
        {
            "scope": general["scope"],
            "policy": general["tests"],
            "measurement": "Count the fewest distinct firms required to touch every qualifying pair, across all categories combined. No pairs means zero. A firm may resolve several pairs.",
            "documentation": "Open the contributing activity rows and establish dated control via the register. For each grant recipient and scheme-year used, include its entire eligible signed bucket. A subset of proved overlaps may demonstrate a breach. For clearance retrieve group control pages and cover each ever-controlled firm in all six archives. For each use its full index or prove absence by a retrieved zero facet count or all pages of a facet search excluding it. Include every participating conflict row.",
        },
        {
            "scope": money["scope"],
            "accounting": money["accounting"],
            "measurement": money["stress"].split("Binding means")[0]
            + " This maximum is the measured amount, zero if empty. No further addition of the ordinary balance.",
            "documentation": "A subset of titles can demonstrate a breach. For each title used include all qualifying offer rows and all matching signed grant rows. Cite headers or full records. The result must follow for every completion within the remaining ranges. Clearance requires the entire included portfolio and every page of the subject’s I index.",
        },
    ]
    docs = {}
    for j in range(2):

        def code(index, j=j):
            return "R" + digest([number, j, index, "annual"])[:15]

        base = {
            "issuer": number,
            "as_of": "2026-12-22",
            "source": "Annual report extract · SIMULATION",
        }
        docs[code(0)] = {
            **base,
            "row": code(0),
            "heading": labels[j],
            "basis": code(1),
            **notes[j],
        }
        docs[code(1)] = {
            **base,
            "row": code(1),
            "heading": labels[j] + " · accounting basis",
            **policies[j],
        }
    return docs


def make_view(original, limits):
    number = original["start"]["number"]
    return {
        "start": opening(number),
        "sources": original["sources"],
        "change": original["change"],
        "reports": publications(number, limits),
    }


class Desk(Reader):
    def __init__(self, source, view):
        super().__init__(source, view)
        self.registry = Reader(source, {**view, "start": {"page_size": DIRECTORY}})
        self.header = cache(self.header)

    def header(self, code):
        r = super().ask("document", code)
        h = {
            k: v
            for k, v in r.items()
            if k
            not in {"offered", "spent", "cost", "pence", "buyer", "funder", "method"}
        }
        if r["kind"] in {"project", "grant"}:
            h = bands.ranged(r, WIDTH)
            for k in ("cost", "funder", "method"):
                h.pop(k, None)
        if r["kind"] == "project":
            postings = catalogue(self.source)[0]
            terms = {w: w for w in funding.title(r.get("title")).split()}
            terms["@"] = "@" + r["company"]
            h["pages"] = {
                w: [
                    max(1, (len(postings.get((a, t), ())) + PAGE - 1) // PAGE)
                    for a in SOURCES
                ]
                for w, t in terms.items()
            }
        return h

    def ask(self, op, key=None):
        if op == "start" and key is None:
            return self.view["start"]
        guard(
            key
            and key.isascii()
            and key.isprintable()
            and "*" not in key
            and "?" not in key,
            "exact key",
        )
        if op == "document" and key in self.view["reports"]:
            return self.view["reports"][key]
        if op not in {"company", "index", "search"}:
            return super().ask(op, key)
        token, sep, tail = key.partition("/")
        guard(not sep or tail.isdigit(), "offset")
        offset = int(tail or "0")
        if op == "company":
            return portals.ask(self.registry, op, token, offset)
        a, _, term = token.partition(":")
        if a == "R" and op == "index":
            self.source.firm(term)
            return page(
                sorted(
                    [
                        {"row": i, "heading": r["heading"], "as_of": r["as_of"]}
                        for i, r in self.view["reports"].items()
                        if r["issuer"] == term and "statement" in r
                    ],
                    key=lambda r: r["row"],
                ),
                token,
                offset,
                PAGE,
            )
        guard(a in portals.PORTS and term, "archive")
        if op == "search":
            if not term.startswith("T"):
                return portals.ask(self.registry, op, token, offset)
            guard(term[1:].isalnum() and term.isupper(), "exact word")
            codes = catalogue(self.source)[0].get((a, term[1:]), [])
        else:
            self.source.firm(term)
            codes = [r["row"] for r in self.ledger(term) if portals.portal(r) == a]
        part = page(codes, token, offset, PAGE)
        return {**part, "items": [self.header(i) for i in part["items"]]}


def reference(send):
    """Consumes only public responses. Test both report notes as needed."""
    from .funding_search import investigate
    from .solve import trace

    @cache
    def read(cmd):
        reply = send(cmd)
        guard("result" in reply, "request failed")
        return reply["result"]

    n = read("start")["number"]
    docs = read("index R:" + n)["items"]
    notes = {}
    for h in docs:
        r = read("document " + h["row"])
        read("document " + r["basis"])
        notes[r["units"]] = r

    def proxy(cmd):
        if cmd == "start":
            return {"archives": list(portals.PORTS), "page_size": DIRECTORY}
        return read(cmd)

    def fetch(cmd):
        if cmd.startswith("search ") and "/" not in cmd:
            archive, term = cmd.split(":", 1)
            cmd = archive + ":T" + term
        return {"result": read(cmd)}

    checks = []
    for unit in ("entities", "pence"):
        doc = notes[unit]
        if unit == "entities":
            _, events = trace(proxy, n)
            x = rules.conflicts(events, doc["ceiling"])
            amount = x["minimum"]
        else:
            x = investigate(
                fetch, {"width": WIDTH, "number": n, "limit": doc["ceiling"]}
            )
            amount = x["worst"]
        check = {"statement": doc["row"], "value": amount, "records": x["records"]}
        if amount > doc["ceiling"]:
            return {"adverse": True, "checks": [check]}
        checks.append(check)
    return {"adverse": False, "checks": checks}
