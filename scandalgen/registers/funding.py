"""Can the annual register be explained by the published offer book?"""

import re
from collections import defaultdict, deque
from datetime import date, timedelta
from itertools import combinations

from ..support import guard


def title(s):
    return " ".join(re.findall("[A-Z0-9]+", (s or "").upper().replace("&", " AND ")))


def project(r):
    return (
        r["kind"] == "project"
        and r["project"]
        and r["start"]
        and r["end"]
        and r["start"] <= "2025-03-31"
        and "2020-04-01" <= r["end"]
        and r["start"] <= r["end"]
        and r["status"] in ("Closed", "Final Claim", "Live")
        and r["participation"] in ("Active", "Closed")
        and (r["offered"] or 0) > 0
    )


def grant(r):
    return (
        r["kind"] == "grant" and "UKRI" in (r["programme"] or "").upper() and r["date"]
    )


def swap(a, b):
    guard(
        grant(a)
        and grant(b)
        and a["pence"] > 0
        and b["pence"] > 0
        and a["pence"] != b["pence"]
        and all(a[k] == b[k] for k in ("company", "fy", "scheme"))
        and title(a["title"]) != title(b["title"]),
        "need two unequal positive charges in one recipient, year and scheme on distinct titles",
    )
    return {a["row"]: b["pence"], b["row"]: a["pence"]}


def question(number, limit):
    return {
        "number": number,
        "limit": limit,
        "budget": 250,
        "confirmation_budget": 0,
        "assignment": "Research simulation. Test whether the stated reserve (limit, integer pence) can cover the largest unexplained balance of the focal company's innovation consortium portfolio if any ONE participant's remaining offer is withdrawn. Include the focal participant as a possible withdrawal. Test only this exercise policy. No inference of actual loss, entitlement or wrongdoing.",
        "tools": "./docket index ARCHIVE:NUMBER for company headers, search ARCHIVE:WORD for an exact title word (ASCII uppercase letters or digits), document ID for a row, company NUMBER or links NUMBER for corporate PSC, lookup exact company name. I is Innovate UK. G21 G22 G23 G24 are government grants by fiscal start year. F is procurement. Follow next with the same operation. Each index or search page contains up to 8 headers. In I headers, pages maps each word and @ (the registered number via index) to the number of pages nationwide in [I,G21,G22,G23,G24] order. An empty search counts as one page. No wildcards. stream accepts one operation per line. One request each including start, repeats and errors.",
        "scope": "Normalize titles by uppercasing, replacing & with space AND space and taking the ordered sequence of maximal [A-Z0-9]+ tokens. Require a nonempty sequence. A qualified I row has a project number, both dates, start <= end, start <= 2025-03-31, end >= 2020-04-01, positive offered, status Closed, Final Claim or Live and participation Active or Closed. Find all normalized titles of qualifying I rows of the focal number. For each title gather ALL qualified I rows with that exact token sequence, even with other project numbers. Include every dated grant in G21..G24 with the same normalized title, programme containing UKRI case-insensitive and company on a qualified I row of that title. Ignore titles with no such grant. Work on registered companies only. No ownership consolidation.",
        "accounting": "Per title and recipient, sum signed grant pence by fiscal year fy. Pool all negative annual subtotals of this title/recipient and apply them against positive annual subtotals, most recent positive year first. Discard any excess credit. Each remaining annual balance may be split into integer pence among eligible I rows within this title. The fiscal period April 1 of fy through March 31 of fy+1 must intersect the destination's [start, end plus 365 days], inclusive. Destination must be the recipient itself or a participant in a project (same project number) where the recipient has a qualified lead Yes row of this title. Only the destination needs date overlap. No onward routing. Each I row provides its offered capacity ONCE across all years and firms.",
        "stress": "Base is the least total unallocated pence across all titles. For each distinct company on any included I row in turn, replace every one of its capacities across the portfolio by min(offered, max(0,spent)), null spent counts as zero. Leave eligibility fixed and reoptimize from scratch. Worst is the maximum of those minimum balances. Binding means all company numbers attaining that worst result, including ties. A stress outcome includes the ordinary shortfall. Do not add base twice.",
        "output": "One JSON object with verdict (supported if worst <= limit else contradicted), base and worst (integer pence), binding (array of company number strings), exposures (object mapping every tested company number to its total minimum unallocated pence under that withdrawal) and records (array of all distinct included I and G row IDs, including credits, fully covered titles, and unused participant capacity on included titles). Open these rows with document for evidence. Order immaterial. No empty-search proof required.",
    }


def solve_flow(needs, caps, edges):
    # Maximum flow in a bipartite network, by augmenting paths.
    end = len(needs) + len(caps) + 1
    residual = [{} for _ in range(end + 1)]

    def arc(a, b, value):
        residual[a][b] = value
        residual[b][a] = 0

    for i, (amount, targets) in enumerate(zip(needs, edges), 1):
        arc(0, i, amount)
        for j in targets:
            arc(i, 1 + len(needs) + j, amount)
    for j, v in enumerate(caps):
        arc(1 + len(needs) + j, end, v)
    balance = sum(needs)
    while balance:
        parent = {0: None}
        queue = deque([0])
        while queue and end not in parent:
            a = queue.popleft()
            for b, available in residual[a].items():
                if available and b not in parent:
                    parent[b] = a
                    queue.append(b)
        if end not in parent:
            break
        path = []
        b = end
        while b:
            path.append((parent[b], b))
            b = parent[b]
        change = min(residual[a][b] for a, b in path)
        for a, b in path:
            residual[a][b] -= change
            residual[b][a] += change
        balance -= change
    return balance


def cut(needs, caps, edges):
    # Independent Hall deficiency enumeration. Merge identical neighbourhoods.
    grouped = defaultdict(int)
    for amount, targets in zip(needs, edges):
        grouped[frozenset(targets)] += amount
    guard(len(grouped) <= 16, "too wide for exhaustive certification")
    worst = 0
    for n in range(1, len(grouped) + 1):
        for subset in combinations(grouped, n):
            worst = max(
                worst,
                sum(grouped[k] for k in subset)
                - sum(caps[j] for j in set().union(*subset)),
            )
    return worst


def matched(number, rows):
    offers, annual = defaultdict(list), defaultdict(list)
    for r in rows:
        k = title(r.get("title"))
        if not k:
            continue
        if project(r):
            offers[k].append(r)
        elif grant(r):
            annual[k].append(r)
    for k, ps in offers.items():
        companies = {r["company"] for r in ps}
        gs = [r for r in annual[k] if r["company"] in companies]
        if number in companies and gs:
            yield ps, gs


def network(ps, gs):
    totals = defaultdict(lambda: defaultdict(int))
    for r in gs:
        totals[r["company"]][r["fy"]] += r["pence"]
    demands, edges = [], []
    for co, years in totals.items():
        credit = -sum(min(0, v) for v in years.values())
        leads = {r["project"] for r in ps if r["company"] == co and r["lead"] == "Yes"}
        for fy, amount in sorted(years.items(), reverse=True):
            if amount <= 0:
                continue
            use = min(credit, amount)
            credit -= use
            if amount == use:
                continue
            demands.append(amount - use)
            edges.append(
                {
                    j
                    for j, r in enumerate(ps)
                    if (r["company"] == co or r["project"] in leads)
                    and r["start"] <= f"{fy + 1}-03-31"
                    and date(fy, 4, 1)
                    <= date.fromisoformat(r["end"]) + timedelta(days=365)
                }
            )
    return demands, edges


def analyze(start, rows, independent=False):
    result = {}
    base = 0
    records = set()
    fn = cut if independent else solve_flow
    for ps, gs in matched(start["number"], rows):
        records.update(r["row"] for r in ps + gs)
        needs, edges = network(ps, gs)
        cap = [r["offered"] for r in ps]
        normal = fn(needs, cap, edges)
        base += normal
        for co in {r["company"] for r in ps}:
            shock = [
                min(v, max(0, r["spent"] or 0)) if r["company"] == co else v
                for v, r in zip(cap, ps)
            ]
            result[co] = result.get(co, 0) + fn(needs, shock, edges) - normal
    exposure = {n: v + base for n, v in result.items()}
    worst = max(exposure.values(), default=0)
    return {
        "base": base,
        "worst": worst,
        "verdict": "contradicted" if worst > start["limit"] else "supported",
        "exposures": exposure,
        "binding": sorted(n for n, v in exposure.items() if v == worst),
        "records": sorted(records),
    }
