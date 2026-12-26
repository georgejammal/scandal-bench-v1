"""Exhaustive comparison of uncertain-graph corrections without SAT assumptions."""

import itertools
import random
import unittest
from importlib.util import find_spec

from scandalgen import Infeasible
from scandalgen.uncertainty.bounds import minima


def brute(costs, graph):
    names = sorted({m for row in graph.values() if row for m, _ in row})
    optimum = sum(costs.values())
    for values in itertools.product((0, 1), repeat=len(names)):
        state = dict(zip(names, values))
        price = sum(
            costs[k]
            for k, row in graph.items()
            if row and tuple(state[m] for m, _ in row) == tuple(b for _, b in row)
        )
        optimum = min(optimum, price)
    return optimum


def block(names):
    return [tuple(zip(names, bits)) for bits in itertools.product((0, 1), repeat=3)]


@unittest.skipUnless(find_spec("pysat"), "requires requirements-discovery.lock")
class Bounds(unittest.TestCase):
    def check(self, costs, worlds):
        answers = minima(costs, iter(worlds))
        self.assertEqual(len(answers), len(worlds))
        for graph, (price, removed, crossed) in zip(worlds, answers):
            self.assertEqual(price, brute(costs, graph))
            self.assertEqual(removed, sorted(set(removed)))
            self.assertEqual(crossed, sorted(set(crossed)))
            self.assertEqual(price, sum(costs[k] for k in removed))
            self.assertLessEqual(
                set(crossed), {m for row in graph.values() if row for m, _ in row}
            )
            for k, row in graph.items():
                if k not in removed and row:
                    self.assertTrue(any(int(m in crossed) != bit for m, bit in row))
        return answers

    def test_cost_threshold_and_neutral_worlds(self):
        names = [str(i) for i in range(8)]
        restricted = dict(zip(names, block("xyz")))
        for k in names:
            costs = dict.fromkeys(names, 21)
            costs[k] = 20
            relieved = dict(restricted)
            relieved[k] = None
            missing = dict(restricted)
            del missing[k]
            swapped = dict(restricted)
            swapped[k] = restricted[names[(int(k) + 1) % 8]]
            items = self.check(
                costs, [restricted, relieved, swapped, missing, restricted]
            )
            self.assertEqual([a[0] for a in items], [20, 0, 0, 0, 20])
            self.assertEqual(items[0][1], [k])
        self.assertEqual(self.check({}, [{}, {}]), [(0, [], []), (0, [], [])])
        self.assertEqual(minima({}, []), [])

    def test_multiple_deletions_beat_single(self):
        # One state costs 7 on one row. Another costs 2+3 on duplicate rows.
        graph = {str(i): row for i, row in enumerate(block("abc"))}
        graph["8"] = graph["0"]
        costs = dict.fromkeys(graph, 7)
        costs.update({"0": 2, "8": 3})
        self.assertEqual(self.check(costs, [graph])[0][:2], (5, ["0", "8"]))
        # Two unrelated conflicts force two withdrawals even with uniform prices.
        for i, row in enumerate(block("def")):
            graph["b" + str(i)] = row
        self.assertEqual(self.check(dict.fromkeys(graph, 1), [graph])[0][0], 2)

    def test_all_equal_or_high_price(self):
        graph = {str(i): row for i, row in enumerate(block("abc"))}
        graph.update({"cheap": block("def")[0], "cheaper": block("def")[-1]})
        prices = dict.fromkeys(graph, 30)
        for price in (1, 15):
            prices.update(cheap=price, cheaper=price)
            self.assertEqual(self.check(prices, [graph])[0][0], 30)

    def test_random_graph_families_against_truth_table(self):
        rng = random.Random(425)
        for _ in range(28):
            names = "abcdef"[: rng.randrange(3, 7)]
            costs = {str(i): rng.randint(1, 20) for i in range(35)}
            rows = {k: block(rng.sample(names, 3)) for k in costs}
            base = {k: rng.choice(v) for k, v in rows.items()}
            worlds = []
            for _ in range(12):
                graph = dict(base)
                for k in rng.sample(list(costs), 14):
                    graph[k] = rng.choice(rows[k] + [None])
                worlds.append(graph)
            self.check(costs, worlds)

    def test_reject_unpriced_and_invalid(self):
        row = block("abc")[0]
        for costs, world in [
            ({}, {"x": row}),
            ({"x": 0}, {"x": row}),
            ({"x": 1}, {"x": block("aaa")[0]}),
            ({"x": 1}, {"x": (("a", 7), ("b", 1), ("c", 0))}),
        ]:
            with self.assertRaises(Infeasible):
                minima(costs, [world])
