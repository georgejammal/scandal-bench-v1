"""Summarise a sealed full database, excluding unresolved filing owners from reachability."""

import json
import sys

from scandalgen import Graph


def coverage(g):
    with g.connect() as db:

        def scalar(query):
            return db.execute(query).fetchone()[0]

        stats = {"snapshot": g.id, "as_of": g.date, "quick_check": scalar("pragma quick_check")}
        for table in ("company", "psc", "link", "filing"):
            stats[table] = scalar("SELECT COUNT(*) FROM " + table)
        stats["open_controls"] = scalar(
            "SELECT count(*) FROM link JOIN psc ON psc.rowid=link.record WHERE ended IS NULL"
        )
        stats["linked_filings"], stats["companies_with_filings"] = db.execute(
            "SELECT count(*),count(DISTINCT company) FROM filing JOIN company ON number=company"
        ).fetchone()
        stats["unresolved_filing_count"] = stats["filing"] - stats["linked_filings"]
        for file, counts in db.execute("SELECT file,counts FROM source"):
            for k, n in json.loads(counts).items():
                stats[k] = stats.get(k, 0) + n
        return stats


if __name__ == "__main__":
    print(json.dumps(coverage(Graph(sys.argv[1])), indent=2))
