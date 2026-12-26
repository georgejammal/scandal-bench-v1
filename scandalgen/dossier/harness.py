"""Seal raw context separately from counterfactual documents. Replay exact receipts."""

import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage.desk import client
from ..procurement.audit import audit
from ..support import guard
from . import UnsuitableSeed
from .context import freeze, stats
from .escrow import create_panels, economic_answer, infer, secure
from .overlay import InvestigationGraph, delta
from .recovery import solve, variants


def judge(graph, view, log, answer):
    trace = audit(graph, view, log, include_commands=True, include_replies=True)
    replies = trace.pop("confirmed")
    seen = set(trace.pop("commands"))
    from ..linkage.desk import Reader

    reader = Reader(graph, view)

    def ask(cmd):
        return reader.ask(*cmd.split())

    supported = True
    if "volumes" in view["start"]:
        expected, needed = economic_answer(graph, view, check=True)
        possible = infer(view, replies)
        trace["widths"] = sorted(len(row) for row in possible.values())
        trace["confirmations"] = len(replies)
        supported = all(row == {expected["deposits"][k]} for k, row in possible.items())
    else:
        expected, needed = solve(ask, check=True)
    trace["complete"] = needed <= seen and supported
    trace["required"] = len(needed)
    sub = answer if type(answer) is dict else {}
    checks = {
        k: type(sub.get(k)) is type(v) and sub[k] == v for k, v in expected.items()
    }
    if "deposits" in expected and checks["deposits"]:
        checks["deposits"] = all(type(x) is int for x in sub["deposits"].values())
    checks.update(fields=sub.keys() == expected.keys(), evidence=trace["complete"])
    return {"passed": all(checks.values()), "checks": checks, "trace": trace}


def verify(graph, view, answer):
    with TemporaryDirectory(dir="/tmp") as temp:
        root = Path(temp)
        log = root / "test.sqlite"
        with client(graph, view, root, log) as send:

            def ask(cmd):
                reply = send(cmd)
                guard("result" in reply, "native replay failed")
                return reply["result"]

            actual, _ = solve(ask)
        report = judge(graph, view, log, actual)
        guard(actual == answer and report["passed"], "failed independent native replay")
        return report


def _generate(graph, context, plan):
    panels = None
    if plan.get("mode") == "escrow":
        direct = variants(graph, context, {**plan, "mode": "indirect"})
        panels = create_panels(direct["misstatement"][0], plan["seed"] + 316)
        cases = secure(graph, direct, panels, plan["seed"])
    else:
        cases = variants(graph, context, plan)
    return cases, panels


def seal(graph, context, plan, path, *, attempts=1):
    """Try consecutive seeds. A broken input, proof or native replay stops the run."""
    guard(type(attempts) is int and attempts > 0, "need positive attempt count")
    guard(type(plan.get("seed")) is int, "need integer seed")
    guard(not path.exists(), "choose a new output directory")
    history = []
    first = plan["seed"]
    for i in range(attempts):
        selected = {**plan, "seed": first + i}
        try:
            cases, panels = _generate(graph, context, selected)
        except UnsuitableSeed as exc:
            if i == attempts - 1:
                raise
            history.append({"seed": first + i, "reason": str(exc)})
        else:
            break
    reports = {
        label: verify(graph, v, answer) for label, (v, answer, _) in cases.items()
    }
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    freeze(context, path / "context.json.gz")
    write(path / "sources.json", stats(context))
    write(path / "plan.json", selected)
    if attempts > 1:
        write(
            path / "selection.json",
            {
                "attempt_limit": attempts,
                "initial_seed": first,
                "rejected": history,
                "selected_seed": selected["seed"],
            },
        )
    if panels is not None:
        write(path / "panels.json", panels)
    for label, (view, answer, _) in cases.items():
        p = path / label
        p.mkdir(mode=0o700)
        change = delta(view)
        InvestigationGraph(graph, context, change)
        write(p / "overlay.json", change)
        write(p / "verification.json", reports[label])
        write(
            p / "private.json",
            {
                "context": digest(context),
                "view": digest(view),
                "plan": digest(selected),
                "answer": answer,
            },
        )
    return reports


def verify_view(graph, path):
    trusted = load_json(path / "private.json")
    with gzip.open(path.parent / "context.json.gz") as f:
        context = json.load(f)
    plan = load_json(path.parent / "plan.json")
    guard(
        digest(context) == trusted["context"] and digest(plan) == trusted["plan"],
        "source or plan changed",
    )
    if plan.get("mode") == "escrow":
        panels = load_json(path.parent / "panels.json")
        indirect = variants(graph, context, {**plan, "mode": "indirect"})
        v, answer, _ = secure(graph, indirect, panels, plan["seed"])[path.name]
    else:
        v, answer, _ = variants(graph, context, plan)[path.name]
    guard(digest(v) == trusted["view"] and answer == trusted["answer"], "case drift")
    guard(delta(v) == load_json(path / "overlay.json"), "scenario graph drift")
    return v
