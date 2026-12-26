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
from .context import freeze, stats
from .overlay import InvestigationGraph, delta
from .recovery import solve, variants


def judge(graph, view, log, answer):
    trace = audit(graph, view, log, include_commands=True)
    seen = set(trace.pop("commands"))
    from ..linkage.desk import Reader

    reader = Reader(graph, view)

    def ask(cmd):
        return reader.ask(*cmd.split())

    expected, needed = solve(ask, check=True)
    trace["complete"] = needed <= seen
    trace["required"] = len(needed)
    sub = answer if type(answer) is dict else {}
    checks = {
        k: type(sub.get(k)) is type(v) and sub[k] == v for k, v in expected.items()
    }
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


def seal(graph, context, plan, path):
    cases = variants(graph, context, plan)
    reports = {
        label: verify(graph, v, answer) for label, (v, answer, _) in cases.items()
    }
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    freeze(context, path / "context.json.gz")
    write(path / "sources.json", stats(context))
    write(path / "plan.json", plan)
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
                "plan": digest(plan),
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
    v, answer, _ = variants(graph, context, plan)[path.name]
    guard(digest(v) == trusted["view"] and answer == trusted["answer"], "case drift")
    guard(delta(v) == load_json(path / "overlay.json"), "scenario graph drift")
    return v
