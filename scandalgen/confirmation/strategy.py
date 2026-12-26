"""Synthesize a sufficient strategy using only the released catalogue.

A pattern separates postings still possible with no stale files, with one
stale file, and with two. Source *pairs* must be retained as well. The
minimum number of bad files alone loses information about future replies.
"""

from functools import lru_cache
from itertools import combinations

from ..support import guard


def synthesize(catalog, depth=13, *, allowance=250_000):
    """Return an executable binary proof tree. Raise TimeoutError on search cutoff."""
    questions = catalog["tests"]
    codes = sorted(questions)
    possible = sorted(catalog["options"])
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

    def empty_or_single(state):
        if not state:
            return True
        return len(state) == 1 and state[0][1].bit_count() == 1

    tried = 0
    failed = set()

    def search(state, available, k):
        nonlocal tried
        if empty_or_single(state):
            return None if not state else possible[state[0][1].bit_length() - 1]
        if k <= 0 or (state, available, k) in failed:
            return False
        tried += 1
        if tried > allowance:
            raise TimeoutError("incomplete strategy search")
        capacity = 1 << (k - 1)
        # An option requiring r origins admits any pattern with <=2-r
        # more deliberate discrepancies. Disjoint leaves are necessary.
        sizes = (k + (k - 1) * (k - 2) // 2, k, 1)
        total = sum(items.bit_count() * sizes[rank(m)] for m, items in state)
        proposals = []
        for j, (mask, yes, no) in enumerate(docs):
            if not available >> j & 1:
                continue
            left = right = total
            for m, items in state:
                rem = m & mask
                delta = sizes[rank(m)] - (sizes[rank(rem)] if rem else 0)
                left -= (items & yes).bit_count() * delta
                right -= (items & no).bit_count() * delta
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
