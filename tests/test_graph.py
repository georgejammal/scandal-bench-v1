import unittest
from collections import Counter
from copy import deepcopy

from scandalbench import F, Invalid, load, restore, validate_graph, verify
from scandalbench.graph import day, digest, period, select

from .common import BASE, ID, SOURCE, make, tiny


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.g = tiny()
        self.own = next(e for e in self.g["edges"] if "percent" in e)
        self.company = next(n for n in self.g["nodes"] if n.get("company_number") == ID)
        self.filing = next(n for n in self.g["nodes"] if n["kind"] == "Filing")

    def reject(self, **kwargs):
        with self.assertRaises(Invalid):
            F(self.g, ID, "related_party", **kwargs)

    def test_real_baseline(self):
        nodes, owners = validate_graph(BASE)
        self.assertEqual((len(nodes), len(owners), len(BASE["edges"])), (247, 227, 256))
        self.assertEqual(len([n for n in nodes.values() if n.get("extracts")]), 6)
        self.assertEqual(Counter(n["kind"] for n in nodes.values())["Company"], 2)
        self.assertEqual(BASE, load(SOURCE))

    def test_source_immutable_reversible(self):
        before = digest(BASE)
        g = make()
        self.assertEqual(restore(g), BASE)
        self.assertEqual(digest(BASE), before)
        self.assertEqual(BASE["edges"], g["edges"])
        self.assertEqual(sum(n != m for n, m in zip(g["nodes"], BASE["nodes"])), 4)
        g["nodes"][0]["name"] = "modified"
        self.assertEqual(before, digest(BASE))
        with self.assertRaises(Invalid):
            restore(g)

    def test_compatible_graph_without_optional_extracts(self):
        for n in self.g["nodes"]:
            n.pop("extracts", None)
        verify(F(self.g, ID, "guarantee"), self.g)

    def test_new_ids_and_company_numbers(self):
        mapping = {n["id"]: str(i) for i, n in enumerate(self.g["nodes"])}
        for n in self.g["nodes"]:
            n["id"] = mapping[n["id"]]
            if n["kind"] == "Company":
                n["name"] = "Record " + n["id"]
                n["company_number"] = "SC00000" + n["id"]
        for e in self.g["edges"]:
            for key in ["source", "target", "evidence_id"]:
                if key in e:
                    e[key] = mapping[e[key]]
        num = self.company["company_number"]
        self.assertEqual(F(self.g, num, "dividend")["_simulation"]["context"]["number"], num)

    def test_no_guessing(self):
        for company in ("WD-40", "", None, 1755958, "05090341", "xyz"):
            with self.subTest(company=company), self.assertRaises(Invalid):
                F(BASE, company, "guarantee")

    def test_exact_name_and_node_id(self):
        for ident in (self.company["id"], self.company["name"]):
            self.assertEqual(make(seed=0), F(BASE, ident, "guarantee", seed=0))

    def test_ambiguous_name(self):
        parent = next(n for n in self.g["nodes"] if n["id"] == self.own["source"])
        parent["name"] = self.company["name"]
        with self.assertRaises(Invalid):
            select(self.g, parent["name"])

    def test_duplicate_id(self):
        self.g["nodes"].append(self.company.copy())
        self.reject()

    def test_invalid_or_duplicate_number(self):
        for number in ["05090341", "BAD", 12345678, "abcdefgh"]:
            self.company["company_number"] = number
            self.reject()

    def test_orphan_filing(self):
        self.g["edges"] = [e for e in self.g["edges"] if e["target"] != self.filing["id"]]
        self.reject()

    def test_repeated_edge(self):
        self.g["edges"].append(self.own.copy())
        self.reject()

    def test_missing_endpoint(self):
        self.own["source"] = "missing"
        self.reject()

    def test_wrong_evidence(self):
        self.own["evidence_id"] = self.company["id"]
        self.reject()

    def test_missing_filings(self):
        for k in select(self.g, ID)["docs"].values():
            g = deepcopy(self.g)
            g["nodes"] = [n for n in g["nodes"] if n["id"] != k]
            g["edges"] = [e for e in g["edges"] if e["target"] != k]
            with self.assertRaises(Invalid):
                F(g, ID, "dividend")

    def test_ambiguous_restatement(self):
        self.g["nodes"].append(dict(self.filing, id="revision"))
        e = next(e for e in self.g["edges"] if e["target"] == self.filing["id"])
        self.g["edges"].append(dict(e, target="revision"))
        self.reject()

    def test_double_assignment(self):
        self.g["edges"].append(
            dict(
                source=self.own["source"],
                target=self.filing["id"],
                kind="HAS_REGISTRY_FILING",
                tag="second",
            )
        )
        self.reject()

    def test_sole_owner_loop(self):
        doc = select(self.g, ID)["docs"]["issuer_current"]
        self.g["edges"].append(
            dict(
                self.own,
                source=self.own["target"],
                target=self.own["source"],
                evidence_id=doc,
                filed="2026-12-17",
            )
        )
        self.reject()

    def test_stake_and_ambiguity(self):
        for p in (None, 0, False, -10, 80, 101):
            self.own["percent"] = p
            self.reject()
        self.own["percent"] = 100
        self.g["edges"].append(dict(self.own, percent=1))
        self.reject()

    def test_self_ownership(self):
        self.own["target"] = self.own["source"]
        self.reject()

    def test_wrong_period(self):
        self.own["year_ended"] = "2025-08-31"
        self.reject()

    def test_no_lookahead(self):
        self.reject(as_of="2026-12-17")
        self.reject(as_of="2026-12-23")
        self.reject(as_of="2024-06-02")
        self.assertEqual(select(self.g, ID, "2026-12-18")["cutoff"], "2026-12-18")

    def test_evidence_file_date(self):
        self.own["filed"] = "2026-12-17"
        self.reject()

    def test_dates_and_names(self):
        self.assertEqual(
            period({"name": "Full accounts made up to 29 February 2024"}), day("2024-02-29")
        )
        for d in ["2026-02-29", "2026-8-1", "20260205", "2026-11-31", None]:
            with self.assertRaises(Invalid):
                day(d)
        self.filing["period_end"] = "2024-08-31"
        self.reject()

    def test_missing_pdf(self):
        self.filing["pdf_link_listed"] = False
        self.reject()

    def test_currency(self):
        for c in ["GBP", "USD", "EUR/GBP"]:
            self.reject(currency=c)

    def test_future_filing(self):
        self.filing["date_filed"] = "2027-01-01"
        self.reject()

    def test_reversed_appointment(self):
        g = deepcopy(BASE)
        e = next(e for e in g["edges"] if e["kind"] == "OFFICER_OF" and e.get("appointed_on"))
        e["resigned_on"] = "1900-10-04"
        with self.assertRaises(Invalid):
            validate_graph(g)

    def test_options(self):
        for options in (
            dict(scale=0),
            dict(scale=1.5),
            dict(scale=True),
            dict(scale=1001),
            dict(seed=True),
            dict(seed=-1),
            dict(seed=2**128),
            dict(variant="other"),
        ):
            self.reject(**options)
        with self.assertRaises(Invalid):
            F(BASE, ID, "unsupported")

    def test_no_layering(self):
        with self.assertRaises(Invalid):
            F(make(), ID, "related_party")

    def test_trusted_reference(self):
        with self.assertRaises(Invalid):
            verify(make(), self.g)
