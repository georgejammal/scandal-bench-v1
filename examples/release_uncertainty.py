"""Run code gates in a clean subprocess before accessing the challenge snapshot."""

import argparse
from pathlib import Path

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES
from scandalgen.investigation.pack import write
from scandalgen.uncertainty.harness import seal

from .release_discovery import code_check


def release(args):
    report = code_check(
        "scandalgen.discovery,scandalgen.linkage,scandalgen.uncertainty"
    )
    fingerprint = seal(
        Graph(args.db),
        args.path,
        args.company,
        family=args.family,
        variant=args.variant,
        depth=args.depth,
        sectors=args.sector,
        span=args.span,
        width=5,
        lower=args.lower,
        upper=args.upper,
        challenge=True,
        attempts=args.attempts,
    )
    write(args.path / "coverage.json", report)
    return fingerprint


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("db")
    p.add_argument("company")
    p.add_argument("path", type=Path)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--family", choices=FAMILIES, default="mandate")
    p.add_argument("--sector", action="append", default=[])
    p.add_argument("--span", type=int, default=11)
    p.add_argument("--attempts", type=int, default=30)
    p.add_argument(
        "--variant",
        choices=ARMS,
        default="misstatement",
        help="source arm before masking",
    )
    p.add_argument("--lower", type=int, default=150)
    p.add_argument("--upper", type=int, default=500)
    print(release(p.parse_args()))
