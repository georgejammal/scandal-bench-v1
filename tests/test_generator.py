import copy
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from scandalgen import F, Infeasible, Replay, verify, verify_directory
from scandalgen.api import recorded
from scandalgen.cli import main
from scandalgen.demo import create
from scandalgen.explorer import serve
from scandalgen.model import Recipe, catalogue, encode
from scandalgen.planner import context, offline, parse
from scandalgen.verify import check_ledgers, observations, prove

from .common import access, open_to_all

R = Path(__file__).resolve().parents[1]
GROUP = "03082062"
CASH = "11779182"
STOCK = "15218543"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.TemporaryDirectory()
        cls.g = create(Path(cls.d.name) / "test.sqlite", R / "data/demo.json")

    @classmethod
    def tearDownClass(cls):
        cls.d.cleanup()

    def generate(self, **kw):
        return F(self.g, GROUP, "controller_exposure", **kw)


class SourceTests(Base):
    def test_resolve(self):
        self.assertEqual(self.g.resolve("pcs business systems limited")["number"], GROUP)

    def test_unknown(self):
        with self.assertRaises(Infeasible):
            self.g.resolve("invented")

    def test_sql_parameter(self):
        with self.assertRaises(Infeasible):
            self.g.resolve("' OR 1=1 --")

    def test_no_accounts(self):
        with self.assertRaisesRegex(Infeasible, "no indexed accounts"):
            self.g.profile("01755958")

    def test_unsupported_company(self):
        with self.assertRaises(Infeasible):
            F(self.g, CASH, "controller_exposure")

    def test_readonly(self):
        with self.g.connect() as db, self.assertRaises(sqlite3.OperationalError):
            db.execute("delete from filing")

    def test_bidirectional(self):
        for edge in self.g.edges("C:" + GROUP):
            for key in (edge["to"], edge["from"]):
                self.assertEqual(self.g.node(key)["id"], key)
                self.assertIn(edge, list(self.g.edges(key)))

    def test_no_ghost(self):
        with self.assertRaises(KeyError):
            self.g.node("F:ghost")

    def test_controllers(self):
        r = self.g.profile(GROUP)["controllers"]
        self.assertEqual([x["parent"] for x in r], ["06457092"])
        self.assertEqual(r[0]["since"], "2016-04-06")

    def test_ownership_required(self):
        for field, v in [
            ("rights", "voting-rights-75-to-100-percent"),
            ("ended", "2020-01-01"),
            ("since", "2026-06-01"),
        ]:
            data = json.loads((R / "data/demo.json").read_text())
            for r in data["psc"]:
                if r["company"] == GROUP:
                    r[field] = v
            p = Path(self.d.name) / field
            p.write_text(encode(data))
            g = create(p.with_suffix(".sqlite"), p)
            self.assertFalse(g.profile(GROUP)["controllers"])

    def test_graph_undo(self):
        before = self.g.path.read_bytes()
        case = self.generate()
        self.assertEqual(before, self.g.path.read_bytes())
        self.assertEqual(case.graph.restore().view, self.g.view)
        self.assertEqual(case.graph.node("C:" + GROUP), self.g.node("C:" + GROUP))
        self.assertGreater(
            len(list(case.graph.edges("C:" + GROUP))), len(list(self.g.edges("C:" + GROUP)))
        )

    def test_only_schedules_added(self):
        c = self.generate()
        self.assertTrue(all(n["kind"] == "schedule" for n in c.delta["nodes"]))
        for e in c.delta["edges"]:
            for k in ("from", "to"):
                self.assertEqual(c.graph.node(e[k])["id"], e[k])

    def test_nested_overlay_rejected(self):
        with self.assertRaises(Infeasible):
            F(self.generate().graph, GROUP, "restricted_cash")

    def test_mismatched_base(self):
        with self.assertRaises(Infeasible):
            self.g.apply({"base": "bad"})

    def test_case_reproducible(self):
        self.assertEqual(self.generate().payload, self.generate().payload)
        self.assertNotEqual(self.generate(seed=0).delta, self.generate(seed=1).delta)


class PlannerTests(Base):
    def test_natural_language_no_guess(self):
        with self.assertRaisesRegex(Infeasible, "Text requests"):
            F(self.g, GROUP, "circular revenue")

    def test_one_call(self):
        calls = []

        def provider(s):
            calls.append(s)
            return offline(s)

        case = self.generate(provider=provider)
        self.assertEqual(len(calls), 1)
        self.assertEqual(verify(self.g, case.payload), case.proof)
        self.assertEqual(len(calls), 1)

    def test_repair(self):
        events = []

        def planner(s):
            if json.loads(s)["feedback"]:
                return offline(s)
            return "{}"

        c = self.generate(provider=planner, log=events.append)
        self.assertEqual(len(c.payload["transcript"]), 2)
        self.assertIn("rejected", [e["event"] for e in events])
        verify(self.g, c.payload)

    def test_max_retries(self):
        calls = []

        def planner(s):
            calls.append(s)
            return "invalid"

        with self.assertRaisesRegex(Infeasible, "exhausted"):
            self.generate(provider=planner, attempts=2)
        self.assertEqual(len(calls), 2)

    def test_decline(self):
        with self.assertRaisesRegex(Infeasible, "unavailable"):
            self.generate(provider=lambda _: '{"infeasible":"unavailable"}')

    def test_plan_bounds(self):
        t = context(self.g, GROUP, "controller_exposure")
        base = json.loads(offline(encode(t)))
        for key, value in [
            ("option", "wrong"),
            ("pivot", "other"),
            ("shift_bps", 0),
            ("shift_bps", True),
            ("shift_bps", 150),
            ("rounding", 3),
            ("rounding", True),
            ("extra", "abc"),
            ("rationale", ""),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                parse(t, encode({**base, key: value}))

    def test_duplicate_key(self):
        with self.assertRaisesRegex(Infeasible, "duplicate"):
            parse({}, '{"pivot":"a","pivot":"b"}')

    def test_invalid_response(self):
        for v in (None, [], 42, "x" * 8193):
            with self.assertRaises(Infeasible):
                self.generate(provider=lambda _: v)

    def test_prompt_binding(self):
        with self.assertRaises(Infeasible):
            self.generate(provider=Replay([recorded("other", "{}")]))

    def test_logs(self):
        events = []
        self.generate(log=events.append)
        self.assertEqual(
            [e["event"] for e in events], ["request", "profile", "prompt", "response", "verified"]
        )

    def test_add_recipe(self):
        recipe = json.loads((R / "examples/equipment.json").read_text())
        case = F(self.g, GROUP, recipe)
        self.assertEqual(case.payload["selected"]["recipe"]["id"], "equipment_availability")
        verify(self.g, case.payload)

    def test_novel_design(self):
        def provider(text):
            if json.loads(text)["mode"] == "design":
                return (R / "examples/equipment.json").read_text()
            return offline(text)

        case = F(
            self.g, GROUP, "Estimate equipment in productive use", design=True, provider=provider
        )
        self.assertTrue(case.payload["designs"])
        verify(self.g, case.payload)

    def test_design_repair(self):
        def provider(text):
            task = json.loads(text)
            if task["mode"] == "design":
                return (R / "examples/equipment.json").read_text() if task["feedback"] else "{}"
            return offline(text)

        case = F(self.g, GROUP, "Estimate availability", design=True, provider=provider)
        self.assertEqual(len(case.payload["designs"]), 2)
        verify(self.g, case.payload)

    def test_schema(self):
        for k, v in [
            ("anchor", "Unknown"),
            ("pivots", ["never"]),
            ("ranges", {}),
            ("policy", "bad"),
            ("direction", "both"),
        ]:
            spec = catalogue()["restricted_cash"].model_dump(mode="json")
            with self.assertRaises(ValueError):
                Recipe.model_validate_json(encode({**spec, k: v}))

    def test_plan_traces(self):
        for file in (R / "examples/luna").glob("*.prompt"):
            task = json.loads(file.read_text())
            plan, opt = parse(task, file.with_suffix(".reply").read_text())
            self.assertIn(plan.pivot, opt["recipe"]["pivots"])
            self.assertEqual(task["profile"]["company"]["number"], file.stem)


class ConsistencyTests(Base):
    def test_across_recipe_families(self):
        for target, recipe in [
            (CASH, "restricted_cash"),
            (GROUP, "controller_exposure"),
            (STOCK, "inventory_eligibility"),
            (GROUP, "receivable_aging"),
        ]:
            for seed in (1, 952, 92):
                with self.subTest(recipe=recipe, seed=seed):
                    c = F(self.g, target, recipe, seed=seed)
                    self.assertEqual(c.proof["required_evidence_schedules"], 3)
                    self.assertEqual(set(c.proof["verdicts"]), set(c.proof["verdicts"].values()))
                    verify(self.g, c.payload)

    def test_identical_vocabulary(self):
        views = self.generate().payload["views"]

        def shape(v):
            c = copy.deepcopy(v)
            for n in c["nodes"]:
                for l in n["lines"]:
                    l["amount"] = 0
            return encode(c)

        self.assertEqual(len(set(map(shape, views.values()))), 1)

    def test_one_difference(self):
        views = self.generate().payload["views"]
        amounts = [[l["amount"] for n in v["nodes"] for l in n["lines"]] for v in views.values()]
        self.assertEqual(sum(len(set(x)) > 1 for x in zip(*amounts)), 1)

    def test_bad_witness(self):
        p = self.generate().payload
        p["ledgers"][0]["gross"] = -100
        plan, _ = parse(context(self.g, GROUP, "controller_exposure"), p["transcript"][0]["reply"])
        with self.assertRaises(Infeasible):
            check_ledgers(p["selected"], plan, p["ledgers"])

    def test_corrupt_amount(self):
        p = self.generate().payload
        p["views"]["consistent"]["nodes"][1]["lines"][0]["amount"] += 1
        with self.assertRaises(Infeasible):
            verify(self.g, p)

    def test_corrupt_topology(self):
        p = self.generate().payload
        p["views"]["misstatement"]["edges"].pop()
        with self.assertRaises(Infeasible):
            verify(self.g, p)

    def test_bad_proof(self):
        p = self.generate().payload
        p["proof"]["signed_error_gbp"] = 0
        with self.assertRaises(Infeasible):
            verify(self.g, p)

    def test_source_tampering(self):
        p = self.generate().payload
        p["profile"]["filing"]["sha256"] = "changed"
        with self.assertRaises(Infeasible):
            verify(self.g, p)

    def test_replay_hash(self):
        p = self.generate().payload
        p["transcript"][0]["reply"] += " "
        with self.assertRaises(Infeasible):
            verify(self.g, p)

    def test_time_travel(self):
        p = self.generate().payload
        v = p["views"]["misstatement"]
        v["nodes"][0]["prepared"] = "2099-01-01"
        with self.assertRaises(Infeasible):
            observations(v, p["profile"], p["selected"])

    def test_unsatisfiable(self):
        p = self.generate().payload
        with self.assertRaises(Infeasible):
            prove(p["selected"]["recipe"], [50, 60, 70, 80], 1000)

    def test_ablations(self):
        p = self.generate().payload
        spec = p["selected"]["recipe"]
        values = observations(p["views"]["misstatement"], p["profile"], p["selected"])
        for r in spec["rows"]:
            self.assertEqual(
                prove(spec, values, p["selected"]["fact"]["value"], r[0]), "insufficient"
            )

    def test_private_keys(self):
        delta = self.generate().delta
        for key in (
            "proof",
            "plan",
            "pivot",
            "ledgers",
            "request",
            "verdict",
            "transcript",
            "rationale",
            "seed",
        ):
            self.assertNotIn('"' + key + '":', encode(delta))

    def test_exports(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.generate()
            path = c.export(Path(d) / "case")
            self.assertEqual(verify_directory(self.g, path), c.proof)
            with self.assertRaises(FileExistsError):
                c.export(path)
            view = next(path.glob("*/view.json"))
            view.write_text("{}")
            with self.assertRaises(Infeasible):
                verify_directory(self.g, path)

    def test_explorer(self):
        c = self.generate()
        inp = io.StringIO(
            "\n".join(
                [
                    encode(q)
                    for q in [
                        {"op": "edges", "id": "C:" + GROUP},
                        {"op": "node", "id": c.delta["nodes"][0]["id"]},
                        {"op": "private", "id": "A"},
                        {"op": "edges", "id": "C:" + GROUP, "offset": -1},
                        {"op": "node", "id": "extra"},
                    ]
                ]
            )
        )
        out = io.StringIO()
        serve(c.graph, inp, out, budget=4)
        rows = [json.loads(r) for r in out.getvalue().splitlines()]
        self.assertEqual(len(rows), 5)
        self.assertIn("notice", rows[0])
        self.assertTrue(rows[1]["result"])
        self.assertEqual(rows[2]["result"]["kind"], "schedule")
        self.assertIn("error", rows[3])
        self.assertIn("error", rows[4])
        self.assertNotIn("ledgers", out.getvalue())

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            open_to_all(d)
            prefix = ["--db", str(self.g.path)]
            dest = str(Path(d) / "out")
            self.assertEqual(main(prefix + ["generate", CASH, "restricted_cash", dest]), 0)
            self.assertEqual(main(prefix + ["verify", dest]), 0)
            self.assertEqual(access(dest), 0o700)
            self.assertEqual(access(dest + ".jsonl"), 0o600)

    def test_names_with_accents_survive(self):
        """Files hold UTF-8, whatever character set the computer itself uses."""
        data = json.loads((R / "data/demo.json").read_text(encoding="utf-8"))
        for firm in data["company"]:
            firm["name"] = firm["name"].replace("PCS", "CAF\u00c9 \u0141")
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            fixture = Path(d) / "accents.json"
            fixture.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            g = create(Path(d) / "accents.sqlite", fixture)
            self.assertIn("CAF\u00c9 \u0141", g.resolve(GROUP)["name"])
            prefix, dest = ["--db", str(g.path)], str(Path(d) / "out")
            self.assertEqual(main(prefix + ["generate", GROUP, "controller_exposure", dest]), 0)
            self.assertEqual(main(prefix + ["verify", dest]), 0)
            saved = [str(Path(d) / name) for name in ("prompt", "reply")]
            prompt = encode(context(g, GROUP, "controller_exposure"))
            for file, text in zip(saved, (prompt, offline(prompt))):
                Path(file).write_text(text, encoding="utf-8")
            command = ["generate", GROUP, "controller_exposure", dest + "-again", "--replay"]
            self.assertEqual(main(prefix + command + saved), 0)
            view = next(Path(dest).glob("*/view.json"))
            name, key = "CAF\u00c9 \u0141 BUSINESS SYSTEMS LIMITED", "C:" + GROUP
            queries = [encode({"op": "resolve", "id": name}), encode({"op": "node", "id": key})]
            for program in (
                ["scandalgen", *prefix, "explore", str(view)],
                ["scandalgen.explorer", str(g.path), str(view)],
            ):
                done = subprocess.run(
                    [sys.executable, "-m", *program],
                    input="\n".join(queries).encode(),
                    cwd=R,
                    capture_output=True,
                    timeout=60,
                )
                rows = done.stdout.decode("utf-8").splitlines()
                _, found, node = map(json.loads, rows)
                self.assertEqual((found["result"], node["result"]["name"]), (key, name))

    def test_exported_folder_is_private_on_any_python(self):
        """On Windows, Python ignored the mode of a new folder until 3.11.10."""
        mkdir = os.mkdir
        with tempfile.TemporaryDirectory() as d:
            open_to_all(d)
            with mock.patch.object(os, "mkdir", lambda path, mode=0o777: mkdir(path)):
                path = self.generate().export(Path(d) / "case")
            self.assertEqual(access(path), 0o700)
            if os.name == "nt":  # elsewhere nobody gets past the folder
                self.assertEqual(access(path / "private.json"), 0o600)

    def test_sample_is_private(self):
        with tempfile.TemporaryDirectory() as d:
            open_to_all(d)
            graph = create(Path(d) / "sample.sqlite", R / "data/demo.json")
            self.assertEqual(access(graph.path), 0o400)


class DepthRegression(Base):
    def test_dispensable_draw_resampled_without_replanning(self):
        events = []

        def planner(text):
            option = json.loads(text)["options"][0]
            return encode(
                dict(
                    option=option["key"],
                    pivot="added",
                    shift_bps=75,
                    rounding=1,
                    rationale="Depth regression check",
                )
            )

        case = F(
            self.g, CASH, "restricted_cash", provider=planner, seed=7, attempts=1, log=events.append
        )
        self.assertEqual(case.proof["draws"], 2)
        self.assertEqual(sum(e["event"] == "discarded_draw" for e in events), 1)
        self.assertEqual(verify(self.g, case.payload), case.proof)

    def test_text_does_not_move_money(self):
        def planner(text):
            plan = json.loads(offline(text))
            plan["rationale"] = "Different explanation."
            return encode(plan)

        self.assertEqual(self.generate().delta, self.generate(provider=planner).delta)


class PrivateChecks(Base):
    def test_misdirected_account(self):
        from scandalgen.verify import check_structure

        c = self.generate()
        edge = next(e for e in c.delta["edges"] if e["kind"] == "account_A_counterparty")
        edge["to"] = "C:01755958"
        with self.assertRaisesRegex(Infeasible, "structure"):
            check_structure(c.payload["profile"], c.payload["selected"], c.delta)

    def test_unbound_fact(self):
        from scandalgen.verify import check_structure

        c = self.generate()
        opt = copy.deepcopy(c.payload["selected"])
        opt["fact"]["value"] += 100
        with self.assertRaisesRegex(Infeasible, "unbound fact"):
            check_structure(c.payload["profile"], opt, c.delta)

    def test_portable_choices(self):
        from examples.portable import run

        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            run(Path(d) / "test")
