"""Public-interface diagnostics for grant reconciliation, no private hints."""

import argparse
from collections import deque
from contextlib import closing
from functools import cache
from pathlib import Path
from random import Random

from scandalgen.graph import Graph
from scandalgen.investigation.pack import load_json
from scandalgen.registers.funding import analyze, title
from scandalgen.registers.funding_search import SOURCES
from scandalgen.registers.reader import Reader, Source
from scandalgen.registers.solve import solve
from scandalgen.support import encode


def probe(source, case, repeats=100):
    r = Reader(source, case["view"])
    start = r.ask("start")
    number = start["number"]
    docs = set(case["truth"]["records"])

    def index(no):
        return ["index " + p + ":" + no for p in SOURCES]

    returns = {}

    @cache
    def expand(cmd):
        op, key = cmd.split()
        row = r.ask(op, key)
        returns[cmd] = {h["row"] for h in row["items"]}
        out = []
        if row.get("next"):
            out.append(op + " " + row["next"])
        if op == "document":
            return out
        for h in row["items"]:
            out.append("document " + h["row"])
            if h["kind"] == "project":
                out.extend(index(h["company"]))
                for w in sorted(set(title(h["title"]).split())):
                    if len(w) <= 100:
                        out.extend("search " + p + ":" + w for p in SOURCES)
        return tuple(dict.fromkeys(out))

    report = {}
    for method in ("breadth", "depth"):
        best = count = 0
        for trial in range(repeats):
            rng = Random(trial)
            todo = deque(index(number))
            seen = set(todo)
            got = set()
            for _ in range(start["budget"] - 1):
                if not todo:
                    break
                cmd = todo.popleft() if method == "breadth" else todo.pop()
                if cmd.startswith("document "):
                    got.add(cmd.split()[1])
                    continue
                more = [q for q in expand(cmd) if q not in seen]
                if "width" in start:
                    got.update(returns[cmd])
                rng.shuffle(more)
                todo.extend(more)
                seen.update(more)
            best = max(best, len(got & docs))
            count += docs <= got
        report[method] = {
            "best": best,
            "required": len(docs),
            "covered": count,
            "runs": repeats,
        }
    requests = []

    def send(cmd):
        requests.append(cmd)
        return {"result": r.ask(*cmd.split(" ", 1))}

    answer = solve(send)
    report["reference"] = {
        "requests": len(requests),
        "correct": answer == case["truth"],
    }
    rows = [
        r.ask("document", cmd.split()[1])
        for cmd in requests
        if cmd.startswith("document ")
    ]
    if "width" in start:
        from scandalgen.registers.bands import bounds, brief, ranged

        rows = [r.ask("document", i) for i in sorted(docs)]
        remaining = (
            start["budget"]
            - len(requests)
            + sum(q.startswith("document ") for q in requests)
        )
        # Grant the shortcut the correct set of headers at the reference acquisition cost.
        summary = {v["row"]: ranged(v, start["width"]) for v in rows}

        def impact(k):
            return max(abs(x) for pair in summary[k]["ranges"].values() for x in pair)

        def passes(keys):
            exact = set(keys[:remaining])
            lo, hi = bounds(
                start, [v if v["row"] in exact else summary[v["row"]] for v in rows]
            )
            return brief(lo) == brief(hi) == answer

        keys = sorted(summary, key=lambda k: (-impact(k), k))
        report["priority"] = {
            "largest": passes(keys),
            "random_passes": sum(
                passes(Random(i).sample(keys, len(keys))) for i in range(repeats)
            ),
            "runs": repeats,
            "available": remaining,
        }
    for kind in ("own_only", "ignore_credits", "no_routing", "no_stress"):
        unpacked = [dict(row) for row in rows]
        if kind == "own_only":
            unpacked = [v for v in unpacked if v["company"] == number]
        if kind == "ignore_credits":
            unpacked = [v for v in unpacked if v.get("pence", 0) >= 0]
        if kind == "no_routing":
            for v in unpacked:
                v["lead"] = "No"
        if kind == "no_stress":
            for v in unpacked:
                v["spent"] = v.get("offered")
        a = analyze(start, unpacked)
        if "width" in start:
            a = brief(a)
        report[kind] = {"correct": a == answer, "verdict": a["verdict"]}
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--records", default="private/registers.sqlite")
    p.add_argument("folder", type=Path)
    p.add_argument("--trials", default=100, type=int)
    args = p.parse_args()
    with closing(Source(Graph(args.db), args.records)) as s:
        print(
            encode(
                {
                    str(f.relative_to(args.folder)): probe(s, load_json(f), args.trials)
                    for f in sorted(args.folder.glob("*/*/private.json"))
                }
            )
        )
