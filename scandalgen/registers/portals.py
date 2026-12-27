"""Separate public archives. Search hits give a directory, never a hidden label."""

import re
from collections import defaultdict
from functools import lru_cache

from ..support import guard
from .reader import page

PORTS = ("F", "I", "G21", "G22", "G23", "G24")
STOP = {"LTD", "LIMITED", "PLC", "THE", "AND", "UK", "HOLDINGS", "GROUP"}


def portal(row):
    if row["kind"] == "grant":
        return "G" + str(row["fy"])[-2:]
    return "I" if row["kind"] == "project" else "F"


def keys(co):
    terms = {
        "W" + w
        for w in re.findall("[A-Z0-9]+", co["name"].upper())
        if len(w) >= 2 and w not in STOP
    }
    sic = (co["industry"] or "")[:5]
    if sic.isdigit():
        terms.add("S" + sic)
    return sorted(terms)


def amend(start, page_size):
    return {
        **start,
        "page_size": page_size,
        "challenge": "Include a sixth output field delays. If the claim is supported return an empty object there. Otherwise test every single PSC entry independently for acquisition timing sensitivity. Report every entry for which moving ONLY its since date later can restore support (minimum <= limit), with the earliest such new date. Keep all other entries, paths and publications fixed and recompute the whole portfolio. New date may reach ended (empty interval), or 2026-12-23, whichever is earlier. Dates are whole days. Return delays as an object mapping PARENT/CHILD/ORIGINAL-SINCE to YYYY-MM-DD, e.g. 12345678/12345679/2020-01-02. Identical keys move together. No other edits. This sensitivity test does not change the verdict.",
        "archives": list(PORTS),
        "tools": "./docket company NUMBER returns its profile and outgoing corporate control entries with child profiles. Profiles give registered names, industry, outgoing edge count (degree), and directory facets. links NUMBER returns incoming control entries. lookup exact registered name (ASCII). search ARCHIVE:KEY returns one page of matching registered numbers in that source. index ARCHIVE:NUMBER returns its catalogue headers (empty if absent). document ID opens one row. Follow next verbatim with the same operation. stream takes one command per line. No wildcard. One request per line including repeats and errors. Only indexed records count.",
        "directories": f"F is Find a Tender (bids and awards), I is Innovate UK, G21 to G24 are annual government grant registers by fy start year. In a profile, facets maps exact search keys to six nationwide hit counts in archives order. W = registered name word, S = primary industry. No fuzzy matches. Directory pages hold {page_size} company numbers sorted ascending. Even zero-hit searches cost one. Search matches any company carrying that key in that archive, regardless of status or dates.",
        "proof": "Audit coverage is part of the task. For the root and every company ever reached by an eligible path in the window, check all six archives for candidate rows before testing event dates. Close a company/archive by reading all its index pages (an empty index counts) OR, for absence, completing all pages of a search on any one of its facet keys with no hit for that company. A zero count on any facet of a retrieved profile also proves absence in that archive. Nonzero facet counts alone do not prove a particular company appears. One completed search can clear many companies. No need to inspect hits outside the group. Open every row contributing to a conflict via document and retrieve paths. Archive coverage is graded from requests, no extra output fields.",
    }


def directory(source):
    if not hasattr(source, "catalogue"):
        result = defaultdict(list)
        sql = """SELECT DISTINCT company,CASE kind WHEN 'grant' THEN 'G'||substr(json_extract(body,'$.fy'),3)
                WHEN 'project' THEN 'I' ELSE 'F' END channel
                FROM party JOIN data USING(id) ORDER BY company"""
        for no, k in source.db.execute(sql):
            for term in keys(source.firm(no)):
                result[k, term].append(no)
        source.catalogue = dict(result)
    return source.catalogue


def effective_directory(reader):
    if hasattr(reader, "postings"):
        return reader.postings
    d = directory(reader.source)
    link = reader.view["change"].get("replace")
    if link:
        d = d.copy()
        for no in [link["from"], link["to"]]:
            present = {portal(r) for r in reader.ledger(no)}
            for term in keys(reader.source.firm(no)):
                for channel in PORTS:
                    numbers = set(d.get((channel, term), []))
                    if channel in present:
                        numbers.add(no)
                    else:
                        numbers.discard(no)
                    d[channel, term] = sorted(numbers)
    reader.postings = d
    return d


def ask(reader, op, code, offset):
    d = effective_directory(reader)

    start = reader.view["start"]

    def counts(key):
        hits = [len(d.get((p, key), ())) for p in PORTS]
        if "bounds" not in start:
            return hits
        size = start["page_size"]
        return [max(1, (n + size - 1) // size) for n in hits]

    def profile(no):
        co = reader.source.firm(no)
        return {
            **co,
            "degree": len(reader.edges(no)),
            "facets": {key: counts(key) for key in keys(co)},
        }

    if op == "company":
        out = page(reader.edges(code), code, offset, 10)
        return {
            **profile(code),
            **out,
            "children": {e["child"]: profile(e["child"]) for e in out["items"]},
        }
    p, _, k = code.partition(":")
    guard(p in PORTS and k, "bad archive")
    if op == "search":
        guard(re.fullmatch(r"W[A-Z0-9]{2,}|S[0-9]{5}", k), "exact facet")
        return page(d.get((p, k), []), code, offset, reader.view["start"]["page_size"])
    reader.source.firm(k)
    return page([x for x in reader.headers(k) if portal(x) == p], code, offset, 12)


def plan(firms, j, size):
    """Greedy cost per unresolved company with direct lookups as a fallback."""
    cover = defaultdict(set)
    cost = {}
    for no, firm in firms.items():
        for key, counts in firm["facets"].items():
            cover[key].add(no)
            cost[key] = max(1, (counts[j] + size - 1) // size)
    left = {n for n, co in firms.items() if all(x[j] for x in co["facets"].values())}
    while left:
        options = [
            (cost[k] / len(v & left), cost[k], k)
            for k, v in cover.items()
            if len(v & left) > cost[k]
        ]
        if not options:
            break
        _, _, term = min(options)
        group = left & cover[term]
        yield term, group
        left -= group
    for no in sorted(left):
        yield None, {no}


def search(read, start, firms, periods):
    def scan(op, key):
        while key:
            part = read(op + " " + key)
            yield from part["items"]
            key = part["next"]

    for j, p in enumerate(PORTS):
        pool, divisor = firms, start["page_size"]
        if "bounds" in start:
            if p not in start["bounds"]:
                continue
            first, last = start["bounds"][p]
            pool = {
                n: f
                for n, f in firms.items()
                if any(a <= last and first < b for a, b in periods[n])
            }
            divisor = 1  # Input facets already count pages.
        for term, group in plan(pool, j, divisor):
            hits = group
            if term:
                hits = group.intersection(scan("search", p + ":" + term))
            for no in sorted(hits):
                for header in scan("index", p + ":" + no):
                    yield no, header


def completeness(reader, commands):
    # Recalculate the audit scope without using the investigator's list.
    from .solve import walk

    periods, _ = walk(
        lambda q: reader.ask(*q.split(" ", 1)), reader.view["start"]["number"]
    )
    looked = set(commands)

    @lru_cache(None)
    def done(op, key):
        all_hits = set()
        while key:
            if op + " " + key not in looked:
                return None
            part = reader.ask(op, key)
            if op == "search":
                all_hits.update(part["items"])
            key = part["next"]
        return all_hits

    profiles = set()
    for cmd in looked:
        if cmd.startswith("company "):
            data = reader.ask("company", cmd.split(" ", 1)[1])
            profiles.add(data["number"])
            profiles.update(data["children"])
    missed = defaultdict(int)
    for no in periods:
        terms = keys(reader.source.firm(no))
        for p in PORTS:
            if no in profiles and any(
                not effective_directory(reader).get((p, k)) for k in terms
            ):
                continue
            if done("index", p + ":" + no) is not None:
                continue
            if any(
                (hits := done("search", p + ":" + k)) is not None and no not in hits
                for k in terms
            ):
                continue
            missed[p] += 1
    return {
        "required": len(periods) * len(PORTS),
        "unresolved": sum(missed.values()),
        "missing": dict(missed),
    }


def open_search(source, start):
    """Publish date ranges and page counts, never a registry-wide absence oracle."""
    import json

    from .rules import observed

    if not hasattr(source, "bounds"):
        bounds = {}
        for k, v in source.db.execute("SELECT kind,body FROM data"):
            r = dict(kind=k, **json.loads(v))
            day = observed(r)
            if day:
                p = portal(r)
                low, high = bounds.get(p, [day, day])
                bounds[p] = [min(day, low), max(day, high)]
        source.bounds = bounds
    return {
        **start,
        "bounds": source.bounds,
        "directories": f"F is Find a Tender (bids and awards), I is Innovate UK, G21 to G24 are annual government grant registers by fy start year. In a profile, facets maps exact search keys to the number of directory PAGES in each archive in archives order. W = registered name word, S = primary industry. A search page contains up to {start['page_size']} registered numbers, sorted ascending. Empty searches count as one page just like small positive results. Matches are nationwide regardless of status or dates. bounds gives the inclusive earliest and latest possible qualifying observation dates in each archive in this capture. Absent archive means no qualifying observations.",
        "proof": "Identify all qualifying conflicts. You may use any search strategy. No requirement to check empty archives or show negative searches. Obtain the contributing rows via document and their control paths for proof. Search and index results alone do not prove a finding.",
    }
