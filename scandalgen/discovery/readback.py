"""Reference investigation uses only the three public operations."""

import itertools
from datetime import date, timedelta

from ..graph import MAJORITY, NOTICE
from ..investigation.reconcile import shared_path
from ..support import guard
from . import contract


def recover(ask, ablate=None):
    start = ask("start")
    seller, close = start["seller"], start["close"]
    guard(
        start["notice"] == NOTICE
        and start["mandate"] == contract.MANDATE
        and start["evidence_date"]
        == (date.fromisoformat(close) + timedelta(days=8)).isoformat(),
        "bad mandate",
    )
    seen = set()
    pages = {}

    def read(k, form=None):
        item = ask("read", k)
        guard(form is None or item["form"] == form, "wrong archive reference")
        seen.add(k)
        return item

    link = start["agreement"]
    for content, key in zip(
        (contract.POOL, contract.INDEX, contract.RULES, contract.REGISTER),
        ("appendix", "annex", "register", None),
    ):
        doc = read(link)
        guard(doc["text"] == content, "contract mismatch")
        if key:
            link = doc[key]

    def register(n):
        if n in pages:
            return
        page = ask("company", n)
        guard(page["number"] == n, "office mismatch")
        pages[n] = page
        for row in page["controls"]:
            if (
                row["since"] <= close
                and (not row["ended"] or row["ended"] > close)
                and MAJORITY.intersection(row["rights"])
            ):
                register(row["owner"])

    register(seller)

    def journal(k):
        item = read(k)
        rows = sorted(item["entries"], key=lambda x: x["revision"])
        guard(
            [x["revision"] for x in rows] == list(range(1, len(rows) + 1))
            and all(a["recorded"] < b["recorded"] for a, b in itertools.pairwise(rows)),
            "bad amendment history",
        )
        valid = [r for r in rows if r["recorded"] <= start["evidence_date"]]
        guard(valid, "no applicable entry")
        v = rows[-1] if ablate == "late" else valid[-1]
        kind = item["form"]
        if kind == "mandate":
            bits = []
            for n in (v["issuer"], v["ratifier"]):
                register(n)
                bits.append(not shared_path(pages, seller, n, close))
        else:
            guard(kind in ("release", "acknowledgment"), "unknown journal")
            fields = (
                ("first", "replacement") if kind == "release" else ("site", "central")
            )
            bits = [bool(v[x] and v[x] <= close) for x in fields]
        return [False, False] if ablate == kind else bits

    def route(k):
        flips = [0, 0]
        visited = set()
        while True:
            guard(k not in visited, "custody cycle")
            visited.add(k)
            note = read(k)
            if note["form"] == "master":
                return [(k, v) for v in flips]
            guard(
                note["form"] == "handover"
                and {note["standing"], note["amendment"]} == {"retain", "exchange"},
                "broken instruction",
            )
            for i, qualified in enumerate(journal(note["journal"])):
                cmd = note["amendment"] if qualified else note["standing"]
                flips[i] ^= int(cmd == "exchange")
            k = note["previous"]

    cursor = start["first_page"]
    packets = {}
    claims = set()
    total = 0
    while cursor:
        guard(cursor not in seen, "statement loop")
        page = read(cursor, "statement")
        for key in page["packets"]:
            guard(key not in packets, "duplicate packet")
            row = read(key, "packet")
            register(row["account"])
            invoices = row["invoices"]
            n = len(invoices)
            for ref, amount in invoices:
                guard(
                    ref not in claims and type(amount) is int and amount > 0,
                    "invalid invoice",
                )
                claims.add(ref)
                total += amount
            docs = [
                read(row[role], role) for role in ("dispatch", "inspection", "schedule")
            ]
            pairs = [x["marked"] for x in docs]
            tables = [x["rows"] for x in docs]
            for pair in pairs:
                guard(
                    len(set(pair)) == len(pair) == 2 and set(pair) <= set(range(n)),
                    "bad tray pair",
                )
            for t in tables:
                guard(
                    len(t) == n
                    and all(
                        len(set(v)) == len(v) == 3 and set(v) <= set(range(n))
                        for v in t
                    ),
                    "invalid compatibility table",
                )
            keys = list(zip(*(route(d["index"]) for d in docs)))
            packets[key] = {
                "pairs": pairs,
                "tables": tables,
                "keys": keys,
                "invoices": invoices,
            }
        cursor = page["continuation"]
    guard(start["outstanding_gbp"] == total, "ledger mismatch")
    return packets, seen, pages
