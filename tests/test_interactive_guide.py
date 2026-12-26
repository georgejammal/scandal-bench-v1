"""The interactive guide, tested by clicking through it.

The page must behave like the desk. So the tests play the page, send the messages it shows to the
real desk and compare. That takes Chrome or Edge, run without a window, a profile or a network.
"""

import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

from examples.guide import CASE, embed, export
from scandalgen.demo import create
from scandalgen.desk import Desk, generate, play
from scandalgen.desk.score import OUTCOMES
from scandalgen.desk.session import COST, FIELD
from scandalgen.dummy import Dummy

R = Path(__file__).resolve().parents[1]
PAGE = R / "docs/interactive-guide.html"
VERSIONS = ("misstatement", "consistent", "insufficient")
PRICE = {0: "free", 1: "1 day", 5: "5 days"}


def find_browser():
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
        if path := shutil.which(name):
            return path
    places = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if base in os.environ:
            places.append(Path(os.environ[base]) / "Google/Chrome/Application/chrome.exe")
            places.append(Path(os.environ[base]) / "Microsoft/Edge/Application/msedge.exe")
    return next((str(path) for path in places if path.is_file()), None)


BROWSER = find_browser()

# Plays the page the way a person would. Without steps it follows the careful choice.
DRIVER = """
<pre id="report"></pre>
<script>
{
  const $ = (q) => document.querySelector(q);
  const all = (q) => [...document.querySelectorAll(q)];
  const gather = (name, value) =>
    Object.fromEntries(all(`[data-${name}]`).map((n) => [n.dataset[name], n.dataset[value] ?? '']));
  const wide = document.documentElement.clientWidth;
  const isCut = (n) =>
    n.getBoundingClientRect().right > wide + 1 ||
    (n.matches('.scroll') && n.scrollWidth > n.clientWidth + 1);
  const cut = () =>
    all('body *:not(#report)').filter(isCut).map((n) => n.outerHTML.slice(0, 80));
  const read = (withText) => ({
    question: $('#question').textContent,
    claim: $('#claim').textContent,
    cut: withText ? cut() : [],
    panelTop: $('#panel').getBoundingClientRect().top / innerHeight,
    daysLeft: Number($('#days-left').textContent),
    form: Boolean($('#answer')),
    options: all('[data-do]').map((b) => ({
      key: b.dataset.do,
      label: b.textContent,
      careful: 'careful' in b.dataset,
      disabled: b.disabled,
      reason: document.getElementById(b.getAttribute('aria-describedby'))?.textContent ?? '',
    })),
    records: gather('node', 'step'),
    nodes: all('[name=evidence]').map((box) => box.value),
    accounts: gather('account', 'state'),
    lines: gather('line', 'state'),
    text: withText ? document.body.innerText : '',
  });
  const tick = (name, wanted) => {
    const wrong = (box) => wanted.includes(box.value) !== box.checked;
    all(`[name=${name}]`).filter(wrong).forEach((box) => box.click());
  };
  const run = ({version, steps, answer, map}) => {
    $(`[name=version][value=${version}]`).click();
    $('#restart').click();
    const full = map || !steps;
    const seen = [read(full)];
    const press = (button) => {
      if (map) scrollTo(0, 0);
      button?.click();
      seen.push(read(full));
    };
    if (steps) steps.forEach((key) => press($(`[data-${map ? 'node' : 'do'}="${key}"]`)));
    else for (let i = 0; i < 20 && !$('#answer'); i++) press($('[data-careful]'));
    if (!$('#answer')) $('[data-do=answer]').click();
    if (answer) {
      tick('verdict', [answer.verdict]);
      tick('evidence', answer.evidence_node_ids);
      $('[name=amount]').value = answer.amount ?? '';
      $('[name=amount]').dispatchEvent(new Event('input', {bubbles: true}));
    } else $('#fill').click();
    $('#send').click();
    const again = () => all('[data-node]').map((n) => {
      n.click();
      const card = $('[data-reply]')?.dataset.reply;
      return {key: n.dataset.node, disabled: n.disabled, card, marked: Boolean($('#result'))};
    });
    return {
      seen,
      messages: all('[data-message]').map((c) => c.textContent),
      marks: gather('mark', 'ok'),
      passed: $('#result').dataset.passed === 'true',
      outcome: $('#result').dataset.outcome,
      said: $('#outcome').textContent,
      shown: all('[data-proof]').map((n) => [n.dataset.proof, n.innerText]),
      needed: all('[data-node] small b').map((b) => b.closest('[data-node]').dataset.node),
      records: $('[data-mark=opened]').innerText,
      lines: gather('line', 'state'),
      again: again(),
    };
  };
  let report;
  try { report = {plays: PLAYS.map(run)}; } catch (error) { report = {error: String(error.stack)}; }
  $('#report').textContent = JSON.stringify(report);
}
</script>
"""


def click_through(plays, width=1200):
    """Play every route in one browser run and return what the page showed."""
    page = PAGE.read_text(encoding="utf-8") + DRIVER.replace("PLAYS", json.dumps(plays))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        copy = Path(d) / "page.html"
        copy.write_text(page, encoding="utf-8")
        command = [
            BROWSER,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-component-update",
            "--disable-extensions",
            "--disable-sync",
            "--host-resolver-rules=MAP * ~NOTFOUND",
            f"--window-size={width},1000",
            f"--user-data-dir={Path(d) / 'profile'}",
            "--dump-dom",
            copy.as_uri(),
        ]
        done = subprocess.run(command, capture_output=True, timeout=120)
    found = re.search(r'<pre id="report">(.+?)</pre>', done.stdout.decode("utf-8"), re.DOTALL)
    if not found:
        raise AssertionError("no report from the page. " + done.stderr.decode(errors="replace"))
    report = json.loads(html.unescape(found[1]))
    if "error" in report:
        raise AssertionError(report["error"])
    return report["plays"]


class Base(unittest.TestCase):
    maxDiff = 2000

    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.d.cleanup)
        cls.graph = create(Path(cls.d.name) / "guide.sqlite", R / "data/demo.json")
        company, use_case, seed = CASE
        cls.cases = generate(cls.graph, company, use_case, seed=seed).cases
        cls.records = {}  # version -> key -> what the desk hands over
        for version, case in cls.cases.items():
            desk = Desk(case, calls=1000, days=1000)
            start = desk.start()
            keys = ["request " + title for title in start["papers"]]
            keys += ["confirm " + contact["name"] for contact in start["contacts"]]
            keys += ["lookup " + start["company"]["number"]]
            cls.records[version] = {k: desk.handle(cls.action(k))["record"] for k in keys}
        cls.start = Desk(cls.cases["consistent"]).start()

    @staticmethod
    def action(key):
        op, name = key.split(" ", 1)
        return {"op": op, FIELD[op]: name}

    @staticmethod
    def cost(key):
        return COST[key.split(" ")[0]]

    @classmethod
    def entries(cls, version, keys):
        """The ids of all the nodes in these records."""
        rows = [row for key in keys for row in cls.records[version][key]["rows"]]
        return [row["id"] for row in rows if "id" in row]


class Page(Base):
    """What can be checked without a browser."""

    def setUp(self):
        self.text = PAGE.read_text(encoding="utf-8")

    def test_it_holds_the_real_case(self):
        block = re.search(
            r'<script type="application/json" id="case">(.+?)</script>', self.text, re.S
        )
        data = json.loads(block[1])
        self.assertEqual(data["start"], self.start)
        self.assertEqual(data["cost"], COST)
        for version, case in self.cases.items():
            self.assertEqual({**data["records"], **data["changes"][version]}, self.records[version])
            answer = {**case.answer, "needs": [" ".join(key) for key in case.answer["needs"]]}
            self.assertEqual(data["answers"][version], answer)
            self.assertEqual(data["outcomes"][version], OUTCOMES[version])

    def test_it_is_up_to_date(self):
        remedy = "rebuild it with examples/guide.py, as docs/use-cases.md explains"
        self.assertEqual(embed(self.text, export(self.graph)), self.text, remedy)

    def test_it_loads_nothing_from_anywhere(self):
        self.assertNotRegex(self.text, r"(?i)https?:|\bsrc=|@import|url\(|fetch\(|XMLHttpRequest")

    def test_it_says_what_is_real_and_what_is_invented(self):
        opening = " ".join(self.text.split('<script type="application/json"')[0].split())
        self.assertIn("Simulation.", opening)
        self.assertIn("come from a real filing", opening)
        self.assertIn("are invented and say nothing about the real company", opening)
        self.assertIn(f"£{self.start['claim']['amount']:,} on 31 May 2026", opening)

    def test_it_says_what_it_leaves_out(self):
        """An agent can do two things that this page has no button for."""
        self.assertEqual({"search", "web"} - set(self.start["actions"]), set())
        self.assertIn("An agent can also search the register and a small pretend web.", self.text)

    def test_it_says_what_a_node_is(self):
        text = " ".join(self.text.split())
        self.assertIn("An account box holds two nodes:", text)
        self.assertIn("Every entry is a node with an id.", text)
        self.assertNotIn("all four parts", text)

    def test_the_documents_point_to_it(self):
        self.assertIn("(docs/interactive-guide.html)", (R / "README.md").read_text("utf-8"))
        self.assertIn("(interactive-guide.html)", (R / "docs/use-cases.md").read_text("utf-8"))


@unittest.skipUnless(BROWSER, "needs Chrome or Edge")
class Clicks(Base):
    """What a person sees while clicking."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        guided = [{"version": version} for version in VERSIONS]
        others = [cls.wander(Random(seed), VERSIONS[seed % 3]) for seed in range(240)]
        needed = [" ".join(key) for key in cls.cases["consistent"].answer["needs"]]
        cheap = [key for key in cls.records["consistent"] if cls.cost(key) < 5]
        route = [*(key for key in cheap if key not in needed), *needed[::-1]]
        taps = [{"version": version, "steps": route, "map": True} for version in VERSIONS]
        with ThreadPoolExecutor() as pool:
            narrow = pool.submit(click_through, taps, width=500)
            played = click_through(guided + others)
        cls.guided = dict(zip(VERSIONS, played))
        cls.others = list(zip(others, played[3:]))
        cls.narrow = narrow.result()

    @classmethod
    def wander(cls, rng, version):
        """A route and an answer. Many are nearly right, so that each mark gets tested alone."""
        records, truth = cls.records[version], cls.cases[version].answer
        needed = [" ".join(key) for key in truth["needs"]]
        steps = rng.sample(list(records), rng.randint(0, len(records)))
        if rng.random() < 0.6:
            steps = rng.sample(needed, len(needed)) + rng.sample(steps, min(2, len(steps)))
            steps = list(dict.fromkeys(steps))
        answer = {part: truth[part] for part in ("verdict", "amount", "evidence_node_ids")}
        nodes = truth["evidence_node_ids"]
        others = [node for node in cls.entries(version, steps) if node not in nodes]
        others = rng.sample(others, min(2, len(others)))
        few, wrong, many = nodes[1:], nodes[:1] + others[:1], nodes + others
        swaps = {
            "verdict": rng.choice(VERSIONS),
            "amount": rng.choice([None, 0, cls.start["claim"]["amount"], 831120, 831121]),
            "evidence_node_ids": rng.choice([few, wrong, many, others]),
        }
        for part in rng.sample(list(swaps), rng.choice([0, 1, 1, 2, 3])):
            answer[part] = swaps[part]
        return {"version": version, "steps": steps, "answer": answer}

    def replay(self, version, result):
        """Send the page's own messages to the real desk."""
        desk = Desk(self.cases[version])
        desk.start()
        replies = [desk.handle(json.loads(message)) for message in result["messages"]]
        for reply in replies[:-1]:
            self.assertIn("record", reply)
        self.assertTrue(replies[-1].get("submitted"), replies[-1])
        return desk.result

    def test_every_node_and_line_is_drawn(self):
        for version, result in self.guided.items():
            first, last = result["seen"][0], result["seen"][-1]
            records = self.records[version]
            sheet = records["request Cash schedule"]["rows"]
            self.assertEqual(set(first["records"]), set(records))
            self.assertEqual(set(first["records"].values()), {""})
            self.assertEqual(len(first["accounts"]), len(sheet))
            self.assertEqual(set(first["accounts"].values()), {"unknown"})
            order = [json.loads(m) for m in result["messages"][:-1]]
            steps = {f"{a['op']} {a[FIELD[a['op']]]}": str(i) for i, a in enumerate(order, 1)}
            self.assertEqual({k: v for k, v in last["records"].items() if v}, steps)
            expected = {}
            for line in sheet:
                rows = records["confirm " + line["bank"]]["rows"]
                at_close = {
                    r["ref"]: r["balance"] for r in rows if r["date"] == self.start["close"]
                }
                balance = at_close[line["ref"]]
                state = "gap" if type(balance) is str else "holds"
                expected[line["ref"]] = (
                    state if balance in (line["stated"], "not available") else "fails"
                )
                self.assertEqual(
                    last["lines"][f"{line['ref']} {line['bank']}"], expected[line["ref"]]
                )
                self.assertIn(f"Cash schedule {line['ref']}", last["lines"])
            self.assertEqual(last["accounts"], expected)

    def test_every_decision_lists_every_option_with_its_cost_and_a_reason(self):
        everyone = set(self.records["consistent"])
        for result in [*self.guided.values(), *(result for _, result in self.others)]:
            for view in result["seen"]:
                self.assertTrue(view["question"].strip())
                opened = {key for key, step in view["records"].items() if step}
                options = {option["key"]: option for option in view["options"]}
                self.assertEqual(len(options), len(view["options"]))
                asks = set(options) - {"answer"}
                self.assertEqual(asks, everyone - opened)
                self.assertNotEqual("answer" in options, view["form"])
                for key, option in options.items():
                    self.assertGreater(len(option["reason"].split()), 4, option)
                    if key != "answer":
                        self.assertIn(PRICE[self.cost(key)], option["label"])
                        self.assertEqual(option["disabled"], self.cost(key) > view["daysLeft"])
                careful = [key for key, option in options.items() if option["careful"]]
                self.assertEqual(len(careful), 0 if view["form"] else 1)

    def test_the_guided_route_is_the_careful_one_and_solves_every_version(self):
        for version, result in self.guided.items():
            sent = []

            def model(prompt, sent=sent):
                sent.append(json.loads(Dummy()(prompt)))
                return json.dumps(sent[-1])

            expected = play(self.cases[version], model)
            messages = [json.loads(message) for message in result["messages"]]
            self.assertEqual(messages[:-1], sent[:-1])
            for part in ("verdict", "amount"):
                self.assertEqual(messages[-1][part], sent[-1][part])
            nodes = [message["evidence_node_ids"] for message in (messages[-1], sent[-1])]
            self.assertEqual(*map(set, nodes))
            self.assertTrue(result["passed"])
            self.assertEqual(30 - result["seen"][-1]["daysLeft"], expected["days_used"])
            self.assertTrue(self.replay(version, result)["passed"])

    def test_any_other_route_is_marked_as_the_desk_marks_it(self):
        solved = 0
        for asked, result in self.others:
            with self.subTest(asked=asked):
                real = self.replay(asked["version"], result)
                marks = {part: ok == "true" for part, ok in result["marks"].items()}
                self.assertEqual(marks, real["checks"])
                self.assertEqual(result["passed"], real["passed"])
                self.assertEqual(result["outcome"], real["outcome"])
                self.assertEqual(30 - result["seen"][-1]["daysLeft"], real["days_used"])
                solved += real["passed"]
        self.assertGreater(solved, 20)
        self.assertGreater(len(self.others) - solved, 100)

    def test_the_form_offers_every_node_that_was_opened_and_no_other(self):
        """That includes the copies and the other months, which are the traps."""
        plays = [*self.guided.items(), *((a["version"], result) for a, result in self.others)]
        for version, result in plays:
            for view in result["seen"]:
                opened = [key for key, step in view["records"].items() if step]
                nodes = self.entries(version, opened) if view["form"] else []
                self.assertEqual(sorted(view["nodes"]), sorted(nodes))

    def test_the_graph_shows_the_nodes_of_the_fraud_once_the_answer_is_marked(self):
        plays = [*self.guided.items(), *((a["version"], result) for a, result in self.others)]
        for version, result in plays:
            answer = self.cases[version].answer
            opened = [key for key, step in result["seen"][-1]["records"].items() if step]
            seen = set(answer["evidence_node_ids"]) <= set(self.entries(version, opened))
            shown = [proof.split(" ") for proof, _ in result["shown"]]
            expected = answer["evidence_node_ids"] if seen else []
            self.assertEqual([node for nodes in shown for node in nodes], expected)
            for proof, text in result["shown"]:
                for node in proof.split(" "):
                    self.assertIn(node, text)

    def test_the_marked_answer_shows_what_it_took(self):
        """The records that were needed, the ones that nobody opened and the lines of the fraud."""
        plays = [*self.guided.items(), *((a["version"], result) for a, result in self.others)]
        for version, result in plays:
            last = result["seen"][-1]
            needs = {" ".join(key) for key in self.cases[version].answer["needs"]}
            opened = {key for key, step in last["records"].items() if step}
            self.assertEqual(set(result["needed"]), needs & opened)
            for key in needs:
                self.assertEqual(key.split(" ", 1)[1] in result["records"], key not in opened)
            for ref, state in last["accounts"].items():
                if "request Cash schedule" in opened:
                    expected = state if state in ("fails", "gap") else "says"
                    self.assertEqual(result["lines"][f"Cash schedule {ref}"], expected)

    def test_nothing_shows_before_it_is_asked_for(self):
        openings = {result["seen"][0]["text"] for result in self.guided.values()}
        self.assertEqual(len(openings), 1)
        for version, result in self.guided.items():
            for view in result["seen"]:
                opened = {key for key, step in view["records"].items() if step}
                known = self.amounts(version, opened)
                for amount in self.amounts(version, set(self.records[version])) - known:
                    self.assertNotIn(amount, view["text"])
                # What decides an account stays in sight. Other months may scroll away.
                for amount in self.amounts(version, opened, date=self.start["close"]):
                    self.assertIn(amount, view["text"])

    def amounts(self, version, keys, date=None):
        rows = [row for key in keys for row in self.records[version][key]["rows"]]
        rows = [row for row in rows if date is None or row.get("date", date) == date]
        values = [row.get("stated", row.get("balance")) for row in rows]
        return {f"£{value:,}" for value in values if type(value) is int}

    def test_the_claim_names_the_filing_it_comes_from(self):
        source = self.start["claim"]["filed"]["source"]
        for result in self.guided.values():
            for view in result["seen"]:
                self.assertIn(source[:14], view["claim"])

    def test_replies_can_be_read_again_after_the_answer_and_nobody_new_can_be_asked(self):
        for result in [*self.guided.values(), *(result for _, result in self.others)]:
            opened = {key for key, step in result["seen"][-1]["records"].items() if step}
            for node in result["again"]:
                self.assertTrue(node["marked"])
                self.assertEqual(node["disabled"], node["key"] not in opened)
                if node["key"] in opened:
                    self.assertEqual(node["card"], node["key"])

    def test_a_narrow_window_shows_the_reply_and_cuts_nothing_off(self):
        for result in [*self.guided.values(), *self.narrow]:
            for view in result["seen"]:
                self.assertEqual(view["cut"], [])
        for result in self.narrow:
            for before, view in zip(result["seen"], result["seen"][1:]):
                if before["records"] != view["records"]:
                    self.assertLess(view["panelTop"], 0.5)

    def test_every_outcome_is_explained(self):
        said = {}
        for _, result in self.others:
            said.setdefault(result["outcome"], set()).add(result["said"])
        self.assertEqual(set(said), {word for row in OUTCOMES.values() for word in row.values()})
        for sentences in said.values():
            self.assertEqual(len(sentences), 1)
        self.assertEqual(len(set().union(*said.values())), len(said))


if __name__ == "__main__":
    unittest.main()
