"""Read-only projections of matched register records through the existing docket."""

import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

from ..investigation.resolve import digest
from ..support import guard


def page(items, key, offset, size):
    guard(offset % size == 0 and (offset == 0 or offset < len(items)), "invalid page")
    return {
        "items": items[offset : offset + size],
        "next": f"{key}/{offset + size}" if len(items) > offset + size else None,
    }


class Source:
    def __init__(self, g, db):
        self.g = g
        self.path = Path(db).resolve()
        self.db = sqlite3.connect(
            self.path.as_uri() + "?mode=ro", uri=True, check_same_thread=False
        )
        self.manifest = json.loads(
            self.db.execute("SELECT binding FROM meta").fetchone()[0]
        )
        guard(self.manifest["base"] == g.id, "different registry")
        self.base = sqlite3.connect(
            g.path.as_uri() + "?mode=ro", uri=True, check_same_thread=False
        )
        self.base.row_factory = sqlite3.Row
        self.firm = lru_cache(24000)(self.firm)
        self.ledger = lru_cache(12000)(self.ledger)
        self.direct = lru_cache(24000)(self.direct)

    def close(self):
        self.db.close()
        self.base.close()

    def firm(self, no):
        guard(re.fullmatch("[A-Z0-9]{8}", no), "company number required")
        row = self.base.execute(
            "select number,name,industry,status,incorporated from company where number=?",
            (no,),
        ).fetchone()
        guard(row, "missing company")
        return dict(row)

    def direct(self, no, reverse=False):
        col = "child" if reverse else "parent"
        rows = self.base.execute(
            "select parent,child,since,ended,rights from link join psc on record=psc.rowid where "
            + col
            + "=?",
            (no,),
        )
        return [
            {
                "parent": r[0],
                "child": r[1],
                "since": r[2] or None,
                "ended": r[3] or None,
                "rights": sorted(r[4].split("|")),
            }
            for r in rows
        ]

    def ledger(self, no):
        return [
            dict(row=i, kind=k, **json.loads(body))
            for i, k, body in self.db.execute(
                "select id,kind,body from party join data using(id) where company=? order by id",
                (no,),
            )
        ]

    def validate(self, view):
        guard(digest(self.manifest) == view["sources"], "different release")


class Reader:
    def __init__(self, source, view):
        source.validate(view)
        self.source = source
        self.view = view

    def edges(self, no, reverse=False):
        change = self.view.get("change", {})
        rows = [
            {**r, "since": change["since"]} if r == change.get("edge") else r
            for r in self.source.direct(no, reverse)
        ]
        return sorted(
            rows,
            key=lambda e: (
                e["parent"],
                e["child"],
                e["since"] or "",
                e["ended"] or "",
                e["rights"],
            ),
        )

    def ledger(self, no):
        change = self.view.get("change", {})
        update = change.get("move", {})
        rows = [r for r in self.source.ledger(no) if r["row"] not in update]
        rows.extend(self.ask("document", key) for key, co in update.items() if co == no)
        if "replace" in change:
            link = change["replace"]
            if no == link["from"]:
                rows = [r for r in rows if r["row"] not in link["rows"]]
            elif no == link["to"]:
                rows.extend(self.ask("document", key) for key in link["rows"])
            else:
                rows = [
                    self.ask("document", r["row"]) if r["row"] in link["rows"] else r
                    for r in rows
                ]
        amounts = change.get("amounts", {})
        return sorted(
            [
                dict(r, pence=amounts[r["row"]]) if r["row"] in amounts else r
                for r in rows
            ],
            key=lambda r: r["row"],
        )

    def ask(self, op, key=None):
        s = self.source
        if op == "start" and key is None:
            return self.view["start"]
        guard(
            key
            and key.isascii()
            and key.isprintable()
            and "*" not in key
            and "?" not in key,
            "exact reference",
        )
        if op == "lookup":
            v = s.g.resolve(key)
            guard(v["name"].upper() == key.upper(), "name lookup")
            return s.firm(v["number"])
        if op == "document":
            item = s.db.execute(
                "select kind,body from data where id=?", (key,)
            ).fetchone()
            guard(item, "unknown row")
            row = dict(kind=item[0], row=key, **json.loads(item[1]))
            move = self.view.get("change", {}).get("move", {})
            if key in move:
                row["company"] = move[key]
            link = self.view["change"].get("replace")
            if link and key in link["rows"]:
                if "company" in row:
                    row["company"] = link["to"]
                else:
                    row["companies"] = [
                        link["to"] if x == link["from"] else x for x in row["companies"]
                    ]
            if key in self.view["change"].get("amounts", {}):
                row["pence"] = self.view["change"]["amounts"][key]
            return row
        name, sep, tail = key.rpartition("/")
        if not sep or not tail.isdigit():
            name, tail = key, "0"
        i = int(tail)
        if "stress" in self.view["start"] and op in {"index", "search"}:
            from .funding_search import ask

            return ask(self, op, name, i)
        if "archives" in self.view["start"] and op in {"company", "search", "index"}:
            from .portals import ask

            return ask(self, op, name, i)
        if op == "search":
            rows = [
                {"row": r[0], "kind": r[1]}
                for r in s.db.execute(
                    "select id,kind from data where series=? order by id", (name,)
                )
            ]
            return page(rows, name, i, 12)
        firm = s.firm(name)
        if op == "company":
            return {
                **firm,
                "public_rows": len(self.ledger(name)),
                **page(self.edges(name), name, i, 10),
            }
        if op == "links":
            return page(self.edges(name, True), name, i, 10)
        if op == "index":
            return page(self.headers(name), name, i, 12)
        raise ValueError("unknown operation")

    def headers(self, name):
        fields = {
            "row",
            "kind",
            "competition",
            "project",
            "lead",
            "start",
            "status",
            "date",
            "scheme",
            "fy",
            "ocid",
            "lots",
            "deadline",
        }
        return [{k: v for k, v in r.items() if k in fields} for r in self.ledger(name)]
