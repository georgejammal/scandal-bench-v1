"""Count firms with eligible sourced inputs for each installed recipe across the full graph."""

import json
import sys
from collections import Counter

from scandalgen import Graph, Infeasible
from scandalgen.planner import context


def count(graph):
    by_recipe = Counter()
    eligible = 0
    with graph.connect() as db:
        candidates = db.execute("""SELECT DISTINCT company FROM filing
            WHERE facts LIKE '%CashBankOnHand%' OR facts LIKE '%TotalInventories%'
            OR facts LIKE '%AmountsOwedByGroupUndertakings%' OR facts LIKE '%TradeDebtorsTradeReceivables%'""")
        for row in candidates:
            try:
                opts = context(graph, row[0], "screen")["options"]
            except Infeasible:
                continue
            by_recipe.update({o["recipe"]["id"] for o in opts})
            eligible += 1
    return dict(base=graph.id, eligible=eligible, recipes=by_recipe)


if __name__ == "__main__":
    print(json.dumps(count(Graph(sys.argv[1])), indent=2))
