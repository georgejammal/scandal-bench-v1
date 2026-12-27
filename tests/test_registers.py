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

    def test_paged_open_search_hides_absence(self):
        p = dict(self.plan, page_size=4, open_search=True)
        r = Reader(self.s, world(self.s, p, True))
        self.assertEqual(r.ask("start")["bounds"]["G23"], ["2023-04-01"] * 2)
        self.assertNotIn("G22", r.ask("start")["bounds"])
        self.assertEqual(r.ask("company", A)["facets"]["WTEST"], [1] * 6)
        self.assertEqual(r.ask("search", "G23:WTEST")["items"], [B, C])
        self.assertEqual(r.ask("search", "G22:WTEST")["items"], [])
        r = Reader(self.s, world(self.s, dict(p, page_size=1), False))
        self.assertEqual(r.ask("company", A)["facets"]["WTEST"], [1, 2, 1, 1, 2, 1])
        self.assertRaises(
            Infeasible, world, self.s, dict(self.plan, open_search=True), False
        )

    def test_open_proof_skips_empty_searches(self):
        with sqlite3.connect(self.path / "acts") as d:
            d.execute("DELETE FROM data WHERE kind='project'")
        p = dict(self.plan, limit=0, page_size=4, open_search=True)
        for i, arm in enumerate(certify(self.s, p)):
            v = arm["view"]
            reader = Reader(self.s, v)
            log = self.path / str(i)
            meter = Meter(self.g, v, log, reader=reader)
            meter.response("start")
            meter.response("company " + A)
            for row in arm["truth"]["records"]:
                meter.response("document " + row)
            report = grade(self.s, v, arm["truth"], log, arm["truth"])
            self.assertTrue(report["passed"])
            self.assertNotIn("coverage", report)
            log = self.path / ("bad" + str(i))
            meter = Meter(self.g, v, log, reader=reader)
            meter.response("start")
            self.assertEqual(
                grade(self.s, v, arm["truth"], log, arm["truth"])["checks"]["evidence"],
                i == 0,
            )

    def test_open_reference_prunes_late_joiners(self):
        p = dict(self.plan, page_size=1, open_search=True)
        for plant in (False, True):
            r = Reader(self.s, world(self.s, p, plant))
            calls = []

            def send(cmd, calls=calls, r=r):
                calls.append(cmd)
                return {"result": r.ask(*cmd.split(" ", 1))}

            self.assertEqual(solve(send), independent(r))
            self.assertEqual(("index G23:" + C) in calls, plant)
            self.assertFalse(any("G22:" in cmd for cmd in calls))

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

    def test_complete_archive_import(self):
        import gzip
        from zipfile import ZipFile

        from scandalgen.registers.load import make

        with ZipFile(self.path / "projects.xlsx", "w") as z:
            z.writestr(
                "xl/sharedStrings.xml",
                "<sst><si><t>CRN</t></si><si><t>Award Offered</t></si><si><t>Actual Spend</t></si></sst>",
            )
            x = '<row><c r="M1" t="s"><v>0</v></c><c r="P1" t="s"><v>1</v></c><c r="R1" t="s"><v>2</v></c></row>'
            for i, name in enumerate(["Test " + A, "unmatched"], 2):
                raw = {
                    "A": "comp",
                    "F": "101",
                    "M": A,
                    "K": name,
                    "P": "17.02",
                    "N": "43952",
                }
                x += (
                    "<row>"
                    + "".join(f'<c r="{k}{i}"><v>{t}</v></c>' for k, t in raw.items())
                    + "</row>"
                )
            z.writestr("xl/worksheets/sheet1.xml", "<sheet>" + x + "</sheet>")
        for f in ["grants", "2021-to-2022", "2022-to-2023", "2023-to-2024"]:
            with ZipFile(self.path / (f + ".ods"), "w") as z:
                cells = [
                    "360G-ID",
                    "title",
                    "",
                    "GBP",
                    "-25.13",
                    "prg",
                    "title",
                    "2021-04-01",
                    "GB-COH-" + B,
                    "Test " + B,
                ] + ["x"] * 10
                body = "".join("<cell>" + x + "</cell>" for x in cells)
                z.writestr(
                    "content.xml",
                    '<sheet xmlns:t="urn:oasis:names:tc:opendocument:xmlns:table:1.0" t:name="#Awards"><table-row>'
                    + body
                    + "</table-row></sheet>",
                )
        party = {
            "id": "p",
            "name": "Test " + D,
            "identifier": {"scheme": "GB-COH", "id": D},
        }
        item = {
            "id": "1",
            "suppliers": [{"id": "p"}],
            "value": {"currency": "GBP", "amount": 12.54},
        }
        proc = {
            "ocid": "oc",
            "parties": [party],
            "awards": [item, dict(item, suppliers=[{"id": "p"}, {"id": "unlinked"}])],
            "bids": {"details": [{"tenderers": [{"id": "p"}]}]},
        }
        with gzip.open(self.path / "fts.jsonl.gz", "wt") as f:
            f.write(json.dumps(proc) + "\n")
        path = self.path / "new"
        meta = make(self.g, self.path, path)
        self.assertEqual(meta["counts"]["grant"], 4)
        self.assertEqual(meta["counts"]["award"], 1)
        self.assertEqual(meta["counts"]["project"], 1)
        self.assertEqual(meta["counts"]["bid"], 1)
        other = Source(self.g, path)
        self.addCleanup(other.close)
        self.assertEqual(len(other.ledger(D)), 2)
        self.assertEqual({r["fy"] for r in other.ledger(B)}, {2021, 2022, 2023, 2024})
        self.assertEqual(other.ledger(A)[0]["offered"], 1702)
        self.assertEqual(other.ledger(B)[0]["pence"], -2513)
        with self.assertRaises(Infeasible):
            make(self.g, self.path, path)

    def test_restarting_and_replaying(self):
        import sys
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        from scandalgen.investigation.pack import write
        from scandalgen.registers.__main__ import main

        with sqlite3.connect(self.path / "acts") as db:
            db.execute("DELETE FROM data WHERE kind='project'")
        self.s.ledger.cache_clear()
        p = self.path / "plans.json"
        write(p, [dict(self.plan, limit=0, page_size=8)])
        cli = [
            "registers",
            "--db",
            str(self.g.path),
            "--records",
            str(self.path / "acts"),
        ]

        def run(*args):
            with (
                patch.object(sys, "argv", cli + list(map(str, args))),
                redirect_stdout(StringIO()),
            ):
                return main()

        self.assertEqual(run("build", p, self.path / "series"), 0)
        folder = self.path / "series" / "1" / "plant"
        case = json.loads((folder / "private.json").read_text())
        v = case["view"]
        m = Meter(self.g, v, folder / "receipts.sqlite", reader=Reader(self.s, v))
        self.assertIn("error", m.response("index *"))
        m = Meter(self.g, v, folder / "receipts.sqlite", reader=Reader(self.s, v))
        answer = solve(m.response)
        self.assertEqual(
            answer["delays"],
            {f"{A}/{B}/2020-01-01": "2023-04-02", f"{A}/{C}/2023-03-01": "2023-04-02"},
        )
        write(self.path / "answer.json", answer)
        report = self.path / "result.json"
        self.assertEqual(run("grade", folder, self.path / "answer.json", report), 0)
        self.assertEqual(json.loads(report.read_text())["trace"]["errors"], 1)
        self.assertEqual(run("client", self.path), 0)
        with self.assertRaises(Infeasible):
            run("serve", folder, folder)


class Crosschecks(unittest.TestCase):
    def test_joint_lots_expired_grants_and_competitions(self):
        rows = [
            procurement("bid", [B, C], "1"),
            procurement("bid", [C, D], "2"),
            procurement("bid", [A], "3"),
            dict(procurement("bid", [D], "4"), status="withdrawn"),
            dict(procurement("bid", [D], "5"), lots=["09"]),
            procurement("award", [B, C], "6"),
            procurement("award", [D], "7"),
            dict(procurement("award", [A], "8"), status="revoked"),
            dict(procurement("award", [A], "9"), date="2027-01-01"),
            dict(project(B, "10", "s"), lead="No"),
            project(C, "11", "s"),
            project(A, "12", "x"),
            dict(project(B, "13", "s"), status="Draft"),
            grant(B, "14"),
            grant(B, "15", -201),
            grant(A, "16"),
            dict(grant(D, "17"), date=None),
        ]
        links = {A: [edge(A, n) for n in (B, C, D)]}
        result = oracle(A, 1, links, rows)
        self.assertEqual(result["pairs"]["partner"], [[B, C]])
        self.assertEqual(result["pairs"]["seat"], [[B, C], [B, D], [C, D]])
        self.assertEqual(result["pairs"]["bid"], [[A, B], [A, C], [A, D]])
        self.assertEqual(result["pairs"]["grant"], [])
        self.assertEqual(result["pairs"]["lead"], [[A, C]])
        events = [
            (n, r)
            for r in rows
            if (t := observed(r)) and "2021-04-01" <= t < "2026-12-23"
            for n in r.get("companies", [r.get("company")])
        ]
        self.assertEqual(conflicts(events, 1), result)

    def test_alternate_paths_and_expirations(self):
        from scandalgen.registers.sensitivity import investigate, verify
        from scandalgen.registers.solve import walk

        bad = dict(edge(A, C), rights=["ownership-of-shares-25-to-50-percent"])
        links = {
            A: [
                edge(A, B),
                bad,
                edge(A, D),
                edge(A, C, None),
                edge(A, C, "2020-01-01", "2020-12-12"),
            ],
            B: [edge(B, C)],
            C: [edge(C, A)],
            D: [edge(D, C, "2023-01-01")],
        }

        def read(cmd):
            _, n = cmd.split()
            return {"items": links[n], "next": None}

        periods, _ = walk(read, A)
        self.assertEqual(set(periods), {A, B, C, D})
        rows = [grant(C, "x"), grant(A, "y")]
        a = oracle(A, 0, links, rows)
        self.assertEqual(a["minimum"], 1)
        self.assertEqual(verify(A, links, rows, 0, a), {})
        self.assertEqual(
            investigate(
                A,
                [e for edges in links.values() for e in edges],
                [(r["company"], r) for r in rows],
                0,
                a,
            ),
            {},
        )

    def test_credit_disappears_earlier_than_amount(self):
        from scandalgen.registers.sensitivity import investigate, verify

        links = {A: [edge(A, B), edge(A, C)]}
        rows = [
            grant(A, "1"),
            dict(grant(B, "2"), date="2023-07-02"),
            dict(grant(B, "3", -220), date="2023-07-01"),
            grant(C, "4"),
        ]
        a = oracle(A, 0, links, rows)
        self.assertEqual(a["minimum"], 1)
        self.assertEqual(a["pairs"]["grant"], [[A, C]])
        delayed = {A: [edge(A, B, "2023-07-02"), edge(A, C)]}
        self.assertEqual(oracle(A, 0, delayed, rows)["minimum"], 2)
        b = verify(A, links, rows, 0, a)
        self.assertEqual(
            b, investigate(A, links[A], [(r["company"], r) for r in rows], 0, a)
        )
        self.assertEqual(b, {f"{A}/{C}/2020-01-01": "2023-04-02"})
