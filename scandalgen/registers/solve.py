"""Blind reference via the public client, with no answers or plan as input."""

from collections import defaultdict
from functools import cache

from ..support import guard
from .rules import END, START, conflicts, observed, qualifies


def walk(read, root):
    # Keep separate intervals. An acquisition after a disposal cannot extend the earlier path.
    periods = defaultdict(set)
    queue = [(root, START, END)]
    profiles = {}
    while queue:
        number, lo, hi = queue.pop()
        if any(a <= lo and hi <= b for a, b in periods[number]):
            continue
        periods[number].add((lo, hi))
        if profiles.get(number, {}).get("degree") == 0:
            continue
        key = number
        while key:
            co = read("company " + key)
            profiles[number] = co
            profiles.update(co.get("children", {}))
            for e in co["items"]:
                if not e["since"] or not qualifies(e["rights"]):
                    continue
                left = max(e["since"], lo)
                right = min(e["ended"] or hi, hi)
                if left < right:
                    queue.append((e["child"], left, right))
            key = co["next"]
    return periods, {no: profiles[no] for no in periods}


def trace(read, root):
    from .portals import search

    periods, firms = walk(read, root)

    def ordinary():
        for no, co in firms.items():
            key = no if co["public_rows"] else None
            while key:
                result = read("index " + key)
                for header in result["items"]:
                    yield no, header
                key = result["next"]

    start = read("start")
    events = {}
    for number, r in (
        search(read, start, firms, periods) if "archives" in start else ordinary()
    ):
        when = observed({**r, "offered": 1, "participation": "Active"})
        if when and any(lo <= when < hi for lo, hi in periods[number]):
            events[number, r["row"]] = r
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
    links = []

    @cache
    def read(cmd):
        result = send(cmd)
        guard("result" in result, "budget or request error")
        if cmd.startswith("company "):
            links.extend(result["result"]["items"])
        return result["result"]

    start = read("start")
    if "stress" in start:
        from .funding_search import investigate as reconcile

        return reconcile(send, start)
    _, events = trace(read, start["number"])
    answer = conflicts(events, start["limit"])
    if "challenge" in start:
        from .sensitivity import investigate

        answer["delays"] = investigate(
            start["number"], links, events, start["limit"], answer
        )
    return answer
