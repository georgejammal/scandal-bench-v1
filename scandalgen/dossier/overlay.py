"""Formal graph projection. Private scenario edges never modify registry tables."""

from collections import defaultdict

from ..graph import NOTICE
from ..support import guard


def delta(view):
    """Model contractual possibilities. Do not commit a single hidden allocation."""
    start = view["start"]
    nodes = {}
    edges = []

    def node(i, kind, record):
        guard(i not in nodes, "duplicate simulated identifier")
        nodes[i] = {"kind": kind, "record": record, "simulation": True}
        return i

    def edge(a, k, b, **attrs):
        edges.append({"from": a, "kind": k, "to": b, "simulation": True, **attrs})

    actors = {k: "C:" + start[k] for k in ("seller", "funder", "reseller")}
    if "volumes" in start:
        from .escrow import unbundle

        view = unbundle(view)
        for account, books in sorted(start["ledgers"].items()):
            cash = node("account:" + account, "cash_collateral", {})
            for book in books:
                edge(cash, "secures", "book:" + book)
            record = view["filing"][account]
            for code, allocation in sorted(record["options"].items()):
                form = node("version:" + code, "schedule_version", allocation)
                edge(cash, "possible_version", form)
            for test, q in sorted(record["tests"].items()):
                marker = node("marker:" + test, "archive_marker", {})
                edge(cash, "examined_by", marker)
                for source in q["from"]:
                    f = "archive:" + source
                    if f not in nodes:
                        node(f, "source_file", {})
                    edge(marker, "derived_from", f)
                for version, prediction in sorted(q["signs"].items()):
                    edge("version:" + version, "predicts", marker, value=prediction)
    terms = {}
    if "families" in start:
        from .mandate import candidates

        directory = []
        for token, part in view["terms"].items():
            file = node("terms:" + token, "schedule", part)
            if part["next"]:
                edge(file, "continued", "terms:" + part["next"])
            if part["series"] == "directory":
                directory.extend(part["entries"])
                for entry in part["entries"]:
                    edge(file, "lists", entry["entry"])
            else:
                for row in part["entries"]:
                    terms[row["tail"], row["principal"], row["draw"]] = file
        worlds = candidates(start, directory)
        for family in start["families"]:
            for code in family["desks"]:
                desk = node("desk:" + code, "operating_desk", family)
                for candidate in sorted({world[code] for world in worlds}):
                    edge(desk, "possible_index", candidate)
    for key, book in view["book"].items():
        file = node("book:" + key, "sales_register", {})
        advice = node("advice:" + book["advice"], "bank_advice", {})
        manifest = node("manifest:" + book["manifest"], "dispatch_register", {})
        edge(file, "indexes", book["payment"])
        edge(file, "cross_reference", advice)
        edge(file, "cross_reference", manifest)
        edge(actors["seller"], "reports", file)
        for load, row in view["manifest"][book["manifest"]].items():
            event = node("load:" + load, "delivery", row)
            edge(manifest, "records", event)
        for line in book["claims"]:
            bill = node("bill:" + line["bill"], "resale_claim", line)
            edge(file, "reports", bill)
            edge(bill, "invoiced_to", actors["reseller"])
            if "desk" in line:
                edge(bill, "assigned_to", "desk:" + line["desk"])
            else:
                edge(bill, "indexed_by", line["benchmark"])
            edge(bill, "dispatch", "load:" + line["load"])
        for transfer in view["advice"][book["advice"]]:
            movement = node(
                "advance:" + transfer["transfer"],
                "advance",
                {k: v for k, v in transfer.items() if k != "destinations"},
            )
            if terms:
                edge(
                    movement,
                    "governed_by",
                    terms[
                        transfer["transfer"][-4:], transfer["amount"], transfer["date"]
                    ],
                )
            edge(advice, "records", movement)
            edge(actors["funder"], "advances", movement)
            edge(movement, "lent_to", actors["reseller"])
            for target, limit in transfer["destinations"].items():
                edge(
                    movement, "candidate_application", "bill:" + target, cap_pence=limit
                )
    return {"notice": NOTICE, "nodes": nodes, "edges": edges}


class InvestigationGraph:
    """Read the union without copying the national graph or minting any firms."""

    def __init__(self, graph, context, change):
        guard(
            context["base"] == graph.id
            and not graph.view["nodes"]
            and not graph.view["edges"],
            "snapshot mismatch",
        )
        self.base = graph
        self.extra = {
            i: v for i, v in context["nodes"].items() if v["kind"] != "registry_pointer"
        }
        self.index = defaultdict(list)
        for i, v in change["nodes"].items():
            guard(
                i.startswith(
                    (
                        "book:",
                        "advice:",
                        "manifest:",
                        "advance:",
                        "bill:",
                        "load:",
                        "terms:",
                        "desk:",
                        "account:",
                        "version:",
                        "marker:",
                        "archive:",
                    )
                )
                and i not in self.extra
                and v.get("simulation") is True
                and v["kind"]
                in {
                    "sales_register",
                    "bank_advice",
                    "dispatch_register",
                    "advance",
                    "resale_claim",
                    "delivery",
                    "operating_desk",
                    "cash_collateral",
                    "schedule_version",
                    "archive_marker",
                    "source_file",
                    "schedule",
                },
                "invalid simulated node",
            )
            self.extra[i] = v
        known = set(self.extra)
        for a, k, b in context["links"]:
            self._add({"from": a, "kind": k, "to": b})
        for edge in change["edges"]:
            guard(
                edge["simulation"] is True
                and any(edge[side] in change["nodes"] for side in ("from", "to")),
                "unanchored simulation",
            )
            self._add(edge)
        for i in self.index.keys() - known:
            guard(
                i.startswith("C:") and graph.resolve(i[2:])["number"] == i[2:],
                "orphan company reference",
            )

    def _add(self, edge):
        self.index[edge["from"]].append(edge)
        self.index[edge["to"]].append(edge)

    def node(self, ident):
        if ident in self.extra:
            return {"id": ident, "data": self.extra[ident]}
        return self.base.node(ident)

    def edges(self, ident):
        yield from self.index.get(ident, ())
        if ident.startswith(("C:", "F:")):
            yield from self.base.edges(ident)
