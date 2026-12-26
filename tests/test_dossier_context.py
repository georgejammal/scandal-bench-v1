"""Small parser fixtures, no network or production case details."""

import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from scandalgen.dossier.context import Context, build, notice, ref, stats
from scandalgen.dossier.recovery import pages
from scandalgen.support import Infeasible
from tests.test_procurement_ingest import IDS, card, detail


def stub():
    g = Mock(id="base", view={"nodes": [], "edges": []}, date="2025-01-01")
    g.resolve.return_value = {"number": "ZZ012345", "name": "Supplier X Limited"}
    return g


OCID = "ocds-abc123-A"


def release():
    return {
        "id": "123456-2025",
        "date": "2025-02-01T01:00:00Z",
        "ocid": OCID,
        "parties": [
            {
                "id": "A",
                "name": "Supplier X Ltd",
                "additionalIdentifiers": [{"scheme": "GB-COH", "id": "ZZ012345"}],
                "contactPoint": {"telephone": "OMIT"},
            },
            {"id": "B", "name": "other"},
        ],
        "buyer": {"id": "B"},
        "relatedProcesses": [{"scheme": "ocid", "identifier": "ocds-abc123-B"}],
        "awards": [
            {
                "id": "1",
                "relatedLots": ["1"],
                "suppliers": [{"id": "A"}],
                "amendments": [{"id": "1"}],
            }
        ],
        "bids": {"details": [{"id": "1", "tenderers": [{"id": "A"}]}]},
        "tender": {
            "id": "1",
            "lots": [{"id": "1"}],
            "documents": [{"id": "1"}],
            "items": [
                {
                    "id": "1",
                    "relatedLot": "1",
                    "classification": {"scheme": "CPV", "id": "A"},
                }
            ],
        },
        "contracts": [
            {"id": "1", "awardID": "1", "dateSigned": "2025-01-04"},
            {"statusDetails": "unattributed"},
        ],
    }


def registration(code="P", day="2025-01-01"):
    return {
        "registrationNumber": code,
        "holder": {"name": "SUPPLIER X LTD"},
        "effectiveDate": day,
        "status": {"comment": "Effective"},
    }


class PublicGraph(unittest.TestCase):
    def setUp(self):
        self.g = stub()
        self.c = Context(self.g, "2025-02-03")

    def test_scoped_references(self):
        self.c.release(OCID, release())
        two = {**release(), "id": "223456-2025", "parties": []}
        self.c.release(OCID, two)
        context = self.c.finish()
        self.assertEqual(stats(context)["nodes"]["award"], 2)
        self.assertEqual(stats(context)["edges"]["supplier"], 1)
        self.assertEqual(context["excluded"]["unresolved_supplier"], 1)
        self.assertNotIn("OMIT", json.dumps(context))
        self.assertEqual(stats(context)["nodes"]["contract"], 4)
        self.assertEqual(
            len({v for _, k, v in context["links"] if k == "classified"}), 1
        )

    def test_cutoff_utc(self):
        self.c.release(OCID, {**release(), "date": "2025-02-03T23:55:00-03:00"})
        self.c.registration(registration(day="2025-02-04"))
        self.c.payment({"published": "2025-04-03", "paid": "2025-04-01"})
        self.assertFalse(self.c.nodes)
        self.assertEqual(sum(self.c.excluded.values()), 3)
        with self.assertRaises(Infeasible):
            self.c.release(OCID, {**release(), "date": "2025-02-01"})
        with self.assertRaises(Infeasible):
            Context(self.g, "2024-12-31")
        with self.assertRaises(Infeasible):
            self.c.release("wrong", release())

    def test_notice_is_exact(self):
        self.assertEqual(notice("2025/S 000-123456"), "123456-2025")
        self.assertIsNone(notice("1"))
        self.c.payment(
            {
                "id": "1",
                "published": "2025-02-03",
                "paid": "2025-02-02",
                "contract": "2025/S 000-123456",
                "ocid": OCID,
            }
        )
        self.c.release(OCID, release())
        self.assertIn(
            (ref("payment", "1"), "cites_notice", ref("release", OCID, "123456-2025")),
            self.c.finish()["links"],
        )

    def test_ambiguous_and_inactive_references(self):
        r = release()
        r["parties"][0]["identifier"] = {"scheme": "GB-COH", "id": "ZZ000001"}
        self.c.release(OCID, r)
        self.c.company("x", "ZZ012345", "different")
        self.c.company("x", None, "unknown")
        self.g.resolve.side_effect = Infeasible("missing")
        self.c.company("x", "ZZ012345", "Supplier X Ltd")
        self.assertEqual(len(self.c.excluded), 4)
        self.assertNotIn("C:ZZ012345", self.c.nodes)
        self.c.registration(registration())
        self.assertNotIn("name_lead_only", stats(self.c.finish())["edges"])

    def test_no_false_edges(self):
        with self.assertRaises(Infeasible):
            self.c.process("not.an.ocid")
        self.c.node("permit", ["id"], a=1)
        with self.assertRaises(Infeasible):
            self.c.node("permit", ["id"], a=2)
        self.c.link("a", "b", "c")
        with self.assertRaises(Infeasible):
            self.c.finish()

    def test_adjacency_is_paginated(self):
        for i in range(75):
            self.c.link(self.c.node("x", [i]), "contains", self.c.node("y", ["all"]))
        public = pages(self.c.finish())
        page = ref("y", "all")
        counts = []
        while page:
            counts.append(len(public[page]["links"]))
            page = public[page]["more"]
        self.assertEqual(counts, [32, 32, 11])

    def test_offline_capture_and_drift(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            for folder in ("raw", "details", "context/ocds"):
                (p / folder).mkdir(parents=True)
            (p / "raw/index.html").write_bytes(card(IDS[0]) + card(IDS[1]))
            path = p / "details" / (IDS[0] + ".html")
            path.write_bytes(detail(IDS[0]))
            (p / "context/permits-results.json").write_text(
                json.dumps({"items": [registration()]})
            )
            records = {
                "records": [
                    {
                        "ocid": OCID,
                        "releases": [release()],
                        "compiledRelease": {"id": "future"},
                    }
                ]
            }
            file = p / "context/ocds" / (OCID + ".json.gz")
            file.write_bytes(gzip.compress(json.dumps(records).encode()))
            first = build(self.g, p, self.c.close)
            self.assertEqual(stats(first)["edges"]["name_lead_only"], 1)
            self.assertEqual(stats(first)["nodes"]["release"], 1)
            self.assertEqual(len(first["sources"]), 4)
            self.assertEqual(first, build(self.g, p, self.c.close))
            path.write_bytes(detail(IDS[0]).replace(b"31,234", b"31,235"))
            with self.assertRaisesRegex(Infeasible, "detail drift"):
                build(self.g, p, self.c.close)
