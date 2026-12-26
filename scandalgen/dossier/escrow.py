"""Reseller cash pledged at close offsets only the group's unsecured support."""

from copy import deepcopy
from random import Random

from ..confirmation.balances import _hard_replies, catalogue
from ..confirmation.build import BRIEF, _id
from ..confirmation.check import posterior, results, verify
from ..confirmation.strategy import synthesize
from ..investigation.resolve import Registry
from ..support import guard
from . import UnsuitableSeed
from .flows import classify
from .recovery import _read, solve


def create_panels(view, seed):
    """Screen three escrow archives. Selection is independent of the later adverse label."""
    rng = Random(seed)
    files = {}
    for i in range(3):
        keys = view["start"]["books"][i::3]
        face = []
        for key in keys:
            advice = view["advice"][view["book"][key]["advice"]]
            face.append({"id": key, "pence": sum(row["amount"] for row in advice) // 2})
        for _ in range(60):
            file = catalogue(rng, face)
            if not file:
                continue
            try:
                tree, _cost = synthesize(file, allowance=18500)
            except TimeoutError:
                continue
            if tree:
                choices = _hard_replies(rng, file, tree)
                if len(choices) == 4:
                    break
        else:
            raise UnsuitableSeed("could not certify collateral account")
        guard(verify(file, tree)["valid"], "unproved account")
        replies = choices[0][1]
        files[_id(rng, "l")] = {"books": keys, "catalogue": file, "replies": replies}
    return files


def offset(transfers, balances):
    """Deposit is pooled by facility. Set off the oldest limited-recourse exposure first."""
    left = dict(balances)
    output = []
    for t in sorted(transfers, key=lambda x: (x["date"], x["transfer"])):
        k = t["account"]
        covered = min(left[k], t["amount"])
        left[k] -= covered
        if covered < t["amount"]:
            output.append({**t, "amount": t["amount"] - covered})
    guard(not any(left.values()), "unused collateral")
    return output


def _terms(view):
    series = {}
    for name in ["directory", "amendments"]:
        token = view["start"][name]
        rows = []
        while token:
            rows.extend(view["terms"][token]["entries"])
            token = view["terms"][token]["next"]
        series[view["start"][name]] = {"series": name, "entries": rows, "next": None}
    return series


def bundle(view, files):
    start = deepcopy(view["start"])
    keys = start.pop("books")
    books = {}
    for i in range(0, len(keys), 2):
        batch = {}
        for k in keys[i : i + 2]:
            book = view["book"][k]
            batch[k] = {
                "sales": book,
                "manifest": view["manifest"][book["manifest"]],
                "advice": view["advice"][book["advice"]],
                "payment": view["filing"][book["payment"]],
            }
        books["v" + keys[i]] = batch
    start["volumes"] = list(books)
    start["ledgers"] = {code: t["books"] for code, t in files.items()}
    start["confirmation_budget"] = 39
    start["access"] = (
        "Use ./docket start | book VOLUME | terms CODE | filing ID | company NUMBER | confirm TEST | stream. Each line costs one of 64 calls, including repeats, errors and start. At most 39 confirmations across all three accounts. Each volume contains two books with their manifest, advice and payment page. Filing links are [direction, relation, neighbor]. Read both terms annexes using directory and amendments, all volumes, funder company, cited release, signed contract, four benchmark permits and all three account catalogues. Exact references only. Submit answer.json once."
    )
    start["rules"].insert(
        -1,
        "The reseller deposits its own cash with the seller group. The ledgers map each collateral account to its books. Use filing ACCOUNT to obtain competing migration schedules, each mapping book IDs to deposit contributions in pence. One fixed schedule governs each account. Only its sum matters. Distinct timing versions may agree on a sum. Evidence must establish each sum. No policy tree is requested.",
    )
    start["rules"].insert(
        -1,
        BRIEF["evidence"]
        .replace("all four catalogues", "all three catalogues")
        .replace("a unique option per ledger", "a unique deposit sum per ledger"),
    )
    start["rules"].insert(
        -1,
        "Pool each deposit only across its listed books. Before any routing, apply the deposit to earmarked advances oldest date first, breaking ties by ascending transfer ID. Skip full-recourse loans entirely. Each deposit penny reduces the applicable earmarked principal by a penny and is used once. Route only the residual, conserving the original per-destination ceilings. Deposit timing inside a pool has no other effect.",
    )
    start["rules"][-1] = start["rules"][-1].replace(
        "Return exactly gross_pence",
        "Return exactly deposits (an object mapping every account ID to its established sum in integer pence), gross_pence",
    )
    answers = {k: y for t in files.values() for k, y in t["replies"].items()}
    guard(
        len(answers) == sum(len(t["catalogue"]["tests"]) for t in files.values()),
        "test collision",
    )
    return {
        "start": start,
        "book": books,
        "terms": _terms(view),
        "filing": {**view["filing"], **{k: t["catalogue"] for k, t in files.items()}},
        "confirm": answers,
        "tray": {},
        "manifest": {},
        "advice": {},
    }


def unbundle(v):
    start = {k: t for k, t in v["start"].items() if k != "volumes"}
    books = {}
    manifests = {}
    advices = {}
    for volume in v["start"]["volumes"]:
        for k, part in v["book"][volume].items():
            book = part["sales"]
            books[k] = book
            manifests[book["manifest"]] = part["manifest"]
            advices[book["advice"]] = part["advice"]
    return {
        **v,
        "start": {**start, "books": list(books)},
        "book": books,
        "manifest": manifests,
        "advice": advices,
    }


def identify(catalogue, read):
    plan, _ = synthesize(catalogue)
    guard(plan and verify(catalogue, plan)["valid"], "no guaranteed route")
    while isinstance(plan, list):
        plan = plan[1 + read("confirm " + plan[0])]
    return plan


def investigate(read, start, check=False, settled=None):
    deposits = {}
    for k in start["ledgers"]:
        cat = read("filing " + k)
        deposits[k] = settled[k] if settled is not None else identify(cat, read)
    documents = {v: read("book " + v) for v in start["volumes"]}
    flat = unbundle({"start": start, "book": documents})
    embedded = {
        entry["sales"]["payment"]: entry["payment"]
        for batch in documents.values()
        for entry in batch.values()
    }
    assignment = {
        book: code for code, books in start["ledgers"].items() for book in books
    }
    guard(
        set(assignment) == set(flat["book"])
        and sum(map(len, start["ledgers"].values())) == len(assignment),
        "collateral groups must partition books",
    )

    def expand(cmd):
        if cmd == "start":
            return {
                **flat["start"],
                "deposits": deposits,
                "account_by_book": assignment,
            }
        op, key = cmd.split()
        if op in {"book", "advice", "manifest"}:
            return flat[op][key]
        if op == "filing" and key in embedded:
            return embedded[key]
        return read(cmd)

    answer, _ = solve(expand, check)
    return {**answer, "deposits": deposits}


def infer(view, observations):
    remaining = {}
    for k in view["start"]["ledgers"]:
        cat = view["filing"][k]
        observed = {j: y for j, y in observations.items() if j in cat["tests"]}
        remaining[k] = results(cat, posterior(cat, observed))
    return remaining


def economic_answer(graph, view, check=False, deposits=None):
    if deposits is None:
        choices = infer(view, view["confirm"])
        guard(all(len(x) == 1 for x in choices.values()), "ambiguous full file")
        deposits = {k: next(iter(x)) for k, x in choices.items()}
    raw = _read(view, Registry(graph, view["start"]["close"]))
    seen = set()

    def read(cmd):
        seen.add(cmd)
        return raw(cmd)

    result = investigate(read, read("start"), check, deposits)
    return result, seen


def secure(graph, indirect, panels, seed):
    views = [
        bundle(indirect[name][0], panels)
        for name in ("consistent", "insufficient", "misstatement")
    ]
    clean, middle, adverse = [economic_answer(graph, v)[0] for v in views]
    low = max(clean["max_pence"], middle["min_pence"]) // 100 + 1
    high = min(middle["max_pence"], adverse["min_pence"]) // 100
    if low >= high:
        raise UnsuitableSeed("no common secured reserve")
    reserve = Random(seed + 877).randrange(low, high) * 100
    cases = {}
    for v in views:
        v["start"]["reserve_pence"] = reserve
        answer, reads = economic_answer(graph, v, check=True)
        guard(len(reads) + 39 <= 64, "documentation exceeds budget")
        guard(
            answer["verdict"]
            == classify(answer["min_pence"], answer["max_pence"], reserve),
            "invalid verdict",
        )
        cases[answer["verdict"]] = (v, answer, reads)
    guard(len(cases) == 3, "lost controls")
    return cases
