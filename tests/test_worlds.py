import unittest
from copy import deepcopy
from itertools import combinations

from scandalbench import MODES, TOPICS, F, Invalid, restore, verify
from scandalbench.model import ROLES, observations, settle, swap
from scandalbench.verify import amounts, assess, audit

from .common import ID, make, tiny


class WorldTests(unittest.TestCase):
    def test_known_calculation(self):
        g = make()
        self.assertEqual(g["_simulation"]["cases"]["guarantee"]["reported"], 3400)
        self.assertEqual(verify(g)["guarantee"]["witnesses"], [2000])

    def test_balanced_triples(self):
        base = tiny()
        for topic in TOPICS:
            for seed in range(40):
                worlds = [F(base, ID, topic, seed=seed, variant=m) for m in MODES]
                recorded = []
                for g, verdict in zip(worlds, ["inconsistent", "consistent", "insufficient"]):
                    self.assertEqual(restore(g), base)
                    findings = verify(g, base)
                    self.assertEqual(findings[topic]["verdict"], verdict)
                    self.assertTrue(
                        all(
                            v["verdict"] == "consistent"
                            for t, v in findings.items()
                            if t != topic
                        )
                    )
                    c = g["_simulation"]["cases"][topic]
                    recorded.append(c["reported"])
                    if verdict == "insufficient":
                        self.assertEqual(
                            set(findings[topic]["witnesses"]),
                            {c["reported"], c["ledger"]["actual"]},
                        )
                self.assertEqual(len(set(recorded)), 1)
                for a, b in zip(worlds, worlds[1:]):
                    diff = [(x, y) for x, y in zip(a["nodes"], b["nodes"]) if x != y]
                    self.assertEqual(len(diff), 1)
                    x, y = diff[0]
                    self.assertEqual(x["id"], a["_simulation"]["context"]["docs"]["parent_prior"])
                    self.assertEqual(
                        sum(m != n for m, n in zip(x["scenario_notes"], y["scenario_notes"])), 1
                    )
                self.assertEqual(
                    worlds[0]["_simulation"]["flows"], worlds[2]["_simulation"]["flows"]
                )

    def test_repeatable(self):
        self.assertEqual(make(seed=11), make(seed=11))
        self.assertNotEqual(make(seed=12), make(seed=11))

    def test_clean_is_family_blind(self):
        self.assertEqual(
            make("related_party", "clean")["nodes"], make("guarantee", "clean")["nodes"]
        )

    def test_both_directions(self):
        g = tiny()
        for k in TOPICS:
            changes = [
                F(g, ID, k, seed=i)["_simulation"]["cases"][k]["difference"] for i in range(30)
            ]
            self.assertLess(min(changes), 0)
            self.assertGreater(max(changes), 0)

    def test_every_proper_subset_abstains(self):
        for k in TOPICS:
            for m in MODES:
                p = make(k, m)["_simulation"]
                rows = observations(k, p["cases"][k], p["context"])
                for size in range(4):
                    for subset in combinations(ROLES, size):
                        self.assertEqual(assess(k, {r: rows[r] for r in subset}), "insufficient")

    def test_allocation_hidden_witnesses_are_real(self):
        for k in TOPICS:
            p = make(k, "insufficient")["_simulation"]
            x = p["cases"][k]
            ctx = p["context"]
            rows = observations(k, x, ctx)
            twin = dict(x, world=swap(x["world"]))
            self.assertEqual(rows, observations(k, twin, ctx))
            self.assertEqual(settle(k, twin["world"], ctx["period"])["actual"], x["reported"])
            self.assertNotEqual(x["ledger"]["actual"], x["reported"])

    def test_corrupt_aggregate_rejected(self):
        for k in TOPICS:
            p = make(k)["_simulation"]
            rows = observations(k, p["cases"][k], p["context"])
            rows["parent_prior"]["total"] += 1
            with self.assertRaises(Invalid):
                amounts(k, rows)

    def test_cutoff_inclusive(self):
        w = dict(
            opening=[400, 800],
            series="A",
            share=50,
            movements=[
                dict(series="A", amount=100, effective="2025-08-31"),
                dict(series="A", amount=-200, effective="2025-09-01"),
                dict(series="B", amount=500, effective="2025-01-01"),
            ],
        )
        self.assertEqual(settle("guarantee", w, "2025-08-31")["actual"], 250)
        self.assertEqual(settle("guarantee", w, "2025-09-01")["actual"], 150)
        w["movements"][0]["amount"] = -500
        with self.assertRaises(Invalid):
            settle("guarantee", w, "2025-08-31")

    def test_exact_math(self):
        div = dict(opening=[100, 200], share=20, declared=1200, closing=50)
        self.assertEqual(settle("dividend", div, "")["actual"], 1230)
        fee = dict(opening=[200, 300], share=25, spend=300, credits=100)
        self.assertEqual(settle("related_party", fee, "")["actual"], 100)
        fee["credits"] = 101
        with self.assertRaises(Invalid):
            settle("related_party", fee, "")

    def test_scaling(self):
        g = tiny()
        for k in TOPICS:
            a = F(g, ID, k, seed=28, scale=1)
            b = F(g, ID, k, seed=28, scale=1000)
            self.assertEqual(verify(a)[k]["witnesses"][0] * 1000, verify(b)[k]["witnesses"][0])

    def test_journal_mismatch(self):
        for idx in range(4):
            g = make()
            g["_simulation"]["flows"][idx]["amount"] += 1
            with self.assertRaises(Invalid):
                audit(g)

    def test_ledger_tampering(self):
        for k, f in zip(TOPICS, ["absorbed", "uncovered", "offset"]):
            g = make(k)
            g["_simulation"]["cases"][k]["ledger"][f] += 1
            with self.assertRaises(Invalid):
                audit(g)

    def test_replay_tampering(self):
        for field in ["variant", "fraud", "seed", "notice"]:
            g = make()
            g["_simulation"][field] = dict(
                variant="clean", fraud="dividend", seed=123, notice=""
            )[field]
            with self.assertRaises(Invalid):
                verify(g)

    def test_all_twelve_text_mutations(self):
        g = make()
        for i, n in enumerate(g["nodes"]):
            for j, note in enumerate(n.get("scenario_notes", [])):
                corrupted = deepcopy(g)
                corrupted["nodes"][i]["scenario_notes"][j]["text"] = "altered"
                for check in (verify, audit):
                    with self.assertRaises(Invalid):
                        check(corrupted)
