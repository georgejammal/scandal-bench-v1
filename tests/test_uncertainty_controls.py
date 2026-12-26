"""Tests for the operator's balanced triplets."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from examples import uncertainty_controls as module
from scandalgen import Infeasible
from scandalgen.investigation.pack import load_json, write


def case():
    return SimpleNamespace(
        masks={"a": ["one"]},
        links={},
        stats={"calls": 6},
        costs={"a": 1},
        worlds=[1, 2],
        scenarios=[{"a": x} for x in (0, 1, 1, 0)],
    )


class ControlTests(unittest.TestCase):
    def test_surface_invariance(self):
        s = case()
        sig = module.signature({"start": 1, "filing": 2}, s)
        self.assertEqual(module.signature({"start": 1, "filing": 3}, s), sig)
        self.assertNotEqual(module.signature({"start": 2}, s), sig)
        s.masks["a"] = ["two"]
        self.assertNotEqual(module.signature({"start": 1}, s), sig)
        s.scenarios[-1]["a"] = 1
        with self.assertRaisesRegex(Infeasible, "edge variation"):
            module.signature({}, s)

    def release(self, target, issue=None):
        def save(graph, dest, company, *, variant, **kwargs):
            dest.mkdir(parents=True)
            label = "consistent" if issue == "outcome" else variant
            write(dest / "private.json", {"answer": {"verdict": label}})

        def read(graph, dest):
            v = load_json(dest / "private.json")["answer"]["verdict"]
            return {"start": v if issue == "surface" else 1}

        with (
            patch.object(module, "seal", side_effect=save),
            patch.object(module, "verify_view", side_effect=read),
            patch.object(module, "Reader"),
            patch.object(module, "build", return_value=case()),
            patch.object(module, "certify", side_effect=lambda study, key: key),
        ):
            return module.controls(None, target, "", family="mandate", seed=1)

    def test_publish_complete_triplet_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "balanced"
            for issue in ("surface", "outcome"):
                with self.subTest(issue=issue), self.assertRaises(Infeasible):
                    self.release(p, issue)
                self.assertFalse(p.exists())
                self.assertEqual(list(Path(tmp).iterdir()), [])
            self.assertEqual(
                self.release(p), {"cases": 3, "graphs": 6, "native_calls": 18}
            )
            labels = load_json(p / "operator.json")["labels"]
            self.assertCountEqual(labels.values(), module.ARMS)
            self.assertTrue(all((p / code).is_dir() for code in labels))
            with self.assertRaisesRegex(Infeasible, "new control"):
                self.release(p)
