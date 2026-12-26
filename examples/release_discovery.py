"""Run code gates in a clean subprocess before accessing the challenge snapshot."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scandalgen import Graph
from scandalgen.discovery.build import ARMS, FAMILIES
from scandalgen.discovery.harness import seal
from scandalgen.investigation.pack import write
from scandalgen.support import guard

ROOT = Path(__file__).resolve().parents[1]


def code_check(scope="scandalgen.discovery"):
    with TemporaryDirectory() as work:
        report = Path(work) / "coverage.json"
        environment = dict(os.environ, COVERAGE_FILE=str(Path(work) / ".coverage"))
        for command in (
            [
                "run",
                "--branch",
                f"--source={scope}",
                "-m",
                "unittest",
                "discover",
                "-q",
            ],
            ["json", "-o", str(report), "-q"],
        ):
            subprocess.run(
                [sys.executable, "-m", "coverage", *command],
                cwd=ROOT,
                env=environment,
                check=True,
            )
        data = json.loads(report.read_text(encoding="utf8"))
    totals = data["totals"]
    guard(
        totals["num_statements"]
        and totals["covered_lines"] * 100 >= 95 * totals["num_statements"],
        "statement coverage below 95%",
    )
    guard(
        totals["num_branches"]
        and totals["covered_branches"] * 100 >= 90 * totals["num_branches"],
        "branch coverage below 90%",
    )
    return {
        "scope": f"{scope} Python",
        "totals": totals,
        "modules": {
            (k if "," in scope else Path(k).name): r["summary"]
            for k, r in data["files"].items()
        },
    }


def release(args):
    report = code_check()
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
