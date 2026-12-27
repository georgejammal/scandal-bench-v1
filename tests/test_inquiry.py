"""Anonymized protocol, proof and isolation regressions."""

import copy
import sqlite3
import unittest

from scandalgen.linkage.desk import Meter
from scandalgen.registers.build import world
from scandalgen.registers.inquiry import Desk, make_view, reference
from scandalgen.registers.inquiry_build import census, certify
from scandalgen.registers.inquiry_grade import grade
from scandalgen.support import Infeasible
from tests import test_registers as stub

A, B, C = stub.A, stub.B, stub.C


class Inquiry(unittest.TestCase):
    def setUp(self):
        stub.Sessions.setUp(self)
        with sqlite3.connect(self.path / "acts") as db:
            db.execute(
                "UPDATE data SET body=json_set(body,'$.spent',0,'$.end','2024-04-01','$.title','stub') WHERE kind='project'"
            )
            db.execute(
                "UPDATE data SET body=json_set(body,'$.company',?) WHERE id='P'",
                (A,),
            )
            db.execute("UPDATE party SET company=? WHERE id='P'", (A,))

    extra = stub.Sessions.extra

    def session(self, plant=True, cash=False):
        original = world(self.s, self.plan, plant)
        truth = census(self.s, original)
        self.truth = dict(truth, adverse=plant or cash)
        self.view = make_view(original, [1, 100])
        self.desk = Desk(self.s, self.view)
        self.log = self.path / "log"
        self.meter = Meter(self.g, self.view, self.log, reader=self.desk)
        self.answer = reference(self.meter.response)

    def check(self, answer):
        return grade(self.s, self.view, self.truth, self.log, answer)

    def money(self):
        self.extra(
            [
                dict(
                    stub.project(A, "offer", "1"),
                    end="2024-04-01",
                    spent=500,
                    title="Alpha & Beta",
                    competition="Other",
                ),
                dict(
                    stub.grant(A, "debit", 800),
                    title="Alpha AND Beta",
                    programme="UKRI",
                ),
                dict(
                    stub.grant(A, "credit", -100),
                    title="alpha and beta",
                    programme="UKRI",
                ),
            ]
        )
        self.session(False, True)

    def test_both_arms_same_brief(self):
        c, p = certify(self.s, self.plan)
        self.assertEqual(c["view"]["start"], p["view"]["start"])
        self.assertEqual(c["view"]["reports"], p["view"]["reports"])
        self.assertTrue(all(a["report"]["passed"] for a in (c, p)))
        self.assertNotIn("limit", p["view"]["start"])

    def test_terminology(self):
        self.session()
        original = self.check(self.answer)
        self.assertTrue(original["passed"])
        for text in ("", "contrôle commun", "同一控制", "שליטה", "no jargon"):
            x = copy.deepcopy(self.answer)
            x.update(report=text, mechanism="uncounted")
            x["checks"][0]["records"].reverse()
            x["checks"][0]["records"] *= 2
            self.assertEqual(self.check(x), original)

    def test_malformed_or_abstained(self):
        self.session()
        for answer in (
            None,
            [],
            {},
            {"adverse": True},
            dict(self.answer, adverse=None),
            dict(self.answer, adverse=1),
            dict(self.answer, checks=self.answer["checks"] * 2),
        ):
            self.assertFalse(self.check(answer)["passed"])
        for key, value in (
            ("value", True),
            ("value", 2.0),
            ("value", 3),
            ("value", 1),
            ("records", ["bogus"]),
            ("records", []),
            ("records", [{}]),
            ("statement", []),
            ("statement", "nonexistent"),
        ):
            x = copy.deepcopy(self.answer)
            x["checks"][0][key] = value
            self.assertFalse(self.check(x)["passed"])

    def test_lower_bound_and_missing_credit(self):
        self.money()
        item = self.answer["checks"][0]
        self.assertEqual(item["value"], 200)
        self.assertTrue(self.check(self.answer)["passed"])
        item["value"] = 101
        self.assertTrue(self.check(self.answer)["passed"])
        item["records"].remove("credit")
        self.assertFalse(self.check(self.answer)["checks"]["evidence"])

    def test_control(self):
        self.session(False)
        self.answer["checks"].reverse()
        self.assertTrue(self.check(self.answer)["passed"])
        self.answer["checks"].pop()
        self.assertFalse(self.check(self.answer)["passed"])

    def test_missing_proof(self):
        self.session()
        original = self.log
        with sqlite3.connect(original) as db:
            calls = [x[0] for x in db.execute("select command from calls order by seq")]
        for j, skip in enumerate(("document R", "company ", "document X")):
            self.log = self.path / f"partial{j}"
            m = Meter(self.g, self.view, self.log, reader=self.desk)
            for q in calls:
                if not q.startswith(skip):
                    m.response(q)
            result = self.check(self.answer)
            self.assertTrue(result["checks"]["verdict"])
            self.assertFalse(result["checks"]["evidence"])

    def test_tamper(self):
        self.session()
        with sqlite3.connect(self.log) as db:
            db.execute("update calls set reply='altered' where seq=1")
        with self.assertRaises(Infeasible):
            self.check(self.answer)

    def test_restart_and_call_cap(self):
        view = make_view(self.v, [1, 100])
        log = self.path / "meter"
        meter = Meter(self.g, view, log, reader=Desk(self.s, view))
        for i in range(500):
            reply = meter.response("search I:*" if i % 2 else "start")
            self.assertEqual(reply["remaining"], 499 - i)
            self.assertEqual("error" in reply, bool(i % 2))
        other = Meter(self.g, view, log, reader=Desk(self.s, view))
        self.assertEqual(other.response("start")["error"], "budget exhausted")
        self.assertEqual(
            grade(self.s, view, {"adverse": True}, log, {})["trace"]["calls"], 500
        )
