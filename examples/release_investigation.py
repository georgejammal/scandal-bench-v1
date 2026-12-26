"""Verify the code first, then prepare one challenge. Run from a clean repository checkout."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from scandalgen.investigation.pack import write
from scandalgen.support import guard

from .prepare_investigation import main as prepare
from .prepare_investigation import parser

ROOT = Path(__file__).resolve().parents[1]
VERIFIERS = {"audit", "reconcile", "preflight", "recovery"}


def acceptance(report):
    """Use the unrounded numerators. Code coverage and case difficulty are separate gates."""
    totals = report["totals"]
    lines = totals["num_statements"]
    branches = totals["num_branches"]
    guard(
        lines > 0 and 100 * totals["covered_lines"] >= 95 * lines,
        "below 95% statement coverage",
    )
    guard(
        branches > 0 and 100 * totals["covered_branches"] >= 90 * branches,
        "below 90% branch coverage",
    )
    found = set()
    for filename, row in report["files"].items():
        name = Path(filename).stem
        if name in VERIFIERS:
            found.add(name)
            t = row["summary"]
            guard(
                t["num_statements"]
                and 100 * t["covered_lines"] >= 95 * t["num_statements"],
                f"below 95% statement coverage in {name}",
            )
    guard(found == VERIFIERS, "missing verifier coverage")
    return {
        "scope": "scandalgen.investigation",
        "totals": totals,
        "modules": {Path(k).name: v["summary"] for k, v in report["files"].items()},
    }


def check_code():
    """Always use fresh coverage data, including unexecuted modules."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "report.json"
        env = {**os.environ, "COVERAGE_FILE": str(Path(tmp) / ".coverage")}
        for command in (
            [
                "run",
                "--branch",
                "--source=scandalgen.investigation",
                "-m",
                "unittest",
                "discover",
                "-q",
            ],
            ["json", "-q", "-o", str(raw)],
        ):
            subprocess.run(
                [sys.executable, "-m", "coverage", *command],
                check=True,
                cwd=ROOT,
                env=env,
            )
        return acceptance(json.loads(raw.read_text(encoding="utf-8")))


def release(args):
    report = check_code()
    digest = prepare(args)
    write(args.directory / "coverage.json", report)
    return digest


if __name__ == "__main__":
    p = parser()
    p.description = __doc__
    print(release(p.parse_args()))
