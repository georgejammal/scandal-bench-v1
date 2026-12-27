"""Small funds fixtures have no real entities, registrations or awards."""

import random
import unittest

from scandalgen.registers.funding import analyze, cut, question, solve_flow, swap, title
from scandalgen.support import Infeasible
from tests.test_registers import A, B, C, grant, project


def unit(no, code, cost=100, spent=50, lead="No", name="A & B"):
    return dict(
        project(no, code, "one"),
        offered=cost,
        spent=spent,
        lead=lead,
        title=name,
        end="2023-04-01",
    )


def line(no, code, amount=100, fy=2023, name="A AND B"):
    return dict(grant(no, code, amount), fy=fy, title=name, programme="UKRI - grant")


class Flow(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(title("a -- & B"), title("a! AND B"))
        self.assertNotEqual(title("AB C"), title("A BC"))

    def test_capacity_once(self):
        rows = [
            unit(A, "p", 100, 55, "Yes"),
            unit(B, "q", 80, 0),
            line(A, "x", 100),
            line(A, "y", 60, 2022),
            line(B, "z", 70),
        ]
        a = analyze(question(A, 90), rows)
        self.assertEqual((a["base"], a["worst"], a["binding"]), (50, 130, [B]))
        self.assertEqual(a["verdict"], "contradicted")
        self.assertEqual(a, analyze(question(A, 90), rows, independent=True))

    def test_credits_and_cutoff(self):
        rows = [
            unit(A, "p"),
            line(A, "x", 110),
            line(A, "y", -20, 2021),
            line(A, "z", 30, 2024),
        ]
        a = analyze(question(A, 80), rows)
        self.assertEqual((a["base"], a["worst"]), (20, 70))
        self.assertEqual(a["verdict"], "supported")

    def test_foreign_excluded(self):
        a = analyze(
            question(A, 50),
            [
                unit(A, "p"),
                unit(C, "q", name="Other"),
                line(A, "x"),
                line(B, "d"),
                line(C, "y", name="Other"),
            ],
        )
        self.assertEqual(a["records"], ["p", "x"])
        self.assertEqual(a["binding"], [A])

    def test_two_project_numbers(self):
        a = analyze(
            question(A, 0),
            [
                unit(A, "p", lead="Yes"),
                dict(unit(B, "q"), project="two"),
                line(A, "x", 165),
            ],
        )
        self.assertEqual(a["base"], 65)

    def test_equivalence(self):
        r = random.Random(42)
        for _ in range(600):
            needs = [r.randrange(21) for _ in range(r.randrange(1, 9))]
            caps = [r.randrange(15) for _ in range(r.randrange(7))]
            edges = [{i for i in range(len(caps)) if r.randrange(3)} for _ in needs]
            self.assertEqual(solve_flow(needs, caps, edges), cut(needs, caps, edges))

    def test_swap(self):
        a, b = line(A, "x", 70), line(A, "y", 90, name="other")
        self.assertEqual(swap(a, b), {"x": 90, "y": 70})
        for x in (
            dict(b, fy=2022),
            dict(b, scheme="bad"),
            dict(b, company=B),
            dict(b, title=a["title"]),
            dict(b, pence=0),
        ):
            with self.assertRaises(Infeasible):
                swap(a, x)


class Trials(unittest.TestCase):
    def setUp(self):
        import json
        import sqlite3

        from tests.test_registers import Sessions

        self.case = Sessions()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.source = self.case.s
        with sqlite3.connect(self.case.path / "acts") as db:
            db.execute("delete from data")
            db.execute("delete from party")
            for v in [
                unit(A, "p", spent=40),
                unit(A, "q", spent=95, name="B C"),
                line(A, "x", 30),
                line(A, "y", 90, name="B C"),
                *[line(B, "b" + str(i)) for i in range(10)],
            ]:
                db.execute("insert into party values(?,?)", (v["row"], v["company"]))
                db.execute(
                    "insert into data values(?,?,?,?)",
                    (v.pop("row"), v.pop("kind"), "1", json.dumps(v)),
                )
        self.plan = {
            "number": A,
            "limit": 20,
            "type": "funding",
            "change": {"amounts": ["x", "y"]},
        }

    def test_arms(self):
        from scandalgen.linkage.desk import Meter
        from scandalgen.registers.build import certify, world
        from scandalgen.registers.check import grade
        from scandalgen.registers.reader import Reader

        control, plant = certify(self.source, self.plan)
        self.assertEqual(control["truth"]["base"], plant["truth"]["base"])
        self.assertEqual([a["truth"]["worst"] for a in (control, plant)], [0, 50])
        r = Reader(self.source, world(self.source, self.plan, True))
        self.assertEqual(next(e for e in r.ledger(A) if e["row"] == "x")["pence"], 90)
        self.assertEqual(r.ask("search", "G23:A")["next"], "G23:A/8")
        self.assertEqual(len(r.ask("search", "G23:A/8")["items"]), 3)
        self.assertNotIn("pence", r.ask("index", "G23:" + A)["items"][0])
        log = self.case.path / "log"
        m = Meter(self.source.g, plant["view"], log, reader=r)
        m.response("start")
        for req in ["search G23:A?", "search G23:*", "index I:0", "index ALL:" + A]:
            self.assertIn("error", m.response(req))
        self.assertFalse(
            grade(self.source, plant["view"], plant["truth"], log, plant["truth"])[
                "passed"
            ]
        )
        for i in plant["truth"]["records"]:
            m.response("document " + i)
        self.assertTrue(
            grade(self.source, plant["view"], plant["truth"], log, plant["truth"])[
                "passed"
            ]
        )
