"""Blind reference via the public client, with no answers or plan as input."""

from collections import defaultdict
from functools import cache

from ..support import guard
from .rules import END, START, conflicts, observed, qualifies


def trace(read, root):
    # Keep separate intervals. An acquisition after a disposal cannot extend the earlier path.
    periods = defaultdict(set)
    queue = [(root, START, END)]
    events = {}
    while queue:
        number, lo, hi = queue.pop()
        if any(a <= lo and hi <= b for a, b in periods[number]):
            continue
        periods[number].add((lo, hi))
        key = number
        while key:
            co = read("company " + key)
            for e in co["items"]:
                if not e["since"] or not qualifies(e["rights"]):
                    continue
                left = max(e["since"], lo)
                right = min(e["ended"] or hi, hi)
                if left < right:
                    queue.append((e["child"], left, right))
            key = co["next"]
        key = number if co["public_rows"] else None
        while key:
            result = read("index " + key)
            for r in result["items"]:
                when = observed({**r, "offered": 1, "participation": "Active"})
                if when and lo <= when < hi:
                    events[number, r["row"]] = r
            key = result["next"]
    # Eliminate single-firm buckets using only published catalogue metadata.
    buckets = defaultdict(set)

    def keys(r):
        k = r["kind"]
        if k == "grant":
            yield k, r["scheme"], r["fy"]
        elif k == "project":
            yield "partner", r["project"]
            if r["lead"] == "Yes":
                yield "lead", r["competition"]
        else:
            for lot in r["lots"]:
                yield k, r["ocid"], lot

    for (no, _), r in events.items():
        for key in keys(r):
            buckets[key].add(no)
    result = []
    for (no, code), r in events.items():
        if any(len(buckets[key]) > 1 for key in keys(r)):
            record = read("document " + code)
            if observed(record):
                result.append((no, record))
    return periods, result


def solve(send):
    @cache
    def read(cmd):
        result = send(cmd)
        guard("result" in result, "budget or request error")
        return result["result"]

    start = read("start")
    _, events = trace(read, start["number"])
    return conflicts(events, start["limit"])
