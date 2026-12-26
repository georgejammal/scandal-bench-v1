"""Resolve the cast before rendering any simulated evidence. No company factory."""

from datetime import date, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from random import Random

from ..graph import MAJORITY
from ..support import Infeasible, encode, guard


def digest(obj):
    return sha256(encode(obj).encode()).hexdigest()


WIDTH = 8
CONCEPT = "TradeDebtorsTradeReceivables"


def source(graph, company):
    guard(
        not graph.view["nodes"] and not graph.view["edges"],
        "a bare snapshot is required",
    )
    profile = graph.profile(company)
    f = profile["filing"]
    guard(
        (date.fromisoformat(graph.date) - date.fromisoformat(f["period"])).days >= 12,
        "snapshot too early for corrections",
    )
    values = [
        x["value"]
        for x in f["facts"]
        if x["tag"].split(":")[-1] == CONCEPT
        and x["date"] == f["period"]
        and x["unit"] == "GBP"
        and type(x["value"]) is int
    ]
    guard(
        len(values) == 1 and values[0] >= 50_000,
        "need one closing GBP trade debtors fact >= 50000",
    )
    return profile["company"]["number"], f["id"], f["period"], values[0]


def birth(firm):
    try:
        return datetime.strptime(firm["incorporated"], "%d/%m/%Y").date().isoformat()
    except ValueError as exc:
        raise Infeasible("missing incorporation date") from exc


def sector(firm):
    return (firm["industry"] or "")[:2]


def operating(firm):
    return (
        sector(firm).isdigit()
        and sector(firm) not in {"00", "64", "65", "66", "98", "99"}
        and not (
            firm["industry"].startswith(("70100", "74990"))
            or firm["category"] == "DORMANT"
        )
    )


@lru_cache(maxsize=2)
def linked_companies(graph):
    """Draw from the whole index, avoiding contiguous company-number blocks."""
    with graph.connect() as db:
        return tuple(
            r[0] for r in db.execute("SELECT DISTINCT child FROM link ORDER BY child")
        )


class Registry:
    """The register is a dated projection. Missing records never establish real independence."""

    def __init__(self, graph, close):
        self.g, self.close = graph, close
        self.pages = {}

    def page(self, number):
        if number not in self.pages:
            firm = self.g.resolve(number)
            guard(firm["number"] == number, "use the exact company number")
            controls = []
            for edge in self.g.edges("C:" + number):
                if edge["kind"] == "corporate_psc" and edge["to"] == "C:" + number:
                    controls.append(
                        {
                            "id": "P:" + digest(edge)[:16],
                            "owner": edge["from"][2:],
                            "since": edge["since"],
                            "ended": edge["ended"] or None,
                            "rights": edge["rights"].split("|"),
                            "origin": edge["origin"],
                        }
                    )
            self.pages[number] = {
                "id": "C:" + number,
                "number": number,
                "name": firm["name"],
                "incorporated": birth(firm),
                "industry": firm["industry"],
                "status": firm["status"],
                "controls": controls,
            }
        return self.pages[number]

    def chain(self, number):
        path = []
        while True:
            guard(number not in path and len(path) < 20, "cyclic or very deep control")
            path.append(number)
            firm = self.page(number)
            guard(
                firm["status"] == "Active" and firm["incorporated"] <= self.close,
                "inactive or not yet incorporated",
            )
            parents = set()
            for row in firm["controls"]:
                start, end = row["since"], row["ended"]
                guard(
                    start
                    and start >= firm["incorporated"]
                    and (not end or end > start),
                    "unclear control chronology",
                )
                if (
                    start <= self.close
                    and (not end or end > self.close)
                    and MAJORITY.intersection(row["rights"])
                ):
                    guard(
                        self.page(row["owner"])["incorporated"] <= start,
                        "owner postdates notification",
                    )
                    parents.add(row["owner"])
            guard(len(parents) <= 1, "conflicting majority links")
            if not parents:
                return path
            number = parents.pop()

    def peers(self, target, earliest, ancestors):
        """Other companies controlled by an ancestor, excluding the target's own branch."""
        seen, queue = set(ancestors), list(ancestors[1:])
        with self.g.connect() as db:
            for parent in queue:
                rows = db.execute(
                    """SELECT DISTINCT child,rights FROM link l JOIN psc p ON p.rowid=l.record
                    WHERE parent=? AND since<=? AND (ended IS NULL OR ended='' OR ended>?)
                    ORDER BY child,rights""",
                    (parent, self.close, self.close),
                )
                for child, rights in rows:
                    if child in seen or not MAJORITY.intersection(rights.split("|")):
                        continue
                    seen.add(child)
                    queue.append(child)
                    try:
                        chain = self.chain(child)
                        firm = self.g.resolve(child)
                        if (
                            target not in chain
                            and operating(firm)
                            and birth(firm) <= earliest
                            and set(chain).intersection(ancestors)
                        ):
                            distance = next(
                                i for i, name in enumerate(chain) if name in ancestors
                            )
                            yield child, distance, sector(firm)
                    except Infeasible:
                        continue

    def resolve(self, target, earliest, rng, depth=1, preferred=()):
        own = self.chain(target)
        guard(
            self.page(target)["incorporated"] <= earliest,
            "target too young for this window",
        )
        guard(operating(self.g.resolve(target)), "need an operating target")
        possible = sorted(self.peers(target, earliest, own))
        preferred = set(preferred)
        if preferred:
            possible = [p for p in possible if p[2] in preferred]
        choices = [p for p in possible if p[1] >= depth]
        guard(choices, "no suitable real counterparty with the required control path")
        # Prefer deeper links. The evidence for all roles has exactly the same format.
        rng.shuffle(choices)
        attempted = set()
        for related, _, industry in sorted(choices, key=lambda p: -p[1]):
            if industry not in attempted:
                attempted.add(industry)
                cast = self.comparisons(related, industry, earliest, own, rng)
                if len(cast) == WIDTH:
                    rng.shuffle(cast)
                    return cast
        raise Infeasible(
            "insufficient independent real companies in the same SIC division"
        )

    def comparisons(self, related, industry, earliest, own, rng):
        pool = []
        with self.g.connect() as db:
            all_numbers = linked_companies(self.g)
            candidates = rng.sample(all_numbers, min(len(all_numbers), 48000))
            for child in candidates:
                firm = db.execute(
                    "SELECT * FROM company WHERE number=?", (child,)
                ).fetchone()
                if (
                    sector(firm) != industry
                    or not operating(firm)
                    or firm["status"] != "Active"
                ):
                    continue
                try:
                    if birth(firm) > earliest:
                        continue
                    path = self.chain(child)
                    if len(path) > 1 and not set(path).intersection(own):
                        pool.append((child, set(path)))
                except Infeasible:
                    continue
                if len(pool) >= 52:
                    break
        # Match some deep unrelated paths, too. Random sampling already breaks ties.
        length = len(self.chain(related))
        pool.sort(key=lambda pair: abs(len(pair[1]) - length))
        cast, used = [related], set(own)
        for name, path in pool:
            if path & used:
                continue
            used.update(path)
            cast.append(name)
            if len(cast) == WIDTH:
                break
        return cast

    def project(self, parties):
        keys = {n for no in parties for n in self.chain(no)}
        return {k: self.page(k) for k in sorted(keys)}


def select(graph, company, seed, periods, depth=1, sectors=()):
    target, filing, close, total = source(graph, company)
    registry = Registry(graph, close)
    earliest = (
        date.fromisoformat(close) - timedelta(days=periods * 7 + 14)
    ).isoformat()
    parties = registry.resolve(
        target,
        earliest,
        Random(digest([seed, target, graph.id, "cast"])),
        depth,
        sectors,
    )
    return (target, filing, close, total), parties, registry.project([target, *parties])


def eligible(graph, seed=1, periods=6, depth=1, limit=None, sectors=()):
    """Yield only targets that can supply the entire real roster for this configuration."""
    with graph.connect() as db:
        for (n,) in db.execute(
            "SELECT DISTINCT company FROM filing WHERE facts LIKE ? ORDER BY company",
            ("%" + CONCEPT + "%",),
        ):
            if limit is not None and limit <= 0:
                return
            try:
                anchor, buyers, _ = select(graph, n, seed, periods, depth, sectors)
                yield {
                    "company": n,
                    "close": anchor[2],
                    "receivables": anchor[3],
                    "buyers": len(buyers),
                }
                if limit is not None:
                    limit -= 1
            except Infeasible:
                continue
