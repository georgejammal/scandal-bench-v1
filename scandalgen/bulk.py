"""Build a frozen SQLite graph from Companies House daily exports. No source writes."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import zipfile
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS source(file TEXT PRIMARY KEY,sha256 TEXT,counts TEXT);
CREATE TABLE IF NOT EXISTS company(number TEXT PRIMARY KEY,name TEXT,status TEXT,industry TEXT,
 incorporated TEXT,last_accounts TEXT,category TEXT,charges INTEGER);
CREATE TABLE IF NOT EXISTS psc(company TEXT,controller TEXT,registered_name TEXT,
 since TEXT,ended TEXT,rights TEXT,ref TEXT,origin TEXT);
CREATE TABLE IF NOT EXISTS filing(id TEXT PRIMARY KEY,company TEXT,period TEXT,available TEXT,
 origin TEXT,sha256 TEXT,facts TEXT);
"""


def private(path):
    """Let nobody but the owner open this file or folder. Windows ignores modes and needs a list."""
    folder = Path(path).is_dir()
    os.chmod(path, 0o700 if folder else 0o600)
    if os.name == "nt":
        full = "(OI)(CI)F" if folder else "F"  # new files take over the list of their folder
        people = "S-1-3-4", "S-1-5-18", "S-1-5-32-544"  # the owner, system and administrators
        who = [f"*{person}:{full}" for person in people]
        command = ["icacls", path, "/inheritance:r", "/grant:r", *who]
        subprocess.run(command, check=True, capture_output=True)


def emit(event, **fields):
    print(
        json.dumps(dict(at=datetime.now(timezone.utc).isoformat(), event=event, **fields)),
        flush=True,
    )


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper().replace("LIMITED", "LTD"))


def firms(con, z):
    files = [n for n in z.namelist() if n.lower().endswith(".csv")]
    require(len(files) == 1, "one registry CSV per ZIP required")
    count = fragments = 0
    with z.open(files[0]) as data:
        r = csv.reader(io.TextIOWrapper(data, encoding="utf-8-sig", newline=""))
        fields = [s.strip() for s in next(r)]
        cols = [
            fields.index(k)
            for k in (
                "CompanyNumber",
                "CompanyName",
                "CompanyStatus",
                "IncorporationDate",
                "Accounts.LastMadeUpDate",
                "Accounts.AccountCategory",
                "Mortgages.NumMortOutstanding",
            )
        ]
        sic = [fields.index("SICCode.SicText_" + str(i)) for i in range(1, 5)]

        def rows():
            nonlocal count, fragments
            for row in r:
                if not row:
                    continue
                if len(row) <= max(cols + sic) or not re.fullmatch(
                    "[A-Z0-9]{8}", row[cols[0]].strip()
                ):
                    fragments += 1
                    continue
                no, name, status, inc, end, category, loans = [row[i] for i in cols]
                count += 1
                yield (
                    no.strip(),
                    name.strip(),
                    status,
                    " | ".join(row[i] for i in sic if row[i]),
                    inc,
                    end,
                    category,
                    int(loans or 0),
                )

        con.executemany("INSERT INTO company VALUES(?,?,?,?,?,?,?,?)", rows())
    return dict(companies=count, ignored_fragments=fragments)


def controllers(con, z):
    # Deliberate data minimisation: no individual names, DOB, personal addresses or officer IDs.
    count = corp = usable = 0

    def rows():
        nonlocal count, corp, usable
        for file in z.namelist():
            if not file.endswith(".txt"):
                continue
            with z.open(file) as f:
                for n, line in enumerate(f, 1):
                    count += 1
                    if b"corporate-entity-person-with-significant-control" not in line:
                        continue
                    record = json.loads(line)
                    d = record["data"]
                    if d.get("kind") != "corporate-entity-person-with-significant-control":
                        continue
                    corp += 1
                    ident = d.get("identification") or {}
                    reg = (ident.get("registration_number") or "").strip().upper().replace(" ", "")
                    if reg.isdigit():
                        reg = reg.zfill(8)
                    jurisdiction = " ".join(
                        (ident.get(k) or "") for k in ("place_registered", "country_registered")
                    ).upper()
                    if not re.fullmatch("[A-Z0-9]{8}", reg) or not re.search(
                        r"COMPANIES HOUSE|UNITED KINGDOM|ENGLAND|SCOTLAND|WALES|NORTHERN IRELAND|\bUK\b",
                        jurisdiction,
                    ):
                        continue
                    usable += 1
                    yield (
                        record["company_number"],
                        reg,
                        d.get("name", ""),
                        d.get("notified_on", ""),
                        d.get("ceased_on"),
                        "|".join(d.get("natures_of_control", [])),
                        d.get("links", {}).get("self", ""),
                        file + "#" + str(n),
                    )

    con.executemany("INSERT INTO psc VALUES(?,?,?,?,?,?,?,?)", rows())
    require(count > 0, "empty PSC batch")
    return dict(records=count, corporate=corp, uk_candidates=usable)


def add(con, path):
    stamp = date.fromisoformat(re.search(r"\d{4}-\d\d-\d\d", path.name)[0]).isoformat()
    h = checksum(path)
    old = con.execute("SELECT sha256 FROM source WHERE file=?", (path.name,)).fetchone()
    if old:
        require(old[0] == h, "changed archive with same name")
        emit("already_indexed", file=path.name)
        return
    with con, zipfile.ZipFile(path) as z:
        if path.name.startswith("Accounts_Bulk_Data-"):
            from .facts import accounts

            counts = accounts(con, z, stamp, path.name)
        else:
            con.execute("INSERT OR IGNORE INTO meta VALUES('snapshot',?)", (stamp,))
            require(
                con.execute("SELECT value FROM meta WHERE key='snapshot'").fetchone()[0] == stamp,
                "company and PSC editions must match",
            )
            if path.name.startswith("BasicCompanyData"):
                counts = firms(con, z)
            elif path.name.startswith("psc-snapshot-"):
                counts = controllers(con, z)
            else:
                raise ValueError("unrecognized Companies House archive")
        con.execute("INSERT INTO source VALUES(?,?,?)", (path.name, h, json.dumps(counts)))
    emit("ingested", file=path.name, sha256=h, **counts)


def seal(con):
    sources = con.execute("SELECT file,sha256 FROM source ORDER BY file").fetchall()
    stamp = con.execute("SELECT value FROM meta WHERE key='snapshot'").fetchone()
    require(
        stamp and any(f.startswith("BasicCompanyDataAsOneFile-") for f, _ in sources),
        "missing one-file registry",
    )
    require(
        all(re.search(r"\d{4}-\d\d-\d\d", f)[0] <= stamp[0] for f, _ in sources), "future source"
    )
    parts = [
        re.fullmatch(r"psc-snapshot-[0-9-]+_(\d+)of(\d+).zip", f)
        for f, _ in sources
        if f.startswith("psc-")
    ]
    if parts:
        require(
            all(parts)
            and all(int(p[2]) == len(parts) for p in parts)
            and {int(p[1]) for p in parts} == set(range(1, len(parts) + 1)),
            "incomplete PSC snapshot",
        )
    con.executescript("""
    CREATE INDEX IF NOT EXISTS by_name ON company(name COLLATE NOCASE);
    CREATE INDEX IF NOT EXISTS filed ON filing(company,available);
    CREATE INDEX IF NOT EXISTS by_child ON psc(company);
    CREATE INDEX IF NOT EXISTS by_controller ON psc(controller);
    """)
    # Keep resolution conservative. A control notification is not an exact equity stake.
    con.create_function("normal", 1, key)
    with con:
        con.execute("DROP TABLE IF EXISTS link")
        con.execute("""CREATE TABLE link AS SELECT p.rowid AS record,p.company AS child,p.controller AS parent
           FROM psc p CROSS JOIN company a ON a.number=p.company CROSS JOIN company b ON b.number=p.controller
           WHERE p.company<>p.controller AND normal(p.registered_name)=normal(b.name)""")
        con.execute("CREATE INDEX idx_link_child ON link(child)")
        con.execute("CREATE INDEX idx_link_parent ON link(parent)")
        counts = {
            k: con.execute("SELECT COUNT(*) FROM " + k).fetchone()[0]
            for k in ["company", "psc", "link", "filing"]
        }
        require(counts["company"] > 0, "empty registry")
        version = hashlib.sha256(json.dumps(["schema1", sources, counts]).encode()).hexdigest()
        con.execute("INSERT INTO meta VALUES('id',?)", (version,))
    emit("sealed", version=version, **counts)


def extend(source, destination):
    """Copy a sealed snapshot before attaching more daily archives."""
    old, new = Path(source).resolve(), Path(destination)
    new.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(old.as_uri() + "?mode=ro", uri=True)) as db:
        old_id = db.execute("SELECT value FROM meta WHERE key='id'").fetchone()
        require(old_id and not old_id[0].startswith("fixture-"), "sealed source required")
        new.touch(mode=0o600, exist_ok=False)
        private(new)
        with closing(sqlite3.connect(new)) as out:
            db.backup(out)
            with out:
                out.execute("DELETE FROM meta WHERE key='id'")
                out.execute("DROP TABLE link")
    emit("copied", parent=old_id[0])


def build(path, archives, final=False):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as check:
            if check.execute("SELECT 1 FROM sqlite_master WHERE name='meta'").fetchone():
                require(
                    not check.execute("SELECT 1 FROM meta WHERE key='id'").fetchone(),
                    "snapshot sealed",
                )
    with closing(sqlite3.connect(path)) as con:
        private(path)
        con.executescript("PRAGMA cache_size=-240000; PRAGMA temp_store=FILE;" + SCHEMA)
        require(not con.execute("SELECT 1 FROM meta WHERE key='id'").fetchone(), "snapshot sealed")
        for f in archives:
            add(con, Path(f))
        if final:
            seal(con)
    if final:
        path.chmod(0o400)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("database")
    p.add_argument("archives", nargs="*")
    p.add_argument("--extend", help="copy a sealed snapshot into a new destination first")
    p.add_argument("--seal", action="store_true")
    a = p.parse_args()
    try:
        if a.extend:
            extend(a.extend, a.database)
        build(a.database, a.archives, a.seal)
    except Exception as exc:
        emit("failed", message=str(exc)[:250])
        sys.exit(1)
