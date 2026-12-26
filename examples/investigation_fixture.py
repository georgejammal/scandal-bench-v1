"""Export a small real graph, never simulation evidence or answers."""

import argparse
import json
from pathlib import Path

from scandalgen import Graph
from scandalgen.investigation.resolve import select


def extract(graph, company, sectors, seed=21):
    (_seller, filing, _, _), _, pages = select(graph, company, seed, 9, 2, sectors)
    origins = {r["origin"] for p in pages.values() for r in p["controls"]}
    with graph.connect() as db:
        psc = [
            dict(r)
            for k in sorted(pages)
            for r in db.execute(
                "SELECT p.* FROM psc p JOIN link l ON l.record=p.rowid WHERE l.child=? ORDER BY origin",
                (k,),
            )
            if r["origin"] in origins
        ]
        firms = set(pages) | {r["controller"] for r in psc}
        return {
            "derived_from": graph.id,
            "date": graph.date,
            "company": [graph.resolve(k) for k in sorted(firms)],
            "psc": psc,
            "filing": [
                dict(
                    db.execute("SELECT * FROM filing WHERE id=?", (filing,)).fetchone()
                )
            ],
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("db")
    p.add_argument("out", type=Path)
    p.add_argument("--company", default="01069525")
    p.add_argument("--sector", default="71")
    args = p.parse_args()
    with args.out.open("x", encoding="utf-8") as fp:
        json.dump(extract(Graph(args.db), args.company, [args.sector]), fp, indent=2)
        fp.write("\n")
