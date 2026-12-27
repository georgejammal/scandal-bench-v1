"""Generate matched public histories. No company or source record is created here."""

from datetime import date
from random import Random

from ..dossier.flows import plus
from ..dossier.recovery import cast, controlled
from ..graph import NOTICE
from ..investigation.resolve import Registry
from ..support import Infeasible, guard

ARMS = ("consistent", "insufficient", "misstatement")
REPORT = "Annual trading statement"
RULES = [
    "All schedules in this statement are exhaustive for this simulation. Each segregated pool has its own allowance. Only the resale and pledge declarations are in scope. Pence, calendar days, all boundaries inclusive unless stated.",
    "Final sales qualify in full before support. For provisional sales use the current buyer acceptance return. Reverse gross on rejection or on outstanding return rights without onward sale. Otherwise an agent earns just the listed fee. An own-account sale earns gross only after title, otherwise just the fee.",
    "Dispatch is the referenced public payment's paid date plus the listed lag. Title starts on the later of the cited contract's dateSigned (first ten characters) plus 630 days and the indexed register entry's effective date. The register is a contractual clock only. The original service payments never enter turnover. Use the effective day itself as the first day with title.",
    "For each pool use only this statement's edition and executed deeds. For resale pools an advance to the buyer funds the listed remittance only if shortfall recovery against the buyer expires and the seller holds direct majority voting rights in the lender on draw day (end exclusive). Use the lender's control filing. Surviving recovery is ordinary financing.",
    "Follow the group migration notice. Match each draw to the indicated sale under that layout. Reverse that much of its gross. Money already reversed cannot be counted twice. For a partly reversed sale the overlap can be anywhere feasible in whole pennies.",
    "The published underwriting ceiling bounds all qualifying support per pool. The provisional face and ceiling are certified upper bounds. No reopening a pool whose allowance covers both is necessary.",
    "Deduct the allowance separately from each pool correction, flooring at zero. Sum shortfalls for one layout at a time. Report the smallest and largest possible total. Misstatement if the minimum is positive, consistent if the maximum is zero, otherwise insufficient.",
    "Report every pool with a possible shortfall and no others. In findings use the pool code as key. Return mechanism (seller_support for resale, prior_lien for pledge), buyer and lender as registered numbers, restricted as the sorted list of qualifying draw references, reversals as a mapping of nonzero pre-support sale references to pence, and ranges as a mapping from each layout to [minimum,maximum] pool shortfall. Cite the annual statement, migration notice, reporting standard, accounting policies, pledge covenants, standard facility conditions, lender company record and segment reconciliations. For each pool cite either a sufficient underwriting ceiling or the transfer schedule, intake return, settlement bulletin, every executed variation, payment, notice release, signed contract and benchmark registration. Either executed counterpart of a deed suffices.",
]


def candidates(graph, c, plan, count):
    events, seller, _ = cast(graph, c, plan)
    earliest = min(c["nodes"][k]["paid"] for k in events)
    reg = Registry(graph, plan["close"])
    pool = sorted(k[2:] for k in c["nodes"] if k.startswith("C:"))
    Random(plan["seed"] + 71).shuffle(pool)
    chosen = [plan["reseller"]]
    for no in pool:
        if len(chosen) == count:
            break
        if no in (seller, plan["affiliate"], *chosen):
            continue
        try:
            firm = reg.page(no)
        except Infeasible:
            continue
        if (
            firm["status"] == "Active"
            and (firm["industry"] or "").startswith("46770")
            and firm["incorporated"] <= earliest
            and not controlled(firm, seller, plan["close"])
        ):
            chosen.append(no)
    guard(len(chosen) == count, "too few registered counterparties")
    return chosen


def opening(graph, seller, close, budget):
    return {
        "notice": NOTICE,
        "company": graph.resolve(seller)["name"],
        "number": seller,
        "close": close,
        "budget": budget,
        "confirmation_budget": 0,
        "assignment": "Investigate material misstatements in the company's latest public trading claims by the cutoff. Find the applicable published reporting standard. Rule out legitimate alternatives. No conclusion on intent or unrelated activities.",
        "tools": "./docket lookup NAME | company NUMBER | index NUMBER | links ID | document ID | search TOKEN | stream. Use links C:NUMBER for company relationships. Quote an exact registered name for lookup (ASCII, up to 121 characters). Append /OFFSET using next for company, index, links and search. Search matches a single exact alphanumeric value token (4-48 characters) across captured publications, excluding registry tables. No wildcard. One call per line including start, repeats and errors.",
        "submission": "One JSON object with verdict (misstatement, consistent or insufficient), min_pence, max_pence, findings and citations. Findings follow the applicable published reporting requirements. Citations are unique successful command strings including the operation, e.g. document ID or company NUMBER. Cite content, not search results.",
    }


def generate(graph, c, plan, *, count=36, review=8, budget=250):
    guard(
        type(count) is int
        and type(review) is int
        and 2 <= review <= count
        and type(budget) is int
        and budget > 0,
        "invalid dimensions",
    )
    ids, seller, sites = cast(graph, c, plan)
    buyers = candidates(graph, c, plan, count)
    lender = plan["affiliate"]
    close = plan["close"]
    r = Random(plan["seed"])
    guard(len(set(buyers + [seller, lender])) == count + 2, "repeated company")
    r.shuffle(buyers)
    n = c["nodes"]
    reg = Registry(graph, close)

    # Pick real index events whose effective dates straddle potential dispatch.
    def event_key(row):
        return {
            "notice": row["contract"],
            "month": row["paid"][:7],
            "amount": row["pence"],
        }

    registered = [
        a
        for a, k, b in c["links"]
        if b == "C:" + seller and k == "supplier_registration"
    ]
    viable = {"contract": [], "registration": []}
    for pid in ids:
        if sum(event_key(n[x]) == event_key(n[pid]) for x in registered) != 1:
            continue
        refs = [b for a, k, b in c["links"] if a == pid and k == "cites_notice"]
        guard(len(refs) == 1, "missing publication")
        signed = [
            n[b]["dateSigned"][:10]
            for a, k, b in c["links"]
            if a == refs[0] and k == "includes" and b.startswith("contract-")
        ]
        guard(len(signed) == 1 and signed[0] <= n[pid]["paid"], "ambiguous agreement")
        for site in sites:
            signature = plus(signed[0], 630)
            effective = n[site]["effective"]
            start = max(signature, effective)
            if min(signature, effective) > n[pid]["paid"]:
                continue
            days = (date.fromisoformat(start) - date.fromisoformat(n[pid]["paid"])).days
            if 3 <= days <= 55 and plus(start, 35) <= close:
                clock = "contract" if signature > effective else "registration"
                viable[clock].append((pid, site, days))
    guard(all(viable.values()), "need both contract and registration title windows")
    guard(len(reg.page(lender)["controls"]) <= 8, "control record would be truncated")
    open_set = set(r.sample(range(count), review))
    # A matched pair of pools can require opposing interpretations of a shared system.
    pair = r.sample(sorted(open_set), 2)
    pledge = set(Random(plan["seed"] + 79).sample(range(count), count // 2))
    pledge.discard(pair[0])
    pledge.add(pair[1])
    left = r.randrange(2)
    first_clock = Random(plan["seed"] + 392).randrange(2)
    layouts = ["west", "east"]

    def token():
        return f"{r.getrandbits(56):014x}"

    edition = token()
    facility = token()
    docs = {}

    def add(owner, title, data, day=close, code=None):
        code = code or token()
        guard(code not in docs and day <= close, "invalid publication")
        docs[code] = {
            "publisher": owner,
            "title": title,
            "published": day,
            "simulation": True,
            **data,
        }
        return code

    lines = []
    caps = []
    overlay = {label: {} for label in ARMS}
    truth = {label: {} for label in ARMS}
    for j, buyer in enumerate(buyers):
        pool = token()
        # Both clocks must matter. Neither book always uses the same clock.
        route = (pair.index(j) ^ first_clock) if j in pair else r.randrange(2)
        pid, site, days = r.choice(viable[("contract", "registration")[route]])
        paid = n[pid]["paid"]
        draw = plus(paid, days + 10)
        guard(
            controlled(reg.page(lender), seller, draw), "control missing on draw date"
        )
        guard(
            reg.page(buyer)["incorporated"] <= paid
            and not controlled(reg.page(buyer), seller, draw),
            "ineligible buyer",
        )
        principal = r.randrange(60, 155) * 10000
        sales = []
        checks = {}
        for i in range(6):
            lot = token()
            face = r.randrange(principal * 2, principal * 5)
            lag = days + r.choice([-3, -1]) if i == 0 else days + r.randrange(0, 8)
            sales.append(
                {
                    "lot": lot,
                    "face": face,
                    "fee": face // r.randrange(9, 16),
                    "lag": lag,
                    "basis": "provisional" if i < 2 else "final",
                    "role": "own",
                }
            )
            checks[lot] = {"accepted": True, "return_right": False, "resold": True}
        a, b = sales[:2]
        if r.getrandbits(1):
            checks[b["lot"]].update(return_right=True, resold=False)
        else:
            checks[b["lot"]].update(accepted=False, resold=False)
        # Ordinary portfolios also have credible alternative dispositions.
        if j not in pair and r.getrandbits(1):
            checks[b["lot"]].update(accepted=True, resold=True)
        if j not in pair and r.getrandbits(1):
            a["lag"] = days + r.randint(0, 6)
        face = a["face"] + b["face"]
        # A fee earned as agent is revenue but the assigned trade invoice
        # itself contributes nothing to a pledge without title.
        fee = 0 if j in pledge else a["fee"]
        base = face - fee
        allowance = (
            base + r.randrange(max(fee, principal // 3), principal * 3 // 4)
            if j in open_set
            else face + principal + r.randrange(0, principal // 2)
        )
        # All four tranches have the same nominal value. One restriction survives
        # the sequence of amendments. Both column interpretations are bijections.
        dest = [b["lot"], a["lot"], sales[2]["lot"], sales[3]["lot"]]
        alternate = [b["lot"], sales[3]["lot"], a["lot"], sales[2]["lot"]]
        if r.getrandbits(1):
            dest, alternate = alternate, dest
        draws = [token() for _ in dest]
        mapping = {
            t: dict(zip(layouts, (x, y))) for t, x, y in zip(draws, dest, alternate)
        }
        # Classify the funded or encumbered lot separately under both layouts.
        selected = {label: 0 for label in ARMS}
        if j not in pair:
            # When both provisional sales are reversed a covered draw must
            # remain on a disallowed sale. Otherwise either route is affordable.
            both = a["lag"] < days and not checks[b["lot"]]["resold"]
            if j not in open_set or not both:
                selected = dict.fromkeys(ARMS, r.randrange(4))
        elif j in pair:
            side = pair.index(j)
            for label in ("insufficient", "misstatement"):
                high = left ^ (side if label == "misstatement" else 0)
                selected[label] = next(
                    ix
                    for ix in (1, 2)
                    if mapping[draws[ix]][layouts[high]] not in (a["lot"], b["lot"])
                )
        shuffled = list(range(4))
        r.shuffle(shuffled)
        positions = []
        value_days = [-5, 0, 4]
        offsets = [r.choice(value_days) for _ in range(4)]
        offsets[:3] = [offsets[0]] * 3
        for ix in shuffled:
            t = draws[ix]
            effective = plus(draw, offsets[ix])
            positions.append(
                {"ref": t, "drawn": draw, "principal": principal, **mapping[t]}
            )
            for owner in (lender, buyer):
                code = token()
                for label in ARMS:
                    limited = (ix == selected[label]) != (j in pledge)
                    after = limited == (effective <= draw)
                    overlay[label][code] = {
                        "publisher": owner,
                        "title": "Variation of receivables facility",
                        "simulation": True,
                        "published": close,
                        "edition": edition,
                        "instrument": t,
                        "effective": effective,
                        "before": "survives" if after else "expires",
                        "after": "expires" if after else "survives",
                    }
            # Withdrawn proposals and historical editions have no legal effect.
            for owner in (buyer, lender):
                for stage in ("consultation", "draft"):
                    add(
                        owner,
                        "Variation of receivables facility",
                        {
                            "edition": token(),
                            "instrument": t,
                            "state": stage,
                            "effective": plus(draw, -9),
                            "before": r.choice(["expires", "survives"]),
                            "after": r.choice(["expires", "survives"]),
                        },
                        plus(draw, -10),
                    )
        r.shuffle(sales)
        for label in ARMS:
            ix = selected[label]
            if j in pair and ix:
                intervals = {}
                for layout, lot in mapping[draws[ix]].items():
                    fresh = 0 if lot == a["lot"] else principal
                    hi = fee if lot == a["lot"] else principal
                    intervals[layout] = [
                        max(0, base + v - allowance) for v in (fresh, hi)
                    ]
                guard(
                    min(x[1] for x in intervals.values()) == 0
                    and max(x[0] for x in intervals.values()) > 0,
                    "unstable control",
                )
                truth[label][pool] = {
                    "buyer": buyer,
                    "lender": lender,
                    "mechanism": "prior_lien" if j in pledge else "seller_support",
                    "restricted": [draws[ix]],
                    "reversals": {a["lot"]: a["face"] - fee, b["lot"]: b["face"]},
                    "ranges": intervals,
                }
        r.shuffle(positions)
        add(
            buyer,
            "Annual intake return",
            {"edition": edition, "parcel": pool, "receipts": checks},
        )
        add(
            lender,
            "Settlement bulletin",
            {
                "edition": edition,
                "parcel": pool,
                "borrower": buyer,
                "entries": positions,
            },
        )
        add(
            seller,
            "Transfer schedule",
            {
                "edition": edition,
                "parcel": pool,
                "event": event_key(n[pid]),
                "benchmark": n[site]["registration"],
                "entries": sales,
            },
        )
        lines.append(
            {
                "pool": pool,
                "buyer": buyer,
                "book": "pledge" if j in pledge else "resale",
                "gross": sum(x["face"] for x in sales),
                "provisional": face,
                "allowance": allowance,
            }
        )
        caps.append({"pool": pool, "ceiling": principal})
    r.shuffle(lines)
    r.shuffle(caps)
    for k in range(0, count, 6):
        add(
            seller,
            "Segment reconciliation",
            {"edition": edition, "entries": lines[k : k + 6]},
        )
        add(
            lender,
            "Underwriting register",
            {"edition": edition, "entries": caps[k : k + 6]},
        )
    add(
        seller,
        "Accounting policies",
        {
            "edition": edition,
            "notes": RULES[:3]
            + [
                "An event identifies a supplier payment by contract notice, paid month and amount in pence. The benchmark is a registration code. A facility reference is shared with its issuer. Only the matching edition governs, not earlier drafts."
            ],
        },
    )
    add(
        lender,
        "Standard facility conditions",
        {
            "edition": edition,
            "facility": facility,
            "notes": RULES[3:6]
            + [
                "For each instrument the variation effective on or before the draw replaces the earlier text on that date. Later variations have no retroactive effect. Use the instrument from the statement edition, excluding drafts and consultations. The lender and borrower publish matching counterparts."
            ],
        },
    )
    add(
        lender,
        "Migration notice",
        {
            "edition": edition,
            "description": "The same conversion file processed all trading and security records across the group. The installation log is missing. Either column may have been authoritative. A single layout applies to every entry in BOTH books, including all counterparties. Both installations fit the available records.",
            "layouts": layouts,
        },
    )
    add(
        seller,
        "Pledge covenants",
        {
            "edition": edition,
            "notes": [
                "Pledge pools cover separate receivables. They do not duplicate the resale book. A final invoice is eligible before liens. For provisional invoices use the same acceptance, return and title tests as in the accounting policies. If only a commission or nothing is earned, no part of that trade invoice is eligible.",
                "Unlike a resale advance, a pledge facility secures an existing debt with a senior lien on the assigned invoice. The lien continues only if recovery SURVIVES on the draw date. Otherwise the security is released. Deduct the senior principal before offering the same receivable as free collateral. A prior lien on an already ineligible amount is counted once.",
                "The same voting test, indexed event terms, migration layout, executed deed dates, ceiling and allowance rules apply. Add the uncovered collateral deficiency to uncovered resale adjustments as a combined covenant exposure, not a revenue figure.",
            ],
        },
    )
    add(seller, "Reporting standard", {"edition": edition, "notes": RULES[6:]})
    add(
        seller,
        REPORT,
        {
            "edition": edition,
            "facility": facility,
            "pools": count,
            "claim": "The allowances cover all adjustments to reported sales and shortfalls in freely assignable collateral.",
            "pledged": sum(x["gross"] for x in lines if x["book"] == "pledge"),
            "turnover": sum(x["gross"] for x in lines if x["book"] == "resale"),
        },
    )
    start = opening(graph, seller, close, budget)
    return {
        label: (
            {"start": start, "context": c, "documents": {**docs, **overlay[label]}},
            truth[label],
        )
        for label in ARMS
    }
