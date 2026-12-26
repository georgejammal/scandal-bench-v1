"""Compare cycle validation with exhaustive, persistent whole-lot choices."""

import unittest
from collections import defaultdict
from copy import deepcopy
from itertools import combinations, product
from random import Random

from scandalgen.procurement.check import validate, witness


def sample(seed, sizes, radius=0):
    rng = Random(seed)
    batches = [f"b{i}" for i in range(len(sizes))]
    rng.shuffle(batches)
    rows = []
    totals = dict.fromkeys(batches, 0)
    for i, count in enumerate(sizes):
        for j in range(count):
            panel = f"p{i}-{j}"
            selected = rng.sample(range(4), 2)
            for k in range(4):
                for b in (batches[i - 1], batches[i]):
                    free = rng.randrange(500, 5000)
                    pledged = free + rng.randint(-3, 3) * 25
                    rows.append(
                        {
                            "id": f"r{len(rows)}",
                            "batch": b,
                            "panel": panel,
                            "lot": f"{panel}-{k}",
                            "free": free,
                            "pledged": pledged,
                        }
                    )
                    totals[b] += pledged if k in selected else free
    rng.shuffle(rows)
    return rows, {b: [v - radius, v + radius] for b, v in totals.items()}


def brute(rows, limits):
    panels = defaultdict(set)
    support = {}
    for r in rows:
        panels[r["panel"]].add(r["lot"])
        support[r["lot"]] = 0
    worlds = []
    for pairs in product(
        *(combinations(sorted(group), 2) for group in panels.values())
    ):
        chosen = {lot for pair in pairs for lot in pair}
        paid = dict.fromkeys(limits, 0)
        exposure = 0
        for r in rows:
            if r["lot"] in chosen:
                paid[r["batch"]] += r["pledged"]
                exposure += r["pledged"]
            else:
                paid[r["batch"]] += r["free"]
        if all(lo <= paid[b] <= hi for b, (lo, hi) in limits.items()):
            worlds.append((exposure, sorted(chosen)))
            for lot in chosen:
                support[lot] += 1
    return {
        "worlds": len(worlds),
        "support": support,
        "low": {"pence": min(worlds)[0], "lots": min(worlds)[1]},
        "high": {"pence": max(worlds)[0], "lots": max(worlds)[1]},
    }


class ProcurementCheckTests(unittest.TestCase):
    def test_exhaustive_randomized_ledger_comparison(self):
        for seed in range(18):
            sizes = ([1, 1, 1], [1, 1, 1, 1], [1, 2, 1])[seed % 3]
            radius = (0, 25, 60)[seed // 3 % 3]
            with self.subTest(seed=seed):
                rows, limits = sample(seed, sizes, radius)
                expected = brute(rows, limits)
                self.assertTrue(validate(rows, limits, expected))
                for name in ("low", "high"):
                    self.assertTrue(witness(rows, limits, expected[name]))

    def test_large_exact_counts_and_tied_witnesses(self):
        rows, limits = sample(1, [4] * 10)
        for r in rows:
            r["free"] = r["pledged"] = 100
        limits = {b: [3200, 3200] for b in limits}
        lots = {r["lot"] for r in rows}
        chosen = {k for k in lots if k.endswith(("0", "1"))}
        result = {
            "worlds": 6**40,
            "support": dict.fromkeys(lots, 6**40 // 2),
            "low": {"lots": sorted(chosen), "pence": 16000},
            "high": {"lots": sorted(lots - chosen), "pence": 16000},
        }
        self.assertTrue(validate(rows, limits, result))
        result["worlds"] += 1
        self.assertFalse(validate(rows, limits, result))

    def test_attainable_but_nonoptimal_prices_and_false_support(self):
        rows, limits = sample(5, [1, 1, 1], 1000)
        key = brute(rows, limits)
        self.assertLess(key["low"]["pence"], key["high"]["pence"])
        self.assertTrue(witness(rows, limits, key["high"]))
        self.assertFalse(validate(rows, limits, {**key, "low": key["high"]}))
        self.assertFalse(validate(rows, limits, {**key, "high": key["low"]}))
        lots = list(key["support"])
        wrong = deepcopy(key)
        wrong["support"][lots[0]] += 1
        wrong["support"][lots[1]] -= 1
        self.assertFalse(validate(rows, limits, wrong))
        del wrong["support"][lots[0]]
        self.assertFalse(validate(rows, limits, wrong))
        for field in ("support", "worlds", "low", "high"):
            self.assertFalse(validate(rows, limits, {**key, field: True}))
        wrong = deepcopy(key)
        wrong["support"][lots[0]] = True
        self.assertFalse(validate(rows, limits, wrong))

    def test_witness_requires_typed_complete_lots_and_both_charges(self):
        rows, limits = sample(6, [1, 1, 1])
        key = brute(rows, limits)
        low = key["low"]
        chosen = low["lots"]
        for error in (
            {"lots": tuple(chosen)},
            {"lots": chosen[:-1]},
            {"lots": [*chosen, chosen[0]]},
            {"lots": [*chosen[:-1], "unknown"]},
            {"lots": [*chosen[:-1], []]},
            {"pence": float(low["pence"])},
            {"pence": low["pence"] // 2},
            {"extra": True},
        ):
            row = {**low, **error}
            self.assertFalse(witness(rows, limits, row))
            self.assertFalse(validate(rows, limits, {**key, "low": row}))
        limits[rows[0]["batch"]] = [1, 1]
        self.assertFalse(witness(rows, limits, low))

    def test_malformed_rows_and_limits_fail_closed(self):
        rows, limits = sample(7, [1, 1, 1])
        result = brute(rows, limits)
        other = next(r for r in rows[1:] if r["lot"] == rows[0]["lot"])
        for error in (
            {"id": rows[1]["id"]},
            {"batch": other["batch"]},
            {"panel": "unpaired"},
            {"pledged": 0},
            {"free": True},
            {"lot": []},
            {"extra": True},
        ):
            bad = [{**rows[0], **error}, *rows[1:]]
            self.assertFalse(validate(bad, limits, result))
            self.assertFalse(witness(bad, limits, result["high"]))
        for wrong in ([True, 100000], [3, 1], [1], None):
            bad_limits = {**limits, rows[0]["batch"]: wrong}
            self.assertFalse(validate(rows, bad_limits, result))

    def test_two_disjoint_rings_are_not_one_cycle(self):
        rows, limits = sample(2, [1, 1, 1])
        endpoint = brute(rows, limits)["low"]
        for r in rows.copy():
            rows.append({k: v + "x" if isinstance(v, str) else v for k, v in r.items()})
        limits.update({b + "x": v for b, v in limits.items()})
        endpoint["lots"] += [lot + "x" for lot in endpoint["lots"]]
        endpoint["pence"] *= 2
        self.assertFalse(witness(rows, limits, endpoint))
