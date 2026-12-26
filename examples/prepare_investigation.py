"""Select by predeclared coverage, without using any agent output."""

import argparse
import secrets
from collections import Counter
from pathlib import Path

from scandalgen import Graph, Infeasible
from scandalgen.investigation import certify, generate
from scandalgen.investigation.pack import seal, write
from scandalgen.investigation.preflight import indirect_cash, shortcut_report

from .investigation_check import challenging, describe


def prepare(
    graph, target, directory, depth, sectors, tries, recovery=False, mixed=False
):
    """Reject weak *positive siblings* before choosing which version to release."""
    rejected = Counter()
    for attempt in range(1, tries + 1):
        plan = {
            "seed": secrets.randbits(63),
            "books": 3,
            "depth": depth,
            "sectors": sectors,
            "recovery": recovery,
        }
        try:
            c = generate(graph, target, **plan)["misstatement"]
        except Infeasible:
            rejected["unsuitable"] += 1
            continue
        # Audit disagreements are errors. Never silently redraw on a broken validator.
        if not indirect_cash(c):
            rejected["direct_cash_only"] += 1
            continue
        verified = certify(c)
        stats = describe(c, verified)
        if not challenging(stats):
            rejected["structural"] += 1
            continue
        shortcuts = shortcut_report(c, *verified)
        if not shortcuts["pass"]:
            rejected.update(shortcuts["survived"])
            continue
        variant = None if mixed else "misstatement"
        public_id = seal(graph, directory, target, variant=variant, **plan)
        write(
            directory / "screen.json",
            {
                "attempts": attempt,
                "rejected_reasons": dict(rejected),
                "criteria": "coverage-v2",
                "reader_digest": public_id,
                "mixed": mixed,
                "positive_sibling": stats,
                "shortcuts": shortcuts,
            },
        )
        return public_id
    raise Infeasible(
        f"no qualifying case after {tries} attempts, no trial created. Reasons {dict(rejected)}"
    )


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("db")
    p.add_argument("company")
    p.add_argument("directory", type=Path)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--sector", action="append", default=[])
    p.add_argument("--attempts", type=int, default=100)
    p.add_argument("--recovery", action="store_true")
    p.add_argument(
        "--mixed",
        action="store_true",
        help="draw the released sibling privately after screening",
    )
    return p


def main(args):
    return prepare(
        Graph(args.db),
        args.company,
        args.directory,
        args.depth,
        args.sector,
        args.attempts,
        args.recovery,
        args.mixed,
    )


if __name__ == "__main__":
    print(main(parser().parse_args()))
