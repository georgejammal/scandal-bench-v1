# Handoff: the investigation desk

This is the state on 26 December 2026. It covers the branch `feature/fraud-investigation-benchmark`, which starts from `main` at `77cdf89`. Claude, the AI assistant that built the branch, wrote it for whoever takes over.

## In short

ScandalBench is an exam for AI investigators. We take a real UK company, plant an invented fraud around it, and see whether an AI finds the fraud and can prove it.

**Example.** PCS Business Systems filed £949,221 of cash at 31 May 2026. That figure is real, and the rest is invented. The company's list says that account AC-867 held £161,782 of it. The bank says £43,681. The AI has to ask the banks and compare their replies with the list. Then it hands in its verdict, the amount that holds and the ids of the two graph nodes that prove it.

- **Finished:** the questions, the exam room, the answer key, the marks and nine dummy players. All 489 tests pass.
- **Not finished:** no real AI has taken the exam, so there is no result yet. [Seven things are missing](#what-is-left-before-a-real-ai-can-be-evaluated) before one can. I would start with the first.
- **Waiting for the project lead:** which AI, which dataset and what it may cost.

### Three rules that still apply

The project lead set them. Ask before you break one.

1. **Do not push to origin.** The repository there is public.
2. **Do not call a live model** until the project lead names one. Use the dummy.
3. **Write the steps first, then the tests, then the code.** For a bug, write the failing test before the fix. Run all the tests before you report anything as done.

[CLAUDE.md](CLAUDE.md) repeats these rules for everyone who works with Claude. If one of them changes, change both files.

## Get it running

The branch is not on GitHub. The project lead can pack it into one file for you. These two commands also work if the repository is deep inside a Windows folder, where the plain ones fail.

```sh
git -c core.longpaths=true clone -b feature/fraud-investigation-benchmark path/to/scandal-bench-v1 copy
git -C copy bundle create ../fraud-investigation-benchmark.bundle feature/fraud-investigation-benchmark
```

Clone from that file and set it up. You need Python 3.11 or newer.

```sh
git clone -b feature/fraud-investigation-benchmark fraud-investigation-benchmark.bundle scandal-bench-v1
cd scandal-bench-v1
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m unittest discover -q
.venv/bin/python -m examples.portable runs/first-look
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate
```

- On Windows, use `py -3.12 -m venv .venv` and `.venv\Scripts\python.exe`. If `pip` complains about a long path, put the environment into a folder with a short one.
- The tests took about three minutes on the computer that I used. Twelve of them click through a web page and are skipped without Chrome or Edge.
- I ran everything with Python 3.12, on Windows and on Linux. For 3.11 I only checked that the code can be read. My environment had the versions in `requirements.lock`, but I didn't run the `pip` line itself.

Then open [the interactive guide](docs/interactive-guide.html) in a browser and play the example above. After that, read [the use case guide](docs/use-cases.md). It explains every kind of case and works through four of them by hand.

## How it fits together

```text
real register and accounts   bulk.py, facts.py, graph.py
        |                    a company, a kind of case and a seed go in
        v
questions                    desk/cases.py and the files it uses
        |                    three versions: false, true, nobody can tell
        v
exam room                    desk/session.py  <-- one JSON action per call -->  AI or dummy
        |                    one answer: verdict, amount, node ids
        v
marks and report             desk/score.py, desk/report.py
```

All of these files are in `scandalgen/`.

| Part of the benchmark | Files | What they do |
|---|---|---|
| Real data | `bulk.py`, `facts.py`, `graph.py`, `fetch.py` | Read the UK company register. They were there before. I only fixed file protection and accented names on Windows |
| Questions, one claim | `desk/world.py`, `families.py`, `ownership.py`, `payments.py` | Build the papers, the outsiders, the invented companies and the people |
| Questions, a whole report | `desk/suspicion.py`, `signs.py`, `filings.py`, `web.py` | Build a report that speaks against none, one or two of its claims |
| Putting a case together | `desk/cases.py` | Makes the versions and refuses any case that is unclear or gives itself away |
| Answer key | `desk/rules.py` | Applies the stated rules and names the nodes that show a fault |
| Updated graph | `desk/layer.py` | Adds the invented facts to the real graph as nodes and edges |
| Exam room | `desk/session.py` | Everything that the AI sees passes through here |
| Marks | `desk/score.py`, `desk/report.py` | Compare the answer with the key and count the results |
| Dummy | `dummy.py` | Nine fixed ways to play, so that the exam can be tried for free |

Four things help when you read the code.

- **The three versions hold the same words and numbers, in different rows.** So nothing gives the answer away until the AI has opened the right record.
- **`UNREAD` and `None` are different.** `UNREAD` means that nobody has opened the record yet. `None` means that it was opened and has a gap, which is a finding.
- **The dummy uses the same `rules.py` as the answer key.** Its perfect score alone proves little. The tests have their own solver, `Notebook`, which works only from what the desk shows.
- **There are three generations of code.** `scandalbench/` is an early pilot. `scandalgen/` is the generator that was there before. `scandalgen/desk/` is this work. Don't test an AI on the four older recipes of the generator, because [they give their answers away](docs/use-cases.md#what-had-to-be-built).

## What I did, and why

I measured the repository against the project's slide deck and closed one gap after another. The project lead chose which gap came next. The order was always the same: write down the steps, write tests that fail, write the code, then break the code on purpose to see whether the tests notice.

The deck isn't in the repository, so ask the project lead for it. What slides 13 to 15 say is in pictures, so a text search doesn't find it.

| Slides | What they ask for | State |
|---|---|---|
| 5 | The AI decides where to look, what to test, which files to request and whom to contact | Done |
| 11, 12 | A company report, locked tables, outsiders such as banks, a deadline, key events, SEC data and a search of public sources | Done, but apart from the filed figures all of it is invented |
| 13 | A locked graph of real data, plus 3 to 5 fraud nodes planted with an accountant | The graph is done. Most false claims take more nodes, and no accountant has seen them |
| 14, 15 | Node ids as the answer, an exact match, F1 and no AI as a judge | Done. Verdict, amount and opened records are extra marks |
| 1 | A test of AI agents | **Not done.** No real AI has taken the exam |

### Step by step

| Step | What I built | Why | Main commits |
|---|---|---|---|
| 0 | Nothing yet. I read the deck and the repository and proposed five use cases | They follow public reports about real scandals: [Frank](https://fortune.com/2025/04/01/wall-street-charlie-javice-jpmorgan-chase-bank-of-america-fraud-bernie-madoff-synthetic-data/) (fake customers), [Wirecard](https://www.irishtimes.com/business/financial-services/wirecard-and-ey-germany-the-anatomy-of-a-flawed-audit-1.4710898) (missing cash), [NMC Health](https://uk.finance.yahoo.com/news/nmc-health-reveals-almost-3bn-195222667.html) (hidden links) and [MFS](https://cms.law/en/gbr/legal-updates/mfs-collapse-and-the-double-pledging-risk) (alleged double pledging). The fifth asks whether the AI accuses an innocent company | `cc5f123` |
| 1 | The desk: cases about cash, collateral, connected parties and customers, in three versions each, with exact marks and a dummy | The old generator wrote sums in which every document told the truth. An AI could not ask anybody or hand in an answer | `18f5c12`, `fc078fa` |
| 2 | The interactive guide to the cash example | People should be able to see the graph and make every decision themselves | `86fb4bb` |
| 3 | Whole reports, in which the AI finds the doubtful claim itself | Slide 5 asks the AI to decide where to look and what to test | `18d624c`, `f661b5f` |
| 4 | Private files and accented names on Windows | In a shared folder, other users could open the answer files, and a name like CAFÉ stopped the program | `c53b828`, `dd8c96c` |
| 5 | People, addresses, payments and a search by name | Slide 13 shows a CEO who owns the company that was paid $12M | `2df76d1` |
| 6 | Reports with none, one or two doubtful claims and several kinds of sign | Every report had one doubt of the same kind, which an AI could learn | `758b7b0`, `ff0b374` |
| 7 | Purchases of companies, a bank that checks account numbers, and dated events | Slides 11 and 12 name them | `d8100f1`, `01fbd7e` |
| 8 | Older filings and a pretend web | Slide 12 names SEC data and a search of public sources | `758d93f`, `e292f3c` |
| 9 | Graph nodes as evidence, and the updated graph | Slides 13 to 15 ask for them | `cec830c`, `09f84e1` |

The [46 steps](docs/use-cases.md#what-had-to-be-built) behind this were written before the code, and each names its file. The commit messages say what went wrong on the way.

### Decisions that stand

| Decision | Reason | Whose |
|---|---|---|
| The company's papers can be false, and only outsiders settle a claim | That is what fraud looks like | Mine, after the slides |
| Three versions of every case | An AI that always shouts fraud gets only one verdict in three right | Mine |
| Asking costs days, and there is a deadline | The AI has to choose whom to ask | Slide 11 |
| A planted error is at least 10% of the claim | The old generator stopped at 1.25%, which an auditor might wave through | Mine |
| Exact marks, F1 as a second score, and no AI as a judge | We planted the fraud, so we know the answer | Slide 15 |
| The evidence is a set of node ids. Verdict and amount stay as extra marks | With ids alone, "innocent" and "nobody can tell" would look the same | Project lead |
| The AI must also have opened every record that it takes | An innocent company has no nodes to cite, so anybody could guess the empty list | Mine. **The project lead has not commented on it yet** |
| Any UK company will do, not only banks. Few real accounts, invented directors | The project lead chose to keep it that way | Project lead |
| All people are invented | A made-up fraud must not point at a real person | Mine, after the old importer |
| The filings and the web are invented | The real web knows nothing about invented suppliers, and it changes, so two AIs would not get the same exam | Mine, agreed by the project lead |
| The written explanation gets no marks | Slide 14 wants no free text in the answer | Slide 14 |

## What I checked, so that you don't have to

| Check | Result | Do it again |
|---|---|---|
| All tests | Windows: 489 pass. Linux: 477 pass, and 12 are skipped because there was no browser | After every change |
| Small faults planted in copies of the code, about 750 in all | The tests missed some in every round, so I added tests. Now they catch every fault that changes a result | After a larger change in `desk/` |
| Fresh cases on real and made-up companies | 9,933 answers in the last round, no mistake | After a change in `desk/` |
| Strange and broken answers | 135,000 of them. No crash, no leak and no wrong mark | After a change in `session.py` or `score.py` |
| Mistakes and guesses | None of 56 typical mistakes gets all versions of a case right, and none of 38 ways to guess finds a doubtful claim in half of the reports. [The tests](docs/use-cases.md#how-we-know-it-works) try them all | When you add a kind of case or a sign |
| A larger dataset | I made up 6,000 companies in the official file format. They loaded in 6 seconds, and the careful dummy solved all 13,727 cases from random ones | When the real data arrives |
| The size of a full run with the careful dummy | Sample database: 190 cases, 2,182 calls, 31.6 million characters. The 6,000 companies: 330 cases, 3,891 calls, 52 million characters, because more companies fit | When the texts change |

The scripts for these checks were throwaway code and are not in the repository. The tests are.

### Traps I fell into

These gave answers away, in the old recipes or in my first drafts. Look for them first when you add a kind of case.

- **A blank that only one version has.** It gave away "nobody can tell".
- **The latest value.** Whoever took the last bank balance got all three versions right in 49% of the cash cases.
- **The number of rows.** In a first draft, the page of a guilty supplier could list one owner and that of an honest one three. Now each lists three.
- **A date that points at the culprit.** A purchase was dated on the day the deciding owner took over.
- **Distance and length.** Events that counted lay further from the reporting date, and remarks that counted were longer.

These cost me time.

- **Tests that pass by luck.** Six did, because of the random numbers in use. Try other seeds.
- **The interactive guide holds a copy of one case.** Rebuild it after a change to the desk. A test fails until you do. On Windows, Git may list the page as changed when only its line endings are.

  ```sh
  .venv/bin/python -m examples.guide runs/first-look/demo.sqlite docs/interactive-guide.html
  ```

- **The examples, tables and commands in the use case guide are tested too.** The number of tests in the README is not, so change it by hand.

## What is left before a real AI can be evaluated

I checked this on 26 December with stand-ins and changed no code. A first small trial needs points 1, 2, 3 and 7. Points 4 to 6 should come before the full run. Point 7 can start as soon as the AI is known.

### 1. Accept replies the way AIs write them

- **Now:** `read()` in `desk/session.py` accepts a reply only if all of it is one JSON object, with at most 8,192 characters. AIs often put it into a code block or write a sentence first. The careful dummy solves 22 of 22 cases. With a code block around the same replies it solved 0, because each refusal costs a call.
- **Build:** take the one JSON object out of a code block or out of the text around it. Refuse the reply if there is none or more than one.
- **Done when** this player scores the same as `Dummy()`:

  ```python
  def in_a_code_block(prompt):
      return "```json\n" + Dummy()(prompt) + "\n```"
  ```

### 2. Survive a busy AI service

- **Now:** `play()` ends the case at the first error and keeps only the name of the error. The printed report calls that "No answer given", so an outage looks like a bad AI. With 2% of the calls failing, 3 of 22 cases were lost. With a wrong key the whole run ends in "solved 0" and no warning.
- **Build:** try again after growing pauses. Stop the run if nothing gets through. Report lost cases apart from the score.
- **Done when** a dummy whose every 20th call fails solves as many cases as one that never fails, and the report says how often it had to try again.

### 3. Save everything as it happens

- **Now:** `evaluate()` in `desk/report.py` prints at the very end, and `play()` throws the conversation away. If a run stops halfway, all of it is lost, and nobody can see why the AI failed.
- **Build:** write each finished case to a file under `runs/`, which Git ignores. Keep the whole conversation, the case (company, kind, seed, version), the AI's exact name and settings, the tokens, the cost, the commit and the database id (`graph.id`). When a run starts again, skip what is there. These files hold answers, so close them with `private()` from `bulk.py`.
- **Done when** a run that was stopped and started again gives the same report as one that never stopped, and no question was paid for twice.

### 4. Play several cases at once

- **Now:** one call after another. If a reply takes 10 seconds, a full run takes 6 hours on the sample database and 11 hours on a larger one.
- **Build:** play a few cases side by side, with a limit that you can set. The calls within a case stay in order.
- **Done when** the report is the same with one case at a time and with eight.

### 5. Pick companies and seeds

- **Now:** `eligible()` in `desk/cases.py` lists companies by number, and the `evaluate` command takes the first ones. Out of 6,000 companies it took numbers 1, 2 and 3 for the cash cases. The seeds of the cases always start at 1, so everybody with the code knows them.
- **Build:** draw the companies at random, with a seed for the draw, and stop once there are enough. Don't check every company first. The `list` command does, and it took 40 seconds for 6,000. Let the operator choose the seeds of the cases as well.
- **Done when** the same seed for the draw gives the same companies and another one gives others.

### 6. Play each case more than once

- **Now:** once. But an AI can answer differently the next time, and even 330 cases are not many. A score of 50% could be off by about 5 points. For a single kind with 45 cases it could be off by about 15.
- **Build:** a number of repeats, and the likely range next to every share.
- **Done when** the report shows both.

### 7. Connect the AI

- **Now:** `evaluate --agent module:function` takes any function that turns JSON text into JSON text. Nobody has written one for a real AI.
- **Build:** one small module for the chosen service, with a time limit for each call. The key comes from an environment variable and never goes into the repository, a prompt or a log. The tests must run without it, as [CONTRIBUTING.md](CONTRIBUTING.md) asks.
- **Cost:** almost 90% of all the text that is sent repeats the message before. A service that charges less for repeated text saves a lot here.
- **Safety:** anyone with the code, the database and the seed can work out the answers. An AI that can open files or run code must run on another computer. For that there is the `play` command, which sends and reads one JSON message per line. It plays one case and doesn't add up results, and the link between the two computers isn't built either.
- **Good to know:** the AI sees its earlier actions in every call, but not its earlier thoughts. Decide whether you want that.

## How to run the evaluation

1. **Load the data.** [DATA.md](DATA.md) has the commands. The program reads three kinds of public files from Companies House and refuses anything else: the company list, the owners and the accounts. The first two must have the same date, and no accounts file may be newer. Another format needs a converter to the tables in `bulk.py`.
2. **See what fits.** A company must be active. Its accounts must have ended at least 60 days before the date of the register, and they must show at least £50,000 of cash, stock, trade debtors, trade creditors, fixed assets or money owed by group companies. A whole report also needs the figures of the year before. Banks mostly have loans and deposits instead, so most kinds of case probably won't fit them.
3. **Let the dummies play on it.** `careful` must solve every case, and `suspicious` only the quiet reports. If not, repair the cases before you pay for anything.
4. **Do a small trial.** `--companies 1 --seeds 1` makes 22 cases, and the careful dummy needs about 230 calls for them. Read every conversation. No real AI has read the rules yet, so some of them may be unclear, and that would be our mistake and not the AI's.
5. **Settle the open decisions below.** Any later change to the cases or the marks makes the old scores useless.
6. **Do the full run.** With enough companies it has 330 cases: 3 companies and 5 seeds for each kind. The careful dummy sends 52 million characters, which I estimate at 13 to 17 million tokens. A real AI may need more. `--companies` and `--seeds` change the size.
7. **Report more than one number.** Give the share of cases solved, each kind on its own, how many innocent companies it accused, and how often it held back when nobody could tell. Put the [dummies](docs/use-cases.md#run-it) next to it.

```sh
.venv/bin/python -m scandalgen.desk --db private/uk.sqlite list
.venv/bin/python -m scandalgen.desk --db private/uk.sqlite evaluate
.venv/bin/python -m scandalgen.desk --db private/uk.sqlite evaluate --agent suspicious
.venv/bin/python -m scandalgen.desk --db private/uk.sqlite evaluate --agent your_module:your_function --companies 1 --seeds 1
.venv/bin/python -m scandalgen.desk --db private/uk.sqlite evaluate --agent your_module:your_function
```

## Decisions for the project lead

| Question | What to know | Needed before |
|---|---|---|
| Which AI, how do we reach it, and what may it cost? | See point 7 and the size of a run | Connecting it |
| Which dataset? | See steps 1 and 2 above | Loading it |
| How large should a fraud be? | Slide 13 plants 3 to 5 nodes. One false line takes 2 to 6, but most false claims hold several lines. Over many companies and seeds, cash took 2 to 4 nodes, payments 8 to 20 and fake customers 8 to 40 | The full run |
| Does the extra mark for opened records stay? | Without it, an empty list for an innocent company counts even as a guess | The full run |
| Which accountant judges the cases? | Slides 13 and 14 plant the fraud with one. So far nobody has judged the rules, the signs or the stories | Publishing a score |
| Who keeps the final cases secret? | Everybody with the code can solve a case whose seed they know. Use new seeds for the final run (point 5) and tell nobody | Publishing a score |

## Where to find more

| You want to know | Look here |
|---|---|
| Every kind of case, with examples worked out by hand | [docs/use-cases.md](docs/use-cases.md) |
| What the benchmark can't do | [Its limits](docs/use-cases.md#limits) |
| Where the data comes from | [DATA.md](DATA.md) |
| How the older generator works | [summary.md](summary.md) |
| What the repository's owner planned | [PLAN.md](PLAN.md). The desk covers much of milestone 3. The secret cases and the record of the AI's version and cost are still open. I did not touch workstream A or the adapter in workstream B |
