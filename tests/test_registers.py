"""Public stubs only. The national data and counterfactuals stay private."""

import json
import sqlite3
import unittest
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from scandalgen.graph import Graph
from scandalgen.linkage.desk import Meter
from scandalgen.registers.build import certify, independent, world
from scandalgen.registers.check import grade, normalize, oracle
from scandalgen.registers.load import clean, day, pennies
from scandalgen.registers.reader import Reader, Source
from scandalgen.registers.rules import conflicts, cover, observed, qualifies
from scandalgen.registers.solve import solve
from scandalgen.support import Infeasible

A, B, C, D = [f"{n:08d}" for n in range(1, 5)]
RIGHT = "voting-rights-75-to-100-percent"


def edge(a, b, since="2020-01-01", ended=None):
    return {"parent": a, "child": b, "since": since, "ended": ended, "rights": [RIGHT]}


def grant(n, code, amount=200):
    return {
        "company": n,
        "row": code,
        "kind": "grant",
        "scheme": "H",
        "fy": 2023,
        "date": "2022-01-01",
        "pence": amount,
    }


def project(n, code, number):
    return {
        "company": n,
        "row": code,
        "kind": "project",
        "competition": "Q",
        "start": "2022-01-01",
        "status": "Live",
        "participation": "Active",
        "offered": 1000,
        "project": number,
        "lead": "Yes",
        "size": "Large",
    }


def procurement(k, no, code):
    return {
        "companies": no,
        "row": code,
        "kind": k,
        "lots": ["1"],
        "ocid": "abc",
        "deadline": "2021-07-01",
        "date": "2022-01-01",
        "status": "valid" if k == "bid" else "active",
    }


class Logic(unittest.TestCase):
    def test_conversion(self):
        self.assertEqual(
            (pennies("28.975"), pennies("-2.00"), day("43952")),
            (2898, -200, "2020-05-01"),
        )
        self.assertEqual(clean("A & B Limited"), clean("A and B Ltd."))

    def test_bands(self):
        self.assertFalse(qualifies(["voting-rights-25-to-50-percent"]))
        self.assertTrue(qualifies(["right-to-appoint-and-remove-directors"]))
        self.assertTrue(qualifies([RIGHT]))

    def test_dates(self):
        self.assertEqual(observed(grant(B, "X")), "2023-04-01")
        self.assertIsNone(
            observed(dict(project(C, "P", "123"), participation="Withdrawn"))
        )
        self.assertIsNone(observed(dict(procurement("bid", [A], "B"), deadline=None)))

    def test_credits(self):
        f = conflicts(
            [(B, grant(B, "1")), (C, grant(C, "2")), (C, grant(C, "3", -200))], 0
        )
        self.assertEqual(f["records"], [])
        f = conflicts(
            [(B, grant(B, "1")), (C, grant(C, "2")), (C, grant(C, "3", -199))], 0
        )
        self.assertEqual(f["records"], ["1", "2", "3"])

    def test_distinct_project_and_lead(self):
        rows = [
            (B, project(B, "1", "a")),
            (C, project(C, "2", "a")),
            (D, project(D, "3", "b")),
        ]
        f = conflicts(rows, 1)
        self.assertEqual(f["pairs"]["partner"], [[B, C]])
        self.assertEqual(f["pairs"]["lead"], [[B, D], [C, D]])
        self.assertEqual(f["minimum"], 2)
        self.assertEqual(f["mandatory"], [])

    def test_shared_bidders_and_seats(self):
        for kind, minimum in [("award", 1), ("bid", 0)]:
            u = procurement(kind, [B, C], "1")
            self.assertEqual(conflicts([(B, u), (C, u)], 0)["minimum"], minimum)
        a, b = procurement("bid", [A, B], "2"), procurement("bid", [A, C], "3")
        self.assertEqual(conflicts([(B, a), (C, b)], 0)["minimum"], 0)
        b["companies"] = [C]
        self.assertEqual(conflicts([(B, a), (C, b)], 0)["minimum"], 1)
        b["lots"] = ["01"]
        self.assertEqual(conflicts([(B, a), (C, b)], 0)["minimum"], 0)

    def test_all_four_vertex_graphs(self):
        possible = list(combinations([A, B, C, D], 2))
        for mask in range(64):
            edges = [e for i, e in enumerate(possible) if (mask >> i) & 1]
            for n in range(5):
                sets = [
                    set(m)
                    for m in combinations([A, B, C, D], n)
                    if all(x in m or y in m for x, y in edges)
                ]
                if sets:
                    break
            self.assertEqual(cover(edges), (n, sorted(set.intersection(*sets))))

    def test_expired_path_and_cycle(self):
        links = {A: [edge(A, B, ended="2023-04-01"), edge(A, C)], B: [edge(B, A)]}
        rows = [grant(B, "1"), grant(C, "2")]
        self.assertEqual(oracle(A, 0, links, rows)["minimum"], 0)
        links[A][0]["ended"] = "2023-04-02"
        self.assertEqual(oracle(A, 0, links, rows)["minimum"], 1)

    def test_permutation(self):
        self.assertEqual(
            normalize({"pairs": {"a": [[C, B]]}}), {"pairs": {"a": [[B, C]]}}
        )


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        with sqlite3.connect(self.path / "base") as d:
            d.executescript("""
            CREATE TABLE meta(key,value);
            INSERT INTO meta VALUES('id','fixture'),('snapshot','2026-12-22');
            CREATE TABLE company(number,name,status,industry,incorporated);
            CREATE TABLE link(parent,child,record);
            CREATE TABLE psc(company,since,ended,rights);
            """)
            for i, no in enumerate([A, B, C, D]):
                d.execute(
                    "insert into company values(?,?,'Active','12345','01/01/2018')",
                    (no, "Test " + no),
                )
                if i:
                    d.execute("insert into link values(?,?,?)", (A, no, i))
                    d.execute(
                        "insert into psc values(?,?,NULL,?)",
                        (no, "2024-04-01" if no == C else "2020-01-01", RIGHT),
                    )
        with sqlite3.connect(self.path / "acts") as d:
            d.executescript(
                """CREATE TABLE meta(binding); CREATE TABLE data(id,kind,series,body); CREATE TABLE party(id,company);"""
            )
            d.execute("INSERT INTO meta values(?)", (json.dumps({"base": "fixture"}),))
            for r in [
                grant(B, "X"),
                grant(C, "Y"),
                project(B, "P", "a"),
                project(D, "Q", "b"),
            ]:
                d.execute("insert into party values(?,?)", (r["row"], r["company"]))
                d.execute(
                    "insert into data values(?,?,?,?)",
                    (r.pop("row"), r.pop("kind"), "H", json.dumps(r)),
                )
        self.g = Graph(self.path / "base")
        self.s = Source(self.g, self.path / "acts")
        self.addCleanup(self.s.close)
        self.plan = {
            "number": A,
            "type": "grant",
            "limit": 1,
            "change": {"edge": edge(A, C, "2024-04-01"), "since": "2023-03-01"},
        }
        self.v = world(self.s, self.plan, True)
        self.r = Reader(self.s, self.v)

    def test_forward_reverse(self):
        self.assertIn(
            self.r.ask("links", C)["items"][0], self.r.ask("company", A)["items"]
        )
        self.assertEqual(self.s.direct(C, True)[0]["since"], "2024-04-01")

    def test_catalogue(self):
        self.assertNotIn("pence", self.r.ask("index", C)["items"][0])
        self.assertEqual(self.r.ask("document", "Y")["pence"], 200)
        for cmd in [
            "index *",
            "search %*",
            "company 1",
            "links 00000003/2",
            "document no",
        ]:
            with self.assertRaises(Infeasible):
                self.r.ask(*cmd.split())

    def test_invalid_plant(self):
        with self.assertRaises(Infeasible):
            world(
                self.s,
                dict(self.plan, change=dict(self.plan["change"], since="2015-01-01")),
                True,
            )

    def test_swap_both_directions(self):
        view = world(self.s, dict(self.plan, change={"swap": ["P", "Q"]}), True)
        reader = Reader(self.s, view)
        self.assertEqual(reader.ask("document", "P")["company"], D)
        self.assertEqual(reader.ask("index", D)["items"][0]["row"], "P")
        self.assertEqual(reader.ask("document", "Q")["company"], B)

    def test_no_credit_for_guess(self):
        log = self.path / "log"
        meter = Meter(self.g, self.v, log, reader=self.r)
        expected = independent(self.r)
        meter.response("start")
        self.assertFalse(grade(self.s, self.v, expected, log, expected)["passed"])
        found = solve(meter.response)
        self.assertTrue(grade(self.s, self.v, expected, log, found)["passed"])
        for fake in [
            dict(found, minimum=True),
            dict(found, extra=0),
            dict(found, records=found["records"] + ["X"]),
        ]:
            self.assertFalse(grade(self.s, self.v, expected, log, fake)["passed"])

    def test_native(self):
        # Two unrelated project participants must not make the contrast vacuous.
        with sqlite3.connect(self.path / "acts") as d:
            d.execute("DELETE FROM data WHERE kind='project'")
        self.s.ledger.cache_clear()
        arms = certify(self.s, dict(self.plan, limit=0))
        self.assertEqual([a["truth"]["minimum"] for a in arms], [0, 1])

    def test_six_archives(self):
        from scandalgen.registers.portals import completeness

        v = world(self.s, dict(self.plan, page_size=1), True)
        r = Reader(self.s, v)
        self.assertNotIn("public_rows", r.ask("company", A))
        self.assertEqual(r.ask("company", A)["children"][B]["degree"], 0)
        self.assertEqual(r.ask("search", "G23:WTEST")["next"], "G23:WTEST/1")
        self.assertEqual(r.ask("search", "G23:WTEST/1")["items"], [C])
        self.assertGreater(completeness(r, ["start"])["unresolved"], 0)
        log = self.path / "check"
        m = Meter(self.g, v, log, reader=r)
        answer = solve(m.response)
        result = grade(self.s, v, independent(r), log, answer)
        self.assertTrue(result["passed"])
        self.assertEqual(result["coverage"]["required"], 24)
        self.assertEqual(result["coverage"]["unresolved"], 0)
        for cmd in [
            "search *",
            "search X:WTEST",
            "search G23:WTEST/9",
            "index F:0000",
            "index 00000001",
        ]:
            with self.assertRaises(Infeasible):
                r.ask(*cmd.split())

    def test_sensitivity(self):
        from scandalgen.registers.sensitivity import investigate, verify

        rows = [grant(B, "X"), grant(C, "Y")]
        data = [(r["company"], r) for r in rows]
        ans = conflicts(data, 0)
        left, right = edge(A, B), edge(A, C)
        answer = investigate(A, [left, right], data, 0, ans)
        self.assertEqual(answer, verify(A, {A: [left, right]}, rows, 0, ans))
        self.assertEqual(list(answer.values()), ["2023-04-02", "2023-04-02"])
        # An alternative simultaneous control path makes the direct edge redundant.
        paths = [left, right, edge(A, D), edge(D, B)]
        self.assertEqual(
            investigate(A, paths, data, 0, ans), {f"{A}/{C}/2020-01-01": "2023-04-02"}
        )

    def test_evidence_has_to_be_observed(self):
        v = world(self.s, dict(self.plan, page_size=2), True)
        r = Reader(self.s, v)
        log = self.path / "zero"
        m = Meter(self.g, v, log, reader=r)
        for q in (
            "start",
            "company " + A,
            "document X",
            "document Y",
            "document P",
            "document Q",
        ):
            m.response(q)
        answer = independent(r)
        result = grade(self.s, v, answer, log, answer)
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"]["coverage"])
        self.assertTrue(result["checks"]["verdict"])

    def extra(self, records):
        with sqlite3.connect(self.path / "acts") as d:
            for row in records:
                code = row.pop("row")
                kind = row.pop("kind")
                for no in row.get("companies", [row.get("company")]):
                    d.execute("insert into party values(?,?)", (code, no))
                d.execute(
                    "insert into data values(?,?,?,?)",
                    (code, kind, "H", json.dumps(row)),
                )
        self.s.ledger.cache_clear()

    def test_other_grant_recipient(self):
        self.extra([grant(B, "Z")])
        base = Reader(self.s, world(self.s, dict(self.plan, page_size=8), False))
        self.assertNotIn(D, base.ask("search", "G23:WTEST")["items"])
        w = world(
            self.s, dict(self.plan, change={"assign": "Z", "to": D}, page_size=8), True
        )
        r = Reader(self.s, w)
        self.assertEqual(r.ask("document", "Z")["company"], D)
        self.assertIn(D, r.ask("search", "G23:WTEST")["items"])
        self.assertNotIn(D, base.ask("search", "G23:WTEST")["items"])
        self.assertEqual(
            [row["row"] for row in r.ask("index", "G23:" + D)["items"]], ["Z"]
        )
        self.assertEqual(
            [row["row"] for row in r.ask("index", "G23:" + B)["items"]], ["X"]
        )

    def test_full_process_reassignment(self):
        self.extra([procurement("bid", [B, C], "L"), procurement("award", [B], "M")])
        change = {"process": "abc", "old": B, "to": D}
        v = world(self.s, dict(self.plan, change=change, page_size=8), True)
        r = Reader(self.s, v)
        self.assertEqual(r.ask("document", "L")["companies"], [D, C])
        self.assertEqual(r.ask("document", "M")["companies"], [D])
        self.assertEqual(
            [x["row"] for x in r.ask("index", "F:" + D)["items"]], ["L", "M"]
        )
        self.assertNotIn(B, r.ask("search", "F:WTEST")["items"])
        self.assertEqual(r.ask("search", "F:WTEST")["items"], [C, D])
        self.assertEqual(
            next(x for x in r.ledger(C) if x["row"] == "L")["companies"], [D, C]
        )
        with self.assertRaises(Infeasible):
            world(self.s, dict(self.plan, change=dict(change, to=C)), True)
