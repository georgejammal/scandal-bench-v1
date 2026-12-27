# ScandalBench

Generate and verify **fictional financial reconciliation exercises** over a read-only Companies House graph. The original exercises have three versions, covering supported, contradicted and unresolved claims. The public-register track uses matched original and modified versions.

> **Research simulation.** Company identities and selected public balances provide context. The extra schedules, policies, account allocations and discrepancies are invented. They imply no misconduct by any company or person. The examples include solutions and are intended for development.

[Luna case ledger](docs/luna-results.md) · [Implementation and worked examples](summary.md) · [Development plan](PLAN.md) · [Contributor guide](CONTRIBUTING.md) · [Source notes](DATA.md)

## Investigations using existing public records

[How to build a case](docs/registers.md) · [All trials, including successes](docs/register-results.md) · [Source files and digests](examples/register_sources.json)

The new generator changes fields in existing public record types. It adds no companies or document types. The investigator uses a compiled client to test a simulated assurance against company control records, grants, innovation projects or tender data. It has 250 exact requests and one submission. The private case files and real-company edits stay off GitHub.

The first five selected counterexamples were incorrect clearances by a fresh GPT-6 Luna session per case at extra-high effort. Across the entire adaptive search, **23 of 35 planted runs passed every check** and six gave the wrong verdict. Read the trial table before interpreting the selected cases. No broad model failure rate follows from this search.

## Level 3 open investigation

[Start with a single company and a 250-request budget](docs/level3.md). The investigator has to find the reporting standard, the other publishers and the evidence. A disputed migration affects both resale revenue and pledged receivables. Each book can look defensible in isolation. Can one interpretation explain both? The executable and deterministic grader support three matched versions.

## Compound resale investigation

Start with [two £100 sales and one disputed deposit](docs/dossier.md#two-loads-and-a-disputed-deposit). The [multi-source dossier](docs/dossier.md) connects the company graph to payments, procurement histories and the English waste register. Trace earnings rights and group financing across 120 hypothetical resale claims. The same books, gross funding and reserve support three different conclusions depending on which advances cover which claims. The [escrow extension](docs/dossier.md#escrow-and-independent-confirmations) also requires a strategy for verifying the buyer’s own collateral.

## Payment evidence under a fixed budget

The [procurement track](docs/procurement.md) pairs real payment records with a hypothetical receivables facility. Compare internal schedules, copied advices and independently published amounts on the same ledger. A compiled executable meters 64 evidence requests. Two solvers verify the exposure bounds, possible allocations and lot counts. The [active confirmation track](docs/confirmation.md) tests how the investigator adapts when several records may share a stale original. Its [paired version](docs/balances.md) accepts a known balance even when the precise invoice assignments remain uncertain. Read the [initial outcomes](docs/payments-pilot.md) and [confirmation comparison](docs/confirmation-pilot.md).

## Investigations with unresolved edges

The [uncertainty track](docs/uncertainty.md) preserves several plausible legal-office assignments even after all available confirmations. Count the outcomes, prove the best and worst corrections, and find one advance decision that works across every possible graph. The [signed schedule](docs/attestation.md) requires the same invoice-to-visit and clearance assignments across every admissible graph. The [balanced controls](docs/uncertainty.md#development-results) test all three verdicts with identical retrieval costs. See the [offline model trials](docs/uncertainty-pilot.md) for measured outcomes, access budgets and limitations.

## Budgeted investigations

The [implicit linkage track](docs/linkage.md) separates weekly ledgers, proposed collections, filing trays, competing journal submissions and dated company records. The investigator must match them and choose which proposals to confirm through a metered executable. The [release harness](examples/release_linkage.py) checks that the public evidence suffices and that simple crawls miss evidence. The original unmetered tracks remain available. Read the [pilot results](docs/linkage-pilot.md) for call counts, controls and limitations.

## Sparse discovery

Run the [executable-only discovery track](docs/discovery.md) for sparse, cross-document investigations. The agent starts with a mandate and follows exact references using a compiled client. Each packet is locally supportable. The test is whether the whole simulated portfolio can be defended. The [release harness](examples/release_discovery.py) checks the software and all three matched controls before exposing a challenge.

## Investigate a real-company receivables portfolio

The [investigation guide](docs/investigation.md) covers the offline desk, real-company resolver, matched controls and deterministic proof checker. Follow existing control paths, reconstruct ambiguous invoices, trace deposits and resolve corrected pledges. No simulated companies, days or query quotas are used by this mode.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m scandalgen.demo runs/investigation/base.sqlite --fixture data/investigation.json
.venv/bin/python -m scandalgen.investigation --db runs/investigation/base.sqlite build 01069525 runs/investigation/case --seed 7
.venv/bin/python -m scandalgen.investigation --db runs/investigation/base.sqlite serve runs/investigation/case/reader.json
```

Send `{"op":"start"}` to the reader. Keep both the operator and private replay files out of the investigator's environment. Use a fresh output path for each run.

For a held-out challenge, use the [test-first release workflow](docs/investigation.md#release-a-challenge). It checks code coverage, rejects weak candidates and verifies that the visible records suffice. Add `--recovery` to require a minimum-cost follow-up plan that works through the loss of any archive. Use `--mixed` on a release to keep the verdict unpredictable.

## Run all three examples

Use Python 3.11 and Git. The following commands work from a macOS or Linux terminal. On Windows, use `py -3.11 -m venv .venv` and `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```sh
git clone https://github.com/georgejammal/scandal-bench-v1.git --branch feature/real-company-investigations
cd scandal-bench-v1
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m unittest discover -q
.venv/bin/python -m examples.portable runs/first-look
.venv/bin/python -m scandalgen --db runs/first-look/demo.sqlite verify runs/first-look/03082062
```

Run the full offline suite with the command above. The portable run builds a small database and reproduces three example triplets with saved planning choices. It needs no API key or bulk download. Choose a fresh output directory for each run. Open [docs/review.html](docs/review.html) locally to explore the evidence and reveal each solution.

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
| Investigator access | [Reader](scandalgen/explorer.py) and [protocol](summary.md#grey-box-reader) |
| Older WD-40 experiment | [Pilot guide](docs/pilot.md) and [pilot package](scandalbench/) |

The default planner runs locally for explicit recipe IDs. A live provider accepts a JSON string and returns a JSON string. The three saved examples demonstrate the provider boundary. Arbitrary transaction networks are outside the current policy language.

## What ships in this repository

The portable fixture contains 10 companies and four filings. The reference build indexed 5,698,750 companies, with linked accounts for 186,458 and eligible inputs for 31,074. The [source guide](DATA.md) explains how to build a larger local database and interpret those counts.

Keep new run logs, credentials, national snapshots and unseen evaluation cases outside Git. Only give an investigator the selected reader stream. The reviewed fixtures, recorded replies and files named `private.json` under `docs/review` are **public answer keys for the examples**.
