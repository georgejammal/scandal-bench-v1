"""Simulated secondary-market sales, group support and contractual cutoffs."""

from collections import defaultdict
from copy import deepcopy
from itertools import product
from random import Random

from ..graph import NOTICE
from ..investigation.resolve import Registry
from ..support import guard
from . import UnsuitableSeed
from .context import ref, release_day
from .flows import bounds, classify, independent, plus, position

VOTES = {"voting-rights-50-to-75-percent", "voting-rights-75-to-100-percent"}
RULES = [
    "Amounts in pence. Review the separate resale ledger only. Council payments are genuine index events. Never include their amounts in resale revenue. Each book references one payment.",
    "Dispatch is paid date plus dispatch_offset calendar days. The private addendum incorporates the unique contract in the notice each payment cites. Use dateSigned (first ten characters). Ordinary title starts on the later of signature plus 540 days and the referenced permit entry's effective date, inclusive. The permit is only a dated contractual index. Its issue date, name match and location establish neither permission nor delivery.",
    "For each claim use the manifest disposition at close. If unaccepted, or if return_right and no onward sale, deny the entire gross. Otherwise an own_account dispatch on or after title start earns gross. Every other accepted unconditional sale earns commission only. Deny the rest.",
    "Bank deliveries are from the group funder via the reseller back to the seller. Only advances with recourse limited to these sales and an active direct majority voting record from seller to funder on the advance date are earmarked. Use the funder's company record. Start inclusive and end exclusive. Full-recourse loans are ordinary financing outside the earmarked pool. They impose no allocation constraints.",
    "Allocate each earmarked amount fully in integer pennies, split across its destinations up to the stated limits, only if advance date is no later than bank_date. Claims jointly take at most their gross across all advances. Outside funds cover the rest. A funded penny invalidates that penny of revenue. It may cover any part of a claim including money already denied. Count the union only once.",
    "Determine sharp min_pence and max_pence of the total correction over feasible allocations. Report misstatement if minimum exceeds reserve_pence, consistent if maximum is at most reserve_pence, otherwise insufficient. Also report gross_pence and denied_before_funding_pence. Do not infer intent.",
]


def controlled(company, owner, day):
    return any(
        c["owner"] == owner
        and c["since"]
        and c["since"] <= day
        and (not c["ended"] or c["ended"] > day)
        and VOTES.intersection(c["rights"])
        for c in company["controls"]
    )


def pages(context):
    """Exact-reference, bounded adjacency pages. Incoming links also remain visible."""
    edges = defaultdict(list)
    for a, k, b in context["links"]:
        edges[a].append(["out", k, b])
        edges[b].append(["in", k, a])
    out = {}
    for code, node in context["nodes"].items():
        links = sorted(edges[code], key=lambda x: (x[0] != "out", x[1], x[2]))
        for i in range(0, max(1, len(links)), 32):
            name = code if not i else f"{code}.{i}"
            out[name] = {
                "id": code,
                "record": node,
                "links": links[i : i + 32],
                "more": f"{code}.{i + 32}" if i + 32 < len(links) else None,
            }
    return out


def _targets(page, role, prefix):
    return [
        b
        for side, k, b in page["links"]
        if side == "out" and k == role and b.startswith(prefix)
    ]


def _one(items):
    guard(len(items) == 1, "need unique evidence reference")
    return items[0]


def _answer(start, sales, transfers, check):
    lo, hi = bounds(sales, transfers)
    if check:
        guard(
            independent(sales, transfers) == (lo, hi), "independent flow check failed"
        )
    return {
        "gross_pence": sum(g for g, _ in sales.values()),
        "denied_before_funding_pence": sum(d for _, d in sales.values()),
        "min_pence": lo,
        "max_pence": hi,
        "verdict": classify(lo, hi, start["reserve_pence"]),
    }


def solve(ask, check=False):
    """Follow only public references. A cache prevents duplicate charges."""
    seen = {}

    def read(cmd):
        if cmd not in seen:
            seen[cmd] = ask(cmd)
        return seen[cmd]

    start = read("start")
    if "volumes" in start:
        from .escrow import investigate

        return investigate(read, start, check), set(seen)
    if "families" in start:
        from .mandate import interpret

        return interpret(read, start, check), set(seen)
    funder = read("company " + start["funder"])
    sales, bank, all_funds = {}, {}, []
    for book_id in start["books"]:
        book = read("book " + book_id)
        payment = read("filing " + book["payment"])
        release = read("filing " + _one(_targets(payment, "cites_notice", "release-")))
        contract = read("filing " + _one(_targets(release, "includes", "contract-")))
        signed = contract["record"]["dateSigned"][:10]
        guard(
            signed <= payment["record"]["paid"]
            and release_day(release["record"]["date"])
            <= payment["record"]["published"],
            "noncontemporaneous procurement reference",
        )
        checks = read("manifest " + book["manifest"])
        rows = read("advice " + book["advice"])
        if "deposits" in start:
            rows = [
                {**row, "account": start["account_by_book"][book_id]} for row in rows
            ]
        all_funds.extend(rows)
        for line in book["claims"]:
            code = line["bill"]
            guard(code not in sales, "duplicate bill")
            permit = read("filing " + line["benchmark"])["record"]
            sales[code] = position(
                line,
                checks[line["load"]],
                payment["record"]["paid"],
                signed,
                permit,
                start["close"],
            )
            bank[code] = line["bank_date"]
    transfers = []
    for t in all_funds:
        if t["recourse"] == "sales_only" and controlled(
            funder, start["seller"], t["date"]
        ):
            eligible = {
                k: v for k, v in t["destinations"].items() if t["date"] <= bank[k]
            }
            transfers.append({**t, "destinations": eligible})
    if "deposits" in start:
        from .escrow import offset

        transfers = offset(transfers, start["deposits"])
    return _answer(start, sales, transfers, check), set(seen)


def cast(graph, context, plan):
    guard(
        context["base"] == graph.id and context["close"] == plan["close"],
        "wrong source snapshot",
    )
    payments = [ref("payment", uid) for uid in sorted(plan["ids"])]
    guard(
        len(set(payments)) == len(payments) == 10, "ten distinct index events required"
    )
    selected = set(payments)
    companies = {
        b[2:]
        for a, k, b in context["links"]
        if a in selected and k == "supplier_registration"
    }
    attached = {
        a
        for a, k, b in context["links"]
        if a in selected and k == "supplier_registration"
    }
    guard(attached == selected and len(companies) == 1, "unverified supplier")
    seller = companies.pop()
    nodes = context["nodes"]
    guard(
        len(
            {
                (nodes[p]["ocid"], nodes[p]["contract"], nodes[p]["buyer"])
                for p in payments
            }
        )
        == 1,
        "multiple contracts",
    )
    registry = Registry(graph, plan["close"])
    numbers = [seller, plan["affiliate"], plan["reseller"]]
    guard(len(set(numbers)) == 3, "overlapping cast")
    earliest = min(nodes[p]["paid"] for p in payments)
    for number, sic in zip(numbers, ["38110", "38320", "46770"], strict=True):
        firm = registry.page(number)
        guard(
            firm["status"] == "Active"
            and firm["incorporated"] <= earliest
            and sic in firm["industry"],
            "incompatible real firm",
        )
    guard(
        controlled(registry.page(numbers[1]), seller, earliest)
        and controlled(registry.page(numbers[1]), seller, plan["close"]),
        "missing group evidence",
    )
    reseller = registry.page(numbers[2])
    guard(
        not any(controlled(reseller, seller, d) for d in (earliest, plan["close"])),
        "seller controls reseller",
    )
    sites = [ref("permit", x) for x in plan["sites"]]
    leads = {
        a
        for a, k, b in context["links"]
        if k == "name_lead_only" and b == "C:" + seller
    }
    guard(
        len(set(sites)) == len(sites) == 4
        and all(nodes[s]["status"] == "Effective" and s in leads for s in sites),
        "unmatched site benchmark",
    )
    return payments, seller, sites


def _schedules(view, context, payments, sites, seed):
    rng = Random(seed)

    def code():
        return f"{rng.getrandbits(64):016x}"

    for payment in payments:
        paid = context["nodes"][payment]["paid"]
        book, manifest, advice = code(), code(), code()
        claims, check, bank = [], {}, []
        for site in sites * 3:
            offset = rng.randrange(0, 59)
            gross = rng.randrange(120000, 760000)
            load = code()
            claims.append(
                {
                    "bill": code(),
                    "load": load,
                    "benchmark": site,
                    "gross": gross,
                    "commission": gross // rng.randrange(7, 16),
                    "return_right": rng.random() < 0.26,
                    "dispatch_offset": offset,
                    "bank_date": plus(paid, offset + rng.randrange(7, 31)),
                    "mandate": "broker" if rng.random() < 0.09 else "own_account",
                }
            )
            accepted = rng.random() < 0.94
            check[load] = {
                "accepted": accepted,
                "sold_on": accepted and rng.random() < 0.65,
            }
        rng.shuffle(claims)
        for turn in range(4):
            # Each transfer has a disjoint, sufficient route, plus shared alternatives.
            reserved = claims[turn * 3 : turn * 3 + 3]
            others = [c for c in claims if c not in reserved]
            targets = reserved + rng.sample(others, 2)
            rng.shuffle(targets)
            limits = {
                c["bill"]: c["gross"]
                * (rng.randint(72, 98) if c in reserved else rng.randint(5, 22))
                // 100
                for c in targets
            }
            advance = plus(min(c["bank_date"] for c in reserved), -rng.randrange(2, 7))
            amount = (
                sum(limits[c["bill"]] for c in reserved) * rng.randrange(88, 99) // 100
            )
            bank.append(
                {
                    "transfer": code(),
                    "amount": amount,
                    "destinations": limits,
                    "date": advance,
                    "recourse": "full",
                }
            )
        for i in (0, 2):
            amount = min(bank[i]["amount"], bank[i + 1]["amount"]) // 100 * 100
            bank[i]["amount"] = bank[i + 1]["amount"] = amount
        rng.shuffle(bank)
        view["book"][book] = {
            "payment": payment,
            "manifest": manifest,
            "advice": advice,
            "claims": claims,
        }
        view["manifest"][manifest] = check
        view["advice"][advice] = bank
    return rng


def _read(view, reg):
    def ask(cmd):
        if cmd == "start":
            return view["start"]
        op, k = cmd.split()
        return reg.page(k) if op == "company" else view[op][k]

    return ask


def variants(graph, context, plan):
    """Same initial record, terms and books. Only the executed recourse schedules change."""
    payments, seller, sites = cast(graph, context, plan)
    reg = Registry(graph, plan["close"])
    common = {
        "filing": pages(context),
        "manifest": {},
        "book": {},
        "advice": {},
        "tray": {},
        "confirm": {},
    }
    rng = _schedules(common, context, payments, sites, plan["seed"])
    common["start"] = {
        "notice": NOTICE,
        "close": plan["close"],
        "budget": 64,
        "confirmation_budget": 0,
        "seller": seller,
        "funder": plan["affiliate"],
        "reseller": plan["reseller"],
        "books": list(common["book"]),
        "reserve_pence": 0,
        "rules": RULES,
        "access": "./docket start | company NUMBER | book CODE | manifest CODE | advice CODE | filing ID | stream. One exact command per line. All responses cost one call. No wildcard or confirmation requests. Filing pages show [direction, relation, neighbor] and an optional more key. Submit answer.json with exactly the five fields in the last rule. Evidence must include start, funder company, every listed book and its advice, manifest and payment, each cited notice, contract and referenced permit. All other pages optional.",
    }
    codes = [t["transfer"] for rows in common["advice"].values() for t in rows]
    guard(len(set(codes)) == 40, "transfer collision")
    # Compare assignments holding total amount, recourse count and every bank entry fixed.
    choices = [deepcopy(common["advice"]) for _ in range(3)]
    for book_key, book in common["book"].items():
        group = book["advice"]
        pool = defaultdict(list)
        for row in common["advice"][group]:
            pool[row["amount"]].append(row["transfer"])
        if len(pool) != 2:
            raise UnsuitableSeed("duplicate bank denomination")
        options = []
        for selected in product(*pool.values()):
            batch = deepcopy(common["advice"][group])
            for row in batch:
                if row["transfer"] in selected:
                    row["recourse"] = "sales_only"
            part = {
                **common,
                "start": {**common["start"], "books": [book_key]},
                "advice": {group: batch},
            }
            answer, _ = solve(_read(part, reg))
            options.append((answer, batch))
        choices[0][group] = min(options, key=lambda pair: pair[0]["max_pence"])[1]
        choices[1][group] = rng.choice(options)[1]
        choices[2][group] = max(options, key=lambda pair: pair[0]["min_pence"])[1]
    candidates = []
    for chosen in choices:
        view = {**common, "advice": chosen}
        answer, path = solve(_read(view, reg))
        candidates.append((view, answer, path))
    clean, middle, adverse = [x[1] for x in candidates]
    bottom = max(clean["max_pence"], middle["min_pence"])
    top = min(middle["max_pence"], adverse["min_pence"])
    if bottom // 100 + 1 >= top // 100:
        raise UnsuitableSeed("no common separation, reject seed")
    common["start"]["reserve_pence"] = (
        rng.randrange(bottom // 100 + 1, top // 100) * 100
    )
    result = {}
    for view, _, _ in candidates:
        answer, required = solve(_read(view, reg), check=True)
        guard(len(required) <= 64, "insufficient evidence budget")
        result[answer["verdict"]] = (view, answer, required)
    guard(len(result) == 3, "indistinguishable controls")
    if plan.get("mode") == "indirect":
        from .mandate import linked

        return linked(context, plan, reg, result)
    guard(plan.get("mode", "direct") == "direct", "unsupported dossier mode")
    return result
