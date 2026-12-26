"""End-to-end controls on a mock registry. Scenario tuples never create firms."""

import csv
import io
import json
import unittest
import zipfile
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from examples.dossier_shortcuts import compare
from scandalgen.dossier.__main__ import main
from scandalgen.dossier.context import Context, ref, stats
from scandalgen.dossier.harness import judge, seal, verify_view
from scandalgen.dossier.overlay import InvestigationGraph, delta
from scandalgen.dossier.recovery import cast, solve, variants
from scandalgen.linkage.desk import Meter
from scandalgen.support import Infeasible
from tests.test_dossier_context import OCID, registration, release, stub


def setup(seed):
    graph = stub()
    ids = ["ZZ012345", "ZZ012346", "ZZ012347"]
    names = ["Supplier X Limited", "Test role B", "Test role C"]

    def resolve(n):
        i = ids.index(n) if n in ids else 0
        return {
            "name": names[i],
            "number": ids[i],
            "status": "Active",
            "industry": ["38110", "38320", "46770"][i],
            "incorporated": "01/01/2010",
        }

    graph.resolve.side_effect = resolve
    graph.edges.return_value = [
        {
            "from": "C:" + ids[0],
            "to": "C:" + ids[1],
            "kind": "corporate_psc",
            "since": "2021-01-01",
            "ended": "",
            "origin": "mock",
            "rights": "voting-rights-75-to-100-percent",
        }
    ]
    plan = {
        "ids": [str(n) for n in range(10)],
        "sites": list("WXYZ"),
        "affiliate": ids[1],
        "reseller": ids[2],
        "seed": seed,
        "close": "2026-12-31",
    }
    ctx = Context(graph, plan["close"])
    r = release()
    r["contracts"] = [{"id": "1", "awardID": "1", "dateSigned": "2024-10-15"}]
    ctx.release(OCID, r)
    for i, uid in enumerate(plan["ids"]):
        ctx.payment(
            {
                "id": uid,
                "paid": ["2026-07-09", "2026-08-07", "2026-09-12"][i % 3],
                "published": "2026-11-30",
                "buyer": "Public test role",
                "contract": "2025/S 000-123456",
                "ocid": OCID,
            }
        )
        ctx.company(ref("payment", uid), ids[0], names[0])
    for site, day in zip(
        plan["sites"],
        ["2026-07-19", "2025-08-12", "2026-10-12", "2019-01-02"],
        strict=True,
    ):
        ctx.registration({**registration(site, day), "issuedDate": "2018-01-02"})
    return graph, ctx.finish(), plan


class TestEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g, cls.c, cls.p = setup(3)
        cls.cases = variants(cls.g, cls.c, cls.p)

    def test_control_marginals(self):
        common = self.cases["consistent"][0]

        def signature(view):
            return sorted(
                (code, t["recourse"], t["amount"])
                for code, batch in view["advice"].items()
                for t in batch
            )

        for label, (view, answer, required) in self.cases.items():
            self.assertEqual(answer["verdict"], label)
            self.assertEqual(len(required), 48)
            self.assertEqual(signature(common), signature(view))
            for op in set(common) - {"advice"}:
                self.assertEqual(common[op], view[op])
            self.assertEqual(compare(self.g, view)["full"], answer)
            self.assertLessEqual(answer["max_pence"], answer["gross_pence"])
            self.assertEqual(sum(len(b["claims"]) for b in view["book"].values()), 120)
            self.assertFalse(any("answer" in b for b in view["book"].values()))

    def test_release_day_for_selection_and_replay(self):
        from examples.dossier_candidates import group

        ctx = deepcopy(self.c)
        for node in ctx["nodes"].values():
            if node["kind"] == "payment":
                node["pence"] = 5000
            if node["kind"] == "release":
                release_record = node
        release_record["date"] = "2026-12-01T00:25:00+01:00"
        self.assertEqual(len(group(ctx, "ZZ012345")), 10)
        self.assertEqual(
            variants(self.g, ctx, self.p)["consistent"][1], self.cases["consistent"][1]
        )
        release_record["date"] = "2026-11-30T23:55:00-03:00"
        with self.assertRaisesRegex(Infeasible, "ten-payment"):
            group(ctx, "ZZ012345")
        with self.assertRaisesRegex(Infeasible, "noncontemporaneous"):
            variants(self.g, ctx, self.p)

    def test_bad_anchors(self):
        for replacement in [
            {"ids": ["1"] * 10},
            {"affiliate": self.p["reseller"]},
            {"sites": ["W"] * 4},
            {"close": "2022-01-01"},
        ]:
            with self.assertRaises(Infeasible):
                cast(self.g, self.c, {**self.p, **replacement})
        partial = deepcopy(self.c)
        partial["links"] = [
            r for r in partial["links"] if r[1] != "supplier_registration"
        ]
        with self.assertRaises(Infeasible):
            cast(self.g, partial, self.p)
        with self.assertRaises(Infeasible):
            variants(
                self.g,
                {
                    **self.c,
                    "links": [r for r in self.c["links"] if r[1] != "cites_notice"],
                },
                self.p,
            )

    def test_formal_overlay(self):
        v, _, _ = self.cases["misstatement"]
        patch = delta(v)
        self.assertEqual(len(patch["nodes"]), 310)
        self.assertEqual(len(patch["edges"]), 960)
        materialized = InvestigationGraph(self.g, self.c, patch)
        self.assertFalse(any(i.startswith("C:") for i in materialized.extra))
        self.assertEqual(
            sum(x["kind"] == "candidate_application" for x in patch["edges"]), 200
        )
        book = "book:" + v["start"]["books"][0]
        self.assertEqual(materialized.node(book)["data"]["kind"], "sales_register")
        self.assertGreaterEqual(len(list(materialized.edges(book))), 15)
        supplier = "C:" + v["start"]["seller"]
        self.assertTrue(
            any(e["kind"] == "corporate_psc" for e in materialized.edges(supplier))
        )
        self.g.node.return_value = {"id": supplier}
        self.assertEqual(materialized.node(supplier)["id"], supplier)
        patch["nodes"]["C:madeup"] = {"kind": "company", "simulation": True}
        with self.assertRaises(Infeasible):
            InvestigationGraph(self.g, self.c, patch)

    def test_site_name_is_never_identity(self):
        ctx = Context(self.g, self.p["close"])
        ctx.registration({**registration(), "holder": {"name": "Supplier X Limited"}})
        self.assertEqual(stats(ctx.finish())["edges"]["name_lead_only"], 1)
        self.assertTrue(all(k != "registered_as" for a, k, b in ctx.links))

    def test_no_outcome_without_evidence(self):
        view, answer, _ = self.cases["misstatement"]
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "trace.sqlite"
            m = Meter(self.g, view, log)
            self.assertIn("error", m.response("filing *"))
            self.assertFalse(judge(self.g, view, log, answer)["passed"])
            actual, needed = solve(lambda cmd: m.response(cmd)["result"])
            self.assertEqual(actual, answer)
            self.assertTrue(judge(self.g, view, log, actual)["passed"])
            self.assertFalse(
                judge(
                    self.g,
                    view,
                    log,
                    {**actual, "min_pence": float(actual["min_pence"])},
                )["passed"]
            )
            self.assertFalse(judge(self.g, view, log, {**actual, "extra": 1})["passed"])
            self.assertFalse(judge(self.g, view, log, [])["passed"])
            for _ in range(64 - len(needed) - 1):
                m.response("book *")
            self.assertEqual(
                Meter(self.g, view, log).response("start")["error"], "budget exhausted"
            )

    def test_seed_search_keeps_the_case_and_checks_fixed(self):
        plan = {**self.p, "seed": 2}
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "trial"
            for count in (True, 0, -1):
                with self.assertRaisesRegex(Infeasible, "attempt count"):
                    seal(self.g, self.c, plan, p, attempts=count)
            with self.assertRaisesRegex(Infeasible, "integer seed"):
                seal(self.g, self.c, {**plan, "seed": False}, p)
            with self.assertRaisesRegex(Infeasible, "common separation"):
                seal(self.g, self.c, plan, p)
            self.assertFalse(p.exists())
            with patch(
                "scandalgen.dossier.harness._generate",
                side_effect=Infeasible("bad input"),
            ) as generate:
                with self.assertRaisesRegex(Infeasible, "bad input"):
                    seal(self.g, self.c, plan, p, attempts=5)
                generate.assert_called_once()
            with patch(
                "scandalgen.dossier.harness.verify", side_effect=Infeasible("bad proof")
            ) as verify:
                with self.assertRaisesRegex(Infeasible, "bad proof"):
                    seal(self.g, self.c, plan, p, attempts=5)
                verify.assert_called_once()
            self.assertFalse(p.exists())
            reports = seal(self.g, self.c, plan, p, attempts=3)
            self.assertTrue(all(r["passed"] for r in reports.values()))
            self.assertEqual(json.loads((p / "plan.json").read_text()), self.p)
            log = json.loads((p / "selection.json").read_text())
            self.assertEqual(log["selected_seed"], 3)
            self.assertEqual([r["seed"] for r in log["rejected"]], [2])
            self.assertEqual(plan["seed"], 2)
            self.assertEqual(
                verify_view(self.g, p / "misstatement")["start"],
                self.cases["misstatement"][0]["start"],
            )
            with self.assertRaisesRegex(Infeasible, "new output"):
                seal(self.g, self.c, plan, p)

    def test_native_triplet_and_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "trial"
            reports = seal(self.g, self.c, self.p, p)
            self.assertTrue(all(r["passed"] for r in reports.values()))
            case = p / "consistent"
            view = verify_view(self.g, case)
            m = Meter(self.g, view, case / "receipts.sqlite")
            answer, _ = solve(lambda cmd: m.response(cmd)["result"])
            f = root / "answer.json"
            f.write_text(json.dumps(answer))
            with (
                patch("scandalgen.dossier.__main__.Graph", return_value=self.g),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(
                    main(
                        [
                            "grade",
                            str(case),
                            str(f),
                            "--save",
                            str(root / "result.json"),
                        ]
                    ),
                    0,
                )
                self.assertEqual(main(["client", str(root)]), 0)
                with self.assertRaises(Infeasible):
                    main(["serve", str(case), str(p)])
                with patch("scandalgen.dossier.__main__.server") as server:
                    server.return_value.__enter__.return_value.serve_forever.side_effect = KeyboardInterrupt
                    self.assertEqual(main(["serve", str(case), str(root / "work")]), 0)
                with patch("scandalgen.dossier.__main__.build", return_value=self.c):
                    self.assertEqual(
                        main(["inspect", str(root), str(p / "plan.json")]), 0
                    )
                    with patch(
                        "scandalgen.dossier.__main__.seal", return_value=reports
                    ):
                        self.assertEqual(
                            main(
                                [
                                    "build",
                                    str(root),
                                    str(p / "plan.json"),
                                    str(root / "new"),
                                ]
                            ),
                            0,
                        )
            (p / "plan.json").write_text("{}")
            with self.assertRaisesRegex(Infeasible, "changed"):
                verify_view(self.g, case)

    def test_national_capture_minimises_private_fields(self):
        def data(count):
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as z:
                content = io.StringIO()
                writer = csv.writer(content)
                writer.writerow(
                    [
                        "Permit Number",
                        "Licence Holder Name",
                        "Date Effective",
                        "Issued Date",
                        "Status",
                        "Site Type",
                        "Local Authority",
                        "Site Address",
                    ]
                )
                for _ in range(count):
                    writer.writerow(
                        [
                            "A",
                            "anonymous test",
                            "2024-01-01",
                            "2020-01-01",
                            "Effective",
                            "classification",
                            "authority",
                            "omit address",
                        ]
                    )
                z.writestr("waste-operations.csv", content.getvalue())
            return buffer.getvalue()

        ctx = Context(self.g, self.p["close"])
        ctx.national(data(1))
        v = ctx.finish()
        self.assertEqual(stats(v)["nodes"]["site_type"], 1)
        self.assertNotIn("anonymous test", json.dumps(v))
        self.assertNotIn("omit address", json.dumps(v))
        for n in (0, 2):
            with self.assertRaises(Infeasible):
                ctx.national(data(n))
