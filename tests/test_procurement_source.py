"""Synthetic HTML fragments for the offline Payments Register reader."""

import unittest
from decimal import localcontext

from scandalgen.procurement.source import parse_detail, parse_index
from scandalgen.support import Infeasible

UUID = "ABCDEF01-2345-4567-89AB-0123456789AB"
PATH = f"/Home/Details/{UUID}?returnUrl=%2F%3Fpage%3D7%26pageSize%3D50"
OCID = "ocds-abc123-A01"
CARD = f"""
<div class="app-payment-card">
 <a class="app-payment-card__link" href="{PATH}">Café &amp; Hall</a>
 <p class="app-payment-card__organization">Buyer A</p>
 <p class="app-payment-card__field"><strong>Supplier:</strong> Supplier&nbsp;B</p>
 <p class="app-payment-card__field"><strong>Contract:</strong>
  001. Hall &amp; café </p>
 <p class="app-payment-card__field"><strong>Payment value (excluding VAT):</strong> £30,001.07</p>
 <p class="app-payment-card__field"><strong>Date payment was made:</strong> 29 February 2024</p>
 <p class="app-payment-card__field"><strong>Published payment date:</strong> 1 May 2024</p>
 <p class="app-payment-card__field"><strong>OCID:</strong> {OCID}</p>
</div>"""
VALUE = "<dt>Contract value (excluding VAT)</dt><dd>&#xA3;1,200,003.06</dd>"
SUPPLIER_ID = "<li>Companies House number: 00123456</li>"
BUYER_ID = "<li>Companies House number: SC012345</li>"
DETAIL = f"""
<h2>Procurement</h2><dl>
 <div><dt>Contract</dt><dd>001. Hall &amp; café</dd></div>
 <dt>Procurement identifier (OCID)</dt><dd>
 <a>{OCID}<span class="govuk-visually-hidden">(opens in new tab)</span></a></dd>
 <dt>Contract value (including VAT)</dt><dd>£1,440,003.67</dd>
 {VALUE}
</dl>
<h2>Payment</h2><dl>
 <dt>Payment value (excluding VAT)</dt><dd>&pound;30,001.07</dd>
 <dt>Date payment made</dt><dd>29 February 2024</dd>
 <dt>Date payment was published</dt><dd>01 May 2024</dd>
</dl>
<h2>Supplier</h2><dl>
 <dt>Name</dt><dd>Supplier B</dd>
 <dt>Unique identifier(s)</dt><dd><ul><li>PPON: 11000000</li>{SUPPLIER_ID}</ul></dd>
</dl>
<h2>Contracting authority who made the payment</h2><dl>
 <dt>Organisation</dt><dd>Buyer A</dd>
 <dt>Address</dt><dd>Ignore this field</dd>
 <dt>Unique identifier(s)</dt><dd><ul>{BUYER_ID}</ul></dd>
</dl>
<h2>Lead contracting authority</h2><dl>
 <dt>Organisation</dt><dd>Another buyer</dd>
 <dt>Unique identifier(s)</dt><dd><ul><li>Companies House number: 00000001</li></ul></dd>
</dl>"""
COMMON = {
    "buyer": "Buyer A",
    "supplier": "Supplier B",
    "contract": "001. Hall & café",
    "ocid": OCID,
    "pence": 3_000_107,
    "paid": "2024-02-29",
    "published": "2024-05-01",
}


class RegisterSourceTests(unittest.TestCase):
    def test_index_preserves_relative_path_and_identifiers(self):
        self.assertEqual(
            parse_index(CARD.encode()),
            [{**COMMON, "id": UUID.lower(), "path": PATH, "title": "Café & Hall"}],
        )

    def test_uuid_is_identity_even_when_facts_coincide(self):
        second = CARD.replace(UUID, "B" + UUID[1:])
        rows = parse_index((CARD + second).encode())
        self.assertEqual(
            [r["id"] for r in rows], [UUID.lower(), "b" + UUID[1:].lower()]
        )
        with self.assertRaises(Infeasible):
            parse_index((CARD + CARD.replace(UUID, UUID.lower())).encode())

    def test_reject_bad_index(self):
        for invalid in (
            "",
            "<html>no results</html>",
            CARD.replace(PATH, "https://example.invalid" + PATH),
            CARD.replace(UUID, "invalid"),
            CARD.replace("Buyer A", ""),
            CARD.replace("Supplier:", "Other:"),
            CARD.replace("Supplier:", "Contract:"),
            CARD.replace("excluding VAT", "including VAT"),
            CARD.replace(OCID, "no-identifier"),
            CARD.replace("29 February 2024", "29 February 2023"),
        ):
            with self.subTest(html=invalid), self.assertRaises(Infeasible):
                parse_index(invalid.encode())

    def test_exact_pence(self):
        with localcontext() as ctx:
            ctx.prec = 3
            amount = "99,999,999,999,999.99"
            record = parse_index(CARD.replace("30,001.07", amount).encode())[0]
            self.assertEqual(record["pence"], 9_999_999_999_999_999)
        for value in ("£1,00.11", "£1.999", "£1e2", "$99.99", "£NaN", "£-0.10"):
            with self.subTest(value=value), self.assertRaises(Infeasible):
                parse_index(CARD.replace("£30,001.07", value).encode())

    def test_detail_roles_legal_identifiers_and_ex_vat_total(self):
        self.assertEqual(
            parse_detail(DETAIL.encode()),
            {
                **COMMON,
                "supplier_number": "00123456",
                "buyer_number": "SC012345",
                "value_pence": 120_000_306,
            },
        )

    def test_no_fallback_to_ppon_lead_authority_or_inclusive_vat(self):
        page = DETAIL.replace(SUPPLIER_ID, "").replace(BUYER_ID, "").replace(VALUE, "")
        self.assertEqual(
            parse_detail(page.encode()),
            {
                **COMMON,
                "supplier_number": None,
                "buyer_number": None,
                "value_pence": None,
            },
        )

    def test_unreported_total(self):
        raw = DETAIL.replace("&#xA3;1,200,003.06", "No data").encode()
        self.assertIsNone(parse_detail(raw)["value_pence"])

    def test_reject_bad_detail(self):
        for invalid in (
            DETAIL.replace(SUPPLIER_ID, SUPPLIER_ID + BUYER_ID),
            DETAIL.replace("00123456", "12"),
            DETAIL.replace("Date payment made", "Other date"),
            DETAIL.replace("1,200,003.06", "invalid"),
            DETAIL.replace("Contracting authority who made the payment", "Other buyer"),
            DETAIL.replace("Buyer A", ""),
            DETAIL + DETAIL,
            CARD,
        ):
            with self.subTest(html=invalid), self.assertRaises(Infeasible):
                parse_detail(invalid.encode())
