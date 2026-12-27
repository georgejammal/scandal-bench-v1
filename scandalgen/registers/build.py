"""Seal a native-record pair only after two different computations agree."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import write
from ..investigation.resolve import birth, digest
from ..linkage.desk import client
from ..support import guard
from .check import assess, grade
from .reader import Reader
from .rules import mandate
from .solve import solve


def world(s, plan, plant):
    root = plan["number"]
    s.firm(root)
    view = {
        "sources": digest(s.manifest),
        "start": mandate(root, plan["limit"]),
        "change": {},
    }
    if plan.get("type") == "funding":
        from .funding import question, swap

        view["start"] = question(root, plan["limit"])
        if "width" in plan:
            from .bands import amend, transfer

            view["start"] = amend(view["start"], plan["width"])
        if plant:
            r = Reader(s, view)
            codes = plan["change"]["amounts"]
            guard(len(codes) == 2, "two charges required")
            a, b = (r.ask("document", i) for i in codes)
            view["change"]["amounts"] = (
                transfer(a, b, plan["change"]["delta"], plan["width"])
                if "width" in plan
                else swap(a, b)
            )
        return view
    if "page_size" in plan:
        from .portals import amend

        guard(
            type(plan["page_size"]) is int and plan["page_size"] > 0,
            "bad directory size",
        )
        view["start"] = amend(view["start"], plan["page_size"])
    if plan.get("open_search"):
        from .portals import open_search

        guard("page_size" in plan, "open search needs paged archives")
        view["start"] = open_search(s, view["start"])
    if not plant:
        return view
    c = plan["change"]
    if "edge" in c:
        e = c["edge"]
        guard(s.direct(e["parent"]).count(e) == 1, "missing control")
        new = date.fromisoformat(c["since"]).isoformat()
        guard(
            max(birth(s.firm(n)) for n in [e["parent"], e["child"]])
            <= new
            < e["since"],
            "impossible interval",
        )
        with s.g.connect() as db:
            other = db.execute(
                "SELECT count(*) FROM psc WHERE company=? AND (since IS NULL OR since<?) AND (ended IS NULL OR ended='' OR ended>?)",
                (e["child"], e["since"], new),
            ).fetchone()[0]
        guard(not other, "conflicting declaration")
        view["change"] = {"edge": e, "since": new}
    elif "assign" in c or "process" in c:
        target = c["to"]
        if "assign" in c:
            original = Reader(s, view).ask("document", c["assign"])
            guard(
                original["kind"] == "grant" and original["pence"] > 0,
                "need a positive grant",
            )
            before = original["company"]
            rows = [original]
            guard(
                any(
                    r["row"] != original["row"]
                    and r.get("scheme") == original["scheme"]
                    and r.get("fy") == original["fy"]
                    and r["pence"] > 0
                    for r in s.ledger(before)
                ),
                "no other source award",
            )
        else:
            before = c["old"]
            rows = [r for r in s.ledger(before) if r.get("ocid") == c["process"]]
            guard(
                rows
                and not any(r.get("ocid") == c["process"] for r in s.ledger(target)),
                "already in process or missing party",
            )
        now = s.firm(target)
        sic = (s.firm(before)["industry"] or "")[:2]
        guard(
            before != target
            and now["status"] == "Active"
            and sic.isdigit()
            and (now["industry"] or "")[:2] == sic,
            "incompatible substitution",
        )
        for r in rows:
            dates = [r.get(k) for k in ("deadline", "date") if r.get(k)]
            guard(dates and birth(now) <= min(dates), "impossible substitution date")
        view["change"] = {
            "replace": {"from": before, "to": target, "rows": [r["row"] for r in rows]}
        }
    else:
        a, b = [Reader(s, view).ask("document", i) for i in c["swap"]]
        guard(
            a["kind"] == b["kind"] == "project"
            and a["company"] != b["company"]
            and a["project"] != b["project"]
            and a["lead"] == b["lead"]
            and a["size"] == b["size"],
            "incompatible exchange",
        )
        guard(
            (s.firm(a["company"])["industry"] or "")[:2]
            == (s.firm(b["company"])["industry"] or "")[:2],
            "incompatible industry",
        )
        for r, t in [(a, b), (b, a)]:
            guard(
                birth(s.firm(r["company"])) <= t["start"]
                and not any(
                    d.get("project") == t["project"] for d in s.ledger(r["company"])
                ),
                "duplicate or impossible role",
            )
        view["change"] = {"move": {a["row"]: b["company"], b["row"]: a["company"]}}
    return view


def independent(reader):
    # Deliberately over-collect all recorded descendants before checking dates.
    if "stress" in reader.view["start"]:
        from .funding import analyze
        from .funding_search import raw

        result = analyze(reader.ask("start"), raw(reader), independent=True)
        if "width" in reader.view["start"]:
            result.pop("exposures")
        return result
    root = reader.ask("start")["number"]
    todo = [root]
    links = {}
    rows = {}
    while todo:
        no = todo.pop()
        if no in links:
            continue
        links[no] = reader.edges(no)
        todo.extend(e["child"] for e in links[no])
        for r in reader.ledger(no):
            rows[r["row"]] = r
    return assess(reader.ask("start"), links, rows.values())


def certify(s, plan):
    cases = []
    for plant in (False, True):
        view = world(s, plan, plant)
        reader = Reader(s, view)
        expected = independent(reader)
        guard(
            expected["verdict"] == ("contradicted" if plant else "supported"),
            "no causal contrast",
        )
        with TemporaryDirectory(dir="/tmp") as tmp:
            d = Path(tmp)
            log = d / "receipts.sqlite"
            with client(s.g, view, d, log, reader=reader) as send:
                response = solve(send)
            guard(response == expected, "solver disagreement")
            report = grade(s, view, expected, log, response)
            guard(report["passed"], "reference failed")
        cases.append({"view": view, "truth": expected, "report": report})
    control, case = cases
    guard(control["view"]["start"] == case["view"]["start"], "leak")
    k = plan["type"]
    if k == "funding":
        guard(
            set(plan["change"]["amounts"]) <= set(case["truth"]["records"]),
            "irrelevant exchange",
        )
        return cases
    guard(
        set(map(tuple, case["truth"]["pairs"][k]))
        - set(map(tuple, control["truth"]["pairs"][k])),
        "wrong mechanism",
    )
    return cases


def seal(s, plans, dest):
    guard(not dest.exists(), "new output directory required")
    results = [certify(s, p) for p in plans]
    dest.mkdir(mode=0o700, parents=True)
    for i, (plan, arms) in enumerate(zip(plans, results), 1):
        folder = dest / str(i)
        folder.mkdir(mode=0o700)
        write(folder / "plan.json", plan)
        for name, case in zip(["control", "plant"], arms):
            d = folder / name
            d.mkdir(mode=0o700)
            write(d / "private.json", case)
    return [[a["report"]["trace"] for a in arms] for arms in results]
