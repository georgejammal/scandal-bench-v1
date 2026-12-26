"""Run deliberately incomplete evidence strategies against a sealed triplet."""

import argparse
from copy import deepcopy
from pathlib import Path

from scandalgen import Graph
from scandalgen.dossier.escrow import infer, investigate
from scandalgen.dossier.harness import verify_view
from scandalgen.dossier.recovery import solve
from scandalgen.linkage.desk import Reader
from scandalgen.support import encode


def compare(graph, view):
    reader = Reader(graph, view)

    def lines(page):
        if "claims" in page:
            return page["claims"]
        return [claim for doc in page.values() for claim in doc["sales"]["claims"]]

    def run(method):
        def read(command):
            page = deepcopy(reader.ask(*command.split()))
            record = page.get("record", {}) if isinstance(page, dict) else {}
            if method == "issue_date" and record.get("kind") == "permit":
                record["effective"] = record["issued"]
            elif method == "publication" and record.get("kind") == "release":
                published.append(record["date"])
            elif method == "publication" and record.get("kind") == "contract":
                record["dateSigned"] = published[-1]
            elif method == "no_control" and command.startswith("company "):
                page["controls"] = []
            elif method == "no_returns" and command.startswith("book "):
                for claim in lines(page):
                    claim["return_right"] = False
            elif method == "all_principal" and command.startswith("book "):
                for claim in lines(page):
                    claim["mandate"] = "own_account"
            elif method == "ignore_bank_dates" and command.startswith("book "):
                for claim in lines(page):
                    claim["bank_date"] = view["start"]["close"]
            elif (
                method == "retroactive"
                and command.startswith("terms ")
                and page["series"] == "amendments"
            ):
                for entry in page["entries"]:
                    entry["change"] = entry["draw"]
            return page

        published = []
        if "volumes" in view["start"]:
            choose = {"low_deposit": min, "high_deposit": max}.get(method)
            options = infer(view, {} if choose else view["confirm"])
            cash = {key: (choose or min)(values) for key, values in options.items()}
            if method == "no_control":
                # The shortcut ignores the group entirely, including its security.
                cash = dict.fromkeys(cash, 0)
            return investigate(read, read("start"), settled=cash)
        return solve(read)[0]

    rows = {
        m: run(m)
        for m in (
            "full",
            "issue_date",
            "publication",
            "no_control",
            "no_returns",
            "all_principal",
            "ignore_bank_dates",
        )
    }
    if "families" in view["start"]:
        rows["retroactive"] = run("retroactive")
        support = sum(
            record["principal"]
            for batch in view["terms"].values()
            if batch["series"] == "amendments"
            for record in batch["entries"]
            if record[
                "shortfall_after"
                if record["change"] <= record["draw"]
                else "shortfall_before"
            ]
            == "expires"
        )
        if "volumes" in view["start"]:
            support -= sum(rows["full"]["deposits"].values())
            for method in ("low_deposit", "high_deposit"):
                rows[method] = run(method)
        rows["gross_addition"] = [
            rows["full"][k] + support for k in ["min_denied_pence", "max_denied_pence"]
        ]
        return rows
    rows["gross_addition"] = rows["full"]["denied_before_funding_pence"] + sum(
        row["amount"]
        for batch in view["advice"].values()
        for row in batch
        if row["recourse"] == "sales_only"
    )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="private/uk.sqlite")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    g = Graph(args.db)
    print(
        encode(
            {
                name: compare(g, verify_view(g, args.path / name))
                for name in ("consistent", "insufficient", "misstatement")
            }
        )
    )


if __name__ == "__main__":
    main()
