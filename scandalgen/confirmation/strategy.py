"""Synthesize a sufficient strategy using only the released catalogue.

A pattern separates postings still possible with no stale files, with one
stale file, and with two. Source *pairs* must be retained as well. The
minimum number of bad files alone loses information about future replies.
"""

from functools import lru_cache
from itertools import combinations

from ..support import guard
from .check import result_for


def synthesize(catalog, depth=13, *, allowance=250_000):
    """Return an executable binary proof tree. Raise TimeoutError on search cutoff."""
    questions = catalog["tests"]
    codes = sorted(questions)
    possible = sorted(catalog["options"], key=lambda v: (result_for(catalog, v), v))
    values = [result_for(catalog, v) for v in possible]
    paired = catalog.get("balance_only", False)
    if paired:
        guard(
            len(possible) % 2 == 0
            and values[::2] == values[1::2]
            and len(set(values)) * 2 == len(possible),
            "expected two versions per balance",
        )
    align = sum(1 << i for i in range(0, len(possible), 2))

    def fold(mask):
        # For each answer use the largest lower bound among its surviving
        # versions. A single leaf may validate more than one timing version.
        return (mask | (mask >> 1)) & align if paired else mask

    origins = sorted({s for q in questions.values() for s in q["from"]})
    guard(len(origins) >= 3, "missing origin universe")
    pairs = list(combinations(origins, 2))
    full = (1 << len(pairs)) - 1
    stars = {
        s: sum(1 << i for i, pair in enumerate(pairs) if s in pair) for s in origins
    }
    docs = []
    for code in codes:
        q = questions[code]
        susceptible = 0
        for source in q["from"]:
            susceptible |= stars[source]
        yes, no = (
            sum(1 << j for j, x in enumerate(possible) if q["signs"][x] == sig)
            for sig in ("1", "0")
        )
        docs.append((susceptible, yes, no))

    @lru_cache(None)
    def rank(mask):
        if mask == full:
            return 0
        return 1 if any(mask & p == p for p in stars.values()) else 2

    def divide(current, mask, miss):
        result = {}
        for suspect, items in current:
            same = items & ~miss
            if same:
                result[suspect] = result.get(suspect, 0) | same
            left = suspect & mask
            different = items & miss
            if left and different:
                result[left] = result.get(left, 0) | different
        return tuple(sorted(result.items()))

    tried = 0
    failed = set()

    def search(state, available, k):
        nonlocal tried
        if not state:
            return None
        valid = sum(items for _, items in state)
        if fold(valid).bit_count() == 1:
            return values[valid.bit_length() - 1]
        if k <= 0 or (state, available, k) in failed:
            return False
        tried += 1
        if tried > allowance:
            raise TimeoutError("incomplete strategy search")
        capacity = 1 << (k - 1)
        # An option requiring r origins admits any pattern with <=2-r
        # more deliberate discrepancies. Disjoint leaves are necessary.
        width = k - 1
        clean = single = 0
        for m, items in state:
            if m == full:
                clean |= items
            if rank(m) <= 1:
                single |= items
        proposals = []
        for j, (mask, yes, no) in enumerate(docs):
            if not available >> j & 1:
                continue
            lost = demote = 0
            for m, items in state:
                rem = m & mask
                if not rem:
                    lost |= items
                if not rem or rank(rem) > 1:
                    demote |= items

            def price(miss, lost=lost, demote=demote, mask=mask):
                # Retained options each occupy a leaf. A spare stale source
                # permits a discrepancy at every remaining step. Two spare
                # sources additionally permit any pair of discrepant steps.
                return (
                    fold(valid & ~(lost & miss)).bit_count()
                    + width * fold(single & ~(demote & miss)).bit_count()
                    + width
                    * (width - 1)
                    // 2
                    * fold(clean if mask == full else clean & ~miss).bit_count()
                )

            left, right = price(yes), price(no)
            if max(left, right) <= capacity:
                proposals.append((max(left, right), left + right, j, left < right))
        for _, __, j, reversed_order in sorted(proposals):
            mask, yes, no = docs[j]
            branches = (yes, no)
            result = [codes[j], None, None]
            for side in (1, 0) if reversed_order else (0, 1):
                sub = divide(state, mask, branches[side])
                child = search(sub, available ^ (1 << j), k - 1)
                if child is False:
                    break
                result[side + 1] = child
            else:
                return result
        failed.add((state, available, k))
        return False

    strategy = search(((full, (1 << len(possible)) - 1),), (1 << len(codes)) - 1, depth)
    return strategy, tried
