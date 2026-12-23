"""Snapshot-backed graph. Overlay nodes are private simulation supplements."""

import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from .support import guard

NOTICE = "RESEARCH SIMULATION | Supplementary scenarios are fictional. No allegation about any real entity."
MAJORITY = {"ownership-of-shares-50-to-75-percent", "ownership-of-shares-75-to-100-percent"}


class Graph:
    def __init__(self, path, view=None):
        self.path = Path(path).resolve()
        self.view = view or {"nodes": [], "edges": []}
        with self.connect() as db:
            m = dict(db.execute("SELECT key,value FROM meta"))
        guard("id" in m, "unsealed snapshot")
        self.id = m["id"]
        self.date = m["snapshot"]
        guard(not view or view["base"] == self.id, "snapshot mismatch")

    def connect(self):
        c = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        c.row_factory = sqlite3.Row
        return closing(c)

    def resolve(self, company):
        s = company.strip()
        with self.connect() as db:
            r = db.execute("SELECT * FROM company WHERE number=?", (s.upper(),)).fetchall()
            if not r:
                r = db.execute(
                    "SELECT * FROM company WHERE name=? COLLATE NOCASE LIMIT 2", (s,)
                ).fetchall()
        guard(len(r) == 1, "company absent or ambiguous. Use the registered number")
        return dict(r[0])

    def node(self, key):
        for n in self.view["nodes"]:
            if n["id"] == key:
                return n
        if key.startswith("C:"):
            return dict(id=key, kind="company", **self.resolve(key[2:]))
        if key.startswith("F:"):
            with self.connect() as db:
                r = db.execute(
                    "SELECT * FROM filing WHERE id=? AND company IN (SELECT number FROM company)",
                    (key,),
                ).fetchone()
            if r:
                return dict(dict(r), kind="filing", facts=json.loads(r["facts"]))
        raise KeyError(key)

    def edges(self, key):
        """Yield incident edges, including incoming control and filing relationships."""
        yield from (e for e in self.view["edges"] if key in (e["from"], e["to"]))
        if key.startswith("F:"):
            yield {"from": "C:" + self.node(key)["company"], "kind": "filed", "to": key}
        if not key.startswith("C:"):
            return
        no = key[2:]
        with self.connect() as db:
            for f in db.execute("SELECT id FROM filing WHERE company=? ORDER BY id", (no,)):
                yield {"from": key, "kind": "filed", "to": f[0]}
            for r in db.execute(
                """SELECT child,parent,since,ended,rights,ref,origin FROM link l JOIN psc p
                ON l.record=p.rowid WHERE child=? OR parent=? ORDER BY origin""",
                (no, no),
            ):
                yield {
                    "from": "C:" + r["parent"],
                    "to": "C:" + r["child"],
                    "kind": "corporate_psc",
                    **{k: r[k] for k in ("since", "ended", "rights", "ref", "origin")},
                }

    def profile(self, target):
        firm = self.resolve(target)
        guard(firm["status"] == "Active", "target must be active at the snapshot")
        co = firm["number"]
        with self.connect() as db:
            latest = db.execute(
                """SELECT * FROM filing WHERE company=? AND available<=?
               ORDER BY period DESC,available DESC,id LIMIT 2""",
                (co, self.date),
            ).fetchall()
            guard(
                latest, "no indexed accounts for this company. Import the relevant accounts release"
            )
            f = latest[0]
            guard(
                len(latest) == 1 or latest[1]["period"] != f["period"],
                "multiple accounts for period. Resolve amendments",
            )
            guard(f["period"] <= f["available"], "impossible filing chronology")
            parents = []
            for r in db.execute(
                """SELECT parent,since,ended,rights,ref,origin,name FROM link l JOIN psc p ON l.record=p.rowid
              JOIN company c ON l.parent=c.number WHERE l.child=? AND c.status='Active' ORDER BY parent,origin""",
                (co,),
            ):
                if (
                    re.fullmatch(r"\d{4}-\d\d-\d\d", r["since"] or "")
                    and r["since"] <= f["period"]
                    and not r["ended"]
                    and set(r["rights"].split("|")) & MAJORITY
                ):
                    parents.append(dict(r))
        facts = json.loads(f["facts"])
        return dict(
            base=self.id,
            snapshot=self.date,
            company=firm,
            filing=dict(dict(f), facts=facts),
            controllers=parents,
        )

    def apply(self, view):
        return Graph(self.path, view)

    def restore(self):
        return Graph(self.path)
