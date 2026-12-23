import csv
import io
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from lxml import etree as xml

from scandalgen.bulk import build, extend
from scandalgen.facts import amount, extract
from scandalgen.fetch import download
from scandalgen.graph import Graph

HEADER = """<html xmlns:x="http://www.xbrl.org/2003/instance" xmlns:ix="http://www.xbrl.org/2013/inlineXBRL">
<x:context id="c"><x:entity><x:identifier scheme="http://www.companieshouse.gov.uk/">11779182</x:identifier></x:entity>
<x:period><x:instant>2025-12-31</x:instant></x:period></x:context>
<x:unit id="gb"><x:measure>iso4217:GBP</x:measure></x:unit>"""
ITEM = '<ix:nonFraction name="e:CashBankOnHand" contextRef="c" unitRef="gb" format="ixt:numcommadot">16,569,747</ix:nonFraction>'


def facts(header=HEADER, body=ITEM):
    return extract((header + body + "</html>").encode(), "11779182", "2025-12-31")


class Xbrl(unittest.TestCase):
    def test_context(self):
        self.assertEqual(facts()[0]["value"], 16569747)

    def test_amount_scale(self):
        self.assertEqual(amount(xml.fromstring('<n sign="-" scale="3">9.125</n>')), -9125)

    def test_wrong_currency(self):
        self.assertEqual(facts(HEADER.replace("GBP", "EUR")), [])

    def test_different_firm(self):
        self.assertEqual(facts(HEADER.replace("11779182", "03082062")), [])

    def test_segment(self):
        self.assertEqual(facts(HEADER.replace("</x:entity>", "<x:segment/></x:entity>")), [])

    def test_future(self):
        self.assertEqual(facts(HEADER.replace("2025", "2030")), [])

    def test_unrecognized(self):
        self.assertEqual(facts(body=ITEM.replace("CashBankOnHand", "Unsupported")), [])

    def test_conflicting_duplicate(self):
        self.assertEqual(facts(body=ITEM + ITEM.replace("747", "123")), [])

    def test_identical_duplicate(self):
        self.assertEqual(len(facts(body=ITEM + ITEM)), 1)

    def test_malformed_numbers(self):
        for s in ("5,45", "N/A", "1,000.12", "1e20", "-----"):
            self.assertEqual(facts(body=ITEM.replace("16,569,747", s)), [])

    def test_unknown_transform(self):
        self.assertEqual(facts(body=ITEM.replace("numcommadot", "unknown")), [])

    def test_nil(self):
        self.assertEqual(
            facts(
                body=ITEM.replace(
                    "name=",
                    'xmlns:i="http://www.w3.org/2001/XMLSchema-instance" i:nil="true" name=',
                )
            ),
            [],
        )


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.path = Path(self.d.name)
        self.db = self.path / "graph.sqlite"
        sink = redirect_stdout(io.StringIO())
        sink.__enter__()
        self.addCleanup(sink.__exit__, None, None, None)
        header = [
            "CompanyNumber",
            "CompanyName",
            "CompanyStatus",
            "IncorporationDate",
            "Accounts.LastMadeUpDate",
            "Accounts.AccountCategory",
            "Mortgages.NumMortOutstanding",
        ] + ["SICCode.SicText_" + str(i) for i in range(1, 5)]
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(header + ["ignored"] * 20)
        w.writerow(
            [
                "11779182",
                "WJR DEVELOPMENTS UK LIMITED",
                "Active",
                "21/01/2019",
                "31/12/2025",
                "SMALL",
                "10",
                "41100",
            ]
            + [""] * 23
        )
        self.register = self.archive(
            "BasicCompanyDataAsOneFile-2026-12-22.zip", "basic.csv", f.getvalue()
        )
        self.accounts = self.archive(
            "Accounts_Bulk_Data-2026-12-12.zip",
            "Prod_11779182_20251231.html",
            HEADER + ITEM + "</html>",
        )

    def archive(self, file, name, body):
        p = self.path / file
        with zipfile.ZipFile(p, "w") as z:
            z.writestr(name, body)
        return p

    def test_ingest(self):
        build(self.db, [self.register, self.accounts], True)
        self.assertEqual(
            Graph(self.db).profile("11779182")["filing"]["facts"][0]["value"], 16569747
        )

    def test_seal_guard(self):
        build(self.db, [self.register], True)
        with self.assertRaises(ValueError):
            build(self.db, [])
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o400)

    def test_resume(self):
        build(self.db, [self.register, self.register], True)

    def test_archive_changed(self):
        build(self.db, [self.register])
        self.register.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            build(self.db, [self.register])

    def test_missing_registry(self):
        with self.assertRaises(ValueError):
            build(self.db, [self.accounts], True)

    def test_unfinished(self):
        build(self.db, [self.register])
        with self.assertRaises(ValueError):
            Graph(self.db)

    def test_psc_incomplete(self):
        p = self.archive("psc-snapshot-2026-12-22_1of2.zip", "p.txt", "{}\n")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            build(self.db, [self.register, p], True)

    def test_future_source(self):
        p = self.accounts.rename(self.path / "Accounts_Bulk_Data-2027-01-01.zip")
        with self.assertRaisesRegex(ValueError, "future"):
            build(self.db, [self.register, p], True)

    def test_extension(self):
        build(self.db, [self.register], True)
        b = self.db.read_bytes()
        out = self.path / "extended.sqlite"
        extend(self.db, out)
        build(out, [self.accounts], True)
        self.assertEqual(self.db.read_bytes(), b)
        self.assertNotEqual(Graph(out).id, Graph(self.db).id)

    def test_url_path_blocked(self):
        with self.assertRaises(ValueError):
            download(self.path, "../x")
