"""Use a fresh directory per private experiment. The manifest belongs to the evaluator."""

import argparse
import secrets
from pathlib import Path
from random import SystemRandom

from scandalbench import MODES, TOPICS, F, load, verify
from scandalbench.cli import save
from scandalbench.graph import NOTICE, digest


def generate(base, company, family, directory, seed=None, **options):
    if seed is None:
        seed = secrets.randbits(128)
    cases = [F(base, company, family, seed=seed, variant=mode, **options) for mode in MODES]
    for case in cases:
        verify(case, base)
    SystemRandom().shuffle(cases)
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = dict(notice=NOTICE, base_sha256=digest(base), seed=seed, family=family, files={})
    for case in cases:
        name = secrets.token_hex(8) + ".json"
        save(directory / name, case)
        manifest["files"][name] = dict(
            variant=case["_simulation"]["variant"], sha256=digest(case)
        )
    save(directory / "manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph")
    parser.add_argument("company")
    parser.add_argument("family", choices=TOPICS)
    parser.add_argument("directory")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--as-of")
    parser.add_argument("--currency", default="EUR")
    parser.add_argument("--scale", type=int, default=1)
    args = parser.parse_args()
    generate(
        load(args.graph),
        args.company,
        args.family,
        args.directory,
        args.seed,
        as_of=args.as_of,
        currency=args.currency,
        scale=args.scale,
    )
    print(NOTICE)
    print("Three cases written. Keep the directory private.")
