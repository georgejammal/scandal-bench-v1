"""Post-build diagnostic. No model calls and no access to a scored session's receipts."""

import argparse
import re
from collections import deque
from functools import cache
from pathlib import Path
from random import Random

from scandalgen import Graph
from scandalgen.openworld.evidence import investigate
from scandalgen.openworld.grade import coverage
from scandalgen.openworld.harness import restore
from scandalgen.openworld.reader import Reader
from scandalgen.support import encode, guard


def references(op, data):
    if op == "start":
        yield from follow("C:" + data["number"])
    elif op in {"index", "search", "links"}:
        if data["next"]:
            yield op + " " + data["next"]
        for item in data["items"]:
            yield from follow(item[2] if op == "links" else item["id"])
    else:
        for k in re.findall(r'"([A-Z0-9]{8}|[a-f0-9]{14})"', encode(data)):
            yield "search " + k
            if len(k) == 8:
                yield from follow("C:" + k)


def follow(code):
    if code.startswith("C:"):
        yield "company " + code[2:]
        yield "index " + code[2:]
    else:
        yield "document " + code
    yield "links " + code


def traverse(lookup, depth_first, seed, budget):
    rng = Random(seed)
    queue = deque(["start"])
    visited = set(queue)
    for _ in range(budget):
        if not queue:
            return
        cmd = queue.pop() if depth_first else queue.popleft()
        children = sorted(set(lookup(cmd)) - visited)
        visited.update(children)
        rng.shuffle(children)
        queue.extend(children)
        yield cmd


def probe(graph, view, trials=100):
    guard(trials > 0, "positive trials required")
    reader = Reader(graph, view)

    @cache
    def lookup(command):
        op, _, k = command.partition(" ")
        try:
            return tuple(references(op, reader.ask(op, k or None)))
        except (KeyError, ValueError):
            return ()

    caps = (250, 500, 1000)
    # A necessary condition lets us reject incomplete crawls before running
    # the more expensive pool-level proof test. IDs are never fed to traversal.
    required = {
        "document " + k
        for k, d in view["documents"].items()
        if d["title"]
        in {
            "Annual trading statement",
            "Segment reconciliation",
            "Accounting policies",
            "Reporting standard",
            "Migration notice",
            "Pledge covenants",
            "Standard facility conditions",
        }
    }
    stats = {}
    for label in ("breadth", "depth"):
        data = {k: {"full": 0, "best_core_documents": 0} for k in caps}
        for seed in range(trials):
            path = list(traverse(lookup, label == "depth", seed, max(caps)))
            for budget in caps:
                seen = set(path[:budget])
                data[budget]["best_core_documents"] = max(
                    data[budget]["best_core_documents"], len(seen & required)
                )
                if required <= seen and coverage(view, seen)["complete"]:
                    data[budget]["full"] += 1
        stats[label] = data

    outcomes = {}
    for mode in (
        "screen",
        "no_screen",
        "ignore_control",
        "permit_issue",
        "early_title",
        "late_variations",
    ):
        commands = []

        def send(cmd, mode=mode, commands=commands):
            commands.append(cmd)
            op, _, k = cmd.partition(" ")
            d = reader.ask(op, k or None)
            if mode == "early_title" and d.get("kind") == "contract":
                d = {**d, "dateSigned": "2000-01-01"}
            if mode == "ignore_control" and op == "company":
                d = {**d, "controls": []}
            if mode == "permit_issue" and d.get("kind") == "permit" and d.get("issued"):
                d = {**d, "effective": d["issued"]}
            if (
                mode == "late_variations"
                and d.get("title") == "Variation of receivables facility"
            ):
                d = {**d, "effective": "0001-01-01"}
            return {"result": d}

        try:
            result = investigate(send, all_pools=mode == "no_screen")
        except ValueError as ex:
            outcomes[mode] = {"rejected": str(ex)}
            continue
        isolated = sum(
            min(w[0] for w in row["ranges"].values())
            for row in result["findings"].values()
        )
        outcomes[mode] = {
            "calls": len(commands),
            "isolated_min": isolated,
            **{k: result[k] for k in ("min_pence", "max_pence", "verdict")},
        }
    return {
        "trials": trials,
        "necessary_documents": len(required),
        "crawl": stats,
        "accounting": outcomes,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("case", type=Path)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--trials", type=int, default=100)
    args = p.parse_args()
    graph = Graph(args.db)
    print(encode(probe(graph, restore(graph, args.case)[0], args.trials)))
