"""Unranked exact-reference searches. No direct access to hidden answer labels."""

import argparse
from collections import deque
from pathlib import Path
from random import Random

from scandalgen import Graph
from scandalgen.dossier.escrow import economic_answer, infer
from scandalgen.dossier.harness import verify_view
from scandalgen.dossier.recovery import solve
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode


def follow(command, item):
    op = command.split()[0]
    if op == "start":
        yield from ("book " + key for key in item.get("volumes", item.get("books", [])))
        yield from ("filing " + code for code in item.get("ledgers", {}))
        yield from ("company " + item[k] for k in ("seller", "reseller", "funder"))
        if "directory" in item:
            yield "terms " + item["directory"]
            yield "terms " + item["amendments"]
    elif op == "filing":
        if "tests" in item:
            yield from ("confirm " + key for key in item["tests"])
            return
        if item.get("more"):
            yield "filing " + item["more"]
        for _, _, neighbor in item["links"]:
            yield "filing " + neighbor
    elif op == "terms":
        if item["next"]:
            yield "terms " + item["next"]
        if item["series"] == "directory":
            yield from ("filing " + e["entry"] for e in item["entries"])
    elif op == "book" and "claims" not in item:
        for f in item.values():
            yield from follow("filing", f["payment"])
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
    left = 0
    while stack and len(visits) < budget:
        cmd = stack.pop() if depth else stack.popleft()
        if cmd.startswith("confirm "):
            if left == 0:
                continue
            left -= 1
        page = ask(cmd)
        visits.add(cmd)
        if cmd == "start":
            budget = page["budget"]
            left = page["confirmation_budget"]
        links = sorted(set(follow(cmd, page)) - found)
        rng.shuffle(links)
        stack.extend(links)
        found.update(links)
    return visits


def baseline(graph, view, trials):
    reader = Reader(graph, view)

    def ask(cmd):
        return reader.ask(*cmd.split())

    secured = "volumes" in view["start"]
    _, needed = economic_answer(graph, view) if secured else solve(ask)
    output = {"required_documents": len(needed), "needed": len(needed)}
    for depth in (False, True):
        hits = []
        successes = 0
        for seed in range(trials):
            route = search(ask, depth, seed)
            hits.append(len(needed & route))
            if needed <= route:
                if secured:
                    replies = {
                        cmd.split()[1]: ask(cmd)
                        for cmd in route
                        if cmd.startswith("confirm ")
                    }
                    if any(len(x) != 1 for x in infer(view, replies).values()):
                        continue
                successes += 1
        output["dfs" if depth else "bfs"] = {
            "successes": successes,
            "max_documents": max(hits),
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
