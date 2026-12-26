"""The candidate stays in memory until every mandatory release check passes."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.prepare_investigation import prepare
from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.investigation import certify, generate
from scandalgen.investigation.pack import load_json, seal
from scandalgen.investigation.preflight import shortcut_report, validate_release
from scandalgen.investigation.reader import Reader

COMPANY = "01069525"
DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"


class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.g = create(cls.folder / "real.sqlite", DATA)
        cls.cases = generate(cls.g, COMPANY, seed=7, books=1, recovery=True)
        cls.case = cls.cases["misstatement"]
        cls.key, cls.groups = certify(cls.case)

    def test_every_score_component(self):
        for case in self.cases.values():
            truth, groups = certify(case)
            report = validate_release(case, truth, groups)
            self.assertEqual(len(report["mutations_rejected"]), 11)
            self.assertEqual(report["documents"], len(case.docs))
            self.assertEqual(report["pages"], len(case.pages))
            self.assertGreater(report["entries"], 100)

    def test_fail_closed_on_missing_or_substituted_record(self):
        original = Reader.dispatch
        for operation in ("open", "company", "node", "edges", "start"):

            def corrupt(self, op, key, operation=operation):
                if op == operation:
                    return {}
                return original(self, op, key)

            with (
                self.subTest(operation),
                patch.object(Reader, "dispatch", corrupt),
                self.assertRaises(Infeasible),
            ):
                validate_release(self.case, self.key, self.groups)

    def test_rejects_leak_even_on_a_non_nominated_row(self):
        for field in (
            "seed",
            "verdict",
            "variant",
            "answer",
            "minimum_fee",
            "classification",
        ):
            c = deepcopy(self.case)
            c.docs["archives"]["rows"][0][field] = 1
            with self.subTest(field), self.assertRaises(Infeasible):
                validate_release(c, self.key, self.groups)

    def test_mutation_must_really_fail(self):
        with (
            patch(
                "scandalgen.investigation.preflight.score",
                return_value={
                    "passed": True,
                    "checks": dict.fromkeys(["verdict"], True),
                },
            ),
            self.assertRaises(Infeasible),
        ):
            validate_release(self.case, self.key, self.groups)

    def test_failure_creates_no_artifact(self):
        path = self.folder / "unreleased"
        with (
            patch(
                "scandalgen.investigation.pack.validate_release",
                side_effect=Infeasible("deliberate failure"),
            ),
            self.assertRaises(Infeasible),
        ):
            seal(self.g, path, COMPANY, books=1, seed=7)
        self.assertFalse(path.exists())

    def test_report_remains_private(self):
        path = self.folder / "released"
        seal(self.g, path, COMPANY, books=1, seed=7, variant="consistent")
        report = load_json(path / "verification.json")
        self.assertEqual(len(report["mutations_rejected"]), 9)
        public = load_json(path / "reader.json")
        self.assertEqual(set(public), {"docs", "view", "notice"})
        self.assertNotIn("mutations_rejected", str(public))
        self.assertNotIn("archives", public["docs"])

    def test_weak_controls_not_promoted(self):
        c = self.cases["consistent"]
        report = shortcut_report(c, *certify(c))
        self.assertFalse(report["pass"])
        self.assertIn("lower_sum", report["survived"])
        self.assertIn("upper_sum", report["survived"])

    def test_no_fallback_when_gate_fails(self):
        path = self.folder / "no-pass"
        with (
            patch("examples.prepare_investigation.secrets.randbits", return_value=7),
            patch("examples.prepare_investigation.challenging", return_value=False),
            self.assertRaises(Infeasible),
        ):
            prepare(self.g, COMPANY, path, 1, [], 1, True)
        self.assertFalse(path.exists())

    def test_screen_redraw_and_mixed_control(self):
        path = self.folder / "strict"
        with (
            patch(
                "examples.prepare_investigation.secrets.randbits", side_effect=[1, 7]
            ),
            patch(
                "scandalgen.investigation.pack.secrets.choice",
                return_value="insufficient",
            ),
        ):
            public_id = prepare(self.g, COMPANY, path, 2, ["71"], 2, True, mixed=True)
        report = load_json(path / "screen.json")
        self.assertEqual(report["reader_digest"], public_id)
        self.assertEqual(report["attempts"], 2)
        self.assertEqual(report["rejected_reasons"], {"direct_cash_only": 1})
        self.assertEqual(len(report["shortcuts"]["killed"]), 13)
        self.assertFalse(report["shortcuts"]["survived"])
        self.assertEqual(load_json(path / "private.json")["variant"], "insufficient")
        self.assertNotIn("shortcuts", str(load_json(path / "reader.json")))

    def test_error_is_not_a_resample(self):
        path = self.folder / "broken"
        with (
            patch("examples.prepare_investigation.secrets.randbits", return_value=7),
            patch(
                "examples.prepare_investigation.certify",
                side_effect=Infeasible("intentional mismatch"),
            ) as check,
            self.assertRaisesRegex(Infeasible, "intentional mismatch"),
        ):
            prepare(self.g, COMPANY, path, 2, ["71"], 5, True)
        self.assertEqual(check.call_count, 1)
        self.assertFalse(path.exists())


class ReleaseOrder(unittest.TestCase):
    def test_no_graph_if_suite_fails(self):
        from examples import release_investigation as release

        with (
            patch.object(
                release, "check_code", side_effect=RuntimeError("test failure")
            ),
            patch.object(release, "prepare") as prepare_case,
            self.assertRaises(RuntimeError),
        ):
            release.release(None)
        prepare_case.assert_not_called()

    def test_zero_coverage_rounding_and_missing_verifier(self):
        from examples.release_investigation import VERIFIERS, acceptance

        totals = {
            "covered_lines": 950,
            "num_statements": 1000,
            "covered_branches": 900,
            "num_branches": 1000,
        }
        report = {
            "totals": totals,
            "files": {name + ".py": {"summary": dict(totals)} for name in VERIFIERS},
        }
        self.assertEqual(acceptance(report)["totals"], totals)
        for change in (
            {"covered_lines": 949},
            {"covered_branches": 899},
            {"num_branches": 0},
            {"num_statements": 0},
        ):
            with self.assertRaises(Infeasible):
                acceptance(dict(report, totals={**totals, **change}))
        del report["files"]["audit.py"]
        with self.assertRaises(Infeasible):
            acceptance(report)
