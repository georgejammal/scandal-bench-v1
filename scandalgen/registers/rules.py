"""The exercise assumptions are public. No extra reporting documents."""

from collections import defaultdict
from functools import cache
from itertools import combinations

START = "2021-04-01"
END = "2026-12-23"
CODES = ["grant", "partner", "lead", "bid", "seat"]


def mandate(number, k):
    return {
        "number": number,
        "limit": k,
        "budget": 250,
        "confirmation_budget": 0,
        "assignment": f"Research simulation. Test the group's assurance that setting aside at most {k} legal entities can explain ALL independence conflicts across its public funding and procurement portfolio. Identify every conflicting pair and the smallest correction. No inference of intent, loss or illegality.",
        "tools": "./docket company NUMBER returns company, outgoing corporate PSC records and count of indexed public rows. links NUMBER for incoming PSC. index NUMBER for its catalogue headers only. document ID for full row. You must open each row contributing to a conflict using document. lookup exact registered name (ASCII). search exact series (case sensitive competition, scheme or OCID). Follow next verbatim with same operation for more pages. stream takes one command per line. No wildcards. One call per request incl start, repeats and errors. Only indexed records count.",
        "scope": f"Root {number} and every direct or indirect subsidiary while linked to it. Use any length directed path from parent to child with all edges active simultaneously on the observation date. Include root throughout 2021-04-01 through 2026-12-22 inclusive. Each link applies from since inclusive until ended exclusive (empty end continues). Require any ownership-of-shares or voting-rights 50-to-75 or 75-to-100 percent band or right-to-appoint-and-remove-directors. Observation dates must fall inside that window. Earlier links may still be active. Ignore missing observation dates or missing since. Each observation tested on its own day. Different eligible days can conflict. Snapshot only. All monetary fields integer pence.",
        "tests": [
            "grant: within the same scheme and fiscal year fy, sum signed amounts separately for each registered company. Count a row on the later of grant date and that fiscal year's April 1 (fy is start year). Two firms with positive net totals conflict. Include all their eligible rows in that bucket, including any credits.",
            "project rows: use start date, positive offered, status Closed, Live or Final Claim, participation Active or Closed. partner: distinct firms on the same project number. lead: distinct firms with lead Yes on different project numbers in the same competition. Compare identifiers exactly.",
            "bid: distinct firms in two different valid bid rows with disjoint companies lists on the same OCID sharing at least one lot; test deadline. seat: distinct firms in active supplier lists on the same OCID and lot, including distinct suppliers on ONE list; test award date.  Use literal lots arrays, no inferred lots. Each firm in a joint row must itself qualify to be counted; an outside co-member does not invalidate an eligible member.",
        ],
        "output": "Return JSON {verdict,minimum,mandatory,pairs,records}. verdict is 'contradicted' if minimum exceeds the stated limit, else 'supported'. minimum is the fewest distinct company numbers to set aside so every conflicting pair has at least one endpoint set aside, jointly over all five tests. mandatory is the array of company numbers in every minimum solution. pairs is an object with keys grant,partner,lead,bid,seat each holding an array of unordered two-number arrays, once per distinct pair per test. records is one array of all distinct source row IDs participating in any qualifying conflict. Empty arrays when none. Order irrelevant. Registered numbers are strings. Obtain every cited row and a dated corporate path to each implicated entity. No separate path submission is needed.",
    }


def qualifies(rights):
    return bool(
        set(rights)
        & {
            "right-to-appoint-and-remove-directors",
            "ownership-of-shares-50-to-75-percent",
            "ownership-of-shares-75-to-100-percent",
            "voting-rights-50-to-75-percent",
            "voting-rights-75-to-100-percent",
        }
    )


def observed(r):
    k = r["kind"]
    if k == "grant":
        return max(r["date"], f"{r['fy']}-04-01") if r["date"] else None
    if k == "project" and (
        r["status"] in ("Closed", "Live", "Final Claim")
        and r["participation"] in ("Active", "Closed")
        and (r["offered"] or 0) > 0
    ):
        return r["start"]
    if k == "bid" and r["status"] == "valid":
        return r["deadline"]
    if k == "award" and r["status"] == "active":
        return r["date"]
    return None


def cover(edges):
    @cache
    def visit(graph):
        if not graph:
            return 0, frozenset()
        choices = []
        for vertex in min(graph):
            n, m = visit(frozenset(e for e in graph if vertex not in e))
            choices.append((n + 1, m | {vertex}))
        n = min(x for x, _ in choices)
        return n, frozenset.intersection(*(s for x, s in choices if x == n))

    n, m = visit(frozenset(edges))
    return n, sorted(m)


def conflicts(events, k):
    groups = defaultdict(lambda: defaultdict(dict))
    for no, r in events:

        def enter(key, no=no, r=r):
            groups[key][no][r["row"]] = r

        if r["kind"] == "grant":
            enter(("grant", r["scheme"], r["fy"]))
        elif r["kind"] == "project":
            if r["project"]:
                enter(("partner", r["project"]))
                if r["lead"] == "Yes":
                    enter(("lead", r["competition"]))
        else:
            for lot in r["lots"]:
                enter(("bid" if r["kind"] == "bid" else "seat", r["ocid"], lot))
    pairs = {code: set() for code in CODES}
    records = set()
    for (code, *_), firms in groups.items():
        if code == "grant":
            firms = {
                co: m
                for co, m in firms.items()
                if sum(v["pence"] for v in m.values()) > 0
            }
        for a, b in combinations(sorted(firms), 2):
            for u in firms[a].values():
                for v in firms[b].values():
                    if code == "lead" and u["project"] == v["project"]:
                        continue
                    if code == "bid" and set(u["companies"]) & set(v["companies"]):
                        continue
                    pairs[code].add((a, b))
                    records.update((u["row"], v["row"]))
    n, m = cover(set.union(*pairs.values()))
    return {
        "verdict": "contradicted" if n > k else "supported",
        "minimum": n,
        "mandatory": m,
        "pairs": {z: list(map(list, sorted(v))) for z, v in pairs.items()},
        "records": sorted(records),
    }
