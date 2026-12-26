"""Freeze calibrated uncertainty cases and replay using only the served projection."""

import secrets
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from ..discovery.audit import alternate_rows
from ..discovery.build import ARMS, generate
from ..discovery.desk import Desk
from ..discovery.harness import twins
from ..discovery.matching import clauses, relations
from ..discovery.readback import recover
from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..linkage import harness as linkage
from ..linkage.desk import Reader, client
from ..linkage.project import project, translate
from ..support import guard
from .graph import redact
from .investigate import build, read
from .robust import RefinementLimit
from .score import answer, grade


def fingerprint():
    return digest(
        [
            linkage.fingerprint(),
            {
                p.name: sha256(p.read_bytes()).hexdigest()
                for p in Path(__file__).parent.glob("*.py")
            },
        ]
    )


def through_client(graph, view):
    with TemporaryDirectory(dir="/tmp") as folder:
        p = Path(folder)
        with client(graph, view, p, p / "meter.sqlite") as request:
            remaining = view["start"]["budget"]
            confirmations = view["start"]["confirmation_budget"]

            def ask(op, key=None):
                nonlocal remaining, confirmations
                response = request(op if key is None else op + " " + key)
                remaining -= 1
                confirmations -= op == "confirm"
                guard(
                    response["remaining"] == remaining
                    and response["confirmations_left"] == confirmations
                    and "result" in response,
                    "native budget or reachability failure",
                )
                return response["result"]

            public = build(ask)
            guard(
                public.stats["calls"] + remaining == view["start"]["budget"],
                "bad receipt count",
            )
            return public


def candidate(graph, plan):
    options = plan.copy()
    mode = options.pop("mode")
    variant = options.pop("variant")
    masking = {k: options.pop(k) for k in ("width", "lower", "upper")}
    controls = generate(graph, **options)
    twins(controls)
    case = controls[variant]
    view, links = project(case, options["seed"])
    view = deepcopy(view)
    view["start"]["budget"] = 0
    planted = redact(view, case.pages, options["seed"], mode=mode, **masking)
    reader = Reader(graph, view)
    study = build(reader.ask)
    guard(
        study.links == links and planted in study.worlds,
        "incorrect admissible evidence",
    )
    linkage.limits(view, study.stats)
    stats = {**study.stats, "budget": view["start"]["budget"]}
    linkage.baselines(graph, view, stats)
    original, _, pages = recover(Desk(graph, case.public()).ask)
    actual = read(reader.ask, planted)[0]
    guard(
        pages == case.pages and actual == translate(original, case.records),
        "source not recoverable",
    )
    stats["invoices"] = sum(len(p["invoices"]) for p in study.packets.values())
    stats["source_records"] = len(case.records)
    return view, study, stats


def check_reconstruction(graph, view, study):
    guard(through_client(graph, view) == study, "executable and projected graph differ")
    local = relations(study.packets)
    for k, p in study.packets.items():
        guard(alternate_rows(p) == local[k], "unsupported local simplification")
    for index in {0, len(study.worlds) // 2, len(study.worlds) - 1}:
        p = read(Reader(graph, view).ask, study.worlds[index])[0]
        for reading in range(2):
            raw = clauses(p, local, reading)
            guard(
                {k: v[0] if v else None for k, v in raw.items()}
                == study.scenarios[2 * index + reading],
                "symbolic and literal world disagree",
            )


def screens(s):
    return (
        s["bfs_references"] == 0
        and s["available_files"] > s["budget"]
        and s["wrong_first"] * 7 >= s["packets"]
        and s["multiple_candidates"] * 3 >= s["packets"]
        and s["ambiguous_weeks"] >= 3
        and s["worst_confirmations"] < s["files"]
        and s["first_informative"] > s["worst_confirmations"]
        and min(s["sensitive_rows"]) >= 12
        and s["worlds"] >= 40
        and min(
            s[k]
            for k in ("frequency", "greedy_work", "greedy_pairs", "first_uncovered")
        )
        + s["fixed"]
        > s["budget"]
        and s["calls"] < s["budget"]
    )


def substantive(key):
    a = key.answer
    return (
        all(a[e]["low"]["gbp"] < a[e]["high"]["gbp"] for e in ("original", "revised"))
        and a["protect"]["gbp"] > max(key.prices)
        and len(a["protect"]["withdraw"]) >= 2
    )


def seal(
    graph,
    path,
    company,
    *,
    seed=None,
    variant="misstatement",
    family="mandate",
    depth=2,
    sectors=(),
    span=5,
    width=4,
    lower=8,
    upper=48,
    mode="live",
    attempts=1,
    challenge=False,
):
    path = Path(path)
    guard(not path.exists() and variant in ARMS, "bad path or source arm")
    guard(1 <= attempts <= 100 and (seed is None or attempts == 1), "bad draw limit")
    rejected = []
    for _ in range(attempts):
        plan = {
            "company": company,
            "variant": variant,
            "family": family,
            "depth": depth,
            "sectors": list(sectors),
            "span": span,
            "width": width,
            "lower": lower,
            "upper": upper,
            "mode": mode,
            "seed": seed if seed is not None else secrets.randbits(63),
        }
        view, study, stats = candidate(graph, plan)
        if challenge and not screens(stats):
            rejected.append({"plan": plan, "stats": stats, "reason": "retrieval"})
            continue
        try:
            key = answer(study, refinement_limit=160 if challenge else None)
        except RefinementLimit:
            rejected.append(
                {"plan": plan, "stats": stats, "reason": "reference work limit"}
            )
            continue
        if challenge and not substantive(key):
            rejected.append(
                {"plan": plan, "stats": stats, "reason": "insufficient variation"}
            )
            continue
        check_reconstruction(graph, view, study)
        guard(grade(study, key, key.answer)["passed"], "invalid endpoint or action")
        manifest = {"digest": digest(view), "base": graph.id, "code": fingerprint()}
        path.mkdir(mode=0o700, parents=True)
        write(path / "reader.json", view)
        write(path / "manifest.json", manifest)
        write(path / "private.json", {"plan": plan, "answer": key.answer})
        write(
            path / "verification.json",
            {"metrics": stats, "challenge": challenge, "rejected": rejected},
        )
        return manifest["digest"]
    raise ValueError("no qualifying graph released")


def verify_view(graph, path):
    manifest = load_json(path / "manifest.json")
    view = load_json(path / "reader.json")
    guard(
        manifest == {"digest": digest(view), "base": graph.id, "code": fingerprint()},
        "case drift",
    )
    return view


def replay(graph, path, submission):
    view = verify_view(graph, path)
    study = build(Reader(graph, view).ask)
    return grade(study, answer(study), submission)
