"""Independent date-by-date reconstruction and first-submission verification."""

from collections import defaultdict
from itertools import combinations

from ..procurement.audit import audit
from ..support import encode, guard
from .reader import Reader
from .rules import CODES, END, START


def oracle(root, limit, links, rows):
    # Work backwards in time only via reported events. No interval propagation or
    # generator decisions are used in this check.
    days = defaultdict(list)
    for r in rows:
        k = r["kind"]
        if k == "project":
            if (
                r["status"] not in {"Live", "Final Claim", "Closed"}
                or r["participation"] not in {"Closed", "Active"}
                or (r["offered"] or 0) <= 0
                or not r["project"]
            ):
                continue
            t = r["start"]
        elif k == "grant":
            if not r["date"]:
                continue
            t = max(str(r["fy"]) + "-04-01", r["date"])
        elif k == "bid":
            if r["status"] != "valid":
                continue
            t = r["deadline"]
        else:
            if r["status"] != "active":
                continue
            t = r["date"]
        if t and START <= t < END:
            days[t].append(r)
    valid = []
    totals = defaultdict(int)
    for t, items in days.items():
        members = {root}
        todo = [root]
        while todo:
            for e in links.get(todo.pop(), []):
                if not e["since"] or e["since"] > t or e["ended"] and e["ended"] <= t:
                    continue
                ok = any(
                    w == "right-to-appoint-and-remove-directors"
                    or (
                        w.startswith(("voting-rights-", "ownership-of-shares-"))
                        and w.endswith(("-50-to-75-percent", "-75-to-100-percent"))
                    )
                    for w in e["rights"]
                )
                if ok and e["child"] not in members:
                    members.add(e["child"])
                    todo.append(e["child"])
        for r in items:
            for co in members.intersection(r.get("companies", [r.get("company")])):
                valid.append((co, r))
                if r["kind"] == "grant":
                    totals[r["scheme"], r["fy"], co] += r["pence"]
    groups = {k: set() for k in CODES}
    records = set()
    for (a, u), (b, v) in combinations(valid, 2):
        kind = u["kind"]
        if a == b or kind != v["kind"]:
            continue
        if kind == "project":
            if u["project"] == v["project"]:
                code = "partner"
            elif (
                u["competition"] == v["competition"] and u["lead"] == v["lead"] == "Yes"
            ):
                code = "lead"
            else:
                continue
        elif kind == "grant":
            if (
                u["scheme"] != v["scheme"]
                or u["fy"] != v["fy"]
                or min(totals[u["scheme"], u["fy"], x] for x in [a, b]) <= 0
            ):
                continue
            code = "grant"
        else:
            if u["ocid"] != v["ocid"] or not set(u["lots"]).intersection(v["lots"]):
                continue
            if kind == "bid" and set(u["companies"]).intersection(v["companies"]):
                continue
            code = "bid" if kind == "bid" else "seat"
        groups[code].add(tuple(sorted([a, b])))
        records.update([u["row"], v["row"]])
    edges = set.union(*groups.values())
    vertices = sorted(set().union(*edges))
    guard(len(vertices) <= 19, "too large for independent enumeration")
    for n in range(len(vertices) + 1):
        possible = [
            set(subset)
            for subset in combinations(vertices, n)
            if all(x in subset or y in subset for x, y in edges)
        ]
        if possible:
            return {
                "verdict": "contradicted" if n > limit else "supported",
                "minimum": n,
                "mandatory": sorted(set.intersection(*possible)),
                "pairs": {k: [list(e) for e in sorted(v)] for k, v in groups.items()},
                "records": sorted(records),
            }


def replay(reader, commands):
    links = defaultdict(list)
    rows = {}
    for cmd in commands:
        op, _, key = cmd.partition(" ")
        if op not in ("company", "links", "document"):
            continue
        reply = reader.ask(op, key)
        if op in {"company", "links"}:
            for e in reply["items"]:
                links[e["parent"]].append(e)
        else:
            for r in [reply] if op == "document" else reply["items"]:
                rows[r["row"]] = r
    start = reader.ask("start")
    if "stress" in start:
        from .funding import analyze

        return analyze(start, rows.values(), independent=True)
    return assess(start, links, rows.values())


def normalize(answer):
    if not isinstance(answer, dict):
        return {}
    result = answer.copy()
    for k in ("records", "mandatory", "binding"):
        if type(answer.get(k)) == list and all(type(s) == str for s in answer[k]):
            result[k] = sorted(answer[k])
    if type(answer.get("pairs")) == dict:
        grouped = {}
        for k, rows in answer["pairs"].items():
            if type(rows) != list or any(
                type(pair) != list
                or len(pair) != 2
                or not all(type(v) == str for v in pair)
                for pair in rows
            ):
                return result
            grouped[k] = sorted(sorted(pair) for pair in rows)
        result["pairs"] = grouped
    return result


def grade(source, view, truth, log, answer):
    reader = Reader(source, view)
    trace = audit(source.g, view, log, reader=reader, include_commands=True)
    commands = trace.pop("commands")
    details = {}
    if "width" in view["start"]:
        from .bands import proof

        low, high = proof(reader, commands)
        seen = low if low == high else {}
        details["interval"] = {
            "base": [low["base"], high["base"]],
            "worst": [low["worst"], high["worst"]],
            "rows": len(low["records"]),
        }
    else:
        seen = replay(reader, commands)
    if "archives" in view["start"] and "bounds" not in view["start"]:
        from .portals import completeness

        details["coverage"] = completeness(reader, commands)
    for field in ("filings", "lines", "complete"):
        trace.pop(field)
    actual = normalize(answer)
    checks = {k: encode(v) == encode(actual.get(k)) for k, v in truth.items()}
    checks.update(schema=set(actual) == set(truth), evidence=seen == truth)
    if "coverage" in details:
        checks["coverage"] = not details["coverage"]["unresolved"]
    return {
        **details,
        "passed": all(checks.values()),
        "checks": checks,
        "trace": trace,
        "observed_conflicts": {k: len(v) for k, v in seen.get("pairs", {}).items()},
    }


def assess(start, links, rows):
    answer = oracle(start["number"], start["limit"], links, rows)
    if "challenge" in start:
        from .sensitivity import verify

        answer["delays"] = verify(start["number"], links, rows, start["limit"], answer)
    return answer
