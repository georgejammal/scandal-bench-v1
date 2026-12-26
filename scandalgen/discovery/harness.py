"""Challenge screening, controlled counterfactuals and frozen replay."""

import secrets
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..investigation.pack import load_json, write
from ..investigation.resolve import digest
from ..support import guard
from .audit import EDITIONS, alternate_rows, check_sources, minimum, score
from .build import ARMS, FAMILIES, generate
from .check import exercise
from .desk import Desk
from .matching import Test, answer, clauses, relations
from .readback import recover


def twins(cases):
    """Require a degree-preserving rotation on exactly three handover references."""
    first = cases[ARMS[0]]
    src = first.records
    changed = None
    for arm in ARMS[1:]:
        other = cases[arm]
        guard(
            first.start == other.start
            and first.pages == other.pages
            and src.keys() == other.records.keys(),
            "control mismatch",
        )
        dst = other.records
        delta = {k for k in src if src[k] != dst[k]}
        guard(
            len(delta) == 3 and (changed is None or delta == changed),
            "unexpected edit footprint",
        )
        for k in delta:
            guard(
                src[k]["form"] == "handover"
                and dict(src[k], journal=dst[k]["journal"]) == dst[k],
                "nonlink change",
            )
        guard(
            Counter(src[k]["journal"] for k in delta)
            == Counter(dst[k]["journal"] for k in delta),
            "degree change",
        )
        changed = delta
    return len(changed)


def certify(cases):
    swaps = twins(cases)
    proofs = {}
    reference = None
    for arm in ARMS:
        case = cases[arm]
        desk = Desk(case.base, case.public())
        packets, refs, pages = recover(desk.ask)
        guard(refs == set(case.records) and pages == case.pages, "unreachable evidence")
        check_sources(case, packets, pages)
        if reference is None:
            reference = packets
            public, calls = exercise(case)
            guard(public == reference, "native round-trip failed")
            choices = relations(packets)
            for ref, p in packets.items():
                guard(
                    alternate_rows(p) == choices[ref], "independent packet disagreement"
                )
        else:
            # twins() established identity of all printed tables and invoices.
            guard(
                all(
                    p["tables"] == reference[k]["tables"]
                    and p["pairs"] == reference[k]["pairs"]
                    for k, p in packets.items()
                ),
                "different schedules",
            )
        truth = answer(packets, choices)
        guard(truth["verdict"] == arm, "unintended control result")
        for e, name in enumerate(EDITIONS):
            minimum(packets, choices, e, truth[name]["gbp"])
        guard(
            score(packets, choices, truth, truth)["passed"], "unverifiable certificate"
        )
        proofs[arm] = truth
    first = cases[ARMS[0]]
    desk = Desk(first.base, first.public())
    key = proofs[ARMS[0]]
    # A shortcut survives if it still substantiates both of the original conflicts.
    ablations = {}
    for mechanism in (*FAMILIES, "late"):
        changed, _, _ = recover(desk.ask, mechanism)
        ablations[mechanism] = [
            Test(clauses(changed, choices, i)).feasible(key[n]["proof"])
            for i, n in enumerate(EDITIONS)
        ]
    costs = {k: min(v for _, v in p["invoices"]) for k, p in reference.items()}
    view = first.graph.view
    allowed = (
        set(first.records)
        | {"D:start", first.start["filing"]}
        | {"C:" + n for n in first.pages}
    )
    guard(
        all(n["kind"] == "document" for n in view["nodes"])
        and all(e["from"] in allowed and e["to"] in allowed for e in view["edges"]),
        "unbound graph overlay",
    )
    stats = {
        "overlay_nodes": len(view["nodes"]),
        "overlay_edges": len(view["edges"]),
        "client_requests": calls,
        "records": len(first.records),
        "companies_added": sum(n["kind"] == "company" for n in view["nodes"]),
        "pages": len(first.pages),
        "packets": len(reference),
        "invoices": sum(len(p["invoices"]) for p in reference.values()),
        "locally_feasible": sum(bool(v) for v in choices.values()),
        "reassigned_references": swaps,
        "ablated_proof_now_feasible": ablations,
        "conflict_sizes": [len(key[n]["proof"]) for n in EDITIONS],
        "distinct_proofs": set(key["original"]["proof"])
        != set(key["revised"]["proof"]),
        "correction_counts": [len(key[n]["withdraw"]) for n in EDITIONS],
        "minimum_invoice": min(costs.values()),
        "minima": [key[n]["gbp"] for n in EDITIONS],
        "verified_variants": list(proofs),
    }
    return proofs, stats


def qualifies(stats):
    return (
        stats["packets"] == stats["locally_feasible"]
        and stats["invoices"] >= 3000
        and stats["reassigned_references"] / stats["records"] < 0.0005
        and min(stats["conflict_sizes"]) >= 160
        and min(stats["minima"]) > stats["minimum_invoice"]
        and stats["distinct_proofs"]
        and stats["correction_counts"] == [1, 1]
        and all(all(pair) for pair in stats["ablated_proof_now_feasible"].values())
    )


def fingerprint():
    folder = Path(__file__).parent
    return digest(
        {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.iterdir())
            if p.suffix in (".py", ".c")
        }
    )


def seal(
    graph,
    path,
    company,
    *,
    family="mandate",
    variant=None,
    span=4,
    seed=None,
    depth=2,
    sectors=(),
    challenge=False,
    attempts=1,
):
    path = Path(path)
    guard(not path.exists(), "destination in use")
    guard(variant is None or variant in ARMS, "bad control")
    guard(1 <= attempts <= 100 and (seed is None or attempts == 1), "invalid search")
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
        proofs, stats = certify(cases)
        if challenge and not qualifies(stats):
            rejected.append({"seed": plan["seed"], "metrics": stats})
            continue
        arm = variant or secrets.choice(ARMS)
        public = cases[arm].public()
        seal_id = digest(public)
        private = {
            "plan": plan,
            "base": graph.id,
            "variant": arm,
            "digest": seal_id,
            "code": fingerprint(),
            "key": proofs[arm],
        }
        path.mkdir(mode=0o700, parents=True)
        write(path / "private.json", private)
        write(
            path / "verification.json",
            {"challenge": challenge, "metrics": stats, "rejected": rejected},
        )
        write(path / "reader.json", public)
        return seal_id
    raise ValueError("no qualifying draw, no case released")


def replay(graph, path):
    path = Path(path)
    meta = load_json(path / "private.json")
    guard(
        meta["base"] == graph.id and meta["code"] == fingerprint(),
        "different code or snapshot",
    )
    case = generate(graph, **meta["plan"])[meta["variant"]]
    guard(
        digest(load_json(path / "reader.json"))
        == meta["digest"]
        == digest(case.public()),
        "evidence changed",
    )
    packets, _, pages = recover(Desk(graph, case.public()).ask)
    check_sources(case, packets, pages)
    choices = relations(packets)
    truth = meta["key"]
    for i, n in enumerate(EDITIONS):
        minimum(packets, choices, i, truth[n]["gbp"])
    amounts = [truth[n]["gbp"] for n in EDITIONS]
    expected = (
        "misstatement"
        if min(amounts)
        else "insufficient"
        if max(amounts)
        else "consistent"
    )
    guard(expected == truth["verdict"] == meta["variant"], "incorrect replay verdict")
    return packets, choices, truth
