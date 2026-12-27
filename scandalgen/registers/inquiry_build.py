"""Build matched inquiry cases from existing native plans, with two checks each."""

from pathlib import Path
from tempfile import TemporaryDirectory

from ..investigation.pack import write
from ..linkage.desk import client
from ..support import guard
from .build import independent, world
from .funding import question
from .inquiry import Desk, make_view, reference
from .inquiry_grade import grade
from .reader import Reader
from .rules import mandate


def census(source, original):
    n = original["start"]["number"]

    def compute(start):
        return independent(Reader(source, {**original, "start": start}))

    return {"entities": compute(mandate(n, 0)), "pence": compute(question(n, 0))}


def certify(source, plan):
    original = world(source, plan, False)
    base = census(source, original)
    money = plan["type"] == "funding"
    limits = [
        base["entities"]["minimum"],
        (base["pence"]["worst"] // 10000 + 1) * 10000,
    ]
    limits[int(money)] = plan["limit"]
    cases = []
    for plant in (False, True):
        if plant:
            original = world(source, plan, True)
        view = make_view(original, limits)
        truth = census(source, original) if plant else base
        flags = [
            truth["entities"]["minimum"] > limits[0],
            truth["pence"]["worst"] > limits[1],
        ]
        guard(
            flags == [plant and not money, plant and money],
            "unexpected causal contrast",
        )
        truth["adverse"] = any(flags)
        for k, flag in zip(("entities", "pence"), flags):
            truth[k]["verdict"] = "contradicted" if flag else "supported"
        with TemporaryDirectory(dir="/tmp") as tmp:
            folder = Path(tmp)
            log = folder / "receipts.sqlite"
            with client(source.g, view, folder, log, reader=Desk(source, view)) as send:
                answer = reference(send)
            report = grade(source, view, truth, log, answer)
            guard(report["passed"], "reference proof failed: " + str(report))
        cases.append({"view": view, "truth": truth, "report": report})
    for key in ("start", "sources", "reports"):
        guard(cases[0]["view"][key] == cases[1]["view"][key], "public framing differs")
    return cases


def seal(source, plans, dest):
    guard(not dest.exists(), "new output directory required")
    pairs = [certify(source, p) for p in plans]
    dest.mkdir(mode=0o700, parents=True)
    for i, (plan, pair) in enumerate(zip(plans, pairs), 1):
        folder = dest / str(i)
        folder.mkdir(mode=0o700)
        write(folder / "plan.json", plan)
        for name, case in zip(("control", "plant"), pair):
            d = folder / name
            d.mkdir(mode=0o700)
            write(d / "private.json", case)
    return [[a["report"]["trace"] for a in pair] for pair in pairs]
