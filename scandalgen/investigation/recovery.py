"""Choose a minimum-cost follow-up panel robust to losing any one archive.

This is a separate question about information. No cost is charged for desk actions.
"""

from collections import Counter, defaultdict
from itertools import combinations, product
from random import Random

import z3

from ..model import digest, guard
from .reconcile import invoice_index, risks

ARCHIVES = ("dispatch", "orders", "returns", "collections", "tax")


def offers(docs, seed):
    """A recoverable docket has its own ID. Archives are record systems, never companies."""
    rng = Random(digest(["recovery-v1", seed, docs["terms"]]))
    stacks = defaultdict(list)
    for ref in sorted(invoice_index(docs)):
        for archive in rng.sample(ARCHIVES, rng.choice([2, 3])):
            stacks[archive].append(ref)
    fees = {a: rng.randint(25, 90) for a in ARCHIVES}
    rows = []
    for archive, refs in stacks.items():
        rng.shuffle(refs)
        while refs:
            count = rng.randint(4, 7)
            rows.append(
                {
                    "id": "E:" + rng.randbytes(8).hex(),
                    "archive": archive,
                    "invoices": refs[:count],
                    "fee": rng.randint(12, 56),
                }
            )
            refs = refs[count:]
    rng.shuffle(rows)
    return {"opening_fee": fees, "rows": rows}


def validate(docs):
    docket = docs["archives"]
    costs = docket["opening_fee"]
    guard(
        set(costs) == set(ARCHIVES)
        and all(type(q) is int and q > 0 for q in costs.values()),
        "invalid archive fees",
    )
    cover = defaultdict(set)
    for row in docket["rows"]:
        guard(
            row["archive"] in costs
            and type(row["fee"]) is int
            and row["fee"] > 0
            and row["invoices"]
            and len(row["invoices"]) == len(set(row["invoices"])),
            "invalid archive bundle",
        )
        for ref in row["invoices"]:
            cover[ref].add(row["archive"])
    guard(
        set(cover) == set(invoice_index(docs)) and min(map(len, cover.values())) >= 2,
        "incomplete or unresolvable archives",
    )


def price(docket, ids):
    chosen = [r for r in docket["rows"] if r["id"] in ids]
    return sum(r["fee"] for r in chosen) + sum(
        docket["opening_fee"][k] for k in {r["archive"] for r in chosen}
    )


def decisions(case, groups):
    """One observable target per joint world. The loss includes cross-book concentration."""
    docs = case.docs
    flags = risks(docs, case.pages)
    pool = docs["certificate"]
    selected = set(pool["invoices"])
    bills = invoice_index(docs)
    choices = []
    for group in groups:
        table = []
        for assignment in group:
            status = []
            passed = Counter()
            for ref in sorted(selected.intersection(assignment)):
                run, amount = bills[ref]
                buyer = assignment[ref]
                reasons = tuple(sorted(flags[run, buyer]))
                status.append(reasons)
                if not reasons:
                    passed[buyer] += amount
            table.append((tuple(status), passed))
        choices.append(table)
    for indices in product(*(range(len(g)) for g in groups)):
        good = Counter()
        status = []
        for i, j in enumerate(indices):
            labels, amounts = choices[i][j]
            status.append(labels)
            good.update(amounts)
        loss = pool["gbp"] - sum(min(pool["per_buyer_cap"], v) for v in good.values())
        yield indices, (loss, tuple(status))


def obligations(case, groups):
    """Derive necessary separators from one-book changes, under every other-book context.

    Sufficiency follows because each surviving reply fixes individual invoice identities.
    Two worlds consistent with these replies can be connected one book at a time, staying
    feasible. If a target changes along this path at least one local change is pivotal.
    """
    docket = case.docs["archives"]
    signatures = [[[] for _ in g] for g in groups]
    for world, result in decisions(case, groups):
        for i, j in enumerate(world):
            signatures[i][j].append(result)
    guard_cols = defaultdict(set)
    for index, row in enumerate(docket["rows"]):
        for ref in row["invoices"]:
            guard_cols[ref].add(index)
    clauses = set()
    for group, outcomes in zip(groups, signatures):
        for i, j in combinations(range(len(group)), 2):
            if outcomes[i] == outcomes[j]:
                continue
            delta = [ref for ref, b in group[i].items() if b != group[j][ref]]
            witnesses = set().union(*(guard_cols[x] for x in delta))
            for lost in docket["opening_fee"]:
                remaining = frozenset(
                    k for k in witnesses if docket["rows"][k]["archive"] != lost
                )
                guard(remaining, "no robust separation")
                clauses.add(remaining)
    minimal = []
    for clause in sorted(clauses, key=lambda s: (len(s), sorted(s))):
        if not any(old <= clause for old in minimal):
            minimal.append(clause)
    return minimal


def optimum(case, groups):
    """Find a panel with integer fees and prove a smaller cost is impossible."""
    docket = case.docs["archives"]
    rows = docket["rows"]
    constraints = obligations(case, groups)
    if not constraints:
        return {"gbp": 0, "bundles": []}
    solver = z3.Solver()
    variables = [z3.Bool("bundle_" + str(i)) for i in range(len(rows))]
    for clause in constraints:
        solver.add(z3.Or(*(variables[k] for k in sorted(clause))))
    weights = [(variables[k], row["fee"]) for k, row in enumerate(rows)]
    for name, cost in docket["opening_fee"].items():
        any_used = z3.Or(
            *(variables[i] for i, r in enumerate(rows) if r["archive"] == name)
        )
        weights.append((any_used, cost))
    best = [r["id"] for r in rows]
    lo, hi = -1, price(docket, best)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        status = solver.check(z3.PbLe(weights, mid))
        guard(status != z3.unknown, "inconclusive panel optimisation")
        if status == z3.unsat:
            lo = mid
        else:
            model = solver.model()
            best = [
                r["id"] for r, x in zip(rows, variables) if z3.is_true(model.eval(x))
            ]
            hi = price(docket, best)
            guard(hi <= mid, "bad archive price")
    guard(solver.check(z3.PbLe(weights, hi - 1)) == z3.unsat, "unproven minimum")
    return {"gbp": hi, "bundles": sorted(best)}


def robust(case, groups, ids):
    """Independent exhaustiveness check by partitioning ALL worlds on the actual replies."""
    docket = case.docs["archives"]
    replies = []
    for lost in docket["opening_fee"]:
        seen = {
            r
            for row in docket["rows"]
            if row["id"] in ids and row["archive"] != lost
            for r in row["invoices"]
        }
        observations = []
        for group in groups:
            refs = sorted(set(group[0]) & seen)
            token = {}
            observations.append(
                [
                    token.setdefault(tuple(match[k] for k in refs), len(token))
                    for match in group
                ]
            )
        replies.append((observations, {}))
    for world, result in decisions(case, groups):
        for obs, answers in replies:
            key = tuple(o[i] for o, i in zip(obs, world))
            if answers.setdefault(key, result) != result:
                return False
    return True


def check_panel(case, groups, plan, minimum):
    docket = case.docs["archives"]
    if not isinstance(plan, dict) or set(plan) != {"gbp", "bundles"}:
        return False, False
    ids = plan["bundles"]
    if (
        not isinstance(ids, list)
        or len(ids) > len(docket["rows"])
        or not all(type(i) is str for i in ids)
        or len(set(ids)) != len(ids)
        or not set(ids) <= {r["id"] for r in docket["rows"]}
        or type(plan["gbp"]) is not int
        or plan["gbp"] != price(docket, set(ids))
    ):
        return False, False
    works = robust(case, groups, set(ids))
    return works, works and plan["gbp"] == minimum
