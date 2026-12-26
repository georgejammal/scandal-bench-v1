"""Exhaust integer routing on tiny networks, independently of either solver."""

import unittest
from itertools import product
from random import Random

from scandalgen.dossier.flows import bounds, classify, independent, plus, position
from scandalgen.dossier.recovery import controlled
from scandalgen.support import Infeasible


def enumerate_money(sales, transfers):
    allowed = []
    for t in transfers:
        caps = [range(t["destinations"].get(k, 0) + 1) for k in sales]
        allowed.append([x for x in product(*caps) if sum(x) == t["amount"]])
    outcomes = set()
    for allocation in product(*allowed):
        rows = list(zip(*allocation, strict=True))
        if any(
            sum(row) > gross
            for row, (gross, _) in zip(rows, sales.values(), strict=True)
        ):
            continue
        outcomes.add(
            sum(
                max(deny, sum(row))
                for row, (_, deny) in zip(rows, sales.values(), strict=True)
            )
        )
        outcomes.add(
            sum(
                min(gross, deny + sum(row))
                for row, (gross, deny) in zip(rows, sales.values(), strict=True)
            )
        )
    return (min(outcomes), max(outcomes)) if outcomes else None


class Accounting(unittest.TestCase):
    def test_random_small_integer_cases(self):
        rng = Random(9401)
        for i in range(140):
            sales = {
                k: (g, rng.randrange(g + 1))
                for k, g in enumerate(rng.choices([1, 2, 3, 4], k=3))
            }
            flows = [
                {
                    "amount": rng.randint(1, 5),
                    "destinations": {
                        k: rng.randint(1, 3)
                        for k in rng.sample(list(sales), rng.randint(1, 3))
                    },
                }
                for _ in range(2)
            ]
            expect = enumerate_money(sales, flows)
            for solver in (bounds, independent):
                with self.subTest(i=i, solver=solver.__name__):
                    if expect:
                        self.assertEqual(solver(sales, flows), expect)
                    else:
                        with self.assertRaises(Infeasible):
                            solver(sales, flows)

    def test_reassignment_shared_capacity(self):
        transfers = [
            {"amount": 2, "destinations": {"a": 2, "b": 2}},
            {"amount": 2, "destinations": {"a": 2}},
        ]
        self.assertEqual(bounds({"a": (2, 1), "b": (2, 2)}, transfers), (4, 4))
        self.assertEqual(bounds({"a": (2, 1)}, []), (1, 1))
        self.assertEqual(independent({"a": (2, 1)}, []), (1, 1))

    def test_overlap(self):
        sales = {"a": (160, 160), "b": (840, 0)}
        self.assertEqual(
            bounds(sales, [{"amount": 220, "destinations": {"b": 130, "a": 90}}]),
            (290, 290),
        )

    def test_malformed(self):
        for s, t in [
            ({"a": (2, 3)}, []),
            ({"a": (True, 0)}, []),
            ({"a": (1, 0)}, [{"amount": 1, "destinations": {"z": 1}}]),
        ]:
            with self.assertRaises(Infeasible):
                bounds(s, t)

    def test_fee_and_activation_boundaries(self):
        date = "2025-02-01"
        day = plus(date, -540)

        def check(shift=0, accepted=True, sold=True, mandate="own_account", late=0):
            return position(
                {
                    "gross": 100,
                    "commission": 12,
                    "dispatch_offset": shift,
                    "bank_date": "2025-02-03",
                    "return_right": True,
                    "mandate": mandate,
                },
                {"accepted": accepted, "sold_on": sold},
                date,
                day,
                {"effective": plus(date, late)},
                "2025-02-03",
            )[1]

        self.assertEqual(check(), 0)
        self.assertEqual(check(-1), 88)
        self.assertEqual(check(late=1), 88)
        self.assertEqual(check(accepted=False), 100)
        self.assertEqual(check(sold=False), 100)
        self.assertEqual(check(mandate="broker"), 88)
        with self.assertRaises(Infeasible):
            check(3)

    def test_voting_control_and_ends(self):
        entry = {
            "owner": "s",
            "rights": ["voting-rights-75-to-100-percent"],
            "since": "2024-11-11",
            "ended": "2025-04-08",
        }
        self.assertTrue(controlled({"controls": [entry]}, "s", entry["since"]))
        self.assertFalse(controlled({"controls": [entry]}, "s", entry["ended"]))
        self.assertFalse(controlled({"controls": [entry]}, "x", entry["since"]))
        self.assertFalse(
            controlled(
                {
                    "controls": [
                        {**entry, "rights": ["ownership-of-shares-75-to-100-percent"]}
                    ]
                },
                "s",
                entry["since"],
            )
        )

    def test_equality(self):
        self.assertEqual(classify(10, 11, 10), "insufficient")
        self.assertEqual(classify(10, 11, 11), "consistent")
        self.assertEqual(classify(10, 11, 9), "misstatement")
