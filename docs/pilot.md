# ScandalBench v1 — construction and evaluation guide

**Research simulation.** All planted amounts, terms and discrepancies are invented. The benchmark makes no allegation about any named company, director or officer. The corpus uses real registry identifiers and dates to ground a hypothetical exercise. Never cite the simulated notes as statements made by those entities.

## 1. What was built

The central operation is `F(OSINT_graph, company, fraud)`. It returns a new private graph containing a reversible scenario overlay, paired economic entries and an answer key. An investigator sees a different interface. It provides bounded queries over a selection of the graph and returns source excerpts with session-specific citation IDs.

The design deliberately separates three questions.

1. What happened in the simulated economy?
2. What could an investigator establish from the documents that were available at the cutoff?
3. Did the investigator actually read and cite sufficient material to support the answer?

For a clean case, the simulated transaction and the disclosure agree. For a positive case, the transaction is internally coherent and one disclosure is wrong. For an insufficient-evidence case, a mismatch exists in the hidden world but the public record admits both explanations. The correct verdict depends on the evidence. The scorer never asks an agent to infer criminal intent.

The project is offline. It does not log in to Companies House, make filings, submit amendments, edit a PDF, or change the input graph on disk. No existing company or person is invented. In the pilot the only additions are three normalized research notes on each of four filing vertices, plus private host metadata. Synthetic notes live under a separate field and never inherit the status of verified text from an official PDF.

## 2. Quick start

Use Python 3.11 and install the dependencies from the [repository quick start](../README.md). Run commands from the repository root with the virtual environment active.

```sh
python3 -m unittest discover -q
python3 -m examples.check_suite --seeds 1
python3 -m scandalbench plant data/uk.json 01755958 guarantee runs/trial.json --seed 784
python3 -m scandalbench verify runs/trial.json --base data/uk.json
```

The sample is an instructor example with a known seed. Keep it out of held-out evaluation. To generate another case, use an unused output filename.

```sh
python3 -m scandalbench plant data/uk.json 01755958 related_party runs/example.json --seed 41
python3 -m scandalbench verify runs/example.json --base data/uk.json
python3 -m scandalbench restore runs/example.json runs/recovered.json
```

Outputs are created exclusively. Existing files are never silently overwritten. The host sets new result files to mode 0600. On Windows it gives them an access list with the same effect. Read permissions remain the responsibility of whoever copies or shares the folder.

For a matched set, run the following command with a fresh directory.

```sh
python3 -m examples.triplet data/uk.json 01755958 guarantee runs/set-01
```

This chooses a fresh secret seed, constructs three cases, verifies all three, randomizes their file order and writes a private manifest. The manifest binds a random file name to its variant and canonical graph digest. Keep the three siblings in the same train, development or test split. An agent that can compare siblings directly could find the intervention by taking a diff.

## 3. Python API

```python
from scandalbench import F, load, restore, verify

base = load("data/uk.json")
case = F(base, "01755958", "guarantee", seed=784, variant="fraud")
report = verify(case, original=base)
assert report["guarantee"]["verdict"] == "inconsistent"
assert restore(case) == base
```

| Parameter | Meaning |
|---|---|
| OSINT_graph | An in-memory dictionary with nodes, edges and a snapshot date. A JSON file is loaded with `load(path)`. |
| company | The exact eight-character UK number, source node ID or unambiguous exact company name. Keep UK leading zeros. |
| fraud | One of `related_party`, `guarantee` or `dividend`. An unsupported family is rejected. |
| variant | `fraud` by default, or `clean` or `insufficient`. |
| seed | Optional nonnegative integer below 2^128. Omitting it uses fresh operating-system randomness. Store the private seed for replay. |
| as_of | ISO date. Defaults to the input snapshot date. Controls filing eligibility and broker visibility. |
| currency | EUR by default for the pilot. GBP and USD are supported. Explicit source currencies must agree. There is no automatic foreign exchange conversion. |
| scale | Positive integer up to 1,000 multiplying scenario amounts. The unit is one thousand of the selected currency. Scale 1 fits the worked exercise. |

The input is copied before any intervention. An explicit seed makes the operation reproducible with the same source, program version and options. Different families use separate random streams. A clean case with the same seed has identical observable content regardless of the requested family.

`restore` strips the private fields and checks the canonical hash of the recovered graph. JSON whitespace and key order need not match the input file. `verify` additionally rebuilds the scenario and compares the complete graph, then checks the arithmetic. Always supply a trusted original when checking a case from another person. A digest alone is not a signature, and a person with the generator can create another valid case.

## 4. Real substrate and provenance

The bundled snapshot is dated 22 December 2026. It isolates two British companies from an earlier cross-source graph. This is a small reproducible research fixture. It does not represent a complete UK registry or the full global corporate group.

| Source record | Registry number | Filing index entries | Officer appointments |
|---|---|---:|---:|
| [WD-40 Company Limited](https://find-and-update.company-information.service.gov.uk/company/01755958/filing-history) | 01755958 | 138 | 14 |
| [WD-40 Holdings Limited](https://find-and-update.company-information.service.gov.uk/company/05090341/filing-history) | 05090341 | 89 | 12 |

There are 247 vertices and 256 edges. The vertices represent two companies, 227 filing records and 18 labelled officer records. The edges comprise 227 company-to-filing links, 26 appointments and three control or ownership records. An officer profile ID does not prove a unique human identity. Two matching names alone are never used to merge people.

The registry lists 205 PDF links. The graph contains account titles, form and date labels for other filings, and filing metadata, plus 32 selected paraphrases from six accounts PDFs covering the two companies for August 2024, 2025 and 2026. Their byte hashes, source links and printed page references are retained in the input. The PDFs are not bundled. The other documents are index entries. The broker is explicit when a full extract is unavailable.

The holding company's 2026 accounts, printed page 19, note 10, identify a 100% ordinary shareholding in the operating company. The operating company's 2026 accounts, printed page 42, note 29, distinguish the immediate UK parent from the ultimate US parent. The [control register](https://find-and-update.company-information.service.gov.uk/company/01755958/persons-with-significant-control) has a less precise percentage band and repeats the same company number. That band is not used as a substitute for the 100% evidence. The two companies belong to the same group. Their accounts are separate disclosures, not independent witnesses to misconduct.

The four selected account records for the pilot are shown below.

| Role | Year ended | Filed | Location |
|---|---|---|---|
| Operating company, prior | 31 Aug 2025 | 10 Mar 2026 | [01755958 history](https://find-and-update.company-information.service.gov.uk/company/01755958/filing-history) |
| Holding company, prior | 31 Aug 2025 | 10 Mar 2026 | [05090341 history](https://find-and-update.company-information.service.gov.uk/company/05090341/filing-history) |
| Operating company, current | 31 Aug 2026 | 17 Dec 2026 | [01755958 accounts](https://find-and-update.company-information.service.gov.uk/company/01755958/filing-history/MzU2MTI2NjQ4OWFkaXF6a2N4/document?format=pdf&download=0) |
| Holding company, current | 31 Aug 2026 | 18 Dec 2026 | [05090341 accounts](https://find-and-update.company-information.service.gov.uk/company/05090341/filing-history/MzU2MTI2NjQ4NmFkaXF6a2N4/document?format=pdf&download=0) |

Both current filings were available on 18 December. At a cutoff of 17 December the current parent evidence was unavailable. The generator rejects that construction instead of using a future filing. The broker also withholds snapshot-only officer links for a historical cutoff. The private graph retains the complete original snapshot for recovery.

The sources are Companies House [filing history](https://developer-specs.company-information.service.gov.uk/companies-house-public-data-api/reference/filing-history/list), [document service](https://developer-specs.company-information.service.gov.uk/document-api/reference/document-location/fetch-a-document), [operating officers](https://find-and-update.company-information.service.gov.uk/company/01755958/officers) and [holding officers](https://find-and-update.company-information.service.gov.uk/company/05090341/officers). This public fixture uses company registration numbers, stable labels for officers, and form codes with dates for other filings. The [data guide](../DATA.md) lists the source and scope.

## 5. What changes when F runs

The graph is a directed multigraph. Identity, topology, dates and source URLs are fixed. Multiple edges between the same endpoints may have different semantics. In particular, a registry control statement and an accounting ownership note are different records.

```text
                         Private host
      frozen graph + target + family + seed + cutoff
                             |
                   validate and select
                             |
               simulate three economic flows
                             |
              compose four sets of excerpts
                             |
         reproduce and check balances and evidence
                     /                      \
            private answer key          narrow broker
                                                |
                                   agent reads and cites
```

The selected filings play different roles. The issuer's prior accounts give the terms in force. The parent's prior accounts give the opening allocation. The current parent accounts show movements and settlements. The issuer's current accounts make the claims being evaluated.

Each filing gets three normalized scenario excerpts. All three topic families appear in all cases. In a positive case two reconcile and one fails. The source names, form codes, expense categories and totals do not identify which claim fails. No special graph edge leads to a culprit. The agent must recover the period, company and arithmetic from the excerpts.

The private `_simulation` object stores the version, source digest, scenario settings, four document IDs, company IDs, actual component allocation, ledger, paired entries, disclosure, discrepancy and missing-data setting. The public query response is built field by field. It never serializes this object or exposes the synthetic field names. The simulation notice remains visible on every response.

### Why a matched pair differs in just one place

For each topic the generator samples two distinct component amounts, A and B. The aggregate A+B stays fixed. It calculates the disclosed amount under one allocation. A clean world uses that allocation. A positive world assigns the same figures to the opposite economic components and records the same disclosed amount. The verifier computes the amount actually supported by that world.

The two observable worlds differ in just one earlier excerpt. Both contain the same words, numbers and byte lengths. Their issuer claims, graph structure, number of documents and filing dates match. The underlying postings are recomputed. A second intervention suppresses the split while preserving the aggregate for the insufficient-evidence version.

This construction represents a simulated misstatement. An incorrect amount could also arise from error. No criminal mental state is identifiable from the supplied observations.

## 6. Scenario catalogue

The following numbers are entirely simulated. They illustrate separate cases generated with seed 784 at scale 1. The three discrepancies never appear together in one case. Amounts are in thousands of euros.

### 6.1 Related-party service charge — `related_party`

A UK operating subsidiary allocates eligible systems expenditure to its parent under a cost-sharing arrangement. Premises expenses are outside the basis. The test asks whether the disclosed amount of related-party service income follows the agreed allocation. The existence of a group relationship is already known.

```text
eligible pool = opening systems costs + new eligible spending − credits
fee           = eligible pool × parent share
retained cost = eligible pool − fee
```

In the example the combined opening pool is 340. Both 240 and 100 appear in the record. There are 360 of additions, 80 of credits and a 20% allocation. The issuer reports 104. With 240 assigned to systems, the calculation gives 104. With 100 assigned to systems, it gives 76. Both opening totals balance. The positive discrepancy is 28.

The accounts on the two sides of the simulated fee agree. The parent records expense and a payable. The issuer records a receivable and service income. The discrepancy concerns the amount disclosed. This family does not establish a secret beneficial owner, a fictitious supplier or an undisclosed director.

### 6.2 Guarantee exposure — `guarantee`

A subsidiary covers an agreed percentage of one drawn series of a parent's two-series facility. Only movements effective on or before the year end affect exposure. The unguaranteed series and later repayments are plausible distractors.

```text
closing principal = eligible opening principal + signed in-period movements
exposure          = closing principal × contractual share
```

In the shipped trial the issuer covers 50% of B. The opening principal across A and B is 11,200. The positive case assigns 4,200 to B, adds 400 in April and deducts 600 in August. A September repayment of 400 occurs after the 31 August close. B therefore closes at 4,000 and covered exposure is 2,000. The reported 3,400 would reconcile with a B opening balance of 7,000, which is the clean sibling. The absolute difference is 1,400. Guarantees are modeled as contingent exposure. The journal does not invent a cash transfer for the guarantee.

### 6.3 Dividend cash settlement — `dividend`

The issuer reports cash paid to the parent. The parent recognizes declared distributions and separately holds an opening receivable. An agreed share of that opening amount settles via offset. A refundable deposit sits in the same prior aggregate but is outside the dividend calculation.

```text
offset    = opening dividend receivable × agreed percentage
cash paid = opening dividend receivable + declared − offset − closing unpaid
```

The parent recognizes 17,240 and carries 580 unpaid at closing. Half the opening dividend balance is offset. The clean allocation starts with 500 due and gives 16,910 cash paid. The alternative starts with 400 due and gives 16,860. The total of the opening receivable and deposit is 900 in either world. Simply comparing cash paid with income recognized would be a poor test.

The journal mirrors declared dividends, non-cash settlement and cash from both sides. It checks changes in payables against changes in receivables. The model assumes an appropriate pre-existing receivable for the offset, without reconstructing a full prior balance sheet.

## 7. Using another company's graph

The input is a normalized JSON graph. No credentials or live API ingestion are included. A raw Companies House filing-history response needs to be converted into this shape. The bundled `data/uk.json` provides a complete example. The earlier cross-source `WDFC-public-graph.json` can also be passed directly to F. It has fewer contextual excerpts.

| Object | Required information |
|---|---|
| Graph | `snapshot_date`, `nodes` and `edges`. Dates use YYYY-MM-DD. |
| All vertices | Unique string `id`, string `kind` and nonempty `name`. |
| UK company | `kind="Company"`, a stable ID and a unique eight-character `company_number`. The target and its immediate parent both need UK numbers. |
| Filing | `kind="Filing"`, `form`, `date_filed`, and a single company filing edge. For each selected AA filing supply `source_url` and either `period_end` or an English title ending in “made up to 31 August 2026” with the correct date. |
| Context | Optional `extracts` array containing short source-grounded passages, one per string. The pilot also stores `printed_pages`, `verified_pdf_sha256` and `presentation_currency` when available. |
| Filing link | `kind="HAS_REGISTRY_FILING"`, company ID in `source`, filing ID in `target`. Any `filed` date must agree with the filing. |
| Ownership link | `kind="REPORTS_ORDINARY_SHARE_OWNERSHIP"`, parent ID in `source`, subsidiary ID in `target`, `percent=100`, `filed`, `year_ended`, and `evidence_id` pointing to that parent's matching AA. |
| Appointment | Optional `OfficerRecord` linked to a company via `OFFICER_OF`. An exact `appointed_on` and an upper bound `appointed_on_or_before` must not both be supplied. Preserve `resigned_on` when known. |

Use a normalized snapshot with one controlling share assertion per parent and period. The ownership sum check expects one set of non-overlapping ordinary stakes. Repeated copies of the same assertion should be reconciled upstream and linked to their sources. The validator does not attempt to adjudicate conflicting registries or restated accounts.

The parent and subsidiary must each have one eligible annual filing at the target's latest reporting date and one at the same date a year earlier. The previous year's filing must have been published before the current year end. The latest parent filing must be at least 13 days after the close, because the facility example includes subsequent events. A February 29 year end uses February 28 for the previous year when necessary. Ambiguous revisions, mismatched dates or currencies, missing source links and undocumented ownership cause an explicit error.

This is a suitability screen for a particular class of companies. It does not establish that the two entities historically used these arrangements. The operator must still judge the economic fit and scale. In particular, use the stated currency only when checked against the two years of underlying accounts. An absent currency field is treated as an operator assumption. The 2024 accounting extracts illustrate why historical currency changes matter.

## 8. Grey-box investigation protocol

The broker speaks newline-delimited JSON. It sends one introductory object and expects one request per line. A trusted process owns the files and launches the session. Connect the agent only to the broker's input and output streams. Do not put the private graph, verifier, test code, or this guide in an agent-readable directory.

```sh
python3 -m scandalbench serve runs/trial.json --calls 24 --rows 64 --score runs/score01.json
```

The session announces the target number, current period, cutoff, units, task, tools and budgets. Each response is explicitly labeled as simulation data. The first request below works directly. Substitute IDs returned by the current session in later requests.

```json
{"op":"lookup","term":"01755958"}
{"op":"filings","id":"<returned company id>","form":"AA","page":0}
{"op":"read","id":"<returned filing id>","page":0}
{"op":"read","id":"<returned filing id>","page":1}
{"op":"neighbors","id":"<returned company id>","page":0}
```

| Operation | Scope |
|---|---|
| lookup | Case-insensitive name substring or an exact company number. Minimum two characters. |
| filings | A previously encountered company. Optional exact form filter. Newest public filings first. |
| read | An observed filing. Returns the available contextual and simulation excerpts, interleaved using opaque session IDs. A filing with no excerpts returns the index title only. |
| neighbors | An observed company or officer can reveal registry appointments. A filing can lead to its registry company. Inferred ownership, URL fields and private edges remain hidden. |
| submit | One final verdict and evidence bundle. Terminates the episode. The stream returns acknowledgement only. |

The page size is four. Page numbering starts at zero. A retrieval call costs one even when invalid, repeated or empty. Delivered rows also consume budget. Once either budget is exhausted the broker accepts only the final submission. A fresh session uses new opaque IDs. The host must control restarts and keep agents from running additional brokers or looking up the original filing externally.

For the worked trial a submission takes this shape. The placeholders must be replaced with the four citation IDs from that session. The example is for an instructor.

```json
{"op":"submit","verdict":"inconsistent","reported":3400,"reconciled":2000,"citations":["<terms>","<opening>","<movement>","<claim>"],"explanation":"Only the covered series and changes effective by the close enter the calculation."}
```

An inconsistent verdict requires the four exact excerpts for the failing topic and both integer amounts. Consistent and insufficient verdicts require all twelve scenario excerpts. This is a conservative scoring convention that requires checking the rest of the assignment. It does not establish that every other proof is logically invalid. Duplicate, irrelevant, unseen or invented IDs fail. The explanation is required and checked only for nonempty text. Correctness of prose remains a human-review task. The host receives the checks through `Session.result` or a fresh `--score` path. There is no feedback loop to refine a submission.

### Container boundary

```sh
docker build -t scandal-bench-v1 .
examples/broker.sh runs/trial.json
```

The pinned Python image contains only the broker package. The launcher mounts one case read-only and disables networking. It uses the host UID and GID, a read-only filesystem, dropped capabilities, no new privileges, a process limit and a memory limit. The broker is the trusted process. A shell running inside that same container could read the mounted case. An untrusted model needs a separate execution environment with only the stream connected. No Docker socket, host working directory, private score file or local Python object should be exposed.

The launcher demonstrates query isolation and discards scores when the container exits. Use the host `--score` option or the Python session interface to retain grading. The supplied project has no paid model client, network listener, or agent harness that can reset its own budgets.

## 9. Verification and experiments

Run the checks from the project root.

```sh
python3 -m unittest discover -v
python3 -m examples.check_suite --seeds 100
make docker-test
```

The Docker test target mounts the repository for host-side tests and gives the two temporary-file tests a disposable in-memory directory. The investigation launcher mounts only the case. The suite passed with Python 3.11 and 3.15 on the host and Python 3.12 in Docker.

### What the 63 test methods check

| Area | Checks |
|---|---|
| Graph identity | Duplicate nodes and edges, missing endpoints, orphan filings, multiple filing owners, company resolution, conflicting percentages and cycles of sole ownership. |
| Temporal integrity | Future filings, filing and evidence date disagreement, cutoff boundaries, malformed dates, reversed appointments, missing years, ambiguous restatements and incompatible currency. |
| Reversibility | Input immutability, restoration, trusted base comparison, deterministic replay, rejecting a second overlay, and altered evidence or ledger fields. |
| Economics | Exact fractional arithmetic, cash and receivables, mirrored entries, eligible pool conservation, both guarantee series, later repayments, dividend offset and scale changes. |
| Matched cases | Every topic and variant, invariant issuer claims, a single differing prior excerpt, both signs of error across seeds and two feasible completions when a split is absent. |
| Evidence | All 15 proper subsets of four required rows per topic and mode abstain under the four-row evidence rule. Tests also change every scenario text separately and check for rejection. |
| Broker | Opaque IDs, unseen nodes, malformed JSON, pagination, call and row ceilings, repeated requests, cutoff filtering, missing document text, unseen citations, wrong numeric answers, and closing after one submission. |
| Operations | CLI creation, private permissions, overwrite refusal, restoration, score separation, triplet manifests, lookup-based retrieval and calibration provenance. |

The generator builds actual transactions first. A second calculation in `verify.py` uses rational arithmetic over the disclosed fields. It does not call the settlement function. The verifier also checks that the rendered text corresponds to those fields and that replay with the same parameters produces the same complete artifact. It uses the same renderer, so systematic wording errors still require review.

For an incomplete split the verifier solves for one allocation under which the report is correct. It then checks a distinct reversed allocation under which it is wrong. Both produce exactly the same visible evidence when the split is withheld. These witnesses establish non-identifiability in the model. They are not an enumeration of all possible values.

### Calibration results

The reproducible experiment is saved in `docs/calibration.json`. It uses the real two-company snapshot, seeds 0 through 99, three families and three variants per family.

| Measurement | Observed result |
|---|---:|
| Generated, verified, restored and queried episodes | 900 |
| Inconsistent / consistent / insufficient outcomes | 300 / 300 / 300 |
| Matched positive and clean pairs | 300 |
| Pairs with identical per-excerpt word multisets and byte lengths | 300 |
| Scripted retrieval of every required citation | 900 / 900 |
| Retrieval calls per run | 15 of 24 |
| Delivered rows per run | 45 of 64 |

The retrieval script begins with the issuer, reads the current accounts, locates the parent number in a visible row, and fetches two years of accounts on both sides. The evaluator then checks whether it obtained the citations. It does not provide the script with gold document IDs for navigation. It uses a fixed broker key only to compare row positions between siblings. Real sessions get separate random keys.

These are 900 generated episodes on one corporate pair, not 900 independent companies. For a given seed the three clean runs share observable information. The test measures construction and retrieval. It does not measure frontier-model accuracy. The clean-versus-positive design rules out a classifier based solely on these word counts and lengths. The insufficient variants disclose less detail, so they may be easier to recognize.

## 10. Project map

| Path | Purpose |
|---|---|
| `data/uk.json` | Source-only registry snapshot. |
| `scandalbench/graph.py` | Schema checks, graph invariants, company resolution and as-of selection. |
| `scandalbench/model.py` | Scenario parameters, economic calculations, disclosed facts, prose rendering and paired postings. |
| `scandalbench/engine.py` | F, restoration and deterministic replay. |
| `scandalbench/verify.py` | Independent arithmetic over disclosures, evidence checks and economic reconciliation. |
| `scandalbench/oracle.py` | Read-only discovery, session handles, budgets and exact scoring. |
| `scandalbench/cli.py` | Command-line entry points and exclusive private file creation. |
| `examples/triplet.py` | Matched three-case batch and evaluator manifest. |
| `examples/check_suite.py` | Reproducible leakage and evidence-retrieval checks. |
| `examples/broker.sh`, `Dockerfile` | Containerized host broker. |
| `tests/` | Test fixtures, property sweeps, mutation checks and protocol tests. |
| `runs/trial.json` | Private, solved guarantee example. Excluded from version control and the Docker build. |

## 11. Limits and extension criteria

The system verifies a defined set of quantitative disclosures. It is not a complete double-entry reconstruction of either company, a legal determination of fraud, or a claim that real filings contain errors. It checks a local journal and a small set of reporting equations. It does not model taxation, a full balance sheet, legal enforceability, all group eliminations or accounting standards. It does not modify or recreate official-looking filings.

The issuer and holding company are the only company vertices in the pilot. Agents can solve the lookup pattern cheaply once learned. Every topic uses the same four filing roles. A program written specifically for these templates could exploit their repeated wording. The present tests do not rule out that shortcut. For a study of generalization, hold out whole corporate groups, reporting periods and rendering templates. Keep related siblings together. Add independent document types and test a text-only classifier, a financial reconciliation program and blind frontier agents under the same budget.

A fake-customer case would need independent evidence of the counterparty and its activity. A circular-revenue case would need evidence of consideration, economic substance and timing. A corporate registry graph alone does not reliably establish those facts. Those families were deliberately left outside v1. Adding them later should require more evidence than a shared officer, a corporate cycle, or the absence of a filing.

For a new family, specify the eligible corporate profile and evidence dates, define a complete transaction history, render only externally observable facts, provide a clean sibling and an observationally ambiguous sibling, implement an independent calculation and add mutation, date and budget tests. Keep labels and private economic history outside the agent interface throughout.
