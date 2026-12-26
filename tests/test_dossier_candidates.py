"""Private plan selection uses evidence already present in the local graph."""

import unittest
from copy import deepcopy
from unittest.mock import MagicMock

from examples.dossier_candidates import group, propose
from scandalgen.dossier.context import ref
from scandalgen.support import Infeasible
from tests.test_dossier_indirect import fixture


class CandidatePlans(unittest.TestCase):
    def setUp(self):
        self.g, self.c, self.p = fixture(52)
        self.seller = "ZZ012345"
        for row in self.c["nodes"].values():
            if row["kind"] == "payment":
                row["pence"] = 100
            if row["kind"] == "site_type":
                row["label"] = ("A11", "A11", "A15", "A16")[int(row["label"])]
        self.g.connect.return_value = MagicMock()
        self.db = self.g.connect.return_value.__enter__.return_value
        self.db.execute.return_value = [(self.p["reseller"],)]

    def plan(self, **kwargs):
        return propose(self.g, self.c, self.seller, self.p["seed"], **kwargs)

    def test_supplied_reseller_and_deterministic_order(self):
        original = deepcopy(self.c)
        plan = self.plan(reseller=self.p["reseller"], mode="escrow")
        self.g.connect.assert_not_called()
        self.assertEqual(self.c, original)
        self.assertEqual(plan["mode"], "escrow")
        self.assertEqual(plan["affiliate"], self.p["affiliate"])
        self.assertEqual(plan["reseller"], self.p["reseller"])
        self.assertEqual(plan["ids"], list("0369147258"))
        self.assertCountEqual(plan["sites"][:2], "WX")
        self.assertCountEqual(plan["sites"][2:], "YZ")
        self.c["links"].reverse()
        self.assertEqual(self.plan(mode="escrow"), plan)
        self.db.execute.assert_called_once()

    def test_auto_pool_excludes_direct_control_and_unknowns(self):
        edge = self.g.edges.return_value[0]
        self.g.edges.return_value.append({**edge, "to": "C:" + self.p["reseller"]})
        self.db.execute.return_value = [
            (self.seller,),
            (self.p["affiliate"],),
            (self.p["reseller"],),
            ("missing",),
        ]
        with self.assertRaisesRegex(Infeasible, "no qualified reseller"):
            self.plan()

    def test_supplied_reseller_cannot_be_controlled_at_either_endpoint(self):
        edge = self.g.edges.return_value[0]
        for change in ({"ended": "2026-07-10"}, {"since": self.p["close"]}):
            with self.subTest(change=change):
                self.g.edges.return_value = [
                    edge,
                    {**edge, "to": "C:" + self.p["reseller"], **change},
                ]
                with self.assertRaisesRegex(Infeasible, "seller controls reseller"):
                    self.plan(reseller=self.p["reseller"])
                with self.assertRaisesRegex(Infeasible, "no qualified reseller"):
                    self.plan()

    def test_invalid_roles(self):
        with self.assertRaisesRegex(Infeasible, "unknown mandate"):
            self.plan(mode="other")
        with self.assertRaisesRegex(Infeasible, "overlapping cast"):
            self.plan(reseller=self.p["affiliate"])
        with self.assertRaisesRegex(Infeasible, "active collection"):
            propose(self.g, self.c, self.p["reseller"], 52)

    def test_affiliate_requires_current_and_historical_control(self):
        edge = self.g.edges.return_value[0]
        for change in (
            {"ended": self.p["close"]},
            {"since": "2026-07-10"},
            {"rights": "ownership-of-shares-75-to-100-percent"},
            {"kind": "name_lead_only"},
        ):
            with self.subTest(change=change):
                self.g.edges.return_value = [{**edge, **change}]
                with self.assertRaisesRegex(
                    Infeasible, "no established recovery affiliate"
                ):
                    self.plan()

    def test_ambiguous_or_missing_evidence(self):
        payment = ref("payment", "0")
        release = next(
            b for a, k, b in self.c["links"] if a == payment and k == "cites_notice"
        )
        for link in (
            (payment, "supplier_registration", "C:" + self.p["reseller"]),
            (payment, "cites_notice", "release-other"),
            (release, "includes", "contract-other"),
            None,
        ):
            with self.subTest(link=link):
                links = (
                    self.c["links"] + [link]
                    if link
                    else [
                        (a, k, b)
                        for a, k, b in self.c["links"]
                        if (a, k) != (payment, "cites_notice")
                    ]
                )
                with self.assertRaisesRegex(Infeasible, "no qualifying"):
                    group({**self.c, "links": links}, self.seller)

    def test_excludes_late_zero_or_unrelated_payments(self):
        for change in (
            {"paid": "2026-11-01"},
            {"pence": 0},
            {"buyer": "Other buyer"},
            {"contract": "Another contract"},
        ):
            with self.subTest(change=change):
                c = deepcopy(self.c)
                c["nodes"][ref("payment", "0")].update(change)
                with self.assertRaisesRegex(Infeasible, "no qualifying"):
                    group(c, self.seller)

    def test_benchmark_change_must_affect_a_possible_dispatch(self):
        entry = self.c["nodes"][ref("permit", "W")]
        for day in ("2026-07-09", "2026-11-10"):
            entry["effective"] = day
            with self.assertRaisesRegex(Infeasible, "benchmark pair"):
                self.plan()
        for day in ("2026-07-10", "2026-11-09"):
            entry["effective"] = day
            self.assertEqual(self.plan()["sites"][:2], ["W", "X"])

    def test_distinct_effective_site_benchmarks_required(self):
        permit = self.c["nodes"][ref("permit", "Y")]
        permit["status"] = "Revoked"
        with self.assertRaisesRegex(Infeasible, "benchmark pair"):
            self.plan()
        permit["status"] = "Effective"
        permit["effective"] = self.c["nodes"][ref("permit", "Z")]["effective"]
        with self.assertRaisesRegex(Infeasible, "benchmark pair"):
            self.plan()
