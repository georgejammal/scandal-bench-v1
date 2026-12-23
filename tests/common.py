from copy import deepcopy
from pathlib import Path

from scandalbench import F, load

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "uk.json"
BASE = load(SOURCE)
ID = "01755958"
BY_ID = {n["id"]: n for n in BASE["nodes"]}
LINK = next(e for e in BASE["edges"] if e["kind"] == "REPORTS_ORDINARY_SHARE_OWNERSHIP")


def make(topic="guarantee", mode="fraud", seed=784, **kwargs):
    return F(BASE, ID, topic, variant=mode, seed=seed, **kwargs)


def tiny():
    cases = make()["_simulation"]["context"]
    keep = {cases["company"], cases["parent"], *cases["docs"].values()}
    return deepcopy(
        dict(
            snapshot_date=BASE["snapshot_date"],
            nodes=[n for n in BASE["nodes"] if n["id"] in keep],
            edges=[e for e in BASE["edges"] if e["source"] in keep and e["target"] in keep],
        )
    )
