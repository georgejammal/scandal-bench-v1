"""Test-first operator. Freeze the view, budget and grading key before an investigation."""

import re
import secrets
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from ..discovery import harness as source
from ..discovery.build import ARMS, generate
from ..discovery.desk import Desk
from ..discovery.readback import recover
from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..support import encode, guard
from .desk import Reader, client
from .project import project, translate
from .proof import certify, grade
from .reconcile import investigate


def fingerprint():
    return digest(
        [
            source.fingerprint(),
            {
                p.name: sha256(p.read_bytes()).hexdigest()
                for p in Path(__file__).parent.iterdir()
                if p.suffix in (".py", ".c")
            },
        ]
    )


def baselines(graph, view, stats):
    """Run non-adaptive readers without charging the eventual live session."""
    reader = Reader(graph, view)
    budget = view["start"]["budget"]
    stats["bfs_references"] = len(
        re.findall(r"D:[0-9a-f]{20}", encode(reader.ask("start")))
    )
    # Always ask the first unconfirmed proposal that still distinguishes
    # live alternatives. This skips redundant questions but does no planning.
    from .clearance import worlds

    naive = 0
    for manifest in view["manifest"].values():
        options = worlds(manifest)
        for group in manifest["lots"]:
            for proposal in group:
                code = proposal["code"]
                yes = [o for o in options if code in o]
                if 0 < len(yes) < len(options):
                    naive += 1
                    options = (
                        yes
                        if reader.ask("confirm", code)
                        else [o for o in options if code not in o]
                    )
        guard(len(options) == 1, "ambiguous confirmation protocol")
    stats["first_informative"] = naive
    orders = {key: [] for key in ("chronological", "field_first", "branch_first")}
    for week in sorted(view["book"]):
        orders["chronological"].extend(f"{week}/{i:02d}" for i in range(1, 19))
        for mode, op in (("field_first", "book"), ("branch_first", "advice")):
            for row in reader.ask(op, week):
                unit = row["site"][:2] if op == "book" else row["branch"][-2:]
                orders[mode].append(week + "/" + unit)
    # After the reference manifest/filing/confirmation cost, give crawlers
    # the start, all terms, all books and notices and the entire register free.
    allowance = budget - stats["files"] - stats["confirmations"] - len(view["book"])
    for mode, keys in orders.items():
        seen = {
            log["citation"]
            for key in list(dict.fromkeys(keys))[:allowance]
            for log in reader.ask("tray", key)
        }
        stats[mode + "_missed_logs"] = 3 * stats["packets"] - len(seen)

    # Bit masks keep replaying a thousand random crawls cheap.
    ids = {}
    masks = []
    for key in orders["chronological"]:
        mask = 0
        for log in reader.ask("tray", key):
            mask |= 1 << ids.setdefault(log["citation"], len(ids))
        masks.append(mask)
    guard(len(ids) == 3 * stats["packets"], "non-unique log citations")
    rng = Random(179)
    best = 0
    for _ in range(1000):
        found = 0
        for m in rng.sample(masks, min(allowance, len(masks))):
            found |= m
        best = max(best, found.bit_count())
    stats["random_best_missed_logs"] = len(ids) - best


def strong(stats):
    return (
        stats["bfs_references"] == 0
        and stats["multiple_candidates"] * 3 >= stats["packets"]
        and stats["wrong_first"] * 6 >= stats["packets"]
        and min(
            stats[k + "_missed_logs"]
            for k in ("chronological", "field_first", "branch_first", "random_best")
        )
        > 0
        and min(
            stats[k]
            for k in ("first_uncovered", "frequency", "greedy_work", "greedy_pairs")
        )
        + stats["fixed"]
        > stats["budget"]
        and stats["available_files"] > stats["budget"]
        and stats["ambiguous_weeks"] >= 9
        and stats["first_informative"] > stats["worst_confirmations"]
        and stats["worst_confirmations"] < stats["files"]
        and stats["calls"] < stats["budget"]
    )


def exercise(graph, view):
    with TemporaryDirectory(dir="/tmp") as tmp:
        folder = Path(tmp)
        with client(graph, view, folder, folder / "spend.sqlite") as request:
            remaining = view["start"]["budget"]

            def ask(op, key=None):
                nonlocal remaining
                receipt = request(op if key is None else op + " " + key)
                remaining -= 1
                guard(
                    receipt["remaining"] == remaining and "result" in receipt,
                    "budget or reachability failure",
                )
                return receipt["result"]

            result = investigate(ask)
            guard(
                result[3]["calls"] + remaining == view["start"]["budget"],
                "cost mismatch",
            )
            return result


def limits(view, stats):
    # Cover the entire decision tree without disclosing which path is live.
    spare = (stats["basic"] + stats["trays"] + 9) // 10
    needed = stats["calls"] - stats["confirmations"] + stats["worst_confirmations"]
    view["start"].update(
        budget=needed + spare, confirmation_budget=stats["worst_confirmations"]
    )


def check(cases, seed, arm):
    expected = None
    for variant in ARMS:
        case = cases[variant]
        view, links = project(case, seed)
        reference = investigate(Reader(case.base, view).ask)
        packets, found, pages, stats = reference
        old, _, _ = recover(Desk(case.base, case.public()).ask)
        guard(
            translate(old, case.records) == packets
            and pages == case.pages
            and links == found,
            "evidence loss",
        )
        if expected is None:
            expected = (links, stats)
        guard(expected == (links, stats), "answer-dependent cost or routing")
        if variant == arm:
            chosen = view, reference
    view, reference = chosen
    packets, links, pages, stats = reference
    limits(view, stats)
    budget = view["start"]["budget"]
    graph = cases[arm].base
    guard(exercise(graph, view) == reference, "native recovery mismatch")
    stats = dict(stats, budget=budget)
    baselines(graph, view, stats)
    truth = certify(packets, links)
    guard(
        truth["verdict"] == arm and grade(packets, truth, truth)["passed"],
        "unverified certificate",
    )
    return view, truth, stats


def seal(
    graph,
    path,
    company,
    *,
    family="mandate",
    variant=None,
    span=3,
    seed=None,
    depth=2,
    sectors=(),
    challenge=False,
    attempts=1,
):
    path = Path(path)
    guard(
        not path.exists() and (variant is None or variant in ARMS),
        "invalid destination or variant",
    )
    guard(1 <= attempts <= 100 and (seed is None or attempts == 1), "bad search limit")
    arm = variant or secrets.choice(ARMS)
    rejected = []
    for _ in range(attempts):
        plan = {
            "company": company,
            "family": family,
            "span": span,
            "seed": secrets.randbits(63) if seed is None else seed,
            "depth": depth,
            "sectors": list(sectors),
        }
        cases = generate(graph, **plan)
        if challenge:
            # Reject cheap retrieval shortcuts before the slower repeated SAT checks.
            candidate, _ = project(cases[arm], plan["seed"])
            preliminary = investigate(Reader(graph, candidate).ask)[3]
            limits(candidate, preliminary)
            preliminary["budget"] = candidate["start"]["budget"]
            baselines(graph, candidate, preliminary)
            if not strong(preliminary):
                rejected.append({"plan": plan, "linkage": preliminary})
                continue
        keys, metrics = source.certify(cases)
        if challenge and not source.qualifies(metrics):
            rejected.append({"plan": plan, "source": metrics})
            continue
        view, key, stats = check(cases, plan["seed"], arm)
        guard(
            all(key[e]["gbp"] == keys[arm][e]["gbp"] for e in ("original", "revised")),
            "optimum changed",
        )
        if challenge and not strong(stats):
            rejected.append({"plan": plan, "source": metrics, "linkage": stats})
            continue
        identity = digest(view)
        private = {
            "base": graph.id,
            "code": fingerprint(),
            "plan": plan,
            "variant": arm,
            "key": key,
            "digest": identity,
        }
        path.mkdir(parents=True, mode=0o700)
        write(path / "reader.json", view)
        write(
            path / "manifest.json", {k: private[k] for k in ("base", "code", "digest")}
        )
        write(path / "private.json", private)
        write(
            path / "verification.json",
            {
                "challenge": challenge,
                "source": metrics,
                "linkage": stats,
                "rejected": rejected,
            },
        )
        return identity
    raise ValueError("no qualifying draw, no release")


def verify_view(graph, path):
    view = load_json(path / "reader.json")
    private = load_json(path / "manifest.json")
    guard(
        graph.id == private["base"]
        and fingerprint() == private["code"]
        and digest(view) == private["digest"],
        "snapshot, code or evidence changed",
    )
    return view


def replay(graph, path, submission):
    view = verify_view(graph, path)
    private = load_json(path / "private.json")
    guard(private["digest"] == digest(view), "wrong key binding")
    case = generate(graph, **private["plan"])[private["variant"]]
    rebuilt, expected = project(case, private["plan"]["seed"])
    packets, links, pages, stats = investigate(Reader(graph, view).ask)
    limits(rebuilt, stats)
    guard(
        digest(rebuilt) == private["digest"]
        and links == expected
        and pages == case.pages,
        "invalid replay",
    )
    key = certify(packets, links)
    guard(
        key["verdict"] == private["variant"]
        and grade(packets, key, private["key"])["passed"],
        "bad key",
    )
    return grade(packets, key, submission)
