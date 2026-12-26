"""Neither distinct timing versions nor copied checks create extra obligations."""

from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scandalgen.confirmation import balances, greedy, harness
from scandalgen.confirmation.check import posterior, results, verify
from scandalgen.confirmation.strategy import synthesize
from scandalgen.linkage.desk import Meter
from scandalgen.support import Infeasible

from .test_confirmation import exhaustive, tiny


def timing():
    c = tiny(8)
    c["balance_only"] = True
    c["options"] = {
        "A": {"x": 10, "y": 40},
        "B": {"x": 11, "y": 41},
        "C": {"x": 20, "y": 30},
        "D": {"x": 21, "y": 31},
    }
    for name, q in c["tests"].items():
        q["signs"].update(C="1" if name == "4" else "0", D="0" if name == "5" else "1")
    return c


class SimultaneousVersions(TestCase):
    def test_all_replies(self):
        c = timing()
        tree, _ = synthesize(c, 8)
        self.assertTrue(verify(c, tree, 8)["valid"])
        self.assertFalse(verify(c, "A")["valid"])
        self.assertFalse(verify(c, True)["valid"])
        self.assertFalse(verify(c, 50)["valid"])
        for values in product([0, 1], repeat=8):
            replies = dict(zip(c["tests"], values))
            expected = exhaustive(c, replies)
            states = posterior(c, replies)
            self.assertEqual(set(states), expected)
            if states:
                node = tree
                while isinstance(node, list):
                    node = node[1 + replies[node[0]]]
                self.assertEqual(results(c, states), {node})
        c["options"].pop("A")
        with self.assertRaises(Infeasible):
            synthesize(c)

    def test_a_single_version_must_explain_every_reply(self):
        c = timing()
        for i in range(6):
            c["tests"][str(i)]["signs"]["C"] = "1"
        # A and C together predict each observed bit somewhere. Neither
        # can explain the combination with just two bad source files.
        obs = {str(i): int(i >= 3) for i in range(6)}
        self.assertNotIn(50, results(c, posterior(c, obs)))

    def test_reference_against_full_information(self):
        rng = Random(730)
        solved = 0
        for _ in range(30):
            c = timing()
            for q in c["tests"].values():
                if rng.random() < 0.4:
                    q["from"].append(rng.randrange(8))
            feasible = all(
                len(results(c, exhaustive(c, dict(zip(c["tests"], v))))) <= 1
                for v in product((0, 1), repeat=8)
            )
            tree, _ = synthesize(c, 8)
            self.assertEqual(bool(tree), feasible)
            if tree:
                solved += 1
                self.assertTrue(verify(c, tree, 8)["valid"])
        self.assertTrue(0 < solved < 30)

    def test_baselines(self):
        c = timing()
        view = {"filing": {"a": c}, "confirm": dict.fromkeys(c["tests"], 0)}
        for scores in (greedy.costs(view), greedy.report(view)):
            self.assertEqual(set(scores), set(greedy.METHODS))
        for name in greedy.METHODS:
            opts, history = greedy.investigate(c, lambda code: 0, name)
            self.assertEqual(opts, [50])
            self.assertEqual(results(c, posterior(c, history)), set(opts))
        with self.assertRaises(ValueError):
            greedy.investigate(c, lambda code: True, "minimax_pairs")
        with self.assertRaises(ValueError):
            greedy.investigate(c, lambda code: 1, "fake")
        with self.assertRaises(ValueError):
            book = tiny(5)
            for q in book["tests"].values():
                q["signs"]["B"] = "0"
            greedy.investigate(book, lambda code: 1, "minimax_pairs")

    def test_integrated_balance(self):
        items = [{"id": str(i), "pence": 5000000 + i} for i in range(10)]
        view, key = balances.generate(
            items, {}, "2030-01-01", 4167, target="misstatement"
        )
        self.assertGreater(key["exposure_pence"], view["start"]["reserve_pence"])
        for cat in view["filing"].values():
            self.assertEqual(len(results(cat, cat["options"])), 78)
            for method in ("minimax_pairs", "minimax_options"):
                self.assertGreater(
                    len(
                        greedy.investigate(cat, view["confirm"].__getitem__, method)[0]
                    ),
                    1,
                )
        for row in items:
            self.assertLessEqual(
                sum(
                    max(v[row["id"]] for v in cat["options"].values())
                    for cat in view["filing"].values()
                ),
                row["pence"],
            )
        with TemporaryDirectory() as tmp:
            graph = SimpleNamespace(id="test")
            log = Path(tmp) / "trace.sqlite"
            meter = Meter(graph, view, log)
            sub = harness.investigate(lambda cmd: meter.response(cmd)["result"])
            self.assertTrue(harness.judge(graph, view, log, sub)["passed"])
            self.assertEqual(sub["selected"], key["selected"])
            sub["selected"] = {k: float(v) for k, v in key["selected"].items()}
            self.assertFalse(harness.judge(graph, view, log, sub)["checks"]["selected"])
        with self.assertRaises(Infeasible):
            balances.generate([], {}, "", 0, target="misstatement")

    def test_empty_pool(self):
        with (
            patch.object(balances, "_freeze", return_value=("A", {}, [])),
            patch.object(balances, "investigate", return_value=([50], {})),
        ):
            self.assertFalse(balances._hard_replies(Random(1), timing(), None))
