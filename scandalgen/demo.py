"""Project a tiny real-data test fixture from the same snapshot for portable testing."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .bulk import SCHEMA, private
from .graph import Graph
from .model import digest


def select(graph):
    targets = ("03082062", "11779182", "15218543", "01755958")
    with graph.connect() as db:
        rels = [
            dict(r)
            for t in targets
            for r in db.execute(
                "SELECT p.* FROM link l JOIN psc p ON p.rowid=l.record WHERE l.child=? OR l.parent=? ORDER BY p.origin",
                (t, t),
            )
        ]
        numbers = set(targets) | {r[k] for r in rels for k in ("company", "controller")}
        companies = [graph.resolve(k) for k in sorted(numbers)]
        filings = [
            dict(r)
            for k in sorted(numbers)
            for r in db.execute("SELECT * FROM filing WHERE company=? ORDER BY id", (k,))
        ]
    return {
        "derived_from": graph.id,
        "date": graph.date,
        "company": companies,
        "filing": filings,
        "psc": rels,
    }


def create(path, fixture="data/demo.json"):
    data = json.loads(Path(fixture).read_text(encoding="utf-8"))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=False)
    private(path)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        for table in ("company", "psc", "filing"):
            cols = [r[1] for r in db.execute("pragma table_info(" + table + ")")]
            db.executemany(
                "INSERT INTO " + table + " VALUES(" + ",".join("?" for k in cols) + ")",
                ([r[k] for k in cols] for r in data[table]),
            )
        db.execute(
            "CREATE TABLE link AS SELECT rowid AS record,company AS child,controller AS parent FROM psc"
        )
        db.executemany(
            "INSERT INTO meta VALUES(?,?)",
            [("snapshot", data["date"]), ("id", "fixture-" + digest(data))],
        )
        db.commit()
    path.chmod(0o400)
    return Graph(path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("--fixture", default="data/demo.json")
    a = p.parse_args()
    print(create(a.path, a.fixture).id)
