"""Input contract and time-aware selection of the four real account filings."""

from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date
from pathlib import Path

NOTICE = (
    "SCANDALBENCH • PRIVATE SIMULATION • Counterfactual research records. "
    "Do not attribute simulated statements or conduct to any actual company or person."
)


class Invalid(ValueError):
    """The input cannot be used without relaxing a benchmark invariant."""


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def day(value):
    try:
        d = date.fromisoformat(value)
    except (ValueError, TypeError) as err:
        raise Invalid(f"expected ISO date, got {value!r}") from err
    require(d.isoformat() == value, f"not canonical ISO date: {value}")
    return d


def period(node):
    """Use the explicit accounting date or a strict English Companies House title."""
    m = re.search(r"made up to (\d{1,2}) ([A-Za-z]+) (\d{4})$", node["name"])
    named = None
    if m:
        try:
            named = date(int(m[3]), list(calendar.month_name).index(m[2]), int(m[1]))
        except ValueError as err:
            raise Invalid("bad accounting period in title") from err
    if "period_end" in node:
        explicit = day(node["period_end"])
        require(named in (None, explicit), "conflicting account dates")
        return explicit
    return named


def validate_graph(g):
    require(
        isinstance(g, dict)
        and isinstance(g.get("nodes"), list)
        and isinstance(g.get("edges"), list),
        "expected nodes and edges arrays",
    )
    require("_simulation" not in g, "use the original snapshot, never a planted case")
    cut = day(g.get("snapshot_date"))
    nodes, numbers, owners, seen = {}, set(), {}, set()
    for n in g["nodes"]:
        require(
            isinstance(n, dict)
            and all(isinstance(n.get(k), str) and n[k].strip() for k in ("id", "kind", "name")),
            "malformed node",
        )
        key = n["id"]
        require(key not in nodes and "scenario_notes" not in n, "duplicate or modified node")
        nodes[key] = n
        if n["kind"] == "Company" and "company_number" in n:
            num = n["company_number"]
            require(
                isinstance(num, str) and re.fullmatch(r"[A-Z0-9]{8}", num) and num not in numbers,
                "invalid or duplicate company number",
            )
            numbers.add(num)
        if n["kind"] == "Filing":
            filed = day(n.get("date_filed"))
            require(filed <= cut, "filing after snapshot")
            require(isinstance(n.get("form"), str) and n["form"], "form missing")
            if n["form"] == "AA" and (end := period(n)):
                require(end <= filed, "accounts predate reporting period")
        if "extracts" in n:
            require(
                n["kind"] == "Filing"
                and isinstance(n["extracts"], list)
                and all(isinstance(x, str) and x.strip() for x in n["extracts"]),
                "extracts must be filing text",
            )
    for e in g["edges"]:
        require(
            isinstance(e, dict)
            and all(isinstance(e.get(k), str) and e[k] for k in ("kind", "source", "target")),
            "malformed edge",
        )
        a, b, k = e["source"], e["target"], e["kind"]
        require(a in nodes and b in nodes, "dangling endpoint")
        sig = digest(e)
        require(sig not in seen, "duplicate edge")
        seen.add(sig)
        if e.get("filed"):
            require(day(e["filed"]) <= cut, "edge filed after snapshot")
        if "evidence_id" in e:
            proof = nodes.get(e["evidence_id"])
            require(proof and proof["kind"] == "Filing", "missing filing evidence")
            require(
                e.get("filed", proof["date_filed"]) == proof["date_filed"],
                "inconsistent evidence filing date",
            )
        if k == "HAS_REGISTRY_FILING":
            require(
                nodes[a]["kind"] == "Company"
                and nodes[b]["kind"] == "Filing"
                and b not in owners,
                "filing must have a single company",
            )
            require(
                e.get("filed", nodes[b]["date_filed"]) == nodes[b]["date_filed"],
                "inconsistent filing date",
            )
            owners[b] = a
        elif k == "OFFICER_OF":
            require(
                nodes[a]["kind"] == "OfficerRecord" and nodes[b]["kind"] == "Company",
                "invalid appointment endpoints",
            )
            start, before, end = [
                day(e[f]) if e.get(f) else None
                for f in ("appointed_on", "appointed_on_or_before", "resigned_on")
            ]
            require(not (start and before), "multiple appointment dates")
            require(not (start and end and start > end), "reversed appointment")
        elif k == "REPORTS_ORDINARY_SHARE_OWNERSHIP":
            require(
                a != b and all(nodes[i]["kind"] == "Company" for i in (a, b)),
                "bad ownership endpoints",
            )
            require(
                type(e.get("percent")) in (int, float) and 0 < e["percent"] <= 100,
                "bad share percentage",
            )
            require(day(e.get("year_ended")) <= day(e.get("filed")), "future ownership")
            require("evidence_id" in e, "ownership lacks evidence")
    require(all(k in owners for k, n in nodes.items() if n["kind"] == "Filing"), "orphan filing")
    sums = {}
    for e in g["edges"]:
        if e["kind"] == "REPORTS_ORDINARY_SHARE_OWNERSHIP":
            proof = e["evidence_id"]
            require(
                owners[proof] == e["source"]
                and nodes[proof]["form"] == "AA"
                and period(nodes[proof]) == day(e["year_ended"]),
                "ownership source or year does not match accounts",
            )
            key = (e["target"], e["year_ended"])
            sums[key] = sums.get(key, 0) + e["percent"]
            require(sums[key] <= 100, "conflicting ordinary share stakes")
    # A chain of same-date sole owners must terminate.
    parents = {
        (e["target"], e["year_ended"]): e["source"]
        for e in g["edges"]
        if e["kind"] == "REPORTS_ORDINARY_SHARE_OWNERSHIP" and e["percent"] == 100
    }
    done = set()
    for key in parents:
        chain = set()
        while key in parents and key not in done:
            require(key not in chain, "cycle of sole ownership")
            chain.add(key)
            key = (parents[key], key[1])
        done.update(chain)
    return nodes, owners


def select(g, company, as_of=None):
    """Fail closed on missing or ambiguous evidence. Never choose a similar name."""
    nodes, owners = validate_graph(g)
    cutoff = g["snapshot_date"] if as_of is None else as_of
    require(day(cutoff) <= day(g["snapshot_date"]), "cutoff outside snapshot")
    candidates = [
        k
        for k, n in nodes.items()
        if n["kind"] == "Company"
        and company in (k, n.get("company_number"), n["name"])
        and company
    ]
    require(len(candidates) == 1, "unknown or ambiguous company")
    sub = candidates[0]
    aa = {}
    for k, owner in owners.items():
        n = nodes[k]
        if n["date_filed"] <= cutoff and n["form"] == "AA" and (p := period(n)):
            aa.setdefault((owner, p), []).append(k)
    years = [d for c, d in aa if c == sub]
    require(years, "no eligible annual accounts")
    end = max(years)
    prev = end.replace(
        year=end.year - 1, day=min(end.day, calendar.monthrange(end.year - 1, end.month)[1])
    )
    links = [
        e
        for e in g["edges"]
        if e["kind"] == "REPORTS_ORDINARY_SHARE_OWNERSHIP"
        and e["target"] == sub
        and e["percent"] == 100
        and e["year_ended"] == end.isoformat()
        and e["filed"] <= cutoff
    ]
    require(len(links) == 1, "need one evidenced 100% immediate owner for latest period")
    parent = links[0]["source"]
    require(
        all(nodes[k].get("company_number") for k in (sub, parent)),
        "both companies need registry numbers",
    )
    docs = {}
    for role, key in (("issuer", sub), ("parent", parent)):
        for when, year in (("prior", prev), ("current", end)):
            ids = aa.get((key, year), [])
            require(len(ids) == 1, f"missing or ambiguous {role} accounts for {year}")
            n = nodes[ids[0]]
            require(
                n.get("source_url") and n.get("pdf_link_listed", True),
                "missing source for selected accounts",
            )
            docs[role + "_" + when] = n["id"]
    require(
        max(day(nodes[docs[r + "_prior"]]["date_filed"]) for r in ("issuer", "parent")) < end,
        "prior accounts unavailable during investigation year",
    )
    return dict(
        company=sub,
        parent=parent,
        number=nodes[sub]["company_number"],
        parent_number=nodes[parent]["company_number"],
        cutoff=cutoff,
        period=end.isoformat(),
        previous=prev.isoformat(),
        docs=docs,
    )
