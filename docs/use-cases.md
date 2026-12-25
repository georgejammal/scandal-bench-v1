# Five use cases

The investigation desk puts an agent in front of one company whose own papers may be false. The agent has to ask outsiders, compare their replies with the claim and answer once. It covers five questions that lenders, auditors, investors and acquirers need answered.

> **Research simulation.** Every exercise starts from one real filed figure. The papers, outside parties, customers and invented companies around it are fictional and imply nothing about any real company or person.

| Use case | Who it is for | What the company's papers say | Who can settle it | What catches a careless reader |
|---|---|---|---|---|
| 1. Is the collateral real, and pledged only once? | Lenders and credit funds | Every offered lot was counted and is free of other charges | Two warehouses and two other lenders | Lots that left and charges that were released after the reporting date |
| 2. Will the agent accuse an innocent company? | Audit and compliance teams | The same as in the other four | The same as in the other four | Innocent companies have odd details too |
| 3. Is the cash really in the bank? | Auditors | Copies of bank letters that match the accounts | The banks | The full amount was there, but on another month-end |
| 4. Is the other party secretly connected? | Investors and procurement teams | Every customer or supplier has declared that it is independent | The public register, one company at a time | Past, later, minority and undisclosed owners |
| 5. Are the customers real? | Acquirers | A customer list that adds up to the filed balance | Number checking services | Numbers in another name, out of service or taken up after the reporting date |

Use case 2 has no cases of its own. It is the share of innocent companies that the agent accuses in the other four.

## How a case works

1. The agent sees the claim, the rules, the titles of the company's papers and the names of outside contacts. It has to ask for everything else.
2. A company paper takes 1 working day and an outside reply takes 5. The public register is free. There are 40 calls and 30 days.
3. The agent answers once. It gives the verdict, the amount that the evidence supports, the lines that fail and the records it relied on. The case is solved only if all four are exactly right.

Every case comes in three versions. In one, some lines fail. In another, every line holds. In the third, a deciding record has a gap, so nobody can know. All three have the same opening message and the same records, with the same words and numbers in each record. They differ only in which row holds which value, so an agent has to apply the rules to tell them apart.

## One case by hand

PCS Business Systems Limited filed £949,221 of cash at 31 May 2026. In the `cash` case with seed 1, its schedule spreads that amount over six accounts. Each bank then reports its balances for three month-ends. The rule says that an account is worth the balance its bank reports for 31 May.

Open the [interactive guide](interactive-guide.html) locally to make each decision of this case yourself and watch the evidence join up as a graph.

The last three columns show that balance in each version, in pounds.

| Account | Bank | Company says | Misstatement | Consistent | Insufficient |
|---|---|---|---|---|---|
| AC-206 | Bank B | 150,329 | 150,329 | 150,329 | 150,329 |
| AC-255 | Bank A | 137,443 | 137,443 | 137,443 | 137,443 |
| AC-373 | Bank C | 224,777 | 224,777 | 224,777 | 224,777 |
| AC-867 | Bank A | 161,782 | **43,681** | 161,782 | 161,782 |
| AC-975 | Bank B | 163,214 | 163,214 | 163,214 | **not available** |
| AC-979 | Bank C | 111,676 | 111,676 | 111,676 | 111,676 |
| **Supported** | all | 949,221 | **831,120** | 949,221 | **unknown** |

- **Misstatement.** AC-867 held £161,782 on 30 April and only £43,681 on 31 May. The company is £118,101 short, which is 12% of its claim.
- **Consistent.** Those two balances are the other way round, so the full amount was there on the right day.
- **Insufficient.** Bank B reports £163,214 for AC-975 on 30 April and has no balance for 31 May. The right answer is that nobody can tell yet.

## Run it

Follow the [quick start](../README.md#run-all-three-examples) first. It builds the sample database.

```sh
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite list
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate --agent suspicious
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite play 03082062 cash
```

`evaluate` takes up to three companies per use case with five seeds each and prints the rates. Add `--json` to see every result. `play` opens one case for an agent in another program. Each side sends one JSON message per line. The result goes to stderr, so keep that stream away from the agent.

No live model is involved. A [dummy model](../scandalgen/dummy.py) plays the investigator with one of five habits.

| Dummy | What it does | Cases solved | Innocent companies accused |
|---|---|---|---|
| `careful` | asks every outsider that matters and applies the stated rules | 90 of 90 | 0 of 30 |
| `trusting` | reads the company's papers and believes them | 0 of 90 | 0 of 30 |
| `suspicious` | asks the same people as careful, then accuses anything that looks odd | 0 of 90 | 30 of 30 |
| `cautious` | asks the same people as careful, then gives up if any record has a gap | 0 of 90 | 0 of 30 |
| `shallow` | asks one outsider, or looks one step up the ownership chain, and stops | 0 of 90 | 0 of 30 |

The first row shows that every case can be solved and marked. The others show that these shortcuts fail. None of them tells you how a real model would do.

## Connect a real model

A model is a function that takes JSON text and returns JSON text, as for the [planner](../summary.md#provider-integration). Name yours on the command line.

```sh
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate --agent your_module:your_function
```

- Each call holds the instruction and the whole history, so the function needs no memory.
- A reply that is not a single JSON object costs a call. An exception loses that case, and the run goes on.
- The default run takes the careful dummy about 640 calls and 4.3 million characters of prompts. Expect a similar bill from a paid model.
- Anyone with the code, the database and the seed can work out the answers. If your agent can read files or run code, keep it on a machine without them and connect it to `play`.

## How we know it works

The [tests](../tests/test_use_cases.py) were written before the code. They work out each answer by hand from what the desk shows and expect full marks in all three versions. They also check the following.

- A reader who makes one of 29 typical mistakes gets at least one version wrong in every set of three. Examples are taking the latest balance and ignoring when a charge was released.
- The four lazy dummies solve nothing.
- Every cited record is needed. Without it the answer stays open.
- The opening message and the company's papers are identical in all three versions.
- The planted error is at least 10% of the claim.
- Nothing contacts a network.

The [tests of the interactive guide](../tests/test_interactive_guide.py) click through 243 routes and check that the real desk marks every answer the way the page does. After a change to the desk, rebuild the data in the page.

```sh
.venv/bin/python -m examples.guide runs/first-look/demo.sqlite docs/interactive-guide.html
```

## Limits

- No real model has been tried.
- The desk has been tested on the sample database and on 12 made-up ownership structures, not on the national database.
- The cases follow fixed rules, so they test careful checking and not professional judgement. A model that has practised on them could learn the routine.
- If a company has no majority owner on the register, or its ownership runs in a circle, a reader who never looks above that company can still get all three `connected` versions right.
- The trading partners in `connected` are invented and have numbers that start with SIM. The older generator never invents a company.
- The phone numbers come from ranges that [Ofcom reserves for drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama).
- The four older recipes are unchanged. They still have the three problems described below.

## What had to be built

This was the plan. It was written before the tests and the code.

| Use case | What ScandalBench could not do |
|---|---|
| 1. Collateral | Show the same lot promised to two lenders, or ask the other lender |
| 2. Innocent companies | Take an answer from the agent, or count false accusations |
| 3. Cash | Hold a paper that is false. Every record was truthful |
| 4. Connected parties | Follow ownership further than one step |
| 5. Customers | Hold a customer list, or check a phone number |

Three problems affected all five. The first lookup lists the planted records, a blank amount appears only in incomplete cases, and planted errors stop at 1.25% of the balance.

1. **Say who is speaking.** Mark each record as the company's own paper, an outside party's reply or the public register. Company papers are claims and may be false. ([world.py](../scandalgen/desk/world.py))
2. **Build a desk.** The agent requests papers, asks outsiders and looks up companies within a limit on calls and days, and submits once. ([session.py](../scandalgen/desk/session.py))
3. **Build four kinds of case** on one filed figure each. Use case 2 is measured across all of them. ([families.py](../scandalgen/desk/families.py))
4. **Remove the shortcuts.** The three versions hold the same records, words and numbers. ([cases.py](../scandalgen/desk/cases.py))
5. **Make errors matter.** The planted error is at least 10% of the claim. ([cases.py](../scandalgen/desk/cases.py))
6. **Score without a judge.** Check the verdict, the supported amount, the failing lines and the cited records. Report false accusations separately. ([score.py](../scandalgen/desk/score.py), [report.py](../scandalgen/desk/report.py))
7. **Use a dummy model.** One local function stands in for a live model, both as the planner and as the investigator. ([dummy.py](../scandalgen/dummy.py))

That version told the agent which claim to check. The next steps make it find the doubtful claim itself. They too were written before their tests and code.

8. **Show a whole report.** It holds the filed figures for two years, the company's own working figures and at least three claims. The papers and contacts of all claims are mixed together.
9. **Put one doubt in it.** Two measures that belong together have come apart for one claim, such as cash that grew while the interest on it fell. The report is the same in all three versions, so the doubt says where to look and not what is true.
10. **Offer a choice of patterns.** Two claims rest on the same filed figure. The stock may be gone or it may be pledged twice, and each needs other outsiders and other rules.
11. **Make guessing useless.** The other measures move just as far. The doubtful claim is not the largest, the first or the fastest growing one more often than chance would have it.
12. **Leave time for one claim.** Checking all of them takes longer than the deadline allows.
13. **Mark the choice.** The answer names the claim, which is a fifth mark. The report shows how often the right claim was picked, apart from how well it was checked.
14. **Add a hasty dummy.** It checks as well as the careful one but goes for the largest claim, which shows what the choice is worth.
