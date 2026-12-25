"""Command line generator and read-only explorer."""

import argparse
import json
import sys
from importlib import import_module
from pathlib import Path

from .api import F, Replay, recorded, verify_directory
from .bulk import private
from .graph import NOTICE, Graph
from .model import catalogue, encode
from .planner import context


def provider_at(ref):
    module, attr = ref.split(":")
    return getattr(import_module(module), attr)


def read(file):
    return Path(file).read_text(encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scandalgen")
    parser.add_argument("--db", default="private/uk.sqlite")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("plan", "generate", "profile", "verify", "explore"):
        p = sub.add_parser(name)
        if name in ("plan", "generate", "profile"):
            p.add_argument("company")
        if name in ("plan", "generate"):
            p.add_argument("fraud", help="recipe id, natural language, or @path to JSON recipe")
        if name == "generate":
            p.add_argument("out", type=Path)
            p.add_argument("--seed", type=int, default=1)
            args = p.add_mutually_exclusive_group()
            args.add_argument("--provider", help="trusted package.module:function")
            args.add_argument("--replay", nargs=2, type=Path, metavar=("PROMPT", "REPLY"))
            p.add_argument("--label")
            p.add_argument(
                "--design",
                action="store_true",
                help="ask the provider for a new recipe before planning",
            )
        if name == "verify":
            p.add_argument("folder", type=Path)
        if name == "explore":
            p.add_argument("view", type=Path)
    a = parser.parse_args(argv)
    if a.cmd == "list":
        print(encode({k: r.description for k, r in catalogue().items()}))
        return 0
    g = Graph(a.db)
    if a.cmd == "verify":
        print(encode(verify_directory(g, a.folder)))
        return 0
    if a.cmd == "profile":
        print(encode(g.profile(a.company)))
        return 0
    if a.cmd == "explore":
        from .explorer import serve

        serve(g.apply(json.loads(read(a.view))), sys.stdin, sys.stdout)
        return 0
    fraud = json.loads(read(a.fraud[1:])) if a.fraud.startswith("@") else a.fraud
    if a.cmd == "plan":
        print(encode(context(g, a.company, fraud)))
        return 0
    if a.out.exists():
        raise FileExistsError(a.out)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    provider = None
    if a.provider:
        provider = provider_at(a.provider)
    if a.replay:
        prompt, reply = a.replay
        provider = Replay([recorded(read(prompt).strip(), read(reply).strip())])
    trace = a.out.with_name(a.out.name + ".jsonl")
    with trace.open("x", encoding="utf-8") as log:
        private(trace)

        def audit(item):
            log.write(encode(item) + "\n")
            log.flush()

        case = F(
            g,
            a.company,
            fraud,
            seed=a.seed,
            provider=provider,
            provider_name=a.label or a.provider,
            log=audit,
            design=a.design,
            attempts=1 if a.replay else 3,
        )
        case.export(a.out)
        verify_directory(g, a.out)
    print(encode(dict(notice=NOTICE, proof=case.proof, folder=str(a.out))))
    return 0


def use_utf8():
    """Read and write UTF-8, whatever character set the computer itself uses."""
    sys.stdin.reconfigure(encoding="utf-8-sig")  # also reads files with a byte-order mark
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")


def entry():
    use_utf8()
    try:
        return main()
    except (OSError, ValueError, KeyError) as exc:
        print(encode({"error": type(exc).__name__, "reason": str(exc)[:300]}), file=sys.stderr)
        return 2
