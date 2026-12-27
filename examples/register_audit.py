"""Operator-side replication of a paired directory and frozen blind trials."""

import argparse
import hashlib
from contextlib import closing
from pathlib import Path

from scandalgen.graph import Graph
from scandalgen.investigation.pack import load_json
from scandalgen.registers.build import certify
from scandalgen.registers.check import grade
from scandalgen.registers.reader import Reader, Source
from scandalgen.support import encode, guard


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_pair(source, folder):
    plan = load_json(folder / "plan.json")
    arms = certify(source, plan)
    hashes = []
    for arm, stored in zip(arms, ("control", "plant")):
        path = folder / stored / "private.json"
        guard(encode(load_json(path)) == encode(arm), "cannot replicate sealed pair")
        hashes.append(sha(path))
    base, altered = arms
    u, v = [Reader(source, x["view"]) for x in arms]
    change = altered["view"]["change"]
    if "amounts" in change:
        codes = sorted(change["amounts"])
        original = [u.ask("document", key) for key in codes]
        revised = [v.ask("document", key) for key in codes]
        guard(
            sum(row["pence"] for row in original)
            == sum(row["pence"] for row in revised),
            "unbalanced change",
        )
        for a, b in zip(original, revised):
            guard(
                a["pence"] != b["pence"] and dict(a, pence=b["pence"]) == b,
                "extraneous differences",
            )
        guard(base["truth"]["records"] == altered["truth"]["records"], "scope changed")
        guard(
            max(x["truth"]["base"] for x in arms) <= plan["limit"],
            "ordinary shortfall gives away verdict",
        )
        if "width" in plan:
            # Monetary fields are the only mutable values. Check every possible
            # header containing them, including pages behind common words.
            from scandalgen.registers.funding import title
            from scandalgen.registers.funding_search import catalogue
            from scandalgen.registers.portals import portal

            postings = catalogue(source)[0]
            for row in original:
                p = portal(row)
                for term in sorted(
                    set(title(row["title"]).split()) | {"@" + row["company"]}
                ):
                    offset = postings[p, term].index(row["row"]) // 8 * 8
                    op = "index" if term.startswith("@") else "search"
                    key = p + ":" + term.lstrip("@") + (f"/{offset}" if offset else "")
                    guard(u.ask(op, key) == v.ask(op, key), "changed search result")
    if "edge" in change:
        link = change["edge"]
        revised = dict(link, since=change["since"])
        guard(
            revised in v.edges(link["parent"])
            and revised in v.edges(link["child"], True),
            "control mismatch",
        )
    if "replace" in change or "move" in change:
        for code in change.get("move", {}) or change["replace"]["rows"]:
            row = v.ask("document", code)
            for x in row.get("companies", [row.get("company")]):
                guard(row in v.ledger(x), "missing reciprocal copy")
    return {
        "case_sha256": hashes,
        "calls": [x["report"]["trace"]["calls"] for x in arms],
    }


def audit_trial(source, folder):
    metadata = load_json(folder / "trial.json")
    case = load_json(folder / "private.json")
    guard(metadata["private"] == sha(folder / "private.json"), "case hash mismatch")
    guard(
        metadata["client"] == sha(folder / "investigator" / "docket"),
        "client hash mismatch",
    )
    guard(metadata["budget"] == case["view"]["start"]["budget"], "budget mismatch")
    answer = folder / "submission.json"
    guard(
        sha(answer) == sha(folder / "investigator" / "answer.json"), "changed response"
    )
    result = grade(
        source,
        case["view"],
        case["truth"],
        folder / "receipts.sqlite",
        load_json(answer),
    )
    guard(
        encode(result) == encode(load_json(folder / "result.json")),
        "non-reproducible grade",
    )
    return {
        "case_sha256": metadata["private"],
        "answer_sha256": sha(answer),
        "grade_sha256": sha(folder / "result.json"),
        "passed": result["passed"],
        "correct_verdict": result["checks"]["verdict"],
        "calls": result["trace"]["calls"],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="private/uk.sqlite")
    p.add_argument("--records", default="private/registers.sqlite")
    p.add_argument("--trials", action="store_true")
    p.add_argument("folders", type=Path, nargs="+")
    args = p.parse_args()
    run = audit_trial if args.trials else audit_pair
    with closing(Source(Graph(args.db), args.records)) as source:
        print(encode([run(source, d) for d in args.folders]))
