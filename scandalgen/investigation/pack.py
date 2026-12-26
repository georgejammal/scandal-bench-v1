"""Seal one case for the reader. Bind the private replay to both snapshot and public records."""

import json
import os
import secrets
from pathlib import Path

from ..graph import NOTICE
from ..model import digest, encode, guard
from .audit import certify
from .build import VARIANTS, generate
from .preflight import validate_release


def load_json(path):
    def distinct(pairs):
        obj = dict(pairs)
        guard(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    return json.loads(
        Path(path).read_text(encoding="utf-8"), object_pairs_hook=distinct
    )


def write(path, value):
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
        encoding="utf-8",
    ) as f:
        f.write(encode(value) + "\n")


def visible(case):
    return {"notice": NOTICE, "docs": case.docs, "view": case.graph.view}


def seal(
    graph,
    destination,
    company,
    fraud="facility",
    *,
    variant=None,
    seed=None,
    books=2,
    depth=1,
    sectors=(),
    recovery=False,
):
    variant = secrets.choice(VARIANTS) if variant is None else variant
    guard(variant in VARIANTS, "invalid control")
    plan = {
        "company": company,
        "fraud": fraud,
        "seed": secrets.randbits(63) if seed is None else seed,
        "books": books,
        "depth": depth,
        "sectors": sectors,
    }
    if recovery:
        plan["recovery"] = True
    triplet = generate(graph, **plan)
    for name, case in triplet.items():
        key, _groups = certify(case)
        guard(key["verdict"] == name, "control disagrees with audit")
        if name == variant:
            report = validate_release(case, key, _groups)
    public = visible(triplet[variant])
    path = Path(destination)
    path.mkdir(mode=0o700, exist_ok=False, parents=True)
    write(
        path / "private.json",
        {"base": graph.id, "plan": plan, "variant": variant, "digest": digest(public)},
    )
    write(path / "verification.json", report)
    write(path / "reader.json", public)
    return digest(public)


def replay(graph, path):
    private = load_json(Path(path) / "private.json")
    guard(graph.id == private["base"], "different snapshot")
    case = generate(graph, **private["plan"])[private["variant"]]
    guard(
        private["digest"]
        == digest(visible(case))
        == digest(load_json(Path(path) / "reader.json")),
        "evidence or plan changed",
    )
    return case
