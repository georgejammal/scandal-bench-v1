"""Offline tests with synthetic page contents and a mock company register."""

import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID

from scandalgen.procurement.ingest import cohort, snapshot
from scandalgen.support import Infeasible

FOLDER = Path("capture")
IDS = [str(UUID(int=i)) for i in range(10, 0, -1)]
CLOSE = "2025-02-03"


def card(payment, page=1):
    fields = {
        "Contract": "A01",
        "Supplier": "Supplier X Ltd.",
        "Payment value (excluding VAT)": "£31,234.05",
        "Date payment was made": "2 February 2025",
        "Published payment date": "3 February 2025",
        "OCID": "ocds-abc123-A",
    }
    body = "".join(
        f'<p class="app-payment-card__field"><strong>{k}:</strong> {v}</p>'
        for k, v in fields.items()
    )
    return f"""<div class="app-payment-card">
    <a class="app-payment-card__link" href="/Home/Details/{payment}?returnUrl=%2F%3Fpage%3D{page}">Test work</a>
    <p class="app-payment-card__organization">Buyer Y</p>{body}</div>""".encode()


def detail(payment):
    return f"""
    <a id="language-toggle-cy" href="/Language/SetLanguage?culture=cy&amp;returnUrl=%2FHome%2FDetails%2F{payment}%3FreturnUrl%3D%252F">Switch</a>
    <h1>Test work</h1>
    <h2>Procurement</h2><dl>
     <dt>Contract</dt><dd>A01</dd>
     <dt>Procurement identifier (OCID)</dt><dd>ocds-abc123-A</dd>
    </dl>
    <h2>Payment</h2><dl>
     <dt>Payment value (excluding VAT)</dt><dd>£31,234.05</dd>
     <dt>Date payment made</dt><dd>2 February 2025</dd>
     <dt>Date payment was published</dt><dd>3 February 2025</dd>
    </dl>
    <h2>Supplier</h2><dl>
     <dt>Name</dt><dd>Supplier X Ltd.</dd>
     <dt>Unique identifier(s)</dt><dd><ul><li>Companies House number: ZZ012345</li></ul></dd>
    </dl>
    <h2>Contracting authority who made the payment</h2><dl>
     <dt>Organisation</dt><dd>Buyer Y</dd>
    </dl>""".encode()


def file_for(payment):
    return FOLDER / "details" / f"{payment}.html"


class IngestTests(unittest.TestCase):
    def setUp(self):
        self.pages = {
            FOLDER / "raw/index.html": b"".join(card(k) for k in IDS[:5]),
            FOLDER / "raw/page-2.html": b"".join(card(k, 2) for k in IDS[4:-1]),
            FOLDER / "review/page-1.html": card(IDS[-1]) + card(IDS[0]),
        }
        self.pages.update({file_for(k): detail(k) for k in IDS})

        def read(path):
            if path not in self.pages:
                raise FileNotFoundError
            return self.pages[path]

        def pages(folder, pattern):
            return [
                path
                for path in self.pages
                if path.parent == folder and path.match(pattern)
            ]

        self.enterContext(patch.object(Path, "read_bytes", read))
        self.enterContext(patch.object(Path, "glob", pages))
        self.graph = Mock()
        self.graph.resolve.return_value = {
            "number": "ZZ012345",
            "name": "SUPPLIER X LIMITED",
            "status": "Active",
        }
        self.index = snapshot(FOLDER)

    def get(self, ids=IDS, close=CLOSE):
        return cohort(self.graph, FOLDER, self.index, ids, close)

    def test_identity_and_normalized_supplier(self):
        self.assertEqual(len(self.index), 10)
        records = self.get()
        self.assertEqual([r["id"] for r in records], sorted(IDS))
        self.assertEqual(records[0]["pence"], 3_123_405)
        self.assertEqual(records[0]["supplier_number"], "ZZ012345")
        self.assertIsNone(records[0]["buyer_number"])
        self.assertIsNone(records[0]["value_pence"])
        self.assertNotIn("path", records[0])
        self.assertNotIn("supplier_number", self.index[IDS[0]])
        self.graph.resolve.assert_called_once_with("ZZ012345")

    def test_index_overlap_conflict_and_optional_pages(self):
        review = FOLDER / "review/page-1.html"
        self.pages[review] = card(IDS[0]).replace(b"Test work", b"Changed")
        with self.assertRaises(Infeasible):
            snapshot(FOLDER)
        del self.pages[review]
        self.assertEqual(len(snapshot(FOLDER)), 9)
        del self.pages[FOLDER / "raw/page-2.html"]
        self.assertEqual(len(snapshot(FOLDER)), 5)
        del self.pages[FOLDER / "raw/index.html"]
        with self.assertRaises(Infeasible):
            snapshot(FOLDER)

    def test_all_comparable_fields_must_match(self):
        for field, value in {
            "id": IDS[-1],
            "title": "Different",
            "supplier": "Other supplier",
            "buyer": "Another buyer",
            "ocid": "ocds-abc123-B",
            "contract": "A02",
            "pence": 3123406,
            "paid": "2025-01-31",
            "published": "2025-02-02",
        }.items():
            with (
                self.subTest(field=field),
                patch.dict(self.index[IDS[0]], {field: value}),
                self.assertRaises(Infeasible),
            ):
                self.get()

    def test_detail_uuid_even_when_every_business_fact_matches(self):
        path = file_for(IDS[0])
        for content in (
            detail(IDS[1]),
            detail(IDS[0]).replace(b"returnUrl=", b"unrelated="),
        ):
            self.pages[path] = content
            with self.assertRaises(Infeasible):
                self.get()
        del self.pages[path]
        with self.assertRaises(Infeasible):
            self.get()

    def test_reject_bad_ids_and_dates(self):
        for ids in (
            IDS[:-1],
            IDS + IDS[:1],
            [*IDS[:-1], IDS[0]],
            [*IDS[:-1], "../foo"],
            [*IDS[:-1], IDS[0].upper()],
        ):
            with self.subTest(ids=ids), self.assertRaises(Infeasible):
                self.get(ids=ids)
        for close in ("2025-02-02", "20250203", "2025-02-31"):
            with self.subTest(close=close), self.assertRaises(Infeasible):
                self.get(close=close)
        self.index[IDS[0]]["paid"] = "2025-02-04"
        self.pages[file_for(IDS[0])] = detail(IDS[0]).replace(
            b"2 February", b"4 February"
        )
        with self.assertRaises(Infeasible):
            self.get(close="2025-02-05")

    def test_registry_status_number_and_name(self):
        for change in (
            {"number": "ZZ012344"},
            {"name": "Supplier Z"},
            {"status": "Dissolved"},
        ):
            with (
                self.subTest(change=change),
                patch.dict(self.graph.resolve.return_value, change),
                self.assertRaises(Infeasible),
            ):
                self.get()
        self.graph.resolve.return_value = None
        with self.assertRaises(Infeasible):
            self.get()

    def test_cohort_drift_even_with_matching_index_and_detail(self):
        changes = (
            ("ocid", "ocds-abc123-A", "ocds-abc123-B"),
            ("supplier", "Supplier X Ltd.", "Supplier Z"),
            ("buyer", "Buyer Y", "Buyer Q"),
            (None, "ZZ012345", "ZZ012344"),
        )
        for field, old, new in changes:
            replacement = detail(IDS[0]).replace(old.encode(), new.encode())
            with (
                self.subTest(old=old),
                patch.dict(self.pages, {file_for(IDS[0]): replacement}),
                patch.dict(self.index[IDS[0]], {field: new} if field else {}),
                self.assertRaises(Infeasible),
            ):
                self.get()

    def test_missing_supplier_or_overlapping_parties(self):
        for old, new in (
            (b"Companies House number:", b"PPON:"),
            (b"Buyer Y", b"Supplier X Limited"),
            (
                b"Buyer Y</dd>",
                b"Buyer Y</dd><dt>Unique identifier(s)</dt><dd>Companies House number: ZZ012345</dd>",
            ),
        ):
            for payment in IDS:
                self.pages[file_for(payment)] = detail(payment).replace(old, new)
                self.index[payment]["buyer"] = (
                    new.decode() if old == b"Buyer Y" else "Buyer Y"
                )
            with self.subTest(old=old), self.assertRaises(Infeasible):
                self.get()
