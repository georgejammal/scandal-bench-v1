"""Operator-only construction, independent replay and private case persistence."""

import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..dossier.context import freeze, stats
from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage.desk import client
from ..support import guard
from .build import ARMS, generate
from .evidence import investigate, summarize
from .grade import grade
from .reader import Reader


def parity(cases):
    """Only executed amendments can change, with equal pre/post clause counts."""
    from collections import Counter

    base = cases["consistent"][0]

    def marginals(view):
        return Counter(
            (d["publisher"], d["published"], d["before"], d["after"])
            for d in view["documents"].values()
            if "before" in d
        )

    for view, _ in cases.values():
        guard(
            view["start"] == base["start"]
            and view["documents"].keys() == base["documents"].keys(),
            "catalogue drift",
        )
        for k, d in view["documents"].items():
            original = base["documents"][k]
            if d != original:
                guard(
                    d["title"] == "Variation of receivables facility"
                    and not d.get("state")
                    and d == {**original, "before": d["before"], "after": d["after"]},
                    "control mismatch",
                )
        guard(marginals(view) == marginals(base), "clause counts leak label")


def verify(graph, view, truth, label):
    reader = Reader(graph, view)

    def complete(command):
        op, _, key = command.partition(" ")
        return {"result": reader.ask(op, key or None)}

    # Offline independent accounting pass opens every segment, including capped ones.
    exhaustive = investigate(complete, all_pools=True, check=True)
    expected = summarize(truth, ["west", "east"])
    guard(
        label == expected["verdict"]
        and all(exhaustive[k] == v for k, v in expected.items()),
        "oracle disagreement",
    )
    with TemporaryDirectory(dir="/tmp") as tmp:
        folder = Path(tmp)
        log = folder / "meter.sqlite"
        with client(graph, view, folder, log, reader=reader) as send:
            answer = investigate(send)
        result = grade(graph, view, truth, log, answer)
        guard(result["passed"], "failed native proof")
    return result


def seal(graph, context, plan, path, **settings):
    guard(not path.exists(), "use a new private directory")
    cases = generate(graph, context, plan, **settings)
    parity(cases)
    reports = {arm: verify(graph, *cases[arm], arm) for arm in ARMS}
    guard(
        len({r["trace"]["calls"] for r in reports.values()}) == 1,
        "unbalanced lookup counts",
    )
    path.mkdir(mode=0o700, parents=True)
    freeze(context, path / "context.json.gz")
    write(path / "sources.json", stats(context))
    write(path / "plan.json", {"plan": plan, "settings": settings})
    for label, (view, truth) in cases.items():
        root = path / label
        root.mkdir(mode=0o700)
        write(
            root / "private.json",
            {"fingerprint": digest([graph.id, view, truth]), "report": reports[label]},
        )
    return reports


def restore(graph, case):
    guard(case.name in ARMS, "unknown case")
    with gzip.open(case.parent / "context.json.gz") as infile:
        context = json.load(infile)
    spec = load_json(case.parent / "plan.json")
    view, truth = generate(graph, context, spec["plan"], **spec["settings"])[case.name]
    guard(
        digest([graph.id, view, truth])
        == load_json(case / "private.json")["fingerprint"],
        "case drift",
    )
    return view, truth
