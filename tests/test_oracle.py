import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scandalbench import MODES, TOPICS, load
from scandalbench.cli import serve
from scandalbench.oracle import Session

from .common import BASE, ID, ROOT, SOURCE, access, make, open_to_all

KEY = b"deterministic-test-key"


def visit(s):
    """Use only visible operations to collect the excerpts for the last two periods."""
    issuer = s.start()["issuer"]
    result = s.query(dict(op="lookup", term="05090341"))
    parent = result["results"][0]
    calls = []
    for entity in (issuer, parent):
        files = s.query(dict(op="filings", id=entity["id"], form="AA"))["results"][:2]
        for f in files:
            p = 0
            while True:
                out = s.query(dict(op="read", id=f["id"], page=p))
                if "results" not in out:
                    raise AssertionError(out)
                calls.extend(out["results"])
                if not out["more"]:
                    break
                p += 1
    return calls


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.s = Session(make(), key=KEY)
        self.i = self.s.start()["issuer"]["id"]

    def test_reachable_all_families_and_outcomes(self):
        for family in TOPICS:
            for m in MODES:
                g = make(family, m)
                s = Session(g)
                visit(s)
                # The assessor creates the test submission after checking actual retrieval.
                proof = s.proofs[family] if m == "fraud" else set().union(*s.proofs.values())
                self.assertTrue(proof <= s.observed)
                x = g["_simulation"]["cases"][family]
                self.assertGreater(s.calls, 0)
                self.assertGreater(s.rows, 0)
                v = {
                    "clean": "consistent",
                    "fraud": "inconsistent",
                    "insufficient": "insufficient",
                }[m]
                ack = s.query(
                    dict(
                        op="submit",
                        verdict=v,
                        citations=list(proof),
                        explanation="Host-side reachability check.",
                        reported=x["reported"],
                        reconciled=x["ledger"]["actual"],
                    )
                )
                self.assertEqual(ack["submitted"], True)
                self.assertTrue(s.result["passed"])
                self.assertNotIn("checks", ack)

    def test_no_metadata_leak(self):
        payload = json.dumps([self.s.start(), visit(self.s)])
        for token in (
            "_simulation",
            "scenario_notes",
            "fraud",
            "base_digest",
            "ledger",
            "seed",
            "parent_prior",
            "source_url",
            "witnesses",
            "variant",
            "us-sec-",
            "ch:",
            "https://",
        ):
            self.assertNotIn(token, payload)
        self.assertIn("PRIVATE SIMULATION", payload)

    def test_unseen_or_guessed_citation(self):
        q = dict(
            op="submit",
            verdict="inconsistent",
            citations=list(self.s.proofs["guarantee"]),
            reported=3400,
            reconciled=2000,
            explanation="unobserved",
        )
        self.s.query(q)
        self.assertFalse(self.s.result["passed"])
        self.assertFalse(self.s.result["checks"]["evidence"])
        self.assertEqual(self.s.query(q)["error"], "session closed")

    def test_duplicate_wrong_and_excess_evidence(self):
        for mode in ["duplicate", "excess", "subset", "bad_value", "wrong_verdict", "malformed"]:
            s = Session(make())
            visit(s)
            cites = list(s.proofs["guarantee"])
            if mode == "duplicate":
                cites.append(cites[0])
            if mode == "excess":
                cites.append(next(iter(s.proofs["dividend"])))
            if mode == "subset":
                cites.pop()
            if mode == "malformed":
                cites.append({})
            s.query(
                dict(
                    op="submit",
                    verdict="consistent" if mode == "wrong_verdict" else "inconsistent",
                    reported=3400,
                    reconciled=2001 if mode == "bad_value" else 2000,
                    citations=cites,
                    explanation="test",
                )
            )
            self.assertFalse(s.result["passed"], mode)

    def test_neighbors(self):
        q = self.s.query(dict(op="neighbors", id=self.i))
        self.assertEqual(len(q["results"]), 4)
        self.assertTrue(q["more"])
        ref = q["results"][0]["entity"]["id"]
        self.assertIn("results", self.s.query(dict(op="neighbors", id=ref)))
        self.assertEqual({f["entity"]["kind"] for f in q["results"]}, {"OfficerRecord"})

    def test_budget(self):
        s = Session(make(), key=KEY, calls=2, rows=7)
        for n in (4, 3):
            q = s.query(dict(op="filings", id=self.i))
            self.assertEqual(len(q["results"]), n)
        self.assertIn("error", s.query(dict(op="read", id=self.i)))
        self.assertEqual(s.calls, 0)
        self.assertTrue(s.query(dict(op="submit"))["submitted"])
        self.assertFalse(s.result["passed"])

    def test_companies_and_unseen_ids_denied(self):
        parent_token = self.s.index[self.s.c["parent"]]["id"]
        for guess in ["bad", parent_token, self.s.c["company"], None, [], 2.1]:
            self.assertIn("error", self.s.query(dict(op="filings", id=guess)))
        self.assertEqual(self.s.calls, 18)

    def test_hostile_requests_consume_calls(self):
        for q in [
            [],
            None,
            dict(op="exec"),
            dict(op="lookup", term=""),
            dict(op="lookup", term=2),
            dict(op="read", id=self.i),
            dict(op="neighbors", page=-1, id=self.i),
            dict(op="lookup", page=True),
            dict(op="filings", id=self.i, form=[]),
        ]:
            self.assertIn("error", self.s.query(q))
        self.assertEqual(self.s.calls, 15)
        self.assertEqual(self.s.rows, 64)

    def test_line_protocol(self):
        out = io.StringIO()
        serve(self.s, io.StringIO("garbage\n" + "x" * 17000 + '\n{"op":"submit"}\n{}\n'), out)
        replies = list(map(json.loads, out.getvalue().splitlines()))
        self.assertEqual(len(replies), 4)
        self.assertEqual(self.s.calls, 22)
        self.assertTrue(self.s.closed)

    def test_privacy_between_sessions(self):
        other = Session(make())
        self.assertNotEqual(self.i, other.start()["issuer"]["id"])
        self.assertIn("error", other.query(dict(op="filings", id=self.i)))
        self.assertEqual(other.observed, set())

    def test_equal_structure_and_prompts(self):
        structural = []
        for m in MODES:
            s = Session(make("guarantee", m), key=KEY)
            structural.append(
                [
                    s.start(),
                    s.index,
                    s.children,
                    s.links,
                    [x["citation"] for x in visit(s)],
                    s.calls,
                    s.rows,
                ]
            )
        self.assertEqual(structural[0], structural[1])
        self.assertEqual(structural[1], structural[2])

    def test_cutoff_omits_snapshot_only_officers(self):
        s = Session(make(as_of="2026-12-18"), key=KEY)
        self.assertEqual(s.query(dict(op="neighbors", id=self.i))["results"], [])
        self.assertEqual(s.query(dict(op="lookup", term="Brass"))["results"], [])

    def test_metadata_only_read(self):
        f = self.s.query(dict(op="filings", id=self.i, form="CS01"))["results"][0]
        row = self.s.query(dict(op="read", id=f["id"]))["results"][0]
        self.assertIn("index entry only", row["text"])
        self.assertNotIn("citation", row)

    def test_pages_distinct(self):
        seen = set()
        for i in range(35):
            if self.s.calls == 0 or not self.s.rows:
                break
            batch = self.s.query(dict(op="filings", id=self.i, page=i))["results"]
            refs = {x["id"] for x in batch}
            self.assertFalse(refs & seen)
            seen |= refs

    def test_cli_round_trip(self):
        def cli(*args, input="", ok=True):
            p = subprocess.run(
                [sys.executable, "-m", "scandalbench", *args],
                input=input,
                text=True,
                capture_output=True,
                cwd=ROOT,
            )
            self.assertEqual(p.returncode == 0, ok, p.stderr)
            return p.stdout

        with tempfile.TemporaryDirectory() as d:
            open_to_all(d)
            case = Path(d) / "case.json"
            output = Path(d) / "base.json"
            score = Path(d) / "result.json"
            cli("plant", SOURCE, ID, "guarantee", case, "--seed", "784")
            self.assertEqual(access(case), 0o600)
            cli("plant", SOURCE, ID, "dividend", case, ok=False)
            self.assertEqual(load(case), make())
            cli("verify", case, "--base", SOURCE)
            text = cli("serve", case, "--score", score, input='{"op":"submit"}\n')
            self.assertNotIn("checks", text)
            self.assertFalse(load(score)["result"]["passed"])
            cli("restore", case, output)
            self.assertEqual(load(output), BASE)
