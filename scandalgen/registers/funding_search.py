"""Title and entity searches over the native register projection."""

import json
import re
from collections import defaultdict
from functools import cache

from ..support import guard
from .funding import analyze, grant, project, title
from .portals import portal
from .reader import page

SOURCES = ("I", "G21", "G22", "G23", "G24")


def catalogue(source):
    if not hasattr(source, "title_index"):
        hits = defaultdict(list)
        groups = defaultdict(list)
        headers = {}
        for row, k, b in source.db.execute("select id,kind,body from data order by id"):
            r = dict(row=row, kind=k, **json.loads(b))
            p = portal(r)
            text = title(r.get("title"))
            if p != "F":
                groups[text].append(row)
            for no in set(r.get("companies", [r.get("company")])):
                hits[p, "@" + no].append(row)
            for word in set(text.split()):
                hits[p, word].append(row)
            headers[row] = {
                k: v
                for k, v in r.items()
                if k
                in (
                    "row",
                    "kind",
                    "title",
                    "company",
                    "companies",
                    "project",
                    "start",
                    "end",
                    "participation",
                    "status",
                    "programme",
                    "date",
                    "fy",
                    "lead",
                )
            }
        source.title_index = (dict(hits), headers, dict(groups))
    return source.title_index


def ask(reader, op, key, offset):
    hits, headers, _ = catalogue(reader.source)
    p, _, term = key.partition(":")
    guard(p in (*SOURCES, "F") and re.fullmatch("[A-Z0-9]+", term), "exact lookup")
    if op == "index":
        reader.source.firm(term)
        term = "@" + term
    response = page(hits.get((p, term), []), key, offset, 8)
    out = []
    for code in response["items"]:
        row = headers[code]
        if p == "I":
            keys = {w: w for w in title(row["title"]).split()}
            keys["@"] = "@" + row["company"]
            counts = {
                k: [max(1, (len(hits.get((src, w), ())) + 7) // 8) for src in SOURCES]
                for k, w in keys.items()
            }
            row = dict(row, pages=counts)
        if "width" in reader.view["start"] and p != "F":
            from .bands import ranged

            complete = reader.ask("document", code)
            row = dict(
                row, ranges=ranged(complete, reader.view["start"]["width"])["ranges"]
            )
        out.append(row)
    return {**response, "items": out}


def raw(reader):
    """Full census within the titles of the focal firm, no facet search."""
    number = reader.view["start"]["number"]
    groups = catalogue(reader.source)[2]
    titles = {title(r.get("title")) for r in reader.ledger(number) if project(r)}
    return [reader.ask("document", i) for t in sorted(titles) if t for i in groups[t]]


def investigate(send, start):
    @cache
    def read(cmd):
        r = send(cmd)
        guard("result" in r, "budget or request error")
        return r["result"]

    def scan(op, key):
        while key:
            response = read(op + " " + key)
            yield from response["items"]
            key = response["next"]

    number = start["number"]

    def candidate(r):
        upper = r.get("ranges", {}).get("offered", [1, 1])[1]
        return project(dict(r, offered=upper)) and title(r.get("title"))

    def acquire(j, rows):
        # Each objective is one company-title cell, or one whole I title.
        coverage = defaultdict(set)
        cost = {}
        for r in rows:
            t = title(r["title"])
            for word, counts in r["pages"].items():
                if word == "@":
                    if j == 0:
                        continue
                    token = ("index", r["company"])
                else:
                    if len(word) > 107:
                        continue
                    token = ("search", word)
                coverage[token].add((t, r["company"]))
                cost[token] = counts[j]
        todo = set().union(*coverage.values())
        while todo:
            choices = [
                (cost[k] / len(v & todo), cost[k], k)
                for k, v in coverage.items()
                if v & todo
            ]
            _, _, k = min(choices)
            op, term = k
            yield from scan(op, SOURCES[j] + ":" + term)
            todo -= coverage[k]

    focal = [r for r in scan("index", "I:" + number) if candidate(r)]
    titles = {title(r["title"]) for r in focal}
    offers = {
        r["row"]: r
        for r in acquire(0, focal)
        if title(r["title"]) in titles and candidate(r)
    }
    cells = {(title(r["title"]), r["company"]) for r in offers.values()}
    charges = {
        r["row"]: r
        for j in range(1, 5)
        for r in acquire(j, offers.values())
        if grant(r) and (title(r["title"]), r["company"]) in cells
    }
    live = {title(r["title"]) for r in charges.values()}
    candidates = [r for r in offers.values() if title(r["title"]) in live]
    if "width" in start:
        from .bands import refine

        return refine(start, candidates + list(charges.values()), read)
    confirmed = [read("document " + r["row"]) for r in candidates]
    valid = {(title(r["title"]), r["company"]) for r in confirmed if project(r)}
    scope = {t for t, n in valid if n == number}
    confirmed.extend(
        read("document " + i)
        for i, r in charges.items()
        if title(r["title"]) in scope and (title(r["title"]), r["company"]) in valid
    )
    return analyze(start, confirmed)
