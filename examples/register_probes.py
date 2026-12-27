"""Acquisition and shortcut diagnostics. Read only untouched private cases."""

import argparse
from collections import deque
from contextlib import closing
from functools import cache
from pathlib import Path
from random import Random

from scandalgen.graph import Graph
from scandalgen.investigation.pack import load_json
from scandalgen.registers.check import replay
from scandalgen.registers.portals import completeness
from scandalgen.registers.reader import Reader, Source
from scandalgen.registers.solve import solve
from scandalgen.support import encode


def probe(s, case, repeats=100):
    reader = Reader(s, case["view"])
    goal = set(case["truth"]["records"])

    @cache
    def read(cmd):
        return reader.ask(*cmd.split(" ", 1))

    start = read("start")
    root = "company " + start["number"]

    @cache
    def children(cmd):
        op = cmd.split()[0]
        v = read(cmd)
        out = []
        if v.get("next"):
            out.append(op + " " + v["next"])
        if op == "company":
            if "archives" in start:
                out.extend(
                    "index " + port + ":" + v["number"] for port in start["archives"]
                )
            elif v["public_rows"]:
                out.append("index " + v["number"])
            out.extend("company " + item["child"] for item in v["items"])
        if op == "index":
            out.extend("document " + row["row"] for row in v["items"])
        return tuple(out)

    result = {}
    for method in ("breadth", "depth"):
        certificates = 0
        best = 0
        for trial in range(repeats):
            rng = Random(trial)
            q = deque([root])
            seen = {root}
            commands = ["start"]
            docs = set()
            while q and len(commands) < start["budget"]:
                cmd = q.popleft() if method == "breadth" else q.pop()
                commands.append(cmd)
                if cmd.startswith("document "):
                    docs.add(cmd.split()[1])
                more = sorted(set(children(cmd)) - seen)
                rng.shuffle(more)
                q.extend(more)
                seen.update(more)
            best = max(best, len(goal & docs))
            if goal <= docs and (
                "archives" not in start
                or "bounds" in start
                or not completeness(reader, commands)["unresolved"]
            ):
                certificates += int(replay(reader, commands) == case["truth"])
        result[method] = {
            "covered": certificates,
            "best": best,
            "required": len(goal),
            "runs": repeats,
        }
    for name in ("current", "ever", "direct", "dated"):
        commands = []

        def send(cmd, name=name, commands=commands):
            commands.append(cmd)
            v = read(cmd)
            if cmd.startswith("company ") and name != "dated":
                es = v["items"]
                if name == "current":
                    es = [e for e in es if not e["ended"]]
                if name == "direct":
                    es = [e for e in es if e["parent"] == start["number"]]
                else:
                    es = [{**e, "since": "2016-04-06", "ended": None} for e in es]
                v = {**v, "items": es}
            return {"result": v}

        a = solve(send)
        result[name] = {
            "requests": len(commands),
            "minimum": a["minimum"],
            "correct": a == case["truth"],
            "verdict": a["verdict"],
        }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--records", default="private/registers.sqlite")
    p.add_argument("folder", type=Path)
    p.add_argument("--trials", type=int, default=100)
    args = p.parse_args()
    with closing(Source(Graph(args.db), args.records)) as source:
        print(
            encode(
                {
                    str(f.relative_to(args.folder)): probe(
                        source, load_json(f), args.trials
                    )
                    for f in sorted(args.folder.glob("*/*/private.json"))
                }
            )
        )
