"""Pre-release tests. No case files or answer keys are sent to a model here."""

import json
from copy import deepcopy

from ..graph import MAJORITY, NOTICE
from ..support import encode, guard
from .audit import score
from .brief import BRIEF, HELP, RECOVERY_BRIEF
from .build import Case
from .reader import Reader
from .reconcile import assess, invoice_index, possibilities, risks
from .recovery import optimum, price

# Restrict the investigator-facing schema independently of the producer.
SCHEMAS = {
    "terms": (
        "seller filing close cutoff receivables buyers runs books tests currency",
        "",
    ),
    "certificate": ("invoices gbp per_buyer_cap", ""),
    "sales": ("date deposit rows", "id gbp candidates"),
    "bank": ("opening closing rows", "id seq from to gbp"),
    "notices": ("rows", "id buyer notice revision priority effective recorded action"),
    "statement": ("rows", "id buyer gbp"),
    "archives": ("opening_fee rows", "id archive invoices fee"),
}


def readback(case):
    """Reach every record through documented operations and the public JSON representation."""
    view = case.graph.view
    client = Reader(case.base, case.docs, view)

    def get(op, key=""):
        envelope = json.loads(encode(client.query({"op": op, "key": key})))
        guard(
            set(envelope) == {"result", "notice"} and envelope["notice"] == NOTICE,
            "reader unavailable",
        )
        return envelope["result"]

    start = get("start")
    brief = RECOVERY_BRIEF if "archives" in case.docs else BRIEF
    guard(
        start == {"brief": brief, "operations": HELP, "documents": sorted(case.docs)}
        and get("list") == start["documents"],
        "wrong public directory",
    )
    docs = {k: get("open", k) for k in start["documents"]}
    guard(docs == case.docs, "lost public document")
    terms = docs["terms"]
    pending = {terms["seller"], *terms["buyers"]}
    pages = {}
    while pending:
        company = pending.pop()
        page = get("company", company)
        guard(
            company in case.pages and page == case.pages[company],
            "unreachable company page",
        )
        pages[company] = page
        for link in page["controls"]:
            guard(get("node", link["id"]) == link, "unreachable control")
            if (
                link["since"] <= terms["close"]
                and (not link["ended"] or terms["close"] < link["ended"])
                and MAJORITY.intersection(link["rights"])
                and link["owner"] not in pages
            ):
                pending.add(link["owner"])
    guard(pages == case.pages, "unreachable control chain")
    guard(
        get("node", terms["filing"])["company"] == terms["seller"],
        "filing inaccessible",
    )
    nodes = {n["id"]: n for n in view["nodes"]}
    guard(
        len(nodes) == len(view["nodes"])
        and all(n["kind"] in ("document", "entry") for n in nodes.values()),
        "bad overlay nodes",
    )
    entries = 0
    expected_edges = set()
    for name, doc in docs.items():
        kind = name.split("/")[0]
        guard(kind in SCHEMAS, "unexpected document")
        fields, columns = SCHEMAS[kind]
        guard(set(doc) == set(fields.split()), "unexpected document fields")
        doc_id = "D:" + name
        body = {k: v for k, v in doc.items() if k != "rows"}
        guard(
            get("node", doc_id)
            == {"id": doc_id, "title": name, "kind": "document", "body": body},
            "unreachable document",
        )
        expected_edges.add(("C:" + terms["seller"], "has_document", doc_id))
        edges = get("edges", doc_id)
        guard(
            isinstance(edges, list)
            and len(edges) == sum(doc_id in (e["from"], e["to"]) for e in view["edges"])
            and all(e in view["edges"] for e in edges),
            "unreachable document edges",
        )
        for row in doc.get("rows", []):
            guard(set(row) == set(columns.split()), "unexpected entry fields")
            ref = row["id"]
            guard(get("node", ref) == dict(row, kind="entry"), "entry mismatch")
            entries += 1
            expected_edges.add((doc_id, "lists", ref))
            for field in ("buyer", "from", "to"):
                if field in row:
                    expected_edges.add((ref, field, "C:" + row[field]))
            for b in row.get("candidates", []):
                expected_edges.add((ref, "possible_buyer", "C:" + b))
            for target in row.get("invoices", []):
                expected_edges.add((ref, "recovers", target))
    expected_edges.add(("D:terms", "anchored_to", terms["filing"]))
    for ref in docs["certificate"]["invoices"]:
        expected_edges.add(("D:certificate", "nominates", ref))
    guard(len(nodes) == len(docs) + entries, "extra overlay entries")
    guard(
        len(expected_edges) == len(view["edges"])
        and all(
            set(e) == {"from", "kind", "to"}
            and (e["from"], e["kind"], e["to"]) in expected_edges
            for e in view["edges"]
        )
        and len({encode(e) for e in view["edges"]}) == len(expected_edges),
        "unexpected overlay edges",
    )
    return docs, pages, entries


def mutations(case, truth):
    """Each check gets a submission designed to violate it."""
    yield "schema", dict(truth, extra=True)
    yield (
        "verdict",
        dict(
            truth,
            verdict="consistent"
            if truth["verdict"] != "consistent"
            else "misstatement",
        ),
    )
    for endpoint, label in (("low", "lower"), ("high", "upper")):
        x = deepcopy(truth)
        x[endpoint]["gbp"] += 1
        yield label, x
        x = deepcopy(truth)
        x[endpoint]["assignment"].popitem()
        yield endpoint + "_witness", x
    ref = next(iter(truth["findings"]), case.docs["certificate"]["invoices"][0])
    for label in ("line_status", "reasons", "evidence"):
        x = deepcopy(truth)
        row = x["findings"].setdefault(ref, {"always": False, "reasons": {}})
        if label == "line_status":
            row["always"] = not row["always"]
        elif label == "reasons":
            row["reasons"]["unknown"] = [ref]
        elif row["reasons"]:
            next(iter(row["reasons"].values())).pop()
        yield label, x
    if "recovery" in truth:
        plan = truth["recovery"]
        docket = case.docs["archives"]
        ids = plan["bundles"]
        fewer = ids[:-1]
        yield (
            "guarantee",
            dict(
                truth,
                recovery={"bundles": fewer, "gbp": price(docket, fewer) if ids else 1},
            ),
        )
        all_ids = [r["id"] for r in docket["rows"]]
        cost = price(docket, all_ids)
        yield (
            "minimum_cost",
            dict(
                truth,
                recovery={"bundles": all_ids, "gbp": cost + (cost == plan["gbp"])},
            ),
        )


def validate_release(case, truth, groups):
    docs, pages, entries = readback(case)
    reconstructed = assess(docs, pages)
    if "recovery" in truth:
        reconstructed["recovery"] = optimum(
            Case(case.base, docs, pages), possibilities(docs)
        )
    result = score(case, reconstructed, truth, groups)
    guard(result["passed"], "reader reconstruction failed")
    rejected = []
    for check, answer in mutations(case, truth):
        result = score(case, answer, truth, groups)
        guard(
            not result["passed"] and result["checks"].get(check) is False,
            "undetected mutation: " + check,
        )
        rejected.append(check)
    guard(set(rejected) == set(result["checks"]), "untested grader component")
    return {
        "documents": len(docs),
        "pages": len(pages),
        "entries": entries,
        "mutations_rejected": sorted(rejected),
    }


def indirect_cash(case, groups=None):
    """Fast early exit before optimizing when no indirect origin will be required."""
    docs = case.docs
    groups = groups or possibilities(docs)
    selected = set(docs["certificate"]["invoices"])
    bills = invoice_index(docs)
    risk = risks(docs, case.pages)
    direct = {
        r["id"]: r["to"]
        for run in docs["terms"]["runs"]
        for r in docs["bank/" + run]["rows"]
        if r["from"] == docs["terms"]["seller"]
    }
    return any(
        any(
            ref in direct and direct[ref] != m[r]
            for ref in risk[bills[r][0], m[r]].get("recycled", [])
        )
        for group in groups
        for m in group
        for r in selected.intersection(m)
    )


def shortcut_report(case, truth, groups):
    """Does each named shortcut give a demonstrably incorrect result on this case?"""
    docs = case.docs
    risk = risks(docs, case.pages)
    bills = invoice_index(docs)
    findings = truth["findings"]
    selected = set(docs["certificate"]["invoices"])
    low, high = truth["low"], truth["high"]
    tests = {
        "lower_sum": sum(bills[r][1] for r, f in findings.items() if f["always"])
        != low["gbp"],
        "upper_sum": sum(bills[r][1] for r in findings) != high["gbp"],
    }

    def proof(flags, assignments):
        return {
            (r, name, e)
            for m in assignments
            for r in selected.intersection(m)
            for name, ids in flags[bills[r][0], m[r]].items()
            for e in ids
        }

    matches = [m for group in groups for m in group]
    expected = proof(risk, matches)
    for name in docs["terms"]["tests"]:
        tests["omit_" + name] = any(rule == name for _, rule, _ in expected)
    tests["endpoint_evidence"] = expected != proof(
        risk, [low["assignment"], high["assignment"]]
    )
    for key, cutoff in (
        ("ignore_late_cutoff", "9999-12-31"),
        ("stop_at_close", docs["terms"]["close"]),
    ):
        changed = dict(docs, terms=dict(docs["terms"], cutoff=cutoff))
        tests[key] = expected != proof(risks(changed, case.pages), matches)
    tests["direct_cash_only"] = indirect_cash(case, groups)
    unconfirmed = [
        {row["id"]: b}
        for run in docs["terms"]["runs"]
        for row in docs["sales/" + run]["rows"]
        for b in row["candidates"]
    ]
    tests["ignore_statements"] = expected != proof(risk, unconfirmed)
    tests["immediate_parents_only"] = any(
        len(risk[bills[r][0], m[r]].get("connected", [])) > 2
        for m in matches
        for r in selected.intersection(m)
    )
    if "recovery" in truth:
        docket = docs["archives"]
        plan = truth["recovery"]
        tests["request_all"] = (
            price(docket, {r["id"] for r in docket["rows"]}) > plan["gbp"]
        )
        tests["request_one"] = len(plan["bundles"]) > 1 and plan["gbp"] > 0
    survived = sorted(k for k, v in tests.items() if not v)
    return {
        "killed": sorted(k for k, v in tests.items() if v),
        "survived": survived,
        "pass": not survived,
    }
