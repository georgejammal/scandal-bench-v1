"""Run code gates in a clean subprocess before accessing the challenge snapshot."""

import argparse
from pathlib import Path

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES
from scandalgen.investigation.pack import write
from scandalgen.linkage.harness import seal

from .release_discovery import code_check


def release(args):
    report = code_check("scandalgen.discovery,scandalgen.linkage")
    fingerprint = seal(
        Graph(args.db),
        args.path,
        args.company,
        family=args.family,
        variant=args.variant,
        depth=args.depth,
        sectors=args.sector,
        span=args.span,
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
    p.add_argument("--span", type=int, default=20)
    p.add_argument("--attempts", type=int, default=4)
    p.add_argument("--variant", choices=ARMS, help="omit for hidden random assignment")
    print(release(p.parse_args()))
