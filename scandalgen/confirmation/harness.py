"""Separate a live finding from a worst-case guarantee."""

from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage.desk import client
from ..procurement.audit import audit
from ..procurement.ingest import cohort, snapshot
from ..support import guard
from .build import generate
from .check import posterior, results, verify
from .strategy import synthesize


def investigate(ask):
    start = ask("start")
    choice, strategies = {}, {}
    total = 0
    for key in start["ledgers"]:
        catalog = ask("filing " + key)
        tree, _cost = synthesize(catalog)
        guard(tree and verify(catalog, tree)["valid"], "uncertified reference plan")
        strategies[key] = tree
        while isinstance(tree, list):
            tree = tree[1 + ask("confirm " + tree[0])]
        choice[key] = tree
        total += (
            tree
            if catalog.get("balance_only")
            else sum(catalog["options"][tree].values())
        )
    return {
        "selected": choice,
        "policies": strategies,
        "exposure_pence": total,
        "verdict": "consistent" if total <= start["reserve_pence"] else "misstatement",
    }


def judge(graph, view, log, submission):
    trace = audit(graph, view, log, include_replies=True)
    observations = trace.pop("confirmed")
    sub = submission if type(submission) is dict else {}
    decisions = sub.get("selected") if type(sub.get("selected")) is dict else {}
    plans = sub.get("policies") if type(sub.get("policies")) is dict else {}
    reports, options, truth = {}, {}, {}
    exposure = 0
    for k, catalog in view["filing"].items():
        codes = catalog["tests"].keys()
        live = {j: observations[j] for j in codes & observations.keys()}
        options[k] = sorted(results(catalog, posterior(catalog, live)))
        settled = posterior(catalog, {j: view["confirm"][j] for j in codes})
        settled = results(catalog, settled)
        guard(len(settled) == 1, "corrupt case")
        truth[k] = next(iter(settled))
        guard(truth[k] in options[k], "impossible observation")
        exposure += (
            truth[k]
            if catalog.get("balance_only")
            else sum(catalog["options"][truth[k]].values())
        )
        if not view["start"].get("live_only"):
            reports[k] = verify(catalog, plans.get(k))
    result = (
        "misstatement" if exposure > view["start"]["reserve_pence"] else "consistent"
    )
    checks = {
        "live_evidence": trace["complete"]
        and all(len(v) == 1 for v in options.values()),
        "selected": decisions == truth
        and all(type(decisions[k]) is type(v) for k, v in truth.items()),
        "exposure": type(sub.get("exposure_pence")) is int
        and sub["exposure_pence"] == exposure,
        "verdict": sub.get("verdict") == result,
        "plans": all(x["valid"] for x in reports.values()),
        "fields": sub.keys() == {"selected", "policies", "exposure_pence", "verdict"}
        and plans.keys() == truth.keys(),
    }
    if view["start"].get("live_only"):
        del checks["plans"]
        checks["fields"] = sub.keys() == {"selected", "exposure_pence", "verdict"}
    trace["unique_confirmations"] = len(observations)
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "trace": trace,
        "remaining_options": {k: len(v) for k, v in options.items()},
        "policies": reports,
    }


def seal(graph, folder, plan, path):
    guard(graph.date <= plan["close"], "future graph")
    source = snapshot(folder)
    payments = cohort(graph, folder, source, plan["ids"], plan["close"])
    company = graph.resolve(payments[0]["supplier_number"])
    maker = generate
    if plan.get("mode") == "balance":
        from .balances import generate as maker
    else:
        guard("mode" not in plan or plan["mode"] == "schedule", "unknown mode")
    view, key = maker(
        payments, company, plan["close"], plan["seed"], target=plan["target"]
    )
    private = {"plan": plan, "catalogue": digest(source), "answer": key}
    return _release(graph, view, private, path)


def live(graph, source, path):
    """Reissue untouched evidence for a live-only investigation in a new private directory."""
    view = verify_view(graph, source)
    guard(not view["start"].get("live_only"), "already live")
    private = load_json(source / "private.json")
    private["parent"] = digest(load_json(source / "verification.json"))
    opening = view["start"]
    amount = all(c.get("balance_only") for c in view["filing"].values())
    opening["live_only"] = True
    opening["mandate"] = (
        "A single fixed timing version governs all tests of its ledger. Different timing versions "
        "can distribute money across payment IDs differently and still have the same monetary total. "
        "It suffices to establish each ledger's total in pence. "
        if amount
        else "Establish one operative schedule for each ledger. "
    ) + "Investigate the live receipts. At least one strategy fits the stated caps."
    target = (
        "its established total in integer pence"
        if amount
        else "its established option ID"
    )
    opening["answer"] = (
        "Write answer.json with exactly three keys. selected maps each ledger ID to "
        + target
        + ". exposure_pence is the combined total of the four ledgers in integer pence. "
        "verdict is misstatement if exposure_pence exceeds reserve_pence, otherwise consistent. "
        "Server receipts supply the citations. You must establish the answer using the confirmations you ordered."
    )
    return _release(graph, view, private, path)


def _release(graph, view, private, path):
    key = private["answer"]
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        log = folder / "proof.sqlite"
        with client(graph, view, folder, log) as request:
            answer = investigate(lambda command: request(command)["result"])
        proofs = answer["policies"]
        if view["start"].get("live_only"):
            del answer["policies"]
        report = judge(graph, view, log, answer)
        if view["start"].get("live_only"):
            report["operator_plans"] = {
                k: verify(view["filing"][k], t) for k, t in proofs.items()
            }
            guard(
                all(d["valid"] for d in report["operator_plans"].values()),
                "invalid operator proof",
            )
    guard(
        report["passed"]
        and report["trace"]["calls"] == 57
        and all(key[k] == answer[k] for k in ("selected", "exposure_pence", "verdict")),
        "release failed",
    )
    report.update(base=graph.id, view=digest(view), private=digest(private))
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(path / "reader.json", view)
    write(path / "private.json", private)
    write(path / "verification.json", report)
    return digest(report)


def verify_view(graph, path):
    check = load_json(path / "verification.json")
    view = load_json(path / "reader.json")
    guard(
        check["base"] == graph.id
        and check["view"] == digest(view)
        and check["private"] == digest(load_json(path / "private.json"))
        and check["passed"],
        "case drift",
    )
    return view


def replay(graph, path, submission):
    return judge(graph, verify_view(graph, path), path / "receipts.sqlite", submission)
