"""Host commands. Only the interactive JSON stream belongs on the agent side."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import MODES, TOPICS, F, load, restore, verify
from .graph import NOTICE
from .oracle import Session


def save(path, obj):
    """Write a new file that nobody but its owner can open. It may hold the answers."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8"
    ) as f:
        if os.name == "nt":  # which ignores the mode, so name the owner, system and administrators
            who = "*S-1-3-4:F", "*S-1-5-18:F", "*S-1-5-32-544:F"
            command = ["icacls", path, "/inheritance:r", "/grant:r", *who]
            subprocess.run(command, check=True, capture_output=True)
        f.write(data)


def serve(session, stream, output):
    def emit(obj):
        print(json.dumps(obj, ensure_ascii=False), file=output, flush=True)

    emit(session.start())
    for line in stream:
        try:
            q = json.loads(line) if len(line) <= 16384 else None
        except (ValueError, RecursionError):
            q = None
        emit(session.query(q))
        if session.closed:
            break


def main():
    parser = argparse.ArgumentParser(prog="scandalbench")
    commands = parser.add_subparsers(dest="action", required=True)
    build = commands.add_parser("plant", help="create a new private graph")
    build.add_argument("graph")
    build.add_argument("company")
    build.add_argument("fraud", choices=TOPICS)
    build.add_argument("output")
    build.add_argument("--variant", default="fraud", choices=MODES)
    build.add_argument("--seed", type=int)
    build.add_argument("--as-of")
    build.add_argument("--currency", default="EUR", choices=["EUR", "GBP", "USD"])
    build.add_argument("--scale", default=1, type=int)
    v = commands.add_parser("verify")
    v.add_argument("graph")
    v.add_argument("--base")
    r = commands.add_parser("restore")
    r.add_argument("graph")
    r.add_argument("output")
    run = commands.add_parser("serve")
    run.add_argument("graph")
    run.add_argument("--calls", type=int, default=24)
    run.add_argument("--rows", type=int, default=64)
    run.add_argument("--score", help="new private result file")
    a = parser.parse_args()
    try:
        g = load(a.graph)
        if a.action == "plant":
            artifact = F(
                g,
                a.company,
                a.fraud,
                variant=a.variant,
                seed=a.seed,
                as_of=a.as_of,
                currency=a.currency,
                scale=a.scale,
            )
            save(a.output, artifact)
            print(NOTICE, "\nPrivate graph written.", a.output)
        elif a.action == "verify":
            print(NOTICE)
            print(json.dumps(verify(g, load(a.base) if a.base else None), indent=2))
        elif a.action == "restore":
            verify(g)
            save(a.output, restore(g))
        else:
            s = Session(g, calls=a.calls, rows=a.rows)
            serve(s, sys.stdin, sys.stdout)
            if a.score and s.closed:
                save(a.score, dict(notice=NOTICE, result=s.result))
    except (ValueError, KeyError, TypeError, OSError) as err:
        parser.exit(2, f"Host error: {err}\n")
