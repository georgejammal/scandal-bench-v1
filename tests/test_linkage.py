"""Adversarial checks of implicit joins, admissible plans, streaming and certificates."""

import contextlib
import io
import itertools
import json
import random
import sqlite3
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.discovery.build import ARMS, generate
from scandalgen.discovery.desk import Desk
from scandalgen.discovery.readback import recover
from scandalgen.investigation.pack import load_json, write
from scandalgen.linkage import harness
from scandalgen.linkage.__main__ import main
from scandalgen.linkage.desk import Meter, Reader, client
from scandalgen.linkage.project import project, translate
from scandalgen.linkage.proof import certify, grade
from scandalgen.linkage.reconcile import candidates, cover, investigate, locate, unique
from scandalgen.support import encode

N = "01069525"
DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"


class Combinatorics(unittest.TestCase):
    def test_overlap_defeats_frequency_with_and_without_recounting(self):
        from scandalgen.linkage.project import routes
        from scandalgen.linkage.reconcile import heuristic_cost

        r = random.Random(933)
        costs = [0] * 4
        for _ in range(100):
            units = list(range(18))
            r.shuffle(units)
            edges = routes(r, units, 58)
            self.assertEqual(len(edges), 58)
            self.assertTrue(all(a != b for a, b in edges))
            for i, cost in enumerate(
                (
                    len(cover(edges)),
                    heuristic_cost(edges),
                    heuristic_cost(edges, dynamic=True),
                    heuristic_cost(edges, dynamic=True, distinct=True),
                )
            ):
                costs[i] += cost
        self.assertGreater(min(costs[1:]), costs[0] + 180)

    def test_weekly_receipt_search_against_enumeration(self):
        from scandalgen.linkage.clearance import plan, worlds

        r = random.Random(91)
        for n in range(1, 8):
            groups = [
                [
                    {
                        "code": f"{i}-{j}",
                        "charge": r.randint(1, 6),
                        "deposit": r.randint(1, 5),
                    }
                    for j in range(3)
                ]
                for i in range(n)
            ]
            for _ in range(4):
                a = r.randint(n, 6 * n)
                b = r.randint(n, 5 * n)
                valid = {
                    tuple(e["code"] for e in row)
                    for row in itertools.product(*groups)
                    if sum(e["charge"] for e in row) == a
                    and sum(e["deposit"] for e in row) == b
                }
                self.assertEqual(
                    set(
                        worlds({"lots": groups, "charge_total": a, "deposit_total": b})
                    ),
                    valid,
                )
        with self.assertRaises(Infeasible):
            plan([])

    def test_match_against_all_permutations(self):
        r = random.Random(913)
        for n in range(1, 7):
            for _ in range(60):
                d = {i: {j for j in range(n) if r.randrange(2)} for i in range(n)}
                possible = [
                    p
                    for p in itertools.permutations(range(n))
                    if all(x in d[j] for j, x in enumerate(p))
                ]
                if len(possible) == 1:
                    self.assertEqual(unique(d), dict(enumerate(possible[0])))
                else:
                    with self.assertRaises(Infeasible):
                        unique(d)

    def test_cover_against_subsets(self):
        r = random.Random(134)
        for n in range(2, 10):
            for _ in range(30):
                edges = [r.sample(range(n), 2) for _ in range(r.randrange(20))]
                answer = cover(edges)
                self.assertTrue(all(set(answer).intersection(e) for e in edges))
                self.assertFalse(
                    any(
                        all(set(s).intersection(e) for e in edges)
                        for s in itertools.combinations(
                            range(n), max(0, len(answer) - 1)
                        )
                    )
                    and answer
                )

    def test_inclusive_dates_reserve_punctuation_and_pence(self):
        book = [
            {
                "invoices": [["item", 100]],
                "service": "2024-02-28",
                "packet": "p",
                "account": N,
            }
        ]
        notices = [
            {
                "payer": "indU-stri.a",
                "posted": "2024-03-01",
                "slip": str(x),
                "net_pence": x,
            }
            for x in (9199, 9200, 10000, 10001)
        ]
        notices += [
            dict(notices[1], posted=d, slip=d) for d in ("2024-03-02", "2024-02-27")
        ]
        notices.append(dict(notices[1], payer="INDUSTRY", slip="wrong"))
        self.assertEqual(
            candidates(book, notices, lambda n: {"name": "i.NDUSTRIAL UK"}),
            {"p": {"9200", "10000"}},
        )


class Linkage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.db = cls.root / "g.sqlite"
        cls.graph = create(cls.db, DATA)
        cls.cases = generate(cls.graph, N, span=3, seed=7)
        cls.case = cls.cases["misstatement"]
        cls.view, cls.key, cls.stats = harness.check(cls.cases, 7, "misstatement")
        cls.packets, cls.links, _, _ = investigate(Reader(cls.graph, cls.view).ask)

    def test_roundtrip_all_controls_multiple_calendars(self):
        for seed in (24, 88, 239):
            controls = []
            for arm in ARMS:
                case = self.cases[arm]
                view, links = project(case, seed)
                p, found, pages, stats = investigate(Reader(self.graph, view).ask)
                original, _, _ = recover(Desk(self.graph, case.public()).ask)
                self.assertEqual(
                    (p, found, pages),
                    (translate(original, case.records), links, case.pages),
                )
                self.assertGreater(stats["wrong_first"], 0)
                self.assertNotIn("D:", encode(view))
                self.assertNotIn('"verdict"', encode(view["tray"]))
                controls.append((stats, links, view["book"], view["advice"]))
                if seed == 24:
                    key = certify(p, found)
                    self.assertEqual(key["verdict"], arm)
                    self.assertTrue(grade(p, key, key)["passed"])
            self.assertEqual(controls[0], controls[1])
            self.assertEqual(controls[1], controls[2])

    def test_unordered_sources(self):
        view = deepcopy(self.view)
        for name in ("advice", "book", "tray", "filing"):
            for page in view[name].values():
                page.reverse()
                if name == "tray":
                    for log in page:
                        log["handovers"].reverse()
                if name == "filing":
                    for row in page:
                        row["journals"].reverse()
        p, items, _, _ = investigate(Reader(self.graph, view).ask)
        self.assertEqual((p, items), (self.packets, self.links))

    def test_never_release_an_ambiguous_calendar(self):
        with (
            patch(
                "scandalgen.linkage.project.unique", side_effect=ValueError("ambiguous")
            ),
            self.assertRaisesRegex(ValueError, "unique service calendar"),
        ):
            project(self.case, 19)

    def test_exhaust_all_confirmation_paths(self):
        from collections import Counter

        from scandalgen.linkage.clearance import confirm, worlds

        for manifest in self.view["manifest"].values():
            choices = worlds(manifest)
            self.assertGreater(len(choices), 1)
            from scandalgen.linkage.clearance import plan

            depth, tree = plan(choices)
            maximum = 0
            for outcome in choices:
                node = tree
                steps = 0
                while isinstance(node, dict):
                    question, (yes, no) = next(iter(node.items()))
                    node = yes if question in outcome else no
                    steps += 1
                maximum = max(maximum, steps)
                self.assertEqual(node, outcome)
            self.assertEqual(maximum, depth)
            self.assertEqual(
                confirm(
                    lambda op, code, target=choices[0]: code in target,
                    manifest,
                    Counter(),
                ),
                choices[0],
            )
        self.assertTrue(
            all(
                "journals" not in log
                for page in self.view["tray"].values()
                for log in page
            )
        )
        self.assertTrue(all(len(row) == 5 for row in self.links.values()))

    def test_confirmation_limit_persists_and_misses_count(self):
        v = dict(self.view, start=dict(self.view["start"], confirmation_budget=2))
        path = self.root / "limits.sqlite"
        meter = Meter(self.graph, v, path)
        confirmed = next(k for k, v in v["confirm"].items() if v)
        self.assertEqual(meter.response("confirm *")["confirmations_left"], 1)
        self.assertTrue(meter.response("confirm " + confirmed)["result"])
        second = Meter(self.graph, v, path)
        self.assertIn("error", second.response("confirm " + confirmed))
        response = second.response("filing " + confirmed)
        self.assertEqual(response["remaining"], v["start"]["budget"] - 4)
        self.assertEqual(response["confirmations_left"], 0)
        self.assertIn("result", response)

    def test_broken_history(self):
        log = deepcopy(next(items[0] for items in self.view["tray"].values() if items))
        log["journals"] = []
        with self.assertRaises(Infeasible):
            locate(log, lambda _: [0, 0])

    def test_silent_drop_and_extra_slip_rejected(self):
        v = deepcopy(self.view)
        page = next(iter(v["advice"].values()))
        page.append(dict(page[0], slip="not-an-advice", net_pence=0))
        with self.assertRaises(Infeasible):
            investigate(Reader(self.graph, v).ask)
        page.pop()
        page.pop()
        with self.assertRaises(Infeasible):
            investigate(Reader(self.graph, v).ask)

    def test_certificate_attacks(self):
        for field, bad in (
            ("crossed", [1]),
            ("crossed", ["missing"]),
            ("crossed", ["duplicate"] * 2),
            ("crossed", []),
            ("gbp", True),
            ("proof", []),
            ("withdraw", []),
        ):
            changed = deepcopy(self.key)
            changed["original"][field] = bad
            self.assertFalse(grade(self.packets, self.key, changed)["passed"])
        for obj in (
            None,
            {},
            dict(self.key, extra="guess"),
            dict(self.key, revised=[]),
        ):
            self.assertFalse(grade(self.packets, self.key, obj)["passed"])
        changed = deepcopy(self.key)
        next(iter(changed["links"].values())).reverse()
        report = grade(self.packets, self.key, changed)
        self.assertFalse(report["passed"])
        self.assertEqual([k for k, v in report["checks"].items() if not v], ["links"])
        changed = deepcopy(self.key)
        changed["original"]["withdraw"] = [
            row[0] for row in next(iter(self.packets.values()))["invoices"][:2]
        ]
        self.assertFalse(
            grade(self.packets, self.key, changed)["checks"]["original_witness"]
        )

    def test_concurrent_clients_durable_charge(self):
        path = self.root / "meter.sqlite"
        v = dict(self.view, start=dict(self.view["start"], budget=16))
        a, b = Meter(self.graph, v, path), Meter(self.graph, v, path)
        with ThreadPoolExecutor(max_workers=8) as pool:
            out = list(pool.map(lambda i: [a, b][i % 2].response("start"), range(48)))
        self.assertEqual(
            sorted(x["remaining"] for x in out if "result" in x), list(range(16))
        )
        self.assertEqual(
            Meter(self.graph, v, path).response("start")["error"], "budget exhausted"
        )
        with self.assertRaises(Infeasible):
            Meter(self.graph, self.view, path)
        with contextlib.closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM calls").fetchone(), (16,))

    def test_native_stream_one_shot_and_errors_share_budget(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            work = Path(tmp)
            bad = [
                "read D:" + "0" * 20,
                "terms *",
                "company 0106%",
                "tray */*",
                "book ????",
                "advice ../reader.json",
                "start ",
                "export",
                "company " + N + " ",
                "grade",
                "",
                "a" * 180,
                "terms control extra",
                "company 00000000",
            ]
            v = dict(self.view, start=dict(self.view["start"], budget=len(bad) + 2))
            with client(self.graph, v, work, self.root / "reads.sqlite") as request:
                self.assertEqual(request("start")["remaining"], len(bad) + 1)
                for m, cmd in enumerate(bad):
                    receipt = request(cmd)
                    self.assertIn("error", receipt)
                    self.assertEqual(receipt["remaining"], len(bad) - m)
                reply = json.loads(
                    subprocess.check_output(["./docket", "company", N], cwd=work)
                )
                self.assertEqual(reply["remaining"], 0)
                self.assertEqual(reply["result"]["number"], N)
                self.assertEqual(request("start")["error"], "budget exhausted")

    def test_release_gate_and_crawlers(self):
        self.assertFalse(harness.strong(self.stats))
        self.assertEqual(self.stats["bfs_references"], 0)
        with (
            patch.object(harness.source, "qualifies", side_effect=[False, True]),
            patch.object(harness, "generate", return_value=self.cases),
            patch.object(harness, "strong", side_effect=[False, True, True, False]),
            self.assertRaisesRegex(ValueError, "no qualifying"),
        ):
            harness.seal(
                self.graph, self.root / "rejected", N, challenge=True, attempts=3
            )
        self.assertFalse((self.root / "rejected").exists())
        from examples import release_linkage

        with (
            patch.object(release_linkage, "Graph") as graph,
            patch.object(release_linkage, "code_check", side_effect=ValueError("gate")),
        ):
            with self.assertRaisesRegex(ValueError, "gate"):
                release_linkage.release(None)
            graph.assert_not_called()

    def test_cli_grade_replay_protection(self):
        folder = self.root / "sealed"
        work = self.root / "workspace"
        work.mkdir()

        def run(*args):
            with contextlib.redirect_stdout(io.StringIO()):
                return main(["--db", str(self.db), *map(str, args)])

        self.assertEqual(run("client", work), 0)
        with self.assertRaises(Infeasible):
            run("client", work)
        self.assertEqual(
            run("build", N, folder, "--seed", 7, "--variant", "insufficient"), 0
        )
        with self.assertRaises(Infeasible):
            run("serve", folder, folder)
        with patch(
            "socketserver.BaseServer.serve_forever", side_effect=KeyboardInterrupt
        ):
            self.assertEqual(run("serve", folder, work), 0)
        self.assertFalse((work / "desk.sock").exists())
        from examples.audit_linkage import audit

        meter = Meter(
            self.graph, load_json(folder / "reader.json"), folder / "receipts.sqlite"
        )
        for cmd in ("start", "terms linkage", "terms linkage", "invalid"):
            meter.response(cmd)
        report = audit(self.graph, folder)
        self.assertEqual(report["charged"], 4)
        self.assertEqual(report["distinct_hits"], {"terms": 1, "start": 1})
        self.assertEqual(report["calls"]["miss"], 1)
        self.assertEqual(report["weeks_resolved"], 0)
        from collections import Counter

        from scandalgen.linkage.clearance import journals

        week = next(iter(meter.reader.view["manifest"]))
        journals(
            lambda op, key: meter.response(op + " " + key)["result"], week, Counter()
        )
        evidence = audit(self.graph, folder)
        self.assertEqual(evidence["weeks_resolved"], 1)
        self.assertEqual(evidence["superseded_opened"], 0)
        self.assertGreater(evidence["accepted_opened"], 0)
        with contextlib.closing(sqlite3.connect(folder / "receipts.sqlite")) as db, db:
            db.execute("UPDATE calls SET reply='broken' WHERE seq=2")
        with self.assertRaisesRegex(Infeasible, "receipt mismatch"):
            audit(self.graph, folder)
        answer = load_json(folder / "private.json")["key"]
        write(work / "answer.json", answer)
        self.assertEqual(
            run(
                "grade", folder, work / "answer.json", "--save", folder / "result.json"
            ),
            0,
        )
        self.assertTrue(load_json(folder / "result.json")["passed"])
        write(work / "bad.json", {})
        self.assertEqual(run("grade", folder, work / "bad.json"), 1)
        with self.assertRaises(Infeasible):
            run("build", N, folder)
        (folder / "reader.json").write_text("{}")
        with self.assertRaises(Infeasible):
            run("grade", folder, work / "answer.json")
