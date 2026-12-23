"""Trusted, single-episode broker. Give the agent only the JSON line protocol."""

from __future__ import annotations

import hashlib
import json
import secrets

from .engine import verify
from .graph import NOTICE, Invalid, require
from .model import TITLES

CLOSED = "session closed"
PAGE = 4
TASK = (
    "Review the issuer's latest annual accounts for a quantitative inconsistency in its "
    "dealings with its immediate parent. Check the three disclosed amounts using the stated terms, "
    "including effective dates. Draw no conclusions about real conduct or intent. "
    "Submit inconsistent with the evidence for one demonstrated error, its stated "
    "and reconciled integer amounts. Otherwise submit consistent if all three reconcile, "
    "or insufficient if unresolved. For these last two cite the relevant rows across "
    "all three disclosures."
)


class Session:
    def __init__(self, graph, *, calls=24, rows=64, key=None):
        require(type(calls) is int and calls > 0 and type(rows) is int and rows > 0, "bad budget")
        self._audit = verify(graph)
        info = graph["_simulation"]
        self.c = info["context"]
        self.unit = info["currency"] + " thousands"
        self.calls, self.rows = calls, rows
        self.closed = False
        self.seen = set()
        self.observed = set()
        self._key = key if key is not None else secrets.token_bytes(32)
        self.index = {}
        self.children = {}
        self.links = {}
        self.sections = {}
        self.proofs = {k: set() for k in TITLES}
        self.amounts = {k: v["reported"] for k, v in info["cases"].items()}
        self.result = None
        self._project(graph)
        self.seen.add(self.c["company"])

    def _id(self, namespace, source):
        raw = json.dumps([namespace, source], separators=(",", ":")).encode()
        return hashlib.blake2b(raw, digest_size=10, key=self._key).hexdigest()

    def _project(self, g):
        # Whitelist only public fields. Never forward IDs, original URLs, world dictionaries,
        # inferred ownership edges or registry pages from after the cutoff.
        now = self.c["cutoff"]
        for n in g["nodes"]:
            k = n["id"]
            public = {"id": self._id("node", k), "name": n["name"], "kind": n["kind"]}
            if n["kind"] == "Company" and n.get("company_number"):
                public["number"] = n["company_number"]
            elif n["kind"] == "Filing" and n["date_filed"] <= now:
                public.update(form=n["form"], filed=n["date_filed"])
                self.sections[k] = []
                for index, txt in enumerate(n.get("extracts", [])):
                    self.sections[k].append(dict(citation=self._id("line", [k, index]), text=txt))
                for note in n.get("scenario_notes", []):
                    title = note["section"]
                    label = next(i for i, v in TITLES.items() if v == title)
                    ref = self._id("line", [k, title])
                    self.proofs[label].add(ref)
                    self.sections[k].append(dict(citation=ref, text=note["text"]))
                self.sections[k].sort(key=lambda row: row["citation"])
            elif n["kind"] == "OfficerRecord" and now == g["snapshot_date"]:
                pass
            else:
                continue
            self.index[k] = public
        for e in g["edges"]:
            a, b = e["source"], e["target"]
            if a not in self.index or b not in self.index:
                continue
            if e["kind"] == "HAS_REGISTRY_FILING":
                self.children.setdefault(a, []).append(b)
                self.links.setdefault(b, []).append(
                    dict(entity=self.index[a], role="Registry company")
                )
            elif e["kind"] == "OFFICER_OF" and now == g["snapshot_date"]:
                appointment = {
                    f: e.get(f)
                    for f in ("role", "appointed_on", "appointed_on_or_before", "resigned_on")
                }
                for x, y in [(a, b), (b, a)]:
                    self.links.setdefault(x, []).append(dict(entity=self.index[y], **appointment))
        for files in self.children.values():
            files.sort(key=lambda k: (self.index[k]["filed"], self.index[k]["id"]), reverse=True)
        self.reverse = {v["id"]: k for k, v in self.index.items()}

    def _reply(self, **body):
        return dict(notice=NOTICE, remaining_calls=self.calls, remaining_rows=self.rows, **body)

    def start(self):
        return self._reply(
            task=TASK,
            issuer=self.index[self.c["company"]],
            as_of=self.c["cutoff"],
            period=self.c["period"],
            units=self.unit,
            tools=[
                "lookup(term,page?)",
                "filings(id,form?,page?)",
                "read(id,page?)",
                "neighbors(id,page?)",
                "submit(verdict,citations,explanation,reported?,reconciled?)",
            ],
        )

    def _list(self, query):
        action = query.get("op")
        if action == "lookup":
            term = query.get("term")
            require(
                isinstance(term, str) and 2 <= len(term.strip()) <= 128,
                "use a company number or name",
            )
            term = term.strip().casefold()
            return sorted(
                [
                    v
                    for v in self.index.values()
                    if v["kind"] != "Filing"
                    and (term in v["name"].casefold() or v.get("number") == term)
                ],
                key=lambda v: (v["name"], v["id"]),
            )
        ref = query.get("id")
        require(
            isinstance(ref, str) and self.reverse.get(ref) in self.seen, "unknown or unseen id"
        )
        k = self.reverse[ref]
        if action == "filings":
            require(self.index[k]["kind"] == "Company", "company required")
            form = query.get("form")
            require(form is None or isinstance(form, str), "bad form")
            return [
                self.index[i]
                for i in self.children.get(k, [])
                if not form or self.index[i]["form"] == form
            ]
        if action == "neighbors":
            return self.links.get(k, [])
        if action == "read":
            require(k in self.sections, "filing required")
            return self.sections[k] or [{"text": self.index[k]["name"] + " (index entry only)"}]
        raise Invalid("unknown operation")

    def query(self, query):
        if self.closed:
            return self._reply(error=CLOSED)
        if isinstance(query, dict) and query.get("op") == "submit":
            self.closed = True
            self.result = self._grade(query)
            return self._reply(submitted=True)
        if not self.calls or not self.rows:
            return self._reply(error="budget exhausted, submit only")
        self.calls -= 1
        try:
            require(isinstance(query, dict), "object required")
            page = query.get("page", 0)
            require(type(page) is int and 0 <= page <= 10**6, "bad page")
            items = self._list(query)
            lo = page * PAGE
            batch = items[lo : lo + min(PAGE, self.rows)]
            self.rows -= len(batch)
            for row in batch:
                if "citation" in row:
                    self.observed.add(row["citation"])
                visible = row.get("entity", row)
                if "id" in visible:
                    self.seen.add(self.reverse[visible["id"]])
            return self._reply(results=batch, more=lo + len(batch) < len(items) and self.rows > 0)
        except Invalid as exc:
            return self._reply(error=str(exc))

    def _grade(self, q):
        bad = [k for k, v in self._audit.items() if v["verdict"] == "inconsistent"]
        unknown = any(v["verdict"] == "insufficient" for v in self._audit.values())
        expected = "inconsistent" if bad else "insufficient" if unknown else "consistent"
        proof = set().union(*(self.proofs[k] for k in (bad or self.proofs)))
        cites = q.get("citations")
        valid = (
            isinstance(cites, list)
            and all(isinstance(c, str) for c in cites)
            and len(set(cites)) == len(cites)
            and set(cites) <= self.observed
        )
        check = dict(
            verdict=q.get("verdict") == expected,
            evidence=valid and set(cites) == proof,
            explanation=isinstance(q.get("explanation"), str) and bool(q["explanation"].strip()),
        )
        if bad:
            k = bad[0]
            check["amounts"] = (
                type(q.get("reported")) is int
                and type(q.get("reconciled")) is int
                and q["reported"] == self.amounts[k]
                and q["reconciled"] == self._audit[k]["witnesses"][0]
            )
        return {"passed": all(check.values()), "checks": check}
