"""Adaptive live-evidence baselines for an operator's frozen reader.json.

Run each method independently with up to 13 distinct requests per ledger.
The optional unrestricted counts measure the cost of identifying the live
option. Neither measure certifies a policy against counterfactual replies.
"""

import argparse
import json
from itertools import combinations
from pathlib import Path

METHODS = ("minimax_pairs", "minimax_options", "two_step_options")


def _prepare(catalog):
    """Represent an explanation as one option and a possible stale pair.

    Padding any smaller stale set to a pair preserves compatibility because
    extra stale files only relax predictions. This preserves exactly which
    options survive. Pair counts are heuristic weights, not probabilities.
    """
    tests = catalog["tests"]
    origins = sorted({f for q in tests.values() for f in q["from"]})
    pairs = list(combinations(origins, min(2, len(origins))))
    all_pairs = (1 << len(pairs)) - 1
    state = dict.fromkeys(sorted(catalog["options"]), all_pairs)
    masks = {}
    for code in sorted(tests):
        test = tests[code]
        files = set(test["from"])
        stale = sum(1 << i for i, pair in enumerate(pairs) if files.intersection(pair))
        masks[code] = tuple(
            {
                option: all_pairs if test["signs"][option] in ("?", bit) else stale
                for option in state
            }
            for bit in "01"
        )
    return state, masks


def _after(state, mask):
    return {k: keep for k, pairs in state.items() if (keep := pairs & mask[k])}


def _size(state):
    return sum(mask.bit_count() for mask in state.values())


def _score(state, test, total, by_pairs):
    left = _after(state, test[0])
    right = _after(state, test[1])
    a, b = _size(left), _size(right)
    worst = max(len(left), len(right))
    # Tie-break as if each remaining explanation were equally likely and
    # ambiguous answers were fair coins. Of total explanations, a+b-total
    # support both answers. Multiply expected survivors by 2*total.
    expected = total * (a + b) + (a - b) ** 2
    if by_pairs:
        return max(a, b), expected, worst
    return worst, expected, len(left) + len(right)


def _choose(state, tests, method):
    """Use only public tests and the current posterior, with ID tie-breaks."""
    total = _size(state)

    def second_step(branch, first):
        if len(branch) <= 1:
            return len(branch)
        return min(
            max(len(_after(branch, mask)) for mask in test)
            for code, test in tests.items()
            if code != first
        )

    def rank(code):
        test = tests[code]
        now = _score(state, test, total, method == "minimax_pairs")
        if method == "two_step_options" and len(tests) > 1:
            # Each hypothetical answer may choose a different second query.
            later = [second_step(_after(state, mask), code) for mask in test]
            return max(later), sum(later), now, code
        return now, code

    return min(tests, key=rank)


def investigate(catalog, confirm, method, limit=13):
    """Return surviving IDs and a chronological dict of actual observations."""
    if method not in METHODS:
        raise ValueError("unknown heuristic")
    state, tests = _prepare(catalog)
    observed = {}
    while tests and len(state) > 1 and (limit is None or len(observed) < limit):
        code = _choose(state, tests, method)
        test = tests.pop(code)
        bit = confirm(code)
        if type(bit) is not int or bit not in (0, 1):
            raise ValueError("expected an integer 0 or 1")
        observed[code] = bit
        state = _after(state, test[bit])
        if not state:
            raise ValueError("inconsistent observations")
    return sorted(state), observed


def _measure(view, limit):
    def confirm(code):
        return view["confirm"][code]

    results = {}
    for method in METHODS:
        results[method] = {}
        for ledger in sorted(view["filing"]):
            catalog = view["filing"][ledger]
            options, history = investigate(catalog, confirm, method, limit)
            if limit is None:
                value = len(history) if len(options) == 1 else None
            else:
                value = len(options)
            results[method][ledger] = value
    return results


def report(view):
    """Surviving option counts after at most 13 live confirmations per ledger."""
    return _measure(view, 13)


def costs(view):
    """Unrestricted confirmations to uniqueness, or None if never identified."""
    return _measure(view, None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path, help="operator's reader.json")
    parser.add_argument(
        "--costs", action="store_true", help="report unrestricted query costs"
    )
    args = parser.parse_args()
    data = json.loads(args.reader.read_text(encoding="utf-8"))
    print(json.dumps((costs if args.costs else report)(data), sort_keys=True))
