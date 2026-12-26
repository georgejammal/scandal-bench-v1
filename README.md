# ScandalBench

Generate and verify **fictional financial reconciliation exercises** over a read-only Companies House graph. Each exercise has three versions. In one the claim reconciles, in one it conflicts with the evidence, and in one a missing observation makes both outcomes possible.

> **Research simulation.** Company identities and selected public balances provide context. The extra schedules, policies, account allocations and discrepancies are invented. They imply no misconduct by any company or person. The examples include solutions and are intended for development.

[Implementation and worked examples](summary.md) · [Development plan](PLAN.md) · [Contributor guide](CONTRIBUTING.md) · [Source notes](DATA.md)

## Run all three examples

Use Python 3.11 and Git. The following commands work from a macOS or Linux terminal. On Windows, use `py -3.11 -m venv .venv` and `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```sh
git clone https://github.com/georgejammal/scandal-bench-v1.git
cd scandal-bench-v1
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m unittest discover -q
.venv/bin/python -m examples.portable runs/first-look
.venv/bin/python -m scandalgen --db runs/first-look/demo.sqlite verify runs/first-look/03082062
```

Expect 480 tests to pass. Eleven of them click through a web page and are skipped without Chrome or Edge. The portable run builds a small database and reproduces three example triplets with saved planning choices. It needs no API key or bulk download. Choose a fresh output directory for each run. Open [docs/review.html](docs/review.html) locally to explore the evidence and reveal each solution.

## Investigate a company whose papers may be false

The investigation desk covers seven use cases. Is the collateral real and pledged only once? Is the cash really in the bank? Is the other party secretly connected? Are the customers real? Did the money go to a director's own company? Does it own the companies it says it bought? And does the agent accuse innocent companies? The company's own papers prove nothing, so the agent has to ask outsiders. It proves its answer with the ids of the graph nodes that show what is wrong.

In an `open` case nobody says what to check. The agent gets a whole company report, and something may speak against none, one or several of its claims. Some of that lies outside the report, in what the company filed before or on a small pretend web that the agent can search. Both are invented, and nothing goes online. The agent has to notice which claims are doubtful, because there is no time to check them all.

```sh
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite list
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate
.venv/bin/python -m scandalgen.desk --db runs/first-look/demo.sqlite evaluate --use-case open
```

A dummy model plays the investigator, so this runs offline. [Seven use cases](docs/use-cases.md) has worked examples, the limits and the way to connect a real model. Open the [interactive guide](docs/interactive-guide.html) locally to make each decision of the cash example yourself.

## Generate a new case

```sh
.venv/bin/python -m scandalgen list
.venv/bin/python -m scandalgen --db runs/first-look/demo.sqlite generate 11779182 restricted_cash runs/new-case --seed 92
.venv/bin/python -m scandalgen --db runs/first-look/demo.sqlite verify runs/new-case
```

The same transformation is available in Python after the portable run.

```python
from scandalgen import F, Graph, verify

graph = Graph("runs/first-look/demo.sqlite")
case = F(graph, "11779182", "restricted_cash", seed=92)
print(verify(graph, case.payload))
print(list(case.graph.edges("C:11779182")))
assert case.graph.restore().id == graph.id
```

| What you want to change | Start here |
|---|---|
| Company lookup, accounts and control links | [Graph](scandalgen/graph.py) and [importers](scandalgen/bulk.py) |
| Supported scenario families | [Policies](scandalgen/specs/) and [custom example](examples/equipment.json) |
| Language model | [Planner](scandalgen/planner.py) and [adapter instructions](summary.md#provider-integration) |
| Simulation and consistency proofs | [Generator](scandalgen/engine.py) and [verifier](scandalgen/verify.py) |
| Investigation use cases | [Desk](scandalgen/desk/) and [guide](docs/use-cases.md) |
| Investigator access | [Reader](scandalgen/explorer.py) and [protocol](summary.md#grey-box-reader) |
| Older WD-40 experiment | [Pilot guide](docs/pilot.md) and [pilot package](scandalbench/) |

The default planner runs locally for explicit recipe IDs. A live provider accepts a JSON string and returns a JSON string. The three saved examples demonstrate the provider boundary. Arbitrary transaction networks are outside the current policy language.

## What ships in this repository

The portable fixture contains 10 companies and four filings. The reference build indexed 5,698,750 companies, with linked accounts for 186,458 and eligible inputs for 31,074. The [source guide](DATA.md) explains how to build a larger local database and interpret those counts.

Keep new run logs, credentials, national snapshots and unseen evaluation cases outside Git. Only give an investigator the selected reader stream. The reviewed fixtures, recorded replies and files named `private.json` under `docs/review` are **public answer keys for the examples**.
