"""Regression checks for the real-company protocol. No generated company fixtures."""

import io
import json
import os
import tempfile
import unittest
from copy import deepcopy
from math import prod
from pathlib import Path

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.investigation import certify, eligible, generate, grade
from scandalgen.investigation.audit import inspect
from scandalgen.investigation.pack import load_json, replay, seal, visible
from scandalgen.investigation.reader import Reader, stream
from scandalgen.investigation.reconcile import (
    POLICIES,
    effective,
    flows,
    invoice_index,
    shared_path,
)
from scandalgen.investigation.resolve import Registry, source

HERE = Path(__file__).resolve().parents[1]
COMPANY = "01069525"


class Investigations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.g = create(cls.folder / "real.sqlite", HERE / "data/investigation.json")
        cls.cases = generate(cls.g, COMPANY, seed=7)
        cls.case = cls.cases["misstatement"]

    def test_real_only(self):
        for c in self.cases.values():
            view = c.graph.view
            self.assertFalse(any(n["kind"] == "company" for n in view["nodes"]))
            self.assertNotIn("SIM0", json.dumps(view))
            for key, page in c.pages.items():
                self.assertEqual(page["name"], self.g.resolve(key)["name"])
                self.assertEqual(
                    page, Registry(self.g, c.docs["terms"]["close"]).page(key)
                )
            for edge in view["edges"]:
                self.assertNotIn(edge["kind"], ("owns", "corporate_psc"))
                for key in (edge["from"], edge["to"]):
                    self.assertEqual(key, c.graph.node(key)["id"])
            self.assertEqual(c.graph.restore().id, self.g.id)
            self.assertEqual(self.g.view, {"nodes": [], "edges": []})

    def test_real_sector_and_depth(self):
        c = generate(self.g, COMPANY, "connected", books=1, depth=2, sectors=["71"])[
            "consistent"
        ]
        t = c.docs["terms"]
        self.assertEqual({c.pages[b]["industry"][:2] for b in t["buyers"]}, {"71"})
        paths = [shared_path(c.pages, COMPANY, b, t["close"]) for b in t["buyers"]]
        self.assertEqual(sum(bool(p) for p in paths), 1)
        self.assertGreaterEqual(max(map(len, paths)), 3)
        self.assertEqual(list(eligible(self.g, depth=12)), [])
        self.assertEqual(next(iter(eligible(self.g, limit=1)))["company"], COMPANY)

    def test_declines(self):
        for kwargs in (
            {"books": 0},
            {"seed": True},
            {"depth": 14},
            {"sectors": ["95"]},
            {"fraud": "unknown"},
            {"fraud": ["connected", "connected"]},
        ):
            with self.subTest(kwargs), self.assertRaises(Infeasible):
                generate(self.g, COMPANY, **kwargs)
        with self.assertRaises(Infeasible):
            generate(self.case.graph, COMPANY)
        with self.assertRaises(Infeasible):
            generate(self.g, "SIM12345")
        with self.assertRaises(Infeasible):
            generate(self.g, self.case.docs["terms"]["buyers"][0])

    def test_same_world(self):
        for name, c in self.cases.items():
            self.assertEqual(
                {k for k, v in c.docs.items() if v != self.case.docs[k]},
                set() if name == "misstatement" else {"certificate"},
            )
            self.assertEqual(c.pages, self.case.pages)
            self.assertEqual(
                c.docs["certificate"]["per_buyer_cap"],
                self.case.docs["certificate"]["per_buyer_cap"],
            )
            self.assertEqual(
                len(c.docs["certificate"]["invoices"]),
                len(self.case.docs["certificate"]["invoices"]),
            )
            self.assertIsNot(
                self.cases["consistent"].docs["terms"],
                self.cases["insufficient"].docs["terms"],
            )
            self.assertEqual(
                sum(x[1] for x in invoice_index(c.docs).values()),
                source(self.g, COMPANY)[3],
            )

    def test_controls_and_independent_enumeration(self):
        for name, c in self.cases.items():
            truth, groups = certify(c)
            self.assertEqual(truth["verdict"], name)
            self.assertTrue(grade(c, truth)["passed"])
            self.assertGreater(prod(map(len, groups)), 1)
            if name != "misstatement":
                self.assertEqual(truth["low"]["gbp"], 0)
            if name != "consistent":
                self.assertGreater(truth["high"]["gbp"], 0)

    def test_every_supported_policy(self):
        for k in [*POLICIES, ["pledged", "connected"], "facility"]:
            with self.subTest(k):
                for name, c in generate(self.g, COMPANY, k, seed=11, books=1).items():
                    self.assertEqual(certify(c)[0]["verdict"], name)

    def test_determinism(self):
        a = visible(self.case)
        self.assertEqual(visible(generate(self.g, COMPANY, seed=7)["misstatement"]), a)
        self.assertNotEqual(
            visible(generate(self.g, COMPANY, seed=8)["misstatement"]), a
        )

    def test_transfer_split_merge_and_exact_quarter(self):
        entries = [
            ("S", "B", 40),
            ("S", "B", 45),
            ("B", "D", 100),
            ("D", "S", 100),
        ]
        bank = {
            "opening": {"S": 100, "B": 60, "D": 15},
            "rows": [
                {"seq": i, "from": a, "to": b, "gbp": q, "id": str(i)}
                for i, (a, b, q) in enumerate(entries)
            ],
        }
        # B sends 60 clean then 40 from the first advance. D consumes
        # 15 of its own, then 60 clean and 25 of that advance.
        self.assertEqual(
            flows(bank, "S")["D"],
            {"gbp": 100, "returned": 25, "advances": ["0"], "receipt": "3"},
        )
        bank["rows"].reverse()
        self.assertEqual(flows(bank, "S")["D"]["returned"], 25)

    def test_notice_revision_precedes_effective_filter(self):
        issue = {
            "buyer": "b",
            "recorded": "01",
            "effective": "01",
            "priority": 1,
            "notice": "r",
            "id": "a",
            "revision": 1,
            "action": "charge",
        }
        release = dict(issue, notice="s", action="release", id="b", priority=2)
        amended = dict(release, revision=2, recorded="03", id="c", effective="04")
        rows = [amended, issue, release]
        self.assertEqual(effective(rows, "02", "02")["b"]["id"], "b")
        self.assertEqual(effective(rows, "02", "03")["b"]["id"], "a")
        self.assertEqual(effective(rows, "04", "04")["b"]["id"], "c")
        amended["action"] = "withdrawn"
        self.assertEqual(effective(rows, "04", "04")["b"]["id"], "a")

    def test_historical_path_cutoff(self):
        c = deepcopy(self.case)
        t = c.docs["terms"]
        paths = [b for b in t["buyers"] if shared_path(c.pages, COMPANY, b, t["close"])]
        self.assertEqual(len(paths), 1)
        buyer = paths[0]
        for link in c.pages[buyer]["controls"]:
            link["ended"] = t["close"]
        self.assertFalse(shared_path(c.pages, COMPANY, buyer, t["close"]))
        with self.assertRaises(Infeasible):
            inspect(c)

    def test_tampering(self):
        run = self.case.docs["terms"]["runs"][0]
        bank = "bank/" + run
        sales = "sales/" + run
        for tamper in [
            lambda c: c.docs["terms"].update(receivables=1),
            lambda c: c.docs[sales].update(date="1900-01-01"),
            lambda c: c.docs[sales]["rows"][0].update(gbp=-1),
            lambda c: c.docs[sales]["rows"][0]["candidates"].append("SIM12345"),
            lambda c: c.docs[bank]["rows"][0].update(gbp=10**11),
            lambda c: c.docs[bank]["closing"].update({COMPANY: 0}),
            lambda c: c.docs[bank]["rows"][0].update(seq=999),
            lambda c: c.docs["certificate"]["invoices"].append("bogus"),
            lambda c: c.docs["certificate"].update(gbp=0),
            lambda c: c.pages[COMPANY].update(name="fabricated"),
            lambda c: c.docs["notices/" + run]["rows"][0].update(recorded="2999-01-01"),
            lambda c: c.docs.pop(bank),
        ]:
            c = deepcopy(self.case)
            tamper(c)
            with self.assertRaises(Infeasible):
                inspect(c)

    def test_unattainable_statement(self):
        case = deepcopy(self.case)
        key = next(iter(case.docs["terms"]["books"]))
        case.docs["statement/" + key]["rows"][0]["gbp"] += 1
        with self.assertRaises(Infeasible):
            certify(case)

    def test_reference_proof_and_witness_rejections(self):
        truth, _groups = certify(self.case)
        first = next(iter(truth["findings"]))
        self.assertGreater(len(truth["findings"][first]["reasons"]), 0)
        for tamper in [
            lambda x: x["low"].update(gbp=True),
            lambda x: x["high"].update(gbp=0),
            lambda x: x.update(verdict="consistent"),
            lambda x: x["findings"].pop(first),
            lambda x: x["low"].update(assignment={}),
            lambda x: x["high"]["assignment"].update({"junk": "ABC"}),
            lambda x: next(iter(x["findings"][first]["reasons"].values())).append(
                "junk"
            ),
            lambda x: x["findings"][first].update(always=1),
        ]:
            x = deepcopy(truth)
            tamper(x)
            self.assertFalse(grade(self.case, x)["passed"])
        for x in (None, [], {}, "hello", {"verdict": "misstatement"}):
            self.assertFalse(grade(self.case, x)["passed"])

    def test_alternate_valid_witness(self):
        c = self.cases["consistent"]
        truth, groups = certify(c)
        self.assertGreater(len(groups[0]), 1)
        truth["high"]["assignment"].update(groups[0][-1])
        self.assertNotEqual(truth["low"]["assignment"], truth["high"]["assignment"])
        self.assertTrue(grade(c, truth)["passed"])

    def test_reader_has_no_answers_or_budget(self):
        c = self.case
        content = visible(c)
        r = Reader(self.g, c.docs, content["view"])
        for field in [
            "variant",
            "verdict",
            "seed",
            "assignment",
            "findings",
            "always",
            "days_left",
            "calls_left",
        ]:
            self.assertNotIn('"' + field + '":', json.dumps(content))
        for i in range(160):
            self.assertIn("result", r.query({"op": "open", "key": "certificate"}))
        self.assertIn("brief", r.query({"op": "start"})["result"])
        for arg in (
            {"op": "submit"},
            {"op": "open", "key": "../private.json"},
            None,
            {"op": "company", "key": "SIM00001"},
            {"op": "list", "extra": True},
        ):
            self.assertIn("error", r.query(arg))
        for n in c.pages:
            self.assertEqual(r.query({"op": "company", "key": n})["result"], c.pages[n])
        self.assertIn(COMPANY, r.dispatch("search", c.pages[COMPANY]["name"]))
        self.assertTrue(r.dispatch("edges", "D:terms"))
        self.assertEqual(r.dispatch("node", "C:" + COMPANY)["number"], COMPANY)

    def test_invalid_json_and_log(self):
        r = Reader(self.g, self.case.docs, self.case.graph.view)
        source = io.BytesIO(b'bad\n{"op":"open","key":"terms"}\n')
        sink, logs = io.BytesIO(), io.StringIO()
        stream(r, source, sink, logs)
        errors, ok = map(json.loads, sink.getvalue().splitlines())
        self.assertIn("error", errors)
        self.assertEqual(ok["result"], self.case.docs["terms"])
        self.assertEqual(len(logs.getvalue().splitlines()), 2)

    def test_sealed_case(self):
        p = self.folder / "sealed"
        seal(self.g, p, COMPANY, seed=19, variant="insufficient", books=1)
        c = replay(self.g, p)
        self.assertEqual(certify(c)[0]["verdict"], "insufficient")
        if os.name != "nt":
            self.assertEqual((p / "private.json").stat().st_mode & 0o777, 0o600)
        (p / "reader.json").write_text("{}", encoding="utf8")
        with self.assertRaises(Infeasible):
            replay(self.g, p)
        (p / "reader.json").write_text('{"x":1,"x":2}', encoding="utf8")
        with self.assertRaises(Infeasible):
            load_json(p / "reader.json")

    def test_public_regression(self):
        # Public worked example. Neither summing certain losses nor summing
        # possible losses gives an attainable endpoint in this fixture.
        truth, groups = certify(self.case)
        self.assertEqual(prod(map(len, groups)), 1900)
        self.assertEqual(truth["low"]["gbp"], 153713)
        self.assertEqual(truth["high"]["gbp"], 310919)
        amounts = invoice_index(self.case.docs)
        flagged = truth["findings"]
        self.assertEqual(
            sum(amounts[k][1] for k, f in flagged.items() if f["always"]), 102309
        )
        self.assertEqual(sum(amounts[k][1] for k in flagged), 408737)

    def test_portfolio_cap_applies_once_across_books(self):
        c = deepcopy(self.cases["consistent"])
        c.docs["certificate"]["per_buyer_cap"] = 1
        truth, _ = certify(c)
        self.assertEqual(truth["verdict"], "misstatement")
        self.assertFalse(truth["findings"])
        for k in ("low", "high"):
            assigned = truth[k]["assignment"]
            buyers = {assigned[x] for x in c.docs["certificate"]["invoices"]}
            self.assertEqual(
                truth[k]["gbp"], c.docs["certificate"]["gbp"] - len(buyers)
            )

    def test_order_invariance(self):
        c = deepcopy(self.case)
        for doc in c.docs.values():
            if "rows" in doc:
                doc["rows"].reverse()
        answer, _ = certify(c)
        self.assertTrue(grade(self.case, answer)["passed"])

    def test_snapshot_bound_page_and_proof(self):
        truth, _ = certify(self.case)
        reader = Reader(self.g, self.case.docs, self.case.graph.view)
        for finding in truth["findings"].values():
            for kind, ids in finding["reasons"].items():
                self.assertTrue(ids)
                for key in ids:
                    self.assertEqual(reader.dispatch("node", key)["id"], key)
                    self.assertEqual(key[:2], "P:" if kind == "connected" else "E:")

    def test_selected_ownership_both_sides_required(self):
        truth, _ = certify(self.case)
        citations = next(
            f["reasons"]["connected"]
            for f in truth["findings"].values()
            if "connected" in f["reasons"]
        )
        self.assertGreaterEqual(len(citations), 2)
        citations.pop()
        self.assertFalse(grade(self.case, truth)["checks"]["evidence"])
