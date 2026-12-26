"""Adversarial end-to-end checks of the operator, evidence, executable and scorer."""

import contextlib
import io
import json
import random
import shutil
import subprocess
import tempfile
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.discovery import audit, build, matching
from scandalgen.discovery.__main__ import main
from scandalgen.discovery.desk import Desk, compile_client
from scandalgen.discovery.harness import certify, qualifies, replay, seal, twins
from scandalgen.discovery.readback import recover
from scandalgen.investigation.pack import load_json, write

COMPANY = "01069525"
DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"


class Algorithms(unittest.TestCase):
    def test_global_against_all_assignments(self):
        r = random.Random(455)
        for _ in range(40):
            terms = {
                str(k): [list(zip(r.sample(range(6), 3), r.choice(matching.BITS)))]
                for k in range(30)
            }

            def brute(names, terms=terms):
                return any(
                    all(
                        any(values[j] != v for j, v in terms[name][0]) for name in names
                    )
                    for values in product(range(2), repeat=6)
                )

            for factory in (matching.Z3Test, matching.Test):
                test = factory(terms)
                self.assertEqual(test.feasible(terms), brute(terms))
                conflict = test.minimal()
                if conflict:
                    self.assertFalse(brute(conflict))
                    for key in conflict:
                        self.assertTrue(brute(conflict - {key}))

    def test_local_against_independent_visit_matcher(self):
        r = random.Random(18)
        for i in range(20):
            packet, bad = build.packet(r, neutral=i % 2 == 0)
            allowed = matching.relations({"p": packet})["p"]
            self.assertEqual(audit.alternate_rows(packet), allowed)
            self.assertEqual(len(allowed), 8 if i % 2 == 0 else 7)
            if i % 2:
                self.assertNotIn(bad, allowed)
                opts = matching.triples(packet, *bad)
                for omit in range(8):
                    assignment = matching.match(opts, omit)
                    self.assertEqual(len(assignment), 7)
                    for axis in [0, 1]:
                        self.assertEqual(len({p[axis] for p in assignment.values()}), 7)

    def test_reject_degree_signal(self):
        packet, _ = build.packet(random.Random(39), True)
        packet["tables"][0][0] = []
        with self.assertRaises(Infeasible):
            audit.alternate_rows(packet)

    def test_alternative_irreducible_conflicts(self):
        rules = {str(i): [[("x", i % 2)]] for i in range(4)}
        t = matching.Test(rules)
        for ids in (["0", "1"], ["3", "2"], ["2", "1"]):
            self.assertTrue(audit.proof(t, ids))
        self.assertFalse(audit.proof(t, ["0", "1", "3"]))
        self.assertFalse(audit.proof(t, ["0", "2"]))


class Sparse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.g = create(cls.root / "source.sqlite", DATA)
        cls.cases = build.generate(cls.g, COMPANY, seed=7, span=3)
        cls.case = cls.cases["misstatement"]
        cls.packets, cls.refs, cls.pages = recover(Desk(cls.g, cls.case.public()).ask)
        cls.choices = matching.relations(cls.packets)
        cls.truth = matching.answer(cls.packets, cls.choices)

    def grade(self, submission):
        return audit.score(self.packets, self.choices, self.truth, submission)

    def test_replay_seed(self):
        again = build.generate(self.g, COMPANY, seed=7, span=3)
        for label, c in again.items():
            self.assertEqual(c.public(), self.cases[label].public())

    def test_all_controls_and_one_removal(self):
        for k, c in self.cases.items():
            p, _, _ = recover(Desk(self.g, c.public()).ask)
            key = matching.answer(p, self.choices)
            self.assertEqual(k, key["verdict"])
            self.assertTrue(audit.score(p, self.choices, key, key)["passed"])
            for e, name in enumerate(audit.EDITIONS):
                audit.minimum(p, self.choices, e, key[name]["gbp"])
                self.assertEqual(len(key[name]["withdraw"]), int(key[name]["gbp"] > 0))

    def test_same_visible_margins(self):
        self.assertEqual(twins(self.cases), 3)
        sig = lambda c: sorted(
            (r["form"], tuple(sorted(r))) for r in c.records.values()
        )
        for c in self.cases.values():
            self.assertEqual(sig(c), sig(self.case))
            self.assertEqual(c.start, self.case.start)
            self.assertEqual(
                {k for k, v in c.records.items() if v["form"] == "packet"},
                set(self.packets),
            )
        altered = deepcopy(self.cases)
        altered["consistent"].records[next(iter(self.packets))]["hint"] = True
        with self.assertRaises(Infeasible):
            twins(altered)

    def test_no_company_insertions(self):
        graph = self.case.graph
        self.assertEqual(set(self.case.records), self.refs)
        self.assertTrue(all(n["kind"] == "document" for n in graph.view["nodes"]))
        self.assertEqual(graph.restore().view, {"nodes": [], "edges": []})
        self.assertEqual(self.g.id, graph.restore().id)
        keys = {n["id"] for n in graph.view["nodes"]}
        for e in graph.view["edges"]:
            for k in (e["from"], e["to"]):
                if k not in keys:
                    self.assertEqual(self.g.node(k)["id"], k)
        for n, p in self.pages.items():
            self.assertEqual(p["name"], self.g.resolve(n)["name"])

    def test_fail_closed(self):
        for opts in [
            {"seed": -1},
            {"span": 0},
            {"span": True},
            {"depth": 18},
            {"family": "arbitrary"},
        ]:
            with self.subTest(opts), self.assertRaises(Infeasible):
                build.generate(self.g, COMPANY, **opts)
        with self.assertRaises(Infeasible):
            build.generate(self.g, "SIM00000")

    def test_corrupt_register_binding(self):
        c = deepcopy(self.case)
        c.start["outstanding_gbp"] += 1
        with self.assertRaises(Infeasible):
            recover(Desk(self.g, c.public()).ask)
        with self.assertRaises(Infeasible):
            audit.check_sources(c, self.packets, self.pages)

    def test_broken_custody(self):
        h = next(k for k, r in self.case.records.items() if r["form"] == "handover")
        for damage in ("cycle", "missing", "duplicate", "late", "marks"):
            c = deepcopy(self.case)
            row = c.records[h]
            journal = c.records[row["journal"]]
            if damage == "cycle":
                row["previous"] = h
            if damage == "missing":
                del c.records[row["journal"]]
            if damage == "duplicate":
                journal["entries"].append(journal["entries"][0])
            if damage == "late":
                journal["entries"] = [
                    dict(journal["entries"][0], revision=1, recorded="2099-01-01")
                ]
            if damage == "marks":
                next(x for x in c.records.values() if x["form"] == "inspection")[
                    "marked"
                ] = [0, 0]
            with self.subTest(damage), self.assertRaises(Infeasible):
                recover(Desk(self.g, c.public()).ask)

    def test_no_listing_or_guessable_patterns(self):
        desk = Desk(self.g, self.case.public())
        for bad in (
            "",
            "*",
            "read *",
            "read D:%",
            "company 01069*",
            "read ..",
            "read ../private.json",
            "search",
            "company 01069525 OR 1",
            "list",
            "export",
            "start more",
            "read D:00000000000000000000",
            "company 99999999",
            "read ?",
            "read D:[0-9]",
            "company *",
            "submit",
            "proof",
            "read D:abc/..",
        ):
            with self.subTest(bad):
                self.assertIn("error", desk.response(bad))
        for _ in range(200):
            self.assertEqual(desk.ask("start"), self.case.start)
        public = json.dumps(self.case.public())
        for field in [
            "seed",
            "variant",
            "key",
            "proof",
            "truth",
            "span",
            "conflict",
            "pivot",
            "solution",
        ]:
            self.assertNotIn('"' + field + '":', public)

    def test_single_packet_never_establishes_fraud(self):
        self.assertTrue(all(len(v) >= 7 for v in self.choices.values()))
        self.assertGreater(min(len(self.truth[n]["proof"]) for n in audit.EDITIONS), 3)

    def test_mutated_submissions(self):
        self.assertTrue(self.grade(self.truth)["passed"])
        for name in audit.EDITIONS:
            for edit in (
                "cost",
                "removed",
                "padding",
                "foreign",
                "wrong_kind",
                "all",
                "duplicates",
                "empty",
            ):
                proposal = deepcopy(self.truth)
                a = proposal[name]
                if edit == "cost":
                    a["gbp"] += 1
                if edit == "removed":
                    a["proof"].pop()
                if edit == "padding":
                    a["proof"].append(next(iter(set(self.packets) - set(a["proof"]))))
                if edit == "foreign":
                    a["withdraw"] = ["I:invalid"]
                if edit == "wrong_kind":
                    a["proof"] = a["withdraw"]
                if edit == "all":
                    a["proof"] = list(self.packets)
                if edit == "duplicates":
                    a["proof"] *= 2
                if edit == "empty":
                    a["withdraw"] = []
                with self.subTest(name=name, edit=edit):
                    self.assertFalse(self.grade(proposal)["passed"])
        for x in (
            None,
            [],
            {},
            True,
            "verdict",
            dict(self.truth, original=None),
            dict(self.truth, revised=dict(self.truth["revised"], gbp=True)),
            dict(self.truth, verdict="consistent"),
        ):
            self.assertFalse(self.grade(x)["passed"])

    def test_wrong_minimum_rejected(self):
        for cost in (0, self.truth["original"]["gbp"] + 1):
            with self.assertRaises(Infeasible):
                audit.minimum(self.packets, self.choices, 0, cost)

    def test_alternative_optimal_invoice(self):
        key = deepcopy(self.truth)
        first = key["original"]["withdraw"][0]
        p = deepcopy(self.packets)
        containing = next(row for row in p.values() if first in dict(row["invoices"]))
        other = next(pair for pair in containing["invoices"] if pair[0] != first)
        other[1] = key["original"]["gbp"]
        key["original"]["withdraw"] = [other[0]]
        self.assertTrue(audit.score(p, self.choices, self.truth, key)["passed"])

    def test_no_release_on_shallow_case(self):
        path = self.root / "rejected"
        with (
            patch(
                "scandalgen.discovery.harness.certify",
                return_value=({}, {"packets": 1, "locally_feasible": 0}),
            ),
            self.assertRaises(ValueError),
        ):
            seal(self.g, path, COMPANY, seed=7, span=3, challenge=True)
        self.assertFalse(path.exists())

    @unittest.skipUnless(shutil.which("cc"), "requires a POSIX C compiler")
    def test_cli_replay_and_tamper(self):
        path = self.root / "sealed"
        args = ["--db", str(self.g.path)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                main(
                    [
                        *args,
                        "build",
                        COMPANY,
                        str(path),
                        "--seed",
                        "7",
                        "--span",
                        "3",
                        "--variant",
                        "misstatement",
                    ]
                ),
                0,
            )
            write(path / "answer.json", self.truth)
            self.assertEqual(
                main(
                    [
                        *args,
                        "grade",
                        str(path),
                        str(path / "answer.json"),
                        "--save",
                        str(path / "grade.json"),
                    ]
                ),
                0,
            )
            self.assertTrue(load_json(path / "grade.json")["passed"])
            self.assertEqual(main(["client", str(path)]), 0)
        with self.assertRaises(Infeasible):
            compile_client(path)
        self.assertNotEqual(
            subprocess.run(
                [str(path / "docket"), "list"], check=False, capture_output=True
            ).returncode,
            0,
        )
        (path / "reader.json").write_text("{}")
        with self.assertRaises(Infeasible):
            replay(self.g, path)

    @unittest.skipUnless(shutil.which("cc"), "requires a POSIX C compiler")
    def test_all_families_through_executable(self):
        for family in build.FAMILIES:
            cases = build.generate(self.g, COMPANY, family, seed=19, span=3)
            proofs, m = certify(cases)
            self.assertEqual(set(proofs), set(build.ARMS))
            self.assertEqual(m["locally_feasible"], m["packets"])
            self.assertGreater(m["client_requests"], m["records"])
            self.assertFalse(qualifies(m))
            self.assertTrue(
                qualifies(
                    dict(
                        m,
                        invoices=5000,
                        records=15000,
                        conflict_sizes=[300, 321],
                        minimum_invoice=1,
                        minima=[2, 3],
                        distinct_proofs=True,
                        ablated_proof_now_feasible={"release": [True, True]},
                    )
                )
            )


class Release(unittest.TestCase):
    def test_cheapest_invoice_shortcut(self):
        stats = {
            "invoices": 4500,
            "packets": 560,
            "locally_feasible": 560,
            "records": 13000,
            "conflict_sizes": [280, 290],
            "reassigned_references": 3,
            "minimum_invoice": 300,
            "correction_counts": [1, 1],
            "distinct_proofs": True,
            "ablated_proof_now_feasible": {"late": [True, True]},
        }
        for amounts in ([300, 300], [300, 320], [331, 300]):
            self.assertFalse(qualifies(dict(stats, minima=amounts)))
        self.assertTrue(qualifies(dict(stats, minima=[320, 321])))

    def test_abort_before_target(self):
        from examples import release_discovery

        with (
            patch.object(release_discovery, "Graph") as graph,
            patch.object(
                release_discovery, "code_check", side_effect=RuntimeError("blocked")
            ),
            self.assertRaises(RuntimeError),
        ):
            release_discovery.release(None)
        graph.assert_not_called()

    def test_thresholds(self):
        from examples import release_discovery

        for lines, branches, passes in [
            (950, 900, True),
            (949, 990, False),
            (970, 899, False),
        ]:

            def simulate(cmd, lines=lines, branches=branches, **kwargs):
                if "json" in cmd:
                    meta = {
                        "num_statements": 1000,
                        "num_branches": 1000,
                        "covered_lines": lines,
                        "covered_branches": branches,
                    }
                    Path(cmd[cmd.index("-o") + 1]).write_text(
                        json.dumps({"totals": meta, "files": {}})
                    )

            with patch.object(
                release_discovery.subprocess, "run", side_effect=simulate
            ):
                if passes:
                    self.assertIn("totals", release_discovery.code_check())
                else:
                    with self.assertRaises(Infeasible):
                        release_discovery.code_check()
