"""Select a hard instance using published structural conditions before an agent sees it."""

import argparse
import secrets
from pathlib import Path

from scandalgen import Graph, Infeasible
from scandalgen.investigation import generate
from scandalgen.investigation.pack import seal, write

from .investigation_check import challenging, describe


def prepare(graph, target, directory, depth, sectors, tries):
    """First accepted seed wins. No model score or previous response enters selection."""
    for attempt in range(1, tries + 1):
        seed = secrets.randbits(63)
        try:
            cases = generate(
                graph, target, seed=seed, books=3, depth=depth, sectors=sectors
            )
            stats = describe(cases["misstatement"])
        except Infeasible:
            continue
        if not challenging(stats):
            continue
        public_id = seal(
            graph,
            directory,
            target,
            seed=seed,
            variant="misstatement",
            books=3,
            depth=depth,
            sectors=sectors,
        )
        write(
            directory / "screen.json",
            {
                "attempts": attempt,
                "criteria": "structural-v1",
                "reader_digest": public_id,
                "stats": stats,
            },
        )
        return public_id
    raise Infeasible("no qualifying case within the seed search, no trial created")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("db")
    p.add_argument("company")
    p.add_argument("directory", type=Path)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--sector", action="append", default=[])
    p.add_argument("--attempts", type=int, default=25)
    args = p.parse_args()
    print(
        prepare(
            Graph(args.db),
            args.company,
            args.directory,
            args.depth,
            args.sector,
            args.attempts,
        )
    )
