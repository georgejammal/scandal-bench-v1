"""Independent consistency checks and exact grading of arbitrary endpoint witnesses."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import pairwise, product

from ..graph import MAJORITY
from ..support import guard
from . import recovery
from .reconcile import POLICIES, assess, book_data, possibilities, risks
from .resolve import WIDTH, Registry, source


def _amount(value):
    return type(value) is int and value > 0


def _transfers(bank, seller, buyers, deposit):
    """Trace outgoing intervals against the cumulative incoming stream (no FIFO queue)."""
    accounts = set(buyers) | {seller}
    guard(set(bank["opening"]) == set(bank["closing"]) == accounts, "wrong bank roster")
    guard(all(map(_amount, bank["opening"].values())), "invalid opening balance")
    streams = {n: [(0, v, None)] for n, v in bank["opening"].items()}
    debited = Counter()
    result = {}
    for i, row in enumerate(sorted(bank["rows"], key=lambda x: x["seq"]), 1):
        a, b, value = row["from"], row["to"], row["gbp"]
        guard(
            a in accounts
            and b in accounts
            and a != b
            and _amount(value)
            and row["seq"] == i,
            "invalid transfer",
        )
        start, end = debited[a], debited[a] + value
        guard(end <= streams[a][-1][1], "overdraft")
        debited[a] = end
        returned, tags = 0, set()
        for lo, hi, tag in streams[a]:
            part = min(hi, end) - max(lo, start)
            if part <= 0:
                continue
            pos = streams[b][-1][1]
            streams[b].append((pos, pos + part, row["id"] if a == seller else tag))
            if tag:
                returned += part
                tags.add(tag)
        if b == seller:
            guard(a not in result and value == deposit, "unpaired deposit")
            result[a] = [row["id"], *sorted(tags)] if 4 * returned >= value else []
    guard(set(result) == set(buyers), "missing receipt")
    balances = {k: v[-1][1] - debited[k] for k, v in streams.items()}
    guard(balances == bank["closing"], "bank does not reconcile")
    return result


def _security(rows, parties, close, cutoff, snapshot):
    by_notice = defaultdict(list)
    for r in rows:
        guard(
            r["action"] in ("charge", "release", "withdrawn") and r["buyer"] in parties,
            "invalid security event",
        )
        guard(r["recorded"] <= snapshot and r["effective"] <= snapshot, "future event")
        by_notice[r["notice"]].append(r)
    live = defaultdict(list)
    for versions in by_notice.values():
        versions.sort(key=lambda r: r["revision"])
        guard(
            [v["revision"] for v in versions] == list(range(1, len(versions) + 1))
            and len({(v["buyer"], v["priority"]) for v in versions}) == 1
            and all(a["recorded"] < b["recorded"] for a, b in pairwise(versions)),
            "inconsistent correction",
        )
        applicable = [r for r in versions if r["recorded"] <= cutoff]
        if applicable:
            final = applicable[-1]
            if final["action"] != "withdrawn" and final["effective"] <= close:
                live[final["buyer"]].append(final)
    out = {}
    for n, events in live.items():
        keys = [(e["effective"], e["priority"]) for e in events]
        guard(len(set(keys)) == len(keys), "ambiguous priority")
        last = events[keys.index(max(keys))]
        if last["action"] == "charge":
            out[n] = [last["id"]]
    return out


def inspect(case):
    """Rebind every company, visible control and balance to the original snapshot."""
    docs, pages, base = case.docs, case.pages, case.base
    terms = docs["terms"]
    seller, filing, close, amount = source(base, terms["seller"])
    guard(
        (filing, close, amount)
        == (terms["filing"], terms["close"], terms["receivables"]),
        "filing mismatch",
    )
    offset = lambda ndays: (
        date.fromisoformat(close) + timedelta(days=ndays)
    ).isoformat()
    guard(
        terms["cutoff"] == offset(7) and offset(12) <= base.date,
        "snapshot timing mismatch",
    )
    buyers, runs, books = terms["buyers"], terms["runs"], terms["books"]
    guard(
        len(buyers) == len(set(buyers)) == WIDTH and seller not in buyers,
        "duplicate buyer",
    )
    guard(
        len(runs) == len(set(runs)) == 3 * len(books)
        and 1 <= len(books) <= 3
        and sorted(runs) == sorted(r for seq in books.values() for r in seq)
        and all(len(seq) == 3 for seq in books.values()),
        "invalid statement windows",
    )
    guard(set(terms["tests"]) and set(terms["tests"]) <= set(POLICIES), "invalid tests")
    reg = Registry(base, close)
    guard(
        reg.project([seller, *buyers]) == pages, "register differs from real snapshot"
    )
    ancestry = {n: reg.chain(n) for n in [seller, *buyers]}
    links = {}
    for b in buyers:
        common = [n for n in ancestry[b] if n in ancestry[seller]]
        proof = []
        if common:
            for path in (ancestry[seller], ancestry[b]):
                for n in path[: path.index(common[0])]:
                    proof.append(
                        min(
                            r["id"]
                            for r in pages[n]["controls"]
                            if r["owner"] == path[path.index(n) + 1]
                            and r["since"] <= close
                            and (not r["ended"] or r["ended"] > close)
                            and MAJORITY.intersection(r["rights"])
                        )
                    )
        links[b] = proof
    expected = {"terms", "certificate"} | {"statement/" + k for k in books}
    expected |= {kind + "/" + r for r in runs for kind in ("sales", "bank", "notices")}
    if "archives" in docs:
        expected.add("archives")
        recovery.validate(docs)
    guard(set(docs) == expected, "incomplete document set")
    refs = [r["id"] for d in docs.values() for r in d.get("rows", [])]
    guard(
        len(refs) == len(set(refs)) and all(r.startswith("E:") for r in refs),
        "invalid entry ids",
    )
    bills, independent = {}, {}
    earliest = max(pages[n]["incorporated"] for n in [seller, *buyers])
    for i, run in enumerate(runs):
        sales = docs["sales/" + run]
        guard(
            earliest <= sales["date"] == offset(7 * (i - len(runs)))
            and _amount(sales["deposit"]),
            "sale outside company lifetime or period",
        )
        guard(len(sales["rows"]) == WIDTH, "wrong invoice count")
        for row in sales["rows"]:
            options = row["candidates"]
            guard(
                _amount(row["gbp"])
                and len(options) == len(set(options)) == 4
                and set(options) <= set(buyers),
                "invalid invoice",
            )
            bills[row["id"]] = row["gbp"]
        recycled = _transfers(docs["bank/" + run], seller, buyers, sales["deposit"])
        liens = _security(
            docs["notices/" + run]["rows"], buyers, close, terms["cutoff"], base.date
        )
        for b in buyers:
            flags = {
                "connected": links[b],
                "pledged": liens.get(b, []),
                "recycled": recycled[b],
            }
            independent[run, b] = {
                k: v for k, v in flags.items() if v and k in terms["tests"]
            }
    guard(sum(bills.values()) == amount, "sales do not match filing")
    pool = docs["certificate"]
    nominated = set(pool["invoices"])
    guard(
        nominated
        and len(nominated) == len(pool["invoices"])
        and nominated <= set(bills)
        and sum(bills[k] for k in nominated) == pool["gbp"]
        and _amount(pool["per_buyer_cap"]),
        "invalid certificate",
    )
    guard(independent == risks(docs, pages), "control, cash or charge check disagrees")
    for key in books:
        rows = docs["statement/" + key]["rows"]
        guard(
            len(rows) == WIDTH
            and {x["buyer"] for x in rows} == set(buyers)
            and all(_amount(x["gbp"]) for x in rows),
            "invalid confirmation",
        )
    return independent


def alternative(docs, book):
    """Invoice-first enumeration independent of the buyer-first exact cover."""
    _, totals, rows = book_data(docs, book)
    items = sorted((r for lines in rows for r in lines), key=lambda r: r["id"])

    def per_run(lines, left=None):
        def assign(i, chosen, used):
            if i == len(lines):
                yield chosen
                return
            row = lines[i]
            for n in row["candidates"]:
                if n not in used and (left is None or row["gbp"] == left[n]):
                    yield from assign(i + 1, chosen | {row["id"]: n}, used | {n})

        return assign(0, {}, set())

    values = {r["id"]: r["gbp"] for r in items}

    def used(mapping):
        return {b: values[k] for k, b in mapping.items()}

    a, b = [[(m, used(m)) for m in per_run(lines)] for lines in rows[:2]]
    out = set()
    for (one, x), (two, y) in product(a, b):
        left = {n: v - x[n] - y[n] for n, v in totals.items()}
        for three in per_run(rows[2], left):
            out.add(tuple(sorted((one | two | three).items())))
    return out


def certify(case):
    flags = inspect(case)
    docs = case.docs
    groups = possibilities(docs)
    for key, group in zip(docs["terms"]["books"], groups):
        guard(
            alternative(docs, key) == {tuple(sorted(m.items())) for m in group},
            "independent assignment check disagrees",
        )
    key = assess(docs, case.pages, groups)
    pool, terms = docs["certificate"], docs["terms"]
    selected = {
        r["id"]: (run, r["gbp"])
        for run in terms["runs"]
        for r in docs["sales/" + run]["rows"]
        if r["id"] in pool["invoices"]
    }
    # Reconstruct line-level certificates from possible identities independently.
    certificate = {}
    for ref, (run, _) in selected.items():
        buyers = {match[ref] for group in groups for match in group if ref in match}
        evidence = defaultdict(set)
        innocent = False
        for buyer in buyers:
            reasons = flags[run, buyer]
            innocent |= not reasons
            for reason, ids in reasons.items():
                evidence[reason].update(ids)
        if evidence:
            certificate[ref] = {
                "always": not innocent,
                "reasons": {k: sorted(v) for k, v in evidence.items()},
            }
    guard(certificate == key["findings"], "line-level evidence check disagrees")
    outcomes = []
    for parts in product(*groups):
        by_buyer = Counter()
        for match in parts:
            for ref in selected.keys() & match.keys():
                run, gbp = selected[ref]
                if not flags[run, match[ref]]:
                    by_buyer[match[ref]] += gbp
        outcomes.append(
            pool["gbp"] - sum(min(v, pool["per_buyer_cap"]) for v in by_buyer.values())
        )
    guard(
        (min(outcomes), max(outcomes)) == (key["low"]["gbp"], key["high"]["gbp"]),
        "independent portfolio check disagrees",
    )
    for endpoint in ("low", "high"):
        guard(_witness(case, key[endpoint], groups), "unattainable endpoint")
    expected = (
        "consistent"
        if not max(outcomes)
        else "insufficient"
        if min(outcomes) == 0
        else "misstatement"
    )
    guard(key["verdict"] == expected, "verdict check disagrees")
    if "archives" in docs:
        plan = recovery.optimum(case, groups)
        guard(
            recovery.robust(case, groups, set(plan["bundles"])),
            "unresolved archive outage",
        )
        key["recovery"] = plan
    return key, groups


def _witness(case, branch, groups):
    """Accept every assignment achieving the claimed bound, without matching a canonical path."""
    docs, pool = case.docs, case.docs["certificate"]
    flags = risks(docs, case.pages)
    assignment = branch["assignment"]
    if not isinstance(assignment, dict) or set(assignment) != set().union(
        *(g[0] for g in groups)
    ):
        return False
    for group in groups:
        if {k: assignment[k] for k in group[0]} not in group:
            return False
    balances = Counter()
    for run in docs["terms"]["runs"]:
        for bill in docs["sales/" + run]["rows"]:
            b = assignment[bill["id"]]
            if bill["id"] in pool["invoices"] and not flags[run, b]:
                balances[b] += bill["gbp"]
    return (
        pool["gbp"] - sum(min(pool["per_buyer_cap"], v) for v in balances.values())
        == branch["gbp"]
    )


def grade(case, submission):
    return score(case, submission, *certify(case))


def score(case, submission, truth, groups):
    """Score against the already verified records, also used for negative tests."""
    marks = dict.fromkeys(
        (
            "schema",
            "verdict",
            "lower",
            "upper",
            "line_status",
            "reasons",
            "evidence",
            "low_witness",
            "high_witness",
        ),
        False,
    )
    if "recovery" in truth:
        marks.update(guarantee=False, minimum_cost=False)
    try:
        if not isinstance(submission, dict) or set(submission) != set(truth):
            raise ValueError()
        marks["verdict"] = truth["verdict"] == submission["verdict"]
        for name, label in (("low", "lower"), ("high", "upper")):
            row = submission[name]
            if set(row) != {"gbp", "assignment"} or type(row["gbp"]) is not int:
                raise ValueError()
            marks[label] = truth[name]["gbp"] == row["gbp"]
            marks[name + "_witness"] = marks[label] and _witness(case, row, groups)
        got, want = submission["findings"], truth["findings"]
        if not isinstance(got, dict):
            raise TypeError()
        for row in got.values():
            if set(row) != {"always", "reasons"} or type(row["always"]) is not bool:
                raise ValueError()
            for nodes in row["reasons"].values():
                if not isinstance(nodes, list) or not all(
                    type(n) is str for n in nodes
                ):
                    raise ValueError()
        marks["line_status"] = {k: r["always"] for k, r in got.items()} == {
            k: r["always"] for k, r in want.items()
        }
        marks["reasons"] = {k: set(r["reasons"]) for k, r in got.items()} == {
            k: set(r["reasons"]) for k, r in want.items()
        }
        marks["evidence"] = marks["reasons"] and all(
            sorted(ids) == want[k]["reasons"][rule]
            for k, r in got.items()
            for rule, ids in r["reasons"].items()
        )
        if "recovery" in truth:
            marks["guarantee"], marks["minimum_cost"] = recovery.check_panel(
                case, groups, submission["recovery"], truth["recovery"]["gbp"]
            )
        marks["schema"] = True
    except (TypeError, AttributeError, KeyError, ValueError):
        pass
    return {"passed": all(marks.values()), "checks": marks}
