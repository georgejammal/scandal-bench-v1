"""Recover local constraints through the existing public executable, with symbolic offices."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from ..discovery.matching import BITS, relations
from ..investigation.reconcile import shared_path
from ..linkage import contract as legacy
from ..linkage.reconcile import investigate
from ..support import guard
from .contract import BRIEF, MIGRATION
from .graph import effective, mappings


@dataclass
class Investigation:
    packets: dict
    links: dict
    schedule: dict
    worlds: list
    masks: dict
    costs: dict
    scenarios: list
    stats: dict


def natural(row):
    return tuple(row[k] for k in ("work", "bay", "reserve_pence", "role"))


def normalized(rows, office):
    return [
        dict(
            row,
            journals=[
                dict(
                    j,
                    entries=[
                        {
                            k: (
                                office(v)
                                if k in ("issuer", "ratifier") and v.startswith("@")
                                else v
                            )
                            for k, v in rev.items()
                        }
                        for rev in j["entries"]
                    ],
                )
                if j["form"] == "mandate"
                else j
                for j in row["journals"]
            ],
        )
        for row in rows
    ]


def read(ask, materialize=None):
    """A conventional pass with desk appointments provisionally resolved.
    Save which effective sign-offs depend on each unresolved edge.
    """
    start = ask("start")
    data = ask("terms", "migration")
    guard(
        start["mandate"] == BRIEF and data["text"] == MIGRATION, "bad uncertainty terms"
    )
    first, second = data["offices"]
    docs = {}
    changes = defaultdict(list)

    def adapter(op, key=None):
        if op == "start":
            return dict(start, mandate=legacy.BRIEF)
        item = ask(op, key)
        if op == "tray":
            for log in item:
                docs[log["citation"]] = natural(log)
        if op == "filing":
            for row in item:
                for j in row["journals"]:
                    if j["form"] != "mandate":
                        continue
                    v = effective(j, start["evidence_date"])
                    for edition, field in enumerate(("issuer", "ratifier")):
                        code = v[field]
                        if code.startswith("@"):
                            guard(code in data["desks"], "unknown desk")
                            changes[natural(row), edition].append(code)
            return normalized(
                item, lambda c: first if materialize and c in materialize else second
            )
        return item

    packets, links, pages, stats = investigate(adapter)
    stats["basic"] += 1
    stats["fixed"] += 1
    stats["calls"] += 1
    independence = [
        not shared_path(pages, start["seller"], n, start["close"])
        for n in (first, second)
    ]
    masks = {}
    for k, refs in links.items():
        masks[k] = [[tuple(changes[docs[ref], i]) for ref in refs[1:4]] for i in (0, 1)]
    for i in (0, 1):
        guard(
            Counter(c for m in masks.values() for ss in m[i] for c in ss)
            == Counter(data["desks"].keys()),
            "incomplete crosswalk",
        )
    if independence[0] == independence[1]:
        masks = {}
    return packets, links, data, masks, stats


def build(ask):
    packets, links, data, masks, stats = read(ask)
    worlds = mappings(data)
    choices = relations(packets)
    blocked = {k: list(set(BITS) - v) for k, v in choices.items()}
    guard(all(len(row) <= 1 for row in blocked.values()), "unexpected local deficiency")
    costs = {k: min(amount for _, amount in p["invoices"]) for k, p in packets.items()}
    constant = [{}, {}]
    variable = [{}, {}]
    for k, p in packets.items():
        for i in range(2):
            if not blocked[k]:
                constant[i][k] = None
                continue
            row = tuple(
                (m, flip ^ bit) for (m, flip), bit in zip(p["keys"][i], blocked[k][0])
            )
            if k in masks and any(masks[k][i]):
                variable[i][k] = row, masks[k][i]
            else:
                constant[i][k] = row
    scenarios = []
    for world in worlds:
        for i in (0, 1):
            s = constant[i].copy()
            for k, (row, cols) in variable[i].items():
                s[k] = tuple(
                    (m, b ^ (sum(c in world for c in codes) % 2))
                    for (m, b), codes in zip(row, cols)
                )
            scenarios.append(s)
    stats["worlds"] = len(worlds)
    stats["sensitive_rows"] = [len(d) for d in variable]
    return Investigation(packets, links, data, worlds, masks, costs, scenarios, stats)
