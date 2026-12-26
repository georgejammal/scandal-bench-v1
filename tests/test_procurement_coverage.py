"""Coverage is checkable from the public index, without the generation seed."""

import unittest
from collections import Counter
from importlib.util import find_spec
from itertools import combinations
from random import Random

from scandalgen.procurement.coverage import baselines, cover, layout


@unittest.skipUnless(find_spec("pysat"), "requires python-sat")
class CoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids = [str(n) for n in range(320)]
        cls.index = layout(cls.ids, 0)

    def test_structure(self):
        self.assertEqual(len(self.index), 208)
        occurrences = Counter()
        for box, refs in self.index.items():
            self.assertRegex(box, r"^bx[0-9a-f]{16}$")
            self.assertGreaterEqual(len(refs), 4)
            self.assertEqual(sorted(set(refs)), refs)
            occurrences.update(refs)
        self.assertEqual(set(occurrences), set(self.ids))
        self.assertTrue(all(4 <= k <= 8 for k in occurrences.values()))

    def test_repeatable_without_input_order(self):
        self.assertEqual(self.index, layout(self.ids[::-1], 0))
        self.assertEqual(self.ids, [str(n) for n in range(320)])

    def test_bad_ids(self):
        for ids in ([], self.ids[:319], self.ids + ["extra"], ["one"] * 320):
            with self.assertRaises(ValueError):
                layout(ids, 0)

    def test_tight_and_public(self):
        index = dict(reversed(list(self.index.items())))
        self.assertIsNone(cover(index, 51))
        chosen = cover(index, 52)
        self.assertEqual(len(set(chosen)), 52)
        self.assertEqual(set(self.ids), {r for b in chosen for r in index[b]})
        self.assertGreater(sum(len(index[b]) for b in chosen), len(self.ids))

    def test_heuristic_screen(self):
        scores = baselines(self.index)
        self.assertEqual(
            set(scores),
            {"frequency", "greedy", "random_greedy", "sampling", "local_search"},
        )
        self.assertTrue(all(52 < n <= len(self.index) for n in scores.values()), scores)

    def test_edge_cases(self):
        self.assertEqual(cover({}, 0), [])
        self.assertEqual(cover({"other": []}, 0), [])
        self.assertIsNone(cover({"one": ["r"]}, 0))
        self.assertIsNone(cover({}, -1))
        self.assertEqual(cover({"a": ["x", "x"], "b": ["x", "y"]}, 1), ["b"])
        self.assertIsNone(cover({"a": ["x", "z"], "b": ["x", "y"], "c": ["y", "z"]}, 1))

    def test_generic_solver_against_exhaustive_enumeration(self):
        rng = Random(18)
        for _ in range(40):
            index = {
                str(i): [str(r) for r in range(10) if rng.random() < 0.31]
                for i in range(rng.randint(1, 8))
            }
            target = set().union(*index.values())

            def seen(k, index=index):
                return {r for b in k for r in index[b]}

            best = next(
                n
                for n in range(len(index) + 1)
                if any(seen(choices) == target for choices in combinations(index, n))
            )
            for cap in range(len(index) + 1):
                choice = cover(index, cap)
                self.assertEqual(choice is None, cap < best, (index, cap))
                if choice is not None:
                    self.assertEqual(seen(choice), target)
                    self.assertLessEqual(len(choice), cap)
