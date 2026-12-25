"""Rebind the three saved choices to the portable fixture after checking source equivalence."""

import json
import sys
from pathlib import Path

from scandalgen import F, verify_directory
from scandalgen.demo import create
from scandalgen.model import encode, guard


def run(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    graph = create(root / "demo.sqlite")
    for ref in sorted(Path("docs/review").glob("*/private.json")):
        expected = json.loads(ref.read_text(encoding="utf-8"))

        def provider(prompt, expected=expected):
            task = json.loads(prompt)
            for attr in ("company", "filing", "controllers", "snapshot"):
                guard(
                    task["profile"][attr] == expected["profile"][attr],
                    "fixture and recorded profile differ",
                )
            selected = expected["selected"]
            choice = next(
                o
                for o in task["options"]
                if o["recipe"] == selected["recipe"] and o["fact"] == selected["fact"]
            )
            return encode({**expected["plan"], "option": choice["key"]})

        c = F(
            graph,
            expected["company"],
            expected["request"],
            seed=expected["seed"],
            provider=provider,
            provider_name="fixture remap of recorded Luna choice",
        )
        guard(
            c.payload["ledgers"] == expected["ledgers"] and c.proof == expected["proof"],
            "portable amounts differ",
        )
        path = c.export(root / ref.parent.name)
        print(encode(dict(company=ref.parent.name, proof=verify_directory(graph, path))))


if __name__ == "__main__":
    run(sys.argv[1])
