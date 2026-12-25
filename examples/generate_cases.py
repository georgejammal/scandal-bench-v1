"""Run recorded Luna plans against the full snapshot. No external calls."""

import json
import sys
from pathlib import Path

from scandalgen.cli import main


def run(destination):
    for seed, file in enumerate(sorted(Path(__file__).with_name("luna").glob("*.prompt")), 704):
        request = json.loads(file.read_text(encoding="utf-8"))["request"]
        main(
            [
                "generate",
                file.stem,
                request,
                str(Path(destination) / file.stem),
                "--seed",
                str(seed),
                "--label",
                "gpt-6-luna / xhigh / default speed / recorded subagent",
                "--replay",
                str(file),
                str(file.with_suffix(".reply")),
            ]
        )


if __name__ == "__main__":
    run(sys.argv[1])
