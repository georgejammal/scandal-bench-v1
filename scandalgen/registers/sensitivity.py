"""Temporal challenges to a reported conflict. Delay one filing at a time."""

from collections import defaultdict
from datetime import date, timedelta

from .rules import END, conflicts, observed, qualifies


def handle(e):
    return "/".join((e["parent"], e["child"], e["since"] or ""))


def after(day):
    return str(date.fromisoformat(day) + timedelta(days=1))


def relevant(links, firms):
    incoming = defaultdict(list)
    for e in links:
        if e["since"] and qualifies(e["rights"]):
            incoming[e["child"]].append(e)
    seen = set()
    stack = list(firms)
    while stack:
        child = stack.pop()
        for e in incoming[child]:
            key = handle(e)
            if key in seen:
                continue
            seen.add(key)
            stack.append(e["parent"])
            yield e


def investigate(root, links, events, k, answer):
    # For each reachability bottleneck, find the events lost if it is disabled.
    # Only the day after one of those observations can be the first restoring day.
    by_parent = defaultdict(list)
    for e in links:
        if e["since"] and qualifies(e["rights"]):
            by_parent[e["parent"]].append(e)
    impacted = {x for group in answer["pairs"].values() for pair in group for x in pair}
    fixes = {}
    if answer["minimum"] <= k:
        return fixes
    for e in relevant(links, impacted):
        lost = defaultdict(set)
        bucket = defaultdict(list)
        for i, (co, row) in enumerate(events):
            t = observed(row)
            if e["since"] <= t < (e["ended"] or END):
                bucket[t].append((co, i))
        for day, rows in bucket.items():
            seen = {root}
            todo = [root]
            while todo:
                for edge in by_parent[todo.pop()]:
                    if handle(edge) == handle(e) or edge["child"] in seen:
                        continue
                    if edge["since"] <= day < (edge["ended"] or END):
                        seen.add(edge["child"])
                        todo.append(edge["child"])
            lost[day].update(i for co, i in rows if co not in seen)
        remove = set()
        for day, affected in sorted(lost.items()):
            if not affected or day >= (e["ended"] or END):
                continue
            remove.update(affected)
            kept = [v for i, v in enumerate(events) if i not in remove]
            if conflicts(kept, k)["minimum"] <= k:
                fixes[handle(e)] = after(day)
                break
    return fixes


def verify(root, links, rows, k, answer):
    # Second implementation: edit dates and rerun the complete static graph.
    from .check import oracle

    if answer["minimum"] <= k:
        return {}
    fixes = {}
    firms = {x for group in answer["pairs"].values() for pair in group for x in pair}
    rows = list(rows)
    dates = sorted(
        {after(observed(r)) for r in rows if observed(r) and observed(r) < END}
    )
    for e in relevant([e for values in links.values() for e in values], firms):
        for d in dates:
            if not e["since"] < d <= (e["ended"] or END):
                continue
            changed = {
                **links,
                e["parent"]: [
                    {**x, "since": d} if handle(x) == handle(e) else x
                    for x in links[e["parent"]]
                ],
            }
            if oracle(root, k, changed, rows)["minimum"] <= k:
                fixes[handle(e)] = d
                break
    return fixes
