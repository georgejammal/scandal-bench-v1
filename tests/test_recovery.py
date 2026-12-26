"""Cross-check archive pricing, robustness and matching against exhaustive small cases."""

import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from itertools import combinations, product
from pathlib import Path

from scandalgen import Infeasible
from scandalgen.demo import create
from scandalgen.investigation import certify, generate, grade, recovery
from scandalgen.investigation.pack import replay, seal
from scandalgen.investigation.reader import Reader
from scandalgen.investigation.reconcile import invoice_index, risks

COMPANY = "01069525"
DATA = Path(__file__).resolve().parents[1] / "data/investigation.json"


def enumerate_truth(case, groups):
    """Independent direct definition of the follow-up targets on small instances."""
    docs = case.docs
    cert = docs["certificate"]
    bills = invoice_index(docs)
    flags = risks(docs, case.pages)
    for parts in product(*groups):
        world = {r: b for m in parts for r, b in m.items()}
        amounts = Counter()
        status = {}
        for ref in cert["invoices"]:
            run, n = bills[ref]
            buyer = world[ref]
            status[ref] = set(flags[run, buyer])
            if not status[ref]:
                amounts[buyer] += n
        loss = cert["gbp"] - sum(
            min(n, cert["per_buyer_cap"]) for n in amounts.values()
        )
        yield world, (status, loss)


def exhaustive(case, groups):
    """No optimizer, local reduction or production partition function."""
    docket = case.docs["archives"]
    rows = docket["rows"]
    pairs = []
    for (a, x), (b, y) in combinations(enumerate_truth(case, groups), 2):
        if x != y:
            pairs.append({r for r in a if a[r] != b[r]})

    def works(subset):
        # Each different target needs two independent sources distinguishing it.
        return all(
            len(
                {row["archive"] for row in subset if diff.intersection(row["invoices"])}
            )
            >= 2
            for diff in pairs
        )

    good = []
    for k in range(len(rows) + 1):
        for chosen in combinations(rows, k):
            if works(chosen):
                fees = sum(
                    docket["opening_fee"][a] for a in {r["archive"] for r in chosen}
                )
                good.append(
                    (fees + sum(r["fee"] for r in chosen), {r["id"] for r in chosen})
                )
    return min(price for price, _ in good), good


class Recoveries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.g = create(cls.folder / "real.sqlite", DATA)
        cls.cases = generate(cls.g, COMPANY, seed=7, books=1, recovery=True)
        cls.case = cls.cases["misstatement"]
        cls.key, cls.groups = certify(cls.case)
        cls.menu = cls.case.docs["archives"]

    def test_brute_force(self):
        for variant, c in self.cases.items():
            with self.subTest(variant):
                key, groups = certify(c)
                minimum, good = exhaustive(c, groups)
                self.assertEqual(key["recovery"]["gbp"], minimum)
                self.assertIn((minimum, set(key["recovery"]["bundles"])), good)
                self.assertTrue(grade(c, key)["passed"])

    def test_ties(self):
        c = deepcopy(self.case)
        row = next(
            r
            for r in c.docs["archives"]["rows"]
            if r["id"] in self.key["recovery"]["bundles"]
        )
        replacement = "E:fedcbafedcbafedc"
        c.docs["archives"]["rows"].append(dict(row, id=replacement))
        plan = deepcopy(self.key)
        ids = plan["recovery"]["bundles"]
        ids[ids.index(row["id"])] = replacement
        self.assertTrue(grade(c, plan)["passed"])
        self.assertTrue(grade(c, self.key)["passed"])

    def test_empty_only_when_decided(self):
        self.assertEqual(
            certify(self.cases["consistent"])[0]["recovery"], {"gbp": 0, "bundles": []}
        )
        self.assertFalse(recovery.robust(self.case, self.groups, set()))

    def test_correct_total_does_not_imply_robust(self):
        for a in self.menu["opening_fee"]:
            ids = [r["id"] for r in self.menu["rows"] if r["archive"] == a]
            plan = {"bundles": ids, "gbp": recovery.price(self.menu, ids)}
            self.assertEqual(
                recovery.check_panel(self.case, self.groups, plan, plan["gbp"]),
                (False, False),
            )

    def test_overspend_and_omission(self):
        ids = [r["id"] for r in self.menu["rows"]]
        plan = {"bundles": ids, "gbp": recovery.price(self.menu, ids)}
        report = grade(self.case, dict(self.key, recovery=plan))
        self.assertTrue(report["checks"]["guarantee"])
        self.assertFalse(report["checks"]["minimum_cost"])
        self.assertFalse(report["passed"])
        best = set(self.key["recovery"]["bundles"])
        for item in best:
            self.assertFalse(recovery.robust(self.case, self.groups, best - {item}))

    def test_nonplans(self):
        ids = self.key["recovery"]["bundles"]
        cost = self.key["recovery"]["gbp"]
        for plan in (
            None,
            [],
            {},
            {"bundles": ids, "gbp": cost + 1},
            {"bundles": ids, "gbp": True},
            {"bundles": ids * 2, "gbp": cost},
            {"bundles": ids + ["missing"], "gbp": cost},
            {"bundles": [[]], "gbp": 0},
            {"bundles": ids, "gbp": cost, "hint": 1},
        ):
            with self.subTest(plan):
                self.assertFalse(
                    grade(self.case, dict(self.key, recovery=plan))["passed"]
                )

    def test_replay_and_graph(self):
        d = self.folder / "recovery"
        seal(self.g, d, COMPANY, seed=7, books=1, variant="misstatement", recovery=True)
        c = replay(self.g, d)
        reader = Reader(self.g, c.docs, c.graph.view)
        self.assertIn("EVERY allowed outage", reader.dispatch("start", "")["brief"])
        self.assertEqual(self.menu, reader.dispatch("open", "archives"))
        self.assertTrue(grade(c, self.key)["passed"])
        for row in self.menu["rows"]:
            edges = reader.dispatch("edges", row["id"])
            self.assertEqual(
                {e["to"] for e in edges if e["kind"] == "recovers"},
                set(row["invoices"]),
            )

    def test_unmodified_evidence(self):
        base = generate(self.g, COMPANY, seed=7, books=1)
        for label, case in self.cases.items():
            self.assertEqual(case.docs["archives"], self.menu)
            self.assertEqual(
                base[label].docs,
                {k: v for k, v in case.docs.items() if k != "archives"},
            )
            self.assertEqual(case.pages, base[label].pages)
        self.assertEqual(len(grade(base["misstatement"], self.key)["checks"]), 9)

    def test_invalid_menu(self):
        for mutate in (
            lambda m: m["rows"].clear(),
            lambda m: m["opening_fee"].update(tax=0),
            lambda m: m["rows"][0].update(fee=True),
            lambda m: m["rows"][0].update(archive="elsewhere"),
            lambda m: m["rows"][0]["invoices"].append("missing"),
            lambda m: m["rows"][0]["invoices"].extend(m["rows"][0]["invoices"]),
        ):
            c = deepcopy(self.case)
            mutate(c.docs["archives"])
            with self.assertRaises(Infeasible):
                certify(c)

    def test_portfolio_coupling(self):
        c = generate(self.g, COMPANY, books=2, seed=7, recovery=True)["consistent"]
        c.docs["certificate"]["per_buyer_cap"] = 1
        key, groups = certify(c)
        self.assertFalse(key["findings"])
        self.assertLess(key["low"]["gbp"], key["high"]["gbp"])
        self.assertGreater(key["recovery"]["gbp"], 0)
        self.assertEqual(
            [v for _, v in enumerate_truth(c, groups)],
            [
                ({key_0: set() for key_0 in c.docs["certificate"]["invoices"]}, out[0])
                for _, out in recovery.decisions(c, groups)
            ],
        )

    def test_independent_price_audit(self):
        from examples.check_recovery import check

        plan = self.key["recovery"]
        report = check(self.case, plan)
        self.assertEqual(report["minimum_gbp"], 225)
        self.assertGreater(report["cheaper_sets_rejected"], 0)
        self.assertGreater(report["optimal_sets"], 0)
        for invalid in (
            dict(plan, gbp=226),
            dict(plan, gbp=224),
            dict(plan, bundles=["bad"]),
        ):
            with self.assertRaises(Infeasible):
                check(self.case, invalid)
