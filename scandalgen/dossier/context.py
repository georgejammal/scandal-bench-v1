"""External evidence indexed alongside the unmodified Companies House graph.

Identifiers for parties, lots and awards have release scope. Site observations
are register entries, never inferred corporate identities or shipment histories.
"""

import csv
import gzip
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from ..bulk import key
from ..investigation.resolve import digest
from ..procurement.ingest import _date, _identity, snapshot
from ..procurement.source import parse_detail
from ..support import Infeasible, encode, guard


def ref(kind, *path):
    return kind + "-" + digest(path)[:24]


def fields(obj, keys):
    return {k: obj[k] for k in keys.split() if k in obj}


def release_day(value):
    """Compare publication instants as UTC days. Leave contract dateSigned as filed."""
    stamp = datetime.fromisoformat(value)
    guard(stamp.tzinfo, "undated timezone")
    return stamp.astimezone(UTC).date().isoformat()


def notice(code):
    m = re.fullmatch(r"(\d{4})/S 000-(\d{6})", code)
    return m[2] + "-" + m[1] if m else None


class Context:
    def __init__(self, graph, close):
        guard(
            not graph.view["nodes"] and not graph.view["edges"],
            "need unmodified company snapshot",
        )
        guard(_date(graph.date) <= _date(close), "company snapshot after cutoff")
        self.graph = graph
        self.close = close
        self.nodes = {}
        self.links = set()
        self.sources = {}
        self.excluded = Counter()
        self.pending = []
        self.holders = {}
        self.candidates = defaultdict(set)

    def node(self, kind, path, **data):
        code = ref(kind, *path)
        obj = dict(kind=kind, **data)
        guard(self.nodes.setdefault(code, obj) == obj, "conflicting source identifier")
        return code

    def link(self, a, role, b):
        self.links.add((a, role, b))

    def company(self, origin, number, name):
        if not isinstance(number, str) or not re.fullmatch("[A-Z0-9]{8}", number):
            self.excluded["no_canonical_number"] += 1
            return
        try:
            firm = self.graph.resolve(number)
        except Infeasible:
            self.excluded["absent_from_snapshot"] += 1
            return
        if firm["number"] != number or not key(name) or key(firm["name"]) != key(name):
            self.excluded["registration_name_conflict"] += 1
            return
        ident = "C:" + number
        self.nodes[ident] = {"kind": "registry_pointer", "number": number}
        self.link(
            origin,
            "supplier_registration"
            if origin.startswith("payment-")
            else "registered_as",
            ident,
        )
        self.candidates[key(name)].add(ident)

    def process(self, ocid):
        guard(
            isinstance(ocid, str)
            and re.fullmatch(r"ocds-[A-Za-z0-9]{6}-[A-Za-z0-9._-]+", ocid),
            "bad process id",
        )
        return self.node("process", [ocid], ocid=ocid)

    def payment(self, row, detail=None):
        guard(_date(row["paid"]) <= _date(row["published"]), "negative publication lag")
        if row["published"] > self.close:
            self.excluded["future_payment"] += 1
            return
        ident = self.node("payment", [row["id"]], **row)
        self.link(ident, "paid_under", self.process(row["ocid"]))
        code = notice(row["contract"])
        if code:
            self.pending.append(
                (ident, "cites_notice", ref("release", row["ocid"], code))
            )
        if detail:
            _identity(detail, row["id"], row["title"])
            extra = parse_detail(detail)
            guard(
                all(extra[k] == v for k, v in row.items() if k not in {"id", "title"}),
                "detail drift",
            )
            self.company(ident, extra.get("supplier_number"), row["supplier"])

    def release(self, ocid, r):
        guard(r["ocid"] == ocid and r["id"], "release scope mismatch")
        if release_day(r["date"]) > self.close:
            self.excluded["future_release"] += 1
            return
        scope = (ocid, r["id"])
        release = self.node("release", scope, **fields(r, "id date tag ocid"))
        self.link(self.process(ocid), "published", release)
        for link in r.get("relatedProcesses", []):
            if link.get("scheme") == "ocid" and link.get("identifier"):
                self.link(release, "related_process", self.process(link["identifier"]))
        for party in r.get("parties", []):
            p = self.node(
                "party", (*scope, party["id"]), **fields(party, "id name roles")
            )
            self.link(release, "names", p)
            numbers = {
                i.get("id")
                for i in [
                    party.get("identifier", {}),
                    *party.get("additionalIdentifiers", []),
                ]
                if i.get("scheme") == "GB-COH"
            }
            if len(numbers) == 1:
                self.company(p, numbers.pop(), party.get("name", ""))
            elif numbers:
                self.excluded["ambiguous_number"] += 1
        if "id" in r.get("buyer", {}):
            self.pending.append(
                (release, "buyer", ref("party", *scope, r["buyer"]["id"]))
            )
        tender = r.get("tender", {})
        for kind, rows in [
            ("tender", [tender] if tender else []),
            ("lot", tender.get("lots", [])),
            ("award", r.get("awards", [])),
            ("contract", r.get("contracts", [])),
            ("bid", r.get("bids", {}).get("details", [])),
        ]:
            for ordinal, obj in enumerate(rows):
                parent = self.node(
                    kind,
                    (*scope, obj.get("id") or {"unreferenced_position": ordinal}),
                    **fields(
                        obj,
                        "id title status period dateSigned date value classification statusDetails contractPeriod",
                    ),
                )
                self.link(release, "includes", parent)
                if kind == "contract" and obj.get("awardID"):
                    self.pending.append(
                        (parent, "awarded_by", ref("award", *scope, obj["awardID"]))
                    )
                for party in obj.get("suppliers", []) + obj.get("tenderers", []):
                    if "id" in party:
                        self.pending.append(
                            (
                                parent,
                                "supplier" if kind == "award" else "bidder",
                                ref("party", *scope, party["id"]),
                            )
                        )
                for lot in obj.get("relatedLots", []):
                    self.pending.append((parent, "concerns", ref("lot", *scope, lot)))
                for group, child in [
                    ("items", "item"),
                    ("documents", "document_reference"),
                    ("amendments", "amendment"),
                    ("proposedAmendments", "proposal"),
                    ("milestones", "milestone"),
                ]:
                    for pos, entry in enumerate(obj.get(group, [])):
                        page = self.node(
                            child,
                            (parent, group, pos),
                            **fields(
                                entry,
                                "id title type documentType classification date datePublished dateModified dueDate dateMet status relatedLot",
                            ),
                        )
                        self.link(parent, group, page)
                        if entry.get("relatedLot"):
                            self.pending.append(
                                (
                                    page,
                                    "concerns",
                                    ref("lot", *scope, entry["relatedLot"]),
                                )
                            )
                        self.classify(page, entry)
                self.classify(parent, obj)

    def classify(self, ident, obj):
        for c in [
            obj.get("classification", {}),
            *obj.get("additionalClassifications", []),
        ]:
            if c.get("scheme") == "CPV" and c.get("id"):
                self.link(
                    ident, "classified", self.node("cpv", [c["id"]], code=c["id"])
                )

    def registration(self, item):
        number = item["registrationNumber"]
        name = item["holder"]["name"]
        site = item.get("site", {})
        stamp = item.get("effectiveDate")
        if not stamp or _date(stamp) > _date(self.close):
            self.excluded["undated_or_future_permit"] += 1
            return
        # Never copy the name or address of an unverified site operator.
        # A matching name is a search lead even if there is one register hit.
        candidates = set(self.candidates[key(name)])
        if name not in self.holders:
            try:
                firm = self.graph.resolve(name)
            except Infeasible:
                firm = None
            self.holders[name] = firm
        firm = self.holders[name]
        if firm and firm["name"].upper() == name.upper():
            code = "C:" + firm["number"]
            self.nodes[code] = {"kind": "registry_pointer", "number": firm["number"]}
            candidates.add(code)
        permit = self.node(
            "permit",
            [number],
            registration=number,
            effective=stamp,
            issued=item.get("issuedDate"),
            status=item.get("status", {}).get("comment"),
        )
        observed = self.node("site_entry", [number])
        self.link(permit, "describes", observed)
        for kind, label in (
            ("authority", item.get("localAuthority", {}).get("prefLabel")),
            ("site_type", site.get("siteType", {}).get("notation")),
        ):
            if label:
                self.link(observed, kind, self.node(kind, [label], label=label))
        for ident in candidates:
            self.link(permit, "name_lead_only", ident)

    def national(self, raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info = z.getinfo("waste-operations.csv")
            guard(info.file_size <= 64_000_000, "unexpected register size")
            with z.open(info) as f:
                rows = csv.DictReader(
                    io.TextIOWrapper(f, encoding="utf-8-sig", newline="")
                )
                seen = set()
                for row in rows:
                    number = row["Permit Number"]
                    guard(number and number not in seen, "duplicate or missing permit")
                    seen.add(number)
                    self.registration(
                        {
                            "registrationNumber": number,
                            "holder": {"name": row["Licence Holder Name"]},
                            "effectiveDate": row["Date Effective"],
                            "issuedDate": row["Issued Date"],
                            "status": {"comment": row["Status"]},
                            "site": {"siteType": {"notation": row["Site Type"]}},
                            "localAuthority": {"prefLabel": row["Local Authority"]},
                        }
                    )
                guard(seen, "empty register")

    def finish(self):
        for a, k, b in self.pending:
            if b in self.nodes:
                self.link(a, k, b)
            else:
                self.excluded["unresolved_" + k] += 1
        guard(
            all(a in self.nodes and b in self.nodes for a, _, b in self.links),
            "dangling evidence",
        )
        return {
            "base": self.graph.id,
            "snapshot": self.graph.date,
            "close": self.close,
            "nodes": self.nodes,
            "links": sorted(self.links),
            "sources": self.sources,
            "excluded": dict(self.excluded),
        }


def build(graph, folder: Path, close: str):
    """Load local captures only. Never silently use a compiled, later release."""
    c = Context(graph, close)

    def read(p):
        raw = p.read_bytes()
        c.sources[p.relative_to(folder).as_posix()] = sha256(raw).hexdigest()
        return raw

    for p in [
        folder / "raw/index.html",
        *sorted(folder.glob("raw/page-*.html")),
        *sorted(folder.glob("review/page-*.html")),
    ]:
        read(p)
    for uid, row in sorted(snapshot(folder).items()):
        p = folder / "details" / f"{uid}.html"
        c.payment(row, read(p) if p.exists() else None)
    for p in sorted((folder / "context/ocds").glob("*.json.gz")):
        raw = json.loads(gzip.decompress(read(p)))
        guard(len(raw["records"]) == 1, "expected one record per package")
        record = raw["records"][0]
        guard(p.name == record["ocid"] + ".json.gz", "package name mismatch")
        for r in record["releases"]:
            c.release(record["ocid"], r)
    bulk = folder / "context/waste-operations.zip"
    if bulk.exists():
        c.national(read(bulk))
    else:
        for entry in json.loads(read(folder / "context/permits-results.json"))["items"]:
            c.registration(entry)
    return c.finish()


def stats(context):
    return {
        "nodes": dict(Counter(n["kind"] for n in context["nodes"].values())),
        "edges": dict(Counter(k for _, k, _ in context["links"])),
        "files": len(context["sources"]),
        "skipped_links_or_records": context["excluded"],
        "digest": digest(context),
    }


def freeze(context, path):
    with path.open("xb") as out:
        out.write(gzip.compress(encode(context).encode(), mtime=0))
