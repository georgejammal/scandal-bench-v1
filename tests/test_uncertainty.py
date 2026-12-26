"""End-to-end adversarial tests, including adverse public combinations and hidden answer independence."""

import contextlib
import io
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.discovery.matching import clauses, relations
from scandalgen.investigation.pack import load_json, write
from scandalgen.linkage.desk import Meter, Reader
from scandalgen.uncertainty import harness
from scandalgen.uncertainty.__main__ import main
from scandalgen.uncertainty.graph import mappings, schedule
from scandalgen.uncertainty.investigate import read
from scandalgen.uncertainty.score import answer, grade

NUMBER = "01069525"
DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"
PLAN = {
    "company": NUMBER,
    "mode": "live",
    "variant": "misstatement",
    "seed": 7,
    "span": 3,
    "width": 4,
    "lower": 6,
    "upper": 16,
}


@unittest.skipUnless(find_spec("pysat"), "requires the investigation solver")
class Uncertain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.graph = create(cls.root / "source.sqlite", DATA)
        cls.view, cls.study, cls.stats = harness.candidate(cls.graph, PLAN)
        cls.key = answer(cls.study)

    def test_every_completion_by_literal_office_substitution(self):
        local = relations(self.study.packets)
        worlds = self.study.worlds
        self.assertGreater(len(worlds), 1)
        for i, world in enumerate(worlds):
            raw, links, *_ = read(Reader(self.graph, self.view).ask, world)
            self.assertEqual(links, self.study.links)
            for r in range(2):
                expected = {
                    k: rows[0] if rows else None
                    for k, rows in clauses(raw, local, r).items()
                }
                self.assertEqual(self.study.scenarios[2 * i + r], expected)
        self.assertGreater(len(set(self.key.prices)), 1)
        self.assertTrue(harness.substantive(self.key))

    def test_alternative_and_superseded_copies_are_also_masked(self):
        hits = Counter()
        for code, rows in self.view["filing"].items():
            for row in rows:
                for log in row["journals"]:
                    for rev in log["entries"]:
                        for k in ("issuer", "ratifier"):
                            if rev.get(k, "").startswith("@"):
                                hits[rev[k], k, self.view["confirm"][code]] += 1
        for desk in self.study.schedule["desks"]:
            for field in ("issuer", "ratifier"):
                self.assertEqual(hits[desk, field, True], 1)
                self.assertEqual(hits[desk, field, False], 3)
        self.assertEqual(
            set(self.study.schedule),
            {"text", "offices", "desks", "by_team", "by_system"},
        )
        self.assertNotIn("answer", self.view["start"])
        self.assertFalse(any(k.startswith("@") for k in self.view["confirm"]))

    def test_stable_ambiguity_across_three_controls(self):
        for arm in ("misstatement", "consistent", "insufficient"):
            _, study, _ = harness.candidate(
                self.graph, dict(PLAN, mode="stable", variant=arm)
            )
            result = answer(study)
            self.assertEqual(result.answer["verdict"], arm)
            self.assertTrue(grade(study, result, result.answer)["passed"])
            self.assertFalse(study.masks)
            self.assertGreater(len(study.worlds), 1)
            self.assertEqual(len(set(result.prices[::2])), 1)
            self.assertEqual(len(set(result.prices[1::2])), 1)

    def test_grader_adversarial_mutations(self):
        def check(fn):
            submitted = deepcopy(self.key.answer)
            fn(submitted)
            self.assertFalse(grade(self.study, self.key, submitted)["passed"])

        check(lambda s: s.update(verdict="consistent"))
        check(lambda s: s["links"].popitem())
        check(lambda s: s["counts"].update(both=True))
        check(lambda s: s["original"]["low"].update(first=[]))
        check(lambda s: s["revised"]["high"].update(crossed=[]))
        check(lambda s: s["protect"].update(gbp=True))
        check(lambda s: s["original"].pop("high"))
        check(lambda s: s["protect"].update(withdraw=["missing"]))
        check(lambda s: s["revised"]["low"].update(crossed=["Z", "Z"]))
        check(lambda s: s["original"]["high"].update(gbp=0, withdraw=[]))
        check(lambda s: s["protect"].update(extra=1))
        self.assertFalse(grade(self.study, self.key, None)["passed"])
        submitted = deepcopy(self.key.answer)
        submitted["protect"]["withdraw"].reverse()
        self.assertTrue(grade(self.study, self.key, submitted)["passed"])

    def test_bad_quotas_and_hidden_desk_ids(self):
        from random import Random

        with self.assertRaises(Infeasible):
            schedule(Random(5), ["A", "B"], 10, 1, 2)
        with self.assertRaises(ValueError):
            schedule(Random(5), ["A", "B"], 2, 55, 56)
        broken = deepcopy(self.study.schedule)
        broken["by_team"]["T1"] = 8
        with self.assertRaises(Infeasible):
            mappings(broken)
        data = deepcopy(self.view)
        data["terms"]["migration"]["desks"].popitem()
        with self.assertRaises(Infeasible):
            read(Reader(self.graph, data).ask)

    def test_limit_never_returns_an_approximation(self):
        from scandalgen.uncertainty.robust import RefinementLimit, solve

        with self.assertRaises(RefinementLimit):
            solve(self.study.costs, self.study.scenarios, refinement_limit=0)
        with (
            patch.object(
                harness, "candidate", return_value=(self.view, self.study, self.stats)
            ),
            patch.object(harness, "screens", return_value=True),
            patch.object(harness, "answer", side_effect=RefinementLimit),
            self.assertRaisesRegex(ValueError, "no qualifying"),
        ):
            harness.seal(
                self.graph, self.root / "no-approximation", NUMBER, challenge=True
            )

    def test_release_rejections(self):
        dest = self.root / "rejected"
        with (
            patch.object(
                harness, "candidate", return_value=(self.view, self.study, self.stats)
            ),
            patch.object(harness, "screens", side_effect=[False, True]),
            patch.object(harness, "substantive", return_value=False),
            self.assertRaisesRegex(ValueError, "no qualifying"),
        ):
            harness.seal(self.graph, dest, NUMBER, attempts=2, challenge=True)
        self.assertFalse(dest.exists())
        self.assertFalse(harness.screens(self.stats))
        with self.assertRaises(Infeasible):
            harness.seal(self.graph, dest, NUMBER, attempts=2, seed=1)
        from examples import release_uncertainty

        with (
            patch.object(release_uncertainty, "Graph") as graph,
            patch.object(
                release_uncertainty, "code_check", side_effect=ValueError("gate")
            ),
        ):
            with self.assertRaisesRegex(ValueError, "gate"):
                release_uncertainty.release(None)
            graph.assert_not_called()

    def test_operator_session_and_replay_without_key(self):
        from examples.audit_linkage import audit

        folder = self.root / "sealed"
        work = self.root / "work"
        work.mkdir()

        def run(*args):
            with contextlib.redirect_stdout(io.StringIO()):
                return main(["--db", str(self.root / "source.sqlite"), *map(str, args)])

        self.assertEqual(run("client", work), 0)
        self.assertEqual(
            run(
                "build",
                NUMBER,
                folder,
                "--seed",
                7,
                "--span",
                3,
                "--lower",
                6,
                "--upper",
                16,
            ),
            0,
        )
        with patch(
            "socketserver.BaseServer.serve_forever", side_effect=KeyboardInterrupt
        ):
            self.assertEqual(run("serve", folder, work), 0)
        self.assertFalse((work / "desk.sock").exists())
        self.assertEqual(load_json(folder / "reader.json"), self.view)
        meter = Meter(self.graph, self.view, folder / "receipts.sqlite")
        for line in (
            "start",
            "terms migration",
            "terms migration",
            "company @0000000",
            "confirm *",
            "filing %",
        ):
            meter.response(line)
        report = audit(self.graph, folder, uncertain=True)
        self.assertEqual(report["charged"], 6)
        self.assertEqual(report["calls"]["miss"], 3)
        key = load_json(folder / "private.json")["answer"]
        (folder / "private.json").unlink()
        write(work / "answer.json", key)
        self.assertEqual(
            run("grade", folder, work / "answer.json", "--save", folder / "score.json"),
            0,
        )
        self.assertTrue(load_json(folder / "score.json")["passed"])
        (folder / "reader.json").write_text("{}")
        with self.assertRaisesRegex(Infeasible, "case drift"):
            run("grade", folder, work / "answer.json")
