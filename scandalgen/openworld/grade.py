"""Evidence sufficiency is defined on source facts, not a canonical command path."""

from ..procurement.audit import audit
from ..support import encode
from .build import REPORT
from .evidence import one, summarize
from .reader import Reader


def coverage(view, commands):
    """Require complete current statements and either an upper bound or a reconstruction per pool."""
    docs = view["documents"]
    cited = set(commands)

    def seen(key):
        return "document " + key in cited

    def records(title):
        return [(k, d) for k, d in docs.items() if d["title"] == title]

    report_id, report = one(records(REPORT))
    _, terms = one(records("Standard facility conditions"))
    core = [report_id] + [
        k
        for name in (
            "Reporting standard",
            "Accounting policies",
            "Pledge covenants",
            "Migration notice",
            "Standard facility conditions",
            "Segment reconciliation",
        )
        for k, d in records(name)
    ]
    prereqs = all(map(seen, core)) and "company " + terms["publisher"] in cited
    rows = {
        x["pool"]: x for _, d in records("Segment reconciliation") for x in d["entries"]
    }
    ceilings = {
        x["pool"]: x["ceiling"]
        for code, d in records("Underwriting register")
        if seen(code)
        for x in d["entries"]
    }
    proved = {
        k
        for k, x in rows.items()
        if k in ceilings and x["provisional"] + ceilings[k] <= x["allowance"]
    }

    active = [
        d for k, d in docs.items() if seen(k) and d["edition"] == report["edition"]
    ]
    intake = {d["parcel"] for d in active if d["title"] == "Annual intake return"}
    deeds = {d["instrument"] for d in active if "instrument" in d}
    bank = {
        d["parcel"]
        for d in active
        if d["title"] == "Settlement bulletin"
        and all(row["ref"] in deeds for row in d["entries"])
    }
    c = view["context"]
    n = c["nodes"]
    releases = {
        a
        for a, k, b in c["links"]
        if k == "includes" and b.startswith("contract-") and seen(b) and seen(a)
    }
    payments = {
        a for a, k, b in c["links"] if k == "cites_notice" and b in releases and seen(a)
    }
    events = {
        (n[a]["contract"], n[a]["paid"][:7], n[a]["pence"])
        for a, k, b in c["links"]
        if k == "supplier_registration"
        and b == "C:" + view["start"]["number"]
        and a in payments
    }
    sites = {
        d["registration"]
        for code, d in n.items()
        if d["kind"] == "permit" and seen(code)
    }
    for d in active:
        if d["title"] != "Transfer schedule" or d["parcel"] not in intake & bank:
            continue
        e = d["event"]
        if d["benchmark"] in sites and (e["notice"], e["month"], e["amount"]) in events:
            proved.add(d["parcel"])
    return {
        "core": prereqs,
        "proved_pools": len(proved),
        "pools": len(rows),
        "complete": prereqs and proved == set(rows),
    }


def grade(graph, view, truth, log, answer):
    trace = audit(graph, view, log, reader=Reader(graph, view), include_commands=True)
    commands = set(trace.pop("commands"))
    trace.pop("complete")
    for k in ("filings", "lines"):
        trace.pop(k)
    expected = summarize(
        truth,
        one(d for d in view["documents"].values() if d["title"] == "Migration notice")[
            "layouts"
        ],
    )
    data = answer if type(answer) is dict else {}
    # Canonical JSON also distinguishes boolean and fractional money from integers.
    checks = {k: encode(data.get(k)) == encode(v) for k, v in expected.items()}
    checks["fields"] = set(data) == set(expected) | {"citations"}
    cited = data.get("citations")
    valid = type(cited) is list and all(
        type(v) is str and v in commands and v.startswith(("document ", "company "))
        for v in cited
    )
    checks["receipts"] = valid and len(cited) == len(set(cited))
    proof = coverage(view, cited if checks["receipts"] else [])
    checks["support"] = proof["complete"]
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "evidence": proof,
        "trace": trace,
    }
