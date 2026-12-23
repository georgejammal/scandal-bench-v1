"""Reconcile observable fields, without importing the generator's settlement code."""

from fractions import Fraction

from .graph import day, require
from .model import ROLES, TITLES, TOPICS, render


def amounts(topic, rows):
    """Withheld allocation is a set of feasible allocations, never a zero."""
    terms, split, delta, statement = [rows[r] for r in ROLES]
    share = Fraction(terms["percent"], 100)
    require(0 < share < 1, "invalid percentage")
    opening = split["total"]
    if "first" in split:
        require(
            split["first"] + split["second"] == opening
            and min(split["first"], split["second"]) > 0,
            "allocation fails to reconcile",
        )
        bases = [split["first"]]
    else:
        require("second" not in split, "partial allocation")
        # Two witnesses suffice. Invert the disclosed amount to find a possible clean split.
        bases = None
    if topic == "related_party":
        slope, fixed = share, share * (delta["additions"] - delta["credits"])
    elif topic == "guarantee":
        series = terms["series"]
        change = sum(
            i["amount"]
            for i in delta["movements"]
            if i["series"] == series and i["effective"] <= statement["period"]
        )
        slope, fixed = (
            (share, share * change) if series == "A" else (-share, share * (opening + change))
        )
    else:
        slope, fixed = 1 - share, delta["declared"] - delta["closing"]
    if bases is None:
        possible = (statement["amount"] - fixed) / slope
        require(
            possible.denominator == 1 and 0 < possible < opening, "aggregate rules out disclosure"
        )
        bases = [int(possible), opening - int(possible)]
    answers = {slope * x + fixed for x in bases}
    require(all(v > 0 and v.denominator == 1 for v in answers), "bad amount")
    return sorted(map(int, answers))


def assess(topic, rows):
    # A missing input invalidates this four-part proof. Other topics are not evidence.
    if not all(k in rows for k in ROLES):
        return "insufficient"
    possible = amounts(topic, rows)
    if rows["issuer_current"]["amount"] not in possible:
        return "inconsistent"
    return "consistent" if len(possible) == 1 else "insufficient"


def audit(g):
    """Check economic identities, evidence, publication dates and rendered text."""
    private = g["_simulation"]
    c = private["context"]
    accounts = {n["id"]: n for n in g["nodes"] if "scenario_notes" in n}
    require(set(accounts) == set(c["docs"].values()), "unexpected overlay footprint")
    outcomes = {}
    for topic in TOPICS:
        rows = {}
        for role, k in c["docs"].items():
            doc = accounts[k]
            notes = doc["scenario_notes"]
            require(
                len(notes) == len(TOPICS)
                and {i["section"] for i in notes} == set(TITLES.values()),
                "incomplete note set",
            )
            item = next(i for i in notes if i["section"] == TITLES[topic])
            values = item["values"]
            require(
                values["period"] == c["previous" if role.endswith("prior") else "period"],
                "period mismatch",
            )
            require(values["period"] <= doc["date_filed"] <= c["cutoff"], "unpublished evidence")
            require(item["text"] == render(topic, role, values, c), "rendered text mismatch")
            rows[role] = values
        actual = private["cases"][topic]["ledger"]["actual"]
        ledger = private["cases"][topic]["ledger"]
        w = private["cases"][topic]["world"]
        a, b = w["opening"]
        require(a != b and min(a, b, actual) > 0, "degenerate allocation")
        require(rows["parent_prior"]["total"] == a + b, "wrong allocation sum")
        if topic == "guarantee":
            dates = [m["effective"] for m in w["movements"]]
            require(
                all(
                    c["previous"] < d <= accounts[c["docs"]["parent_current"]]["date_filed"]
                    for d in dates
                ),
                "loan event outside available interval",
            )
            require(min(dates) <= c["period"] < max(dates), "missing cutoff events")
            for series, opening in zip("AB", (a, b)):
                change = sum(
                    i["amount"]
                    for i in w["movements"]
                    if i["series"] == series and day(i["effective"]) <= day(c["period"])
                )
                require(ledger["balances"][series] == opening + change, "principal roll-forward")
            require(
                ledger["covered"] + ledger["uncovered"] == ledger["balances"][w["series"]],
                "principal not conserved",
            )
        elif topic == "dividend":
            require(
                ledger["cash"] + ledger["offset"] + w["closing"] == a + w["declared"],
                "dividend roll-forward",
            )
        else:
            require(
                ledger["absorbed"] + ledger["billed"] == a + w["spend"] - w["credits"],
                "service pool not conserved",
            )
        answers = amounts(topic, rows)
        require(actual in answers, "observable evidence rules out economic world")
        verdict = assess(topic, rows)
        expected = private["variant"] if topic == private["fraud"] else "clean"
        require(
            verdict
            == {"fraud": "inconsistent", "clean": "consistent", "insufficient": "insufficient"}[
                expected
            ],
            "incorrect diagnosis",
        )
        if verdict == "insufficient":
            require(
                len(answers) == 2 and actual != rows["issuer_current"]["amount"],
                "need both a matching and a conflicting completion",
            )
        outcomes[topic] = {"verdict": verdict, "witnesses": answers}
    # Positive changes in a cash account are debits. Payables normally carry credits.
    balance = {}
    require(len(private["flows"]) == 4, "incomplete journal")
    for flow in private["flows"]:
        value = flow["amount"]
        require(
            value > 0
            and len(flow["entries"]) == 2
            and {leg["company"] for leg in flow["entries"]} == {c["company"], c["parent"]},
            "unpaired intercompany event",
        )
        for leg in flow["entries"]:
            for account, sign in (("debit", 1), ("credit", -1)):
                name = leg["company"], leg[account]
                balance[name] = balance.get(name, 0) + sign * value
    s, h = c["company"], c["parent"]
    div = private["cases"]["dividend"]
    change = div["world"]["closing"] - div["world"]["opening"][0]
    require(
        balance[h, "dividend receivable"] == change == -balance[s, "dividend payable"],
        "unreconciled intercompany dividend balances",
    )
    require(balance[h, "cash"] == div["ledger"]["cash"] == -balance[s, "cash"], "cash mismatch")
    require(
        balance[s, "fees receivable"]
        == private["cases"]["related_party"]["ledger"]["billed"]
        == -balance[h, "fees payable"],
        "fee balance mismatch",
    )
    return outcomes
