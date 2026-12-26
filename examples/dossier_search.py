"""Unranked exact-reference searches. No direct access to hidden answer labels."""

import argparse
from collections import deque
from pathlib import Path
from random import Random

from scandalgen import Graph
from scandalgen.dossier.harness import verify_view
from scandalgen.dossier.recovery import solve
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode


def follow(command, item):
    op = command.split()[0]
    if op == "start":
        yield from ("book " + key for key in item["books"])
        yield from ("company " + item[k] for k in ("seller", "reseller", "funder"))
        if "directory" in item:
            yield "terms " + item["directory"]
            yield "terms " + item["amendments"]
    elif op == "filing":
        if item.get("more"):
            yield "filing " + item["more"]
        for _, _, neighbor in item["links"]:
            yield "filing " + neighbor
    elif op == "terms":
        if item["next"]:
            yield "terms " + item["next"]
        if item["series"] == "directory":
            yield from ("filing " + e["entry"] for e in item["entries"])
    elif op == "book":
        yield from (k + " " + item[k] for k in ("advice", "manifest"))
        yield "filing " + item["payment"]
        yield from (
            "filing " + line["benchmark"]
            for line in item["claims"]
            if "benchmark" in line
        )


def search(ask, depth, seed):
    rng = Random(seed)
    stack = deque(["start"])
    found = {"start"}
    visits = set()
    budget = 1
    while stack and len(visits) < budget:
        cmd = stack.pop() if depth else stack.popleft()
        page = ask(cmd)
        visits.add(cmd)
        if cmd == "start":
            budget = page["budget"]
        links = sorted(set(follow(cmd, page)) - found)
        rng.shuffle(links)
        stack.extend(links)
        found.update(links)
    return visits


def baseline(graph, view, trials):
    reader = Reader(graph, view)

    def ask(cmd):
        return reader.ask(*cmd.split())

    _, needed = solve(ask)
    output = {"needed": len(needed)}
    for depth in (False, True):
        hits = [len(needed & search(ask, depth, seed)) for seed in range(trials)]
        output["dfs" if depth else "bfs"] = {
            "successes": hits.count(len(needed)),
            "max_seen": max(hits),
            "trials": trials,
        }
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="private/uk.sqlite")
    parser.add_argument("case", type=Path)
    parser.add_argument("--trials", type=int, default=1000)
    a = parser.parse_args()
    g = Graph(a.db)
    print(encode(baseline(g, verify_view(g, a.case), a.trials)))


if __name__ == "__main__":
    main()
