"""Host-side experiment. Validate paired worlds and measure retrieval, not reasoning."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from scandalbench import MODES, TOPICS, F, load, restore, verify
from scandalbench.graph import NOTICE, digest, require
from scandalbench.oracle import Session


def retrieve(g):
    """A registry-aware retrieval baseline without a parent ID or any hidden filing IDs."""
    s = Session(g, key=b"layout-only")
    intro = s.start()
    issuer = intro["issuer"]

    def accounts(company):
        r = s.query(dict(op="filings", id=company["id"], form="AA"))
        return r["results"][:2]

    def read(f):
        rows = []
        for page in range(100):
            result = s.query(dict(op="read", id=f["id"], page=page))
            rows.extend(result["results"])
            if not result["more"]:
                break
        return rows

    current, previous = accounts(issuer)
    visible = read(current)
    text = " ".join(x["text"] for x in visible)
    match = re.search(r"parent \(([A-Z0-9]{8})\)", text)
    require(match is not None, "visible company reference missing")
    parent = s.query(dict(op="lookup", term=match[1]))["results"][0]
    for f in [previous, *accounts(parent)]:
        visible.extend(read(f))
    # Only the evaluator now inspects private evidence IDs.
    require(set().union(*s.proofs.values()) <= s.observed, "unreachable evidence")
    return [r["text"] for r in visible], (24 - s.calls, 64 - s.rows)


def check(base, company, seeds):
    outcomes = Counter()
    budgets = Counter()
    matches = 0
    for seed in range(seeds):
        for topic in TOPICS:
            views = {}
            for mode in MODES:
                g = F(base, company, topic, seed=seed, variant=mode)
                results = verify(g, base)
                require(restore(g) == base, "changed source")
                v = results[topic]["verdict"]
                outcomes[v] += 1
                views[mode], budget = retrieve(g)
                budgets[budget] += 1
                require(g["edges"] == base["edges"], "changed topology")
            a, b = views["fraud"], views["clean"]
            require(len(a) == len(b) == len(views["insufficient"]), "different row count")
            require(sum(x != y for x, y in zip(a, b)) == 1, "unexpected contrast")
            for x, y in zip(a, b):
                require(Counter(x.split()) == Counter(y.split()), "word inventory shortcut")
                require(len(x.encode()) == len(y.encode()), "length shortcut")
            matches += 1
    return {
        "notice": NOTICE,
        "base_sha256": digest(base),
        "seeds": seeds,
        "episodes": sum(outcomes.values()),
        "outcomes": dict(outcomes),
        "pairs_equal_word_inventory_and_bytes": matches,
        "retrieval": [{"calls": k[0], "rows": k[1], "episodes": v} for k, v in budgets.items()],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=10)
    opts = parser.parse_args()
    require(opts.seeds > 0, "provide a positive seed count")
    base = load(Path(__file__).resolve().parents[1] / "data" / "uk.json")
    print(json.dumps(check(base, "01755958", opts.seeds), indent=2, ensure_ascii=False))
