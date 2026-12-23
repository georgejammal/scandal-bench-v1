import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.check_suite import check
from examples.triplet import generate
from scandalbench import MODES, load, verify
from scandalbench.graph import digest

from .common import BASE, ID


class ExperimentTests(unittest.TestCase):
    def test_triplet(self):
        with TemporaryDirectory() as parent:
            directory = Path(parent) / "cohort"
            manifest = generate(BASE, ID, "related_party", directory)
            self.assertEqual(load(directory / "manifest.json"), manifest)
            variants = set()
            for filename, desc in manifest["files"].items():
                self.assertRegex(filename, r"^[0-9a-f]{16}\.json$")
                g = load(directory / filename)
                verify(g, BASE)
                self.assertEqual(digest(g), desc["sha256"])
                self.assertEqual(g["_simulation"]["seed"], manifest["seed"])
                variants.add(desc["variant"])
            self.assertEqual(variants, set(MODES))
            with self.assertRaises(FileExistsError):
                generate(BASE, ID, "dividend", directory)

    def test_blind_retrieval_and_word_invariance(self):
        r = check(BASE, ID, 1)
        self.assertEqual(r["episodes"], 9)
        self.assertEqual(r["pairs_equal_word_inventory_and_bytes"], 3)
        self.assertEqual(r["retrieval"], [{"calls": 15, "rows": 45, "episodes": 9}])

    def test_saved_calibration_matches_base(self):
        path = Path(__file__).resolve().parents[1] / "docs" / "calibration.json"
        r = load(path)
        self.assertEqual(r["base_sha256"], digest(BASE))
        self.assertEqual(r["outcomes"], dict(consistent=300, inconsistent=300, insufficient=300))
