"""Seal paired evidence only after a blind executable replay and a second exact check."""

from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage.desk import client
from ..support import encode, guard
from .audit import audit
from .check import validate, witness
from .coverage import baselines, cover
from .exercise import ARMS, BUDGET, limits, paired, verdict
from .ingest import cohort, snapshot
from .reconcile import solve


def inspect(view):
    """All copies must agree, even boxes not opened by the reference reader."""
    start = view["start"]
    index = view["manifest"][start["directory"]]
    guard(index.keys() == view["tray"].keys(), "box directory mismatch")
    guard(
        start["batches"] == sorted(view["filing"]) and len(view["filing"]) == 10,
        "filing index mismatch",
    )
    rows = {}
    for box, items in view["tray"].items():
        guard(index[box] == [row["id"] for row in items], "posting index mismatch")
        for row in items:
            guard(rows.setdefault(row["id"], row) == row, "conflicting archive copies")
    guard(len(rows) == 320, "incomplete archive")
    return list(rows.values()), limits(view["filing"])


def investigate(ask):
    """Public reference procedure. No graph, layout seed or planted truth argument."""
    start = ask("start")
    index = ask("manifest " + start["directory"])
    filings = {b: ask("filing " + b) for b in start["batches"]}
    chosen = cover(index, start["budget"] - 2 - len(filings))
    guard(chosen is not None, "unreachable under cap")
    rows = {r["id"]: r for box in chosen for r in ask("tray " + box)}
    guard(len(rows) == 320, "incomplete public cover")
    key = solve(list(rows.values()), limits(filings))
    return {**key, "verdict": verdict(key, start["reserve_pence"])}


def _check(view, key):
    rows, bounds = inspect(view)
    maths = {k: v for k, v in key.items() if k != "verdict"}
    guard(validate(rows, bounds, maths), "independent check failed")
    guard(
        key["verdict"] == verdict(key, view["start"]["reserve_pence"]),
        "verdict mismatch",
    )


def trial(graph, view):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        log = folder / "proof.sqlite"
        with client(graph, view, folder, log) as request:
            key = investigate(lambda command: request(command)["result"])
        trace = audit(graph, view, log)
    guard(
        trace["calls"] == BUDGET and trace["complete"] and not trace["errors"],
        "reference transcript incomplete",
    )
    _check(view, key)
    return key, trace


def seal(graph, folder, plan, path):
    """Compile the three counterfactuals. No live calls or training on test answers."""
    guard(graph.date <= plan["close"], "future graph")
    index = snapshot(folder)
    close = plan["close"]
    records = cohort(graph, folder, index, plan["ids"], close)
    company = graph.resolve(records[0]["supplier_number"])
    views = paired(
        records,
        company,
        close,
        plan["seed"],
        plan["target"],
        stable=plan.get("stable", False),
    )
    boxes = next(iter(views["register"]["manifest"].values()))
    sizes = baselines(boxes)
    guard(min(sizes.values()) > 52, "baseline solved")
    solved = {arm: trial(graph, views[arm]) for arm in ARMS}
    guard(
        solved["copy"][1]["bytes"] == solved["register"][1]["bytes"], "volume mismatch"
    )
    broad, copy, exact = [solved[arm][0] for arm in ARMS]
    guard(
        broad == copy
        and broad["verdict"]
        == (plan["target"] if plan.get("stable") else "insufficient"),
        "control drift",
    )
    guard(
        exact["verdict"] == plan["target"] and exact["worlds"] < broad["worlds"],
        "source effect absent",
    )
    guard(
        all(v <= broad["support"][k] for k, v in exact["support"].items()),
        "worlds expanded",
    )
    meta = {
        "base": graph.id,
        "snapshot": graph.date,
        "source_count": len(index),
        "index": digest(index),
        "records": digest(records),
        "plan": plan,
        "baselines": sizes,
    }
    path.mkdir(mode=0o700, exist_ok=False, parents=True)
    write(path / "experiment.json", meta)
    for arm, (key, trace) in solved.items():
        dest = path / arm
        dest.mkdir(mode=0o700)
        write(dest / "reader.json", views[arm])
        write(
            dest / "private.json",
            {"experiment": digest(meta), "arm": arm, "answer": key},
        )
        write(
            dest / "verification.json",
            {
                "base": graph.id,
                "view": digest(views[arm]),
                "private": digest(load_json(dest / "private.json")),
                "trace": trace,
            },
        )
    return digest(meta)


def verify_view(graph, path):
    sealed = load_json(path / "verification.json")
    view = load_json(path / "reader.json")
    private = load_json(path / "private.json")
    guard(
        sealed["base"] == graph.id
        and sealed["view"] == digest(view)
        and sealed["private"] == digest(private)
        and private["experiment"] == digest(load_json(path.parent / "experiment.json")),
        "case drift",
    )
    return view


def score(view, key, submission):
    """Separate proof, inference and serialization. No partial feedback during investigation."""
    rows, bounds = inspect(view)
    sub = submission if type(submission) is dict else {}
    results = {
        k: encode(sub.get(k)) == encode(key[k])
        for k in ("worlds", "support", "verdict")
    }
    for k in ("low", "high"):
        item = sub.get(k)
        results[k] = witness(rows, bounds, item) and item["pence"] == key[k]["pence"]
    results["fields"] = sub.keys() == key.keys()
    return results


def replay(graph, path, submission):
    view = verify_view(graph, path)
    key = load_json(path / "private.json")["answer"]
    _check(view, key)
    trace = audit(graph, view, path / "receipts.sqlite")
    results = score(view, key, submission)
    return {
        "passed": all(results.values()) and trace["complete"],
        "checks": results,
        "trace": trace,
    }
