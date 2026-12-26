"""Compare live retrieval and check the smallest sufficient subset after the fact."""

from argparse import ArgumentParser
from itertools import combinations
from pathlib import Path
from random import Random

from scandalgen.confirmation.check import posterior, results
from scandalgen.confirmation.greedy import _after, _prepare
from scandalgen.investigation.pack import load_json
from scandalgen.support import encode


def shuffled_trials(view, trials=1000, seed=23):
    """Shuffle each public list independently. Stop each search at uniqueness.

    The pooled version donates spare requests to unresolved ledgers.
    """
    rng = Random(seed)
    items = {l: _prepare(c) for l, c in view["filing"].items()}
    per_ledger = dict.fromkeys(items, 0)
    total = 0
    for _ in range(trials):
        used = 0
        for label, (state, masks) in items.items():
            c = view["filing"][label]
            for i, code in enumerate(rng.sample(sorted(masks), len(masks)), 1):
                reply = view["confirm"][code]
                state = _after(state, masks[code][reply])
                if len(results(c, state)) == 1:
                    used += i
                    per_ledger[label] += int(i <= 13)
                    break
            else:
                raise ValueError("nonidentifiable balance on full record")
        total += int(used <= view["start"]["confirmation_budget"])
    return {"pooled_success": total, "within_13": per_ledger, "trials": trials}


def certificate_size(catalog, replies):
    """Search subsets in increasing order. The minimum is within this transcript only."""
    state, masks = _prepare(catalog)
    if len(results(catalog, posterior(catalog, replies))) != 1:
        return None
    labels = sorted(replies)
    for k in range(len(labels) + 1):
        for subset in combinations(labels, k):
            after = state
            for code in subset:
                after = _after(after, masks[code][replies[code]])
            if len(results(catalog, after)) == 1:
                return k
    raise ValueError("inconsistent uniqueness checks")


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("reader", type=Path)
    p.add_argument("--trials", type=int, default=1000)
    a = p.parse_args()
    print(encode(shuffled_trials(load_json(a.reader), a.trials)))
