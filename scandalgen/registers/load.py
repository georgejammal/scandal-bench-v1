"""Reduce public archives to comparable rows. Never import natural-person data."""

import gzip
import hashlib
import json
import re
import sqlite3
import zipfile
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from lxml import etree

from ..support import encode, guard


def pennies(x):
    if x is None or x == "":
        return None
    return int((Decimal(str(x)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def day(stamp):
    if not stamp:
        return None
    if str(stamp).isdigit():
        return str(date(1899, 12, 30) + timedelta(days=int(stamp)))
    return date.fromisoformat(stamp[:10]).isoformat()


def clean(name):
    return re.sub(
        r"[^A-Z0-9]", "", name.upper().replace("&", "AND").replace("LIMITED", "LTD")
    )


def xlsx(file):
    with zipfile.ZipFile(file) as z:
        strings = [
            "".join(e.itertext())
            for _, e in etree.iterparse(
                z.open("xl/sharedStrings.xml"), tag="{*}si", resolve_entities=False
            )
        ]
        for i, (_, row) in enumerate(
            etree.iterparse(
                z.open("xl/worksheets/sheet1.xml"), tag="{*}row", resolve_entities=False
            )
        ):
            data = {
                e.get("r").rstrip("0123456789"): strings[int(e[0].text)]
                if e.get("t") == "s"
                else e[0].text
                for e in row
                if len(e) and e[0].text
            }
            row.clear()
            if i == 0:
                guard(
                    data["M"] == "CRN"
                    and data["P"].startswith("Award Offered")
                    and data["R"].startswith("Actual Spend"),
                    "unrecognised project columns",
                )
            else:
                yield i + 1, data


def ods(file):
    with zipfile.ZipFile(file) as z:
        for i, (_, row) in enumerate(
            etree.iterparse(
                z.open("content.xml"), tag="{*}table-row", resolve_entities=False
            )
        ):
            if (
                row.getparent().get(
                    "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}name"
                )
                == "#Awards"
            ):
                data = []
                for cell in row:
                    data.extend(
                        ["".join(cell.itertext())]
                        * min(
                            26,
                            int(
                                cell.get(
                                    "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}number-columns-repeated",
                                    1,
                                )
                            ),
                        )
                    )
                    if len(data) >= 26:
                        break
                if (
                    len(data) >= 20
                    and data[0].startswith("360G-")
                    and data[3] == "GBP"
                    and data[8].startswith("GB-COH-")
                ):
                    yield i, data
            row.clear()


def procurement(file, match, stats):
    with gzip.open(file) as f:
        for line in f:
            p = json.loads(line, parse_float=Decimal)
            stats["processes"] += 1
            parties = {}
            for org in p.get("parties", []):
                ids = {
                    i.get("id")
                    for i in [org.get("identifier", {})]
                    + org.get("additionalIdentifiers", [])
                    if i.get("scheme") == "GB-COH" and i.get("id")
                }
                if len(ids) == 1:
                    parties[org["id"]] = match(ids.pop(), org.get("name", ""))
            tender = p.get("tender", {})
            close = day(tender.get("tenderPeriod", {}).get("endDate"))
            for kind, items, role in [
                ("bid", p.get("bids", {}).get("details", []), "tenderers"),
                ("award", p.get("awards", []), "suppliers"),
            ]:
                for pos, item in enumerate(items):
                    stats[kind + "_raw"] += 1
                    members = item.get(role, [])
                    companies = [parties.get(i["id"]) for i in members if "id" in i]
                    if (
                        not companies
                        or None in companies
                        or len(companies) != len(members)
                    ):
                        continue
                    val = item.get("value", {})
                    record = {
                        "ocid": p["ocid"],
                        "title": tender.get("title"),
                        "deadline": close,
                        "buyer": p.get("buyer", {}).get("name"),
                        "id": item.get("id"),
                        "status": item.get("status"),
                        "lots": item.get("relatedLots", []),
                        "companies": companies,
                    }
                    if kind == "award":
                        record.update(
                            date=day(item.get("date")),
                            pence=pennies(val.get("amount"))
                            if val.get("currency") == "GBP"
                            else None,
                        )
                    yield kind, p["ocid"], companies, record


def make(graph, folder, out):
    guard(not out.exists(), "new index required")
    stats = Counter()
    files = [
        "projects.xlsx",
        "grants.ods",
        "fts.jsonl.gz",
        "2021-to-2022.ods",
        "2022-to-2023.ods",
        "2023-to-2024.ods",
    ]
    hashes = {}
    for name in files:
        with (folder / name).open("rb") as f:
            hashes[name] = hashlib.file_digest(f, "sha256").hexdigest()
    with graph.connect() as base, sqlite3.connect(out) as db:
        db.executescript("""
        CREATE TABLE data(id TEXT PRIMARY KEY,kind TEXT,series TEXT,body TEXT);
        CREATE TABLE party(id TEXT,company TEXT);
        CREATE TABLE meta(binding TEXT);
        """)

        @lru_cache(None)
        def match(no, name):
            no = str(no).strip().upper()
            if no.isdigit():
                no = no.zfill(8)
            if re.fullmatch("[A-Z0-9]{8}", no) and name:
                r = base.execute(
                    "SELECT name FROM company WHERE number=?", (no,)
                ).fetchone()
                if r and clean(name) == clean(r[0]):
                    return no
            return None

        def add(kind, scope, companies, record):
            if not scope:
                return
            body = encode(record)
            code = (
                kind[0].upper()
                + hashlib.sha256(f"{kind}/{stats[kind]}".encode()).hexdigest()[:18]
            )
            db.execute("INSERT INTO data VALUES(?,?,?,?)", (code, kind, scope, body))
            for no in set(companies):
                db.execute("INSERT INTO party VALUES(?,?)", (code, no))
            stats[kind] += 1

        for _, d in xlsx(folder / files[0]):
            stats["project_raw"] += 1
            co = match(d.get("M", ""), d.get("K", ""))
            if not co:
                continue
            add(
                "project",
                d.get("A"),
                [co],
                {
                    "competition": d.get("A"),
                    "round": d.get("B"),
                    "application": d.get("E"),
                    "project": d.get("F"),
                    "title": d.get("G"),
                    "product": d.get("J"),
                    "company": co,
                    "lead": d.get("L"),
                    "start": day(d.get("N")),
                    "end": day(d.get("O")),
                    "offered": pennies(d.get("P")),
                    "cost": pennies(d.get("Q")),
                    "spent": pennies(d.get("R")),
                    "participation": d.get("S"),
                    "status": d.get("T"),
                    "size": d.get("U"),
                },
            )
        for year, file in enumerate(files[3:] + [files[1]], 2021):
            for _, d in ods(folder / file):
                stats["grant_coh"] += 1
                co = match(d[8][7:], d[9])
                if co:
                    add(
                        "grant",
                        d[5],
                        [co],
                        {
                            "fy": year,
                            "award": d[0],
                            "title": d[1],
                            "scheme": d[5],
                            "programme": d[6],
                            "date": day(d[7]),
                            "company": co,
                            "pence": pennies(d[4]),
                            "funder": d[17],
                            "method": d[19],
                        },
                    )
        for row in procurement(folder / files[2], match, stats):
            add(*row)
        db.executescript("""CREATE INDEX by_type ON data(kind,series,id);
        CREATE INDEX by_company ON party(company,id);CREATE INDEX by_row ON party(id);""")
        manifest = {
            "projection": 1,
            "sources": hashes,
            "base": graph.id,
            "counts": dict(stats),
        }
        db.execute("INSERT INTO meta VALUES(?)", (encode(manifest),))
        return manifest
