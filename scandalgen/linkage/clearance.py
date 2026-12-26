"""Selective external confirmation of otherwise indistinguishable journal submissions."""

from collections import Counter, defaultdict
from datetime import datetime
from itertools import product
from random import Random

from ..investigation.resolve import digest
from ..support import guard


def batch(work, bay):
    day = datetime.strptime(work, "%d/%m/%Y").date().isoformat()
    return day + ("/E" if bay % 2 == 0 else "/O")


def halves(rows):
    for proposal in product(*rows):
        yield (
            sum(a["charge"] for a in proposal),
            sum(a["deposit"] for a in proposal),
            tuple(a["code"] for a in proposal),
        )


def worlds(manifest):
    """Keep all allocations satisfying both independent weekly receipts."""
    groups = manifest["lots"]
    mid = len(groups) // 2
    index = defaultdict(list)
    for a, b, codes in halves(groups[:mid]):
        index[a, b].append(codes)
    return [
        prefix + suffix
        for a, b, suffix in halves(groups[mid:])
        for prefix in index.get(
            (manifest["charge_total"] - a, manifest["deposit_total"] - b), ()
        )
    ]


def plan(options):
    """Fully expand a deterministic balanced decision tree. Return worst cost and tree."""
    guard(options, "irreconcilable receipts")
    if len(options) == 1:
        return 0, options[0]
    counts = Counter(code for row in options for code in row)
    chosen = min(counts, key=lambda code: (abs(len(options) - 2 * counts[code]), code))
    guard(0 < counts[chosen] < len(options), "duplicate paths")
    yes, left = plan([v for v in options if chosen in v])
    no, right = plan([v for v in options if chosen not in v])
    return 1 + max(yes, no), {chosen: (left, right)}


def confirm(ask, manifest, stats):
    options = worlds(manifest)
    bound, tree = plan(options)
    stats["possible_allocations"] += len(options)
    stats["ambiguous_weeks"] += int(len(options) > 1)
    stats["worst_confirmations"] += bound
    stats["available_files"] += sum(map(len, manifest["lots"]))
    while isinstance(tree, dict):
        code, (yes, no) = next(iter(tree.items()))
        receipt = ask("confirm", code)
        guard(type(receipt) is bool, "invalid confirmation")
        stats["confirmations"] += 1
        tree = yes if receipt else no
    return tree


def approval_copy(r, rows):
    """A competing attachment has the same forms, dates of capture and editorial history
    shape. Reassign complete journal histories only among like forms within this lot.
    """
    pools = defaultdict(list)
    for row in rows:
        for entry in row["journals"]:
            pools[entry["form"]].append(entry["entries"])
    for pool in pools.values():
        r.shuffle(pool)
    copy = []
    for row in rows:
        journals = [dict(e, entries=pools[e["form"]].pop()) for e in row["journals"]]
        r.shuffle(journals)
        copy.append(dict(row, journals=journals))
    return copy


def separate(view, expected, seed):
    """Move journals out of the trays. Bind the accepted filing to evidence, never the verdict."""
    r = Random(digest(["confirmation-v1", seed, view["start"]["seller"]]))
    view.update(manifest={}, confirm={}, filing={})
    operative = {}
    for week in sorted(view["book"]):
        logs = {}
        for key, page in view["tray"].items():
            if key.startswith(week + "/"):
                logs.update((log["citation"], log) for log in page)
        grouped = defaultdict(list)
        lot_of = {}
        for citation, log in sorted(logs.items()):
            lot = batch(log["work"], log["bay"])
            lot_of[citation] = lot
            row = {k: log[k] for k in ("work", "role", "bay", "reserve_pence")}
            row["journals"] = log.pop("journals")
            grouped[lot].append(row)
        manifest = {"lots": [], "charge_total": 0, "deposit_total": 0}
        for lot, rows in sorted(grouped.items()):
            choices = []
            accepted = r.randrange(4)
            for i in range(4):
                code = "R-" + r.randbytes(8).hex()
                guard(code not in view["filing"], "duplicate submission")
                proposal = {
                    "lot": lot,
                    "code": code,
                    "charge": r.randint(10, 140),
                    "deposit": r.randint(80, 260),
                }
                choices.append(proposal)
                view["confirm"][code] = i == accepted
                if i == accepted:
                    operative[lot] = code
                    manifest["charge_total"] += proposal["charge"]
                    manifest["deposit_total"] += proposal["deposit"]
                    content = rows.copy()
                else:
                    content = approval_copy(r, rows)
                r.shuffle(content)
                view["filing"][code] = content
            r.shuffle(choices)
            manifest["lots"].append(choices)
        r.shuffle(manifest["lots"])
        view["manifest"][week] = manifest
        for citation, lot in lot_of.items():
            operative[citation] = operative[lot]
    for refs in expected.values():
        refs.append(operative[refs[1]])


def journals(ask, week, stats):
    manifest = ask("manifest", week)
    selected = confirm(ask, manifest, stats)
    stats["files"] += len(selected)
    result = {}
    for choices, code in zip(manifest["lots"], selected):
        for row in ask("filing", code):
            key = tuple(row[k] for k in ("work", "bay", "reserve_pence", "role"))
            guard(
                batch(*key[:2]) == choices[0]["lot"] and key not in result,
                "wrong journal lot",
            )
            result[key] = (code, row["journals"])
    return result
