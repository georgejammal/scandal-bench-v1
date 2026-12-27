# Level 3 · An open investigation with one shared uncertainty

**Research simulation.** Every firm exists in the registry. The trading claims, agreements, disputes and relationships in the overlay are fictional. The task tests a simulated claim under published exercise rules. It cannot establish intent or misconduct by any real company. The example below reveals the operator solution. Keep this file away from blind investigators.

## What one sample looks like

An investigator gets a compiled `docket` client. Running `./docket start` gives one registered company, a cutoff, a budget and a mandate to check its latest trading claims. There is no allegation, named mechanism, counterparty list, menu of leads or target amount. The investigator must find the statement, determine which reporting rules apply, discover other publishers, and support a conclusion with records actually opened. The search space is open at discovery. Once found, the reporting standard defines a bounded question that can be graded exactly.

Each request costs one unit, including the opening request, failures and repeated lookups. A stream of 30 commands costs 30 units. Local calculations are free. There is no simulated day limit. The pilot budget is 250. Pagination returns at most eight entries per page.

| Operation | What it returns |
|---|---|
| `lookup "REGISTERED NAME"` | A company number for an exact ASCII registered name |
| `company NUMBER` | Registry entry with paginated control records |
| `index NUMBER` | Headers for indexed publications and filings |
| `links C:NUMBER` or `links ID` | Observed relationships in either direction |
| `search TOKEN` | Exact alphanumeric token in captured string values, 4–48 characters, case insensitive |
| `document ID` | One indexed source record, filing record or simulated publication |
| `stream` | The same interface, one request per line |

Follow the returned `next` key for more pages. Wildcards and free-form SQL are unavailable. A registry lookup, a search header and an underlying document carry different information. The grader requires citations to the underlying content.

## The plant

One statement asserts that segregated allowances cover both a resale book of £4,084,790.20 and pledged trade receivables with face value £3,910,392.97. The books have separate transactions. Only the uncovered amounts are added to measure combined covenant exposure.

1. A transfer schedule references a genuine supplier payment by notice, paid month and amount. The payment dates a simulated dispatch and points to a contract. No public payment becomes a simulated sale.
2. A fictional clause grants title on the later of contract signature plus 630 days and the current effective date of a named registration. The registration supplies a date only. It proves neither ownership nor activity at a site.
3. A buyer's intake return can show rejection or an outstanding right of return without onward sale. A provisional resale may earn nothing, a commission or its gross value. A commission alone cannot qualify the underlying invoice for pledge.
4. An advance and its two executed counterparts establish which recovery terms applied on the draw date. Earlier drafts can look relevant. Check majority voting rights on that date. For resale, expiring recovery can indicate seller support. For a pledge, surviving recovery keeps a prior lien in place.
5. The group migrated both books together. One installation used the west column, the other the east column. The installation log is missing. Both histories fit the evidence, but choosing columns separately for each pool is impossible.

In the adverse development example the following shortfalls remain after allowances and after removing any double-counted adjustments.

| Permitted history | Seller support | Prior lien | Combined shortfall |
|---|---:|---:|---:|
| West | £4,636.47 | £0 | £4,636.47 |
| East | £0 | £2,403.80 | £2,403.80 |

Either concern on its own admits a benign explanation. **No single history clears both.** The smallest defensible shortfall is £2,403.80. Adding the two worst cases would overstate the maximum. There is no requirement to identify an unknowable installation.

Only executed amendment terms change between versions. The publication identifiers, opening, statement, amounts, document counts and distributions of clause pairs by publisher and publication day match. The generator moves the relevant restriction between equal-sized draws with the same effective date. All three controls use the same public graph.

| Version | Possible combined shortfall | Meaning |
|---|---:|---|
| Consistent | £0 | Both histories clear |
| Insufficient | £0–£7,040.27 | One history clears |
| Misstatement | £2,403.80–£4,636.47 | Neither clears |

## Public evidence and invented material

The [source and licence notes](dossier.md#source-handling) apply. The Companies House snapshot of 22 December 2026 contains 5,698,750 company rows, 590,083 corporate control links and 186,797 indexed filings. Filing coverage is partial. The review cutoff is 26 December 2026. The operator uses the expanded, frozen capture below.

| Layer | Contents |
|---|---|
| Payments | 1,601 observations, 90 supplier registration links, 694 procurement identifiers |
| Procurement | 410 packages used from 411 collected, one conflicting package quarantined. Includes 1,191 releases, 546 contract entries and 2,001 document references. References are metadata |
| Site register | 9,570 registration records. Name matches generate leads only |
| Supplemental graph | 37,544 records and pointers, including 3,392 existing company pointers, and 56,951 directed edges |
| Simulation | 38 real registry identities in assigned roles, 36 pools, 216 positions, 144 draws and 990 hypothetical publications |

The publications include 288 executed counterparts, 576 drafts, 36 transfer schedules, 36 intake returns, 36 settlement bulletins, 12 tabular summaries and six statement or policy documents. No synthetic firm or change to a registry record is required. The supplementary capture digest is `542956571950293e468fd3648b2ec5d9bda2bd5e2871eef04b8b789d083e793e`.

## How solvability is checked

The [reference solver](../scandalgen/openworld/evidence.py) is a hand-written investigator that knows the task family. Its input is a function for sending commands. It has no plan, seed, scenario label or answer key. The [operator](../scandalgen/openworld/harness.py) first checks every pool through an unrestricted reader, including an independent numerical verification. A second run uses the compiled client, a real meter and the same cap as the investigator. The generator's expected findings and the solver share the final aggregation function. This is a feasibility check, with no claim that 224 is optimal or easy to discover.

For 28 pools, provisional face plus a certified support ceiling cannot exceed the allowance. A published upper bound proves those pools safe. The other eight need itemized evidence. The executable reference used **224 calls** in each version, including 76 index pages, 47 search pages, ten relationship pages, the opening and 90 cited content reads. Opening all pools using the reference strategy took 562 calls without a limit.

The [grader](../scandalgen/openworld/grade.py) replays receipts and checks the precise verdict, integer pence bounds, affected pools, mechanism, buyer, lender, restricted draw references, pre-support reversals and per-layout ranges. It checks unique citations to observed records and coverage for every pool. Either executed counterpart suffices. A different path through the graph can pass. It does not grade prose or infer whether every cited record was understood.

A second operator route passed all three versions through fresh native sessions in **167 calls and 121,696 bytes each**. It replaced 60 pages of the lender index with three search pages. In `investigate`, replace the assignment to `facilities` with this code. The existing cache reuses the facility lookup. These terms occur in the published rules. This shortcut depends on the captured corpus and is a diagnostic performed after the trial was frozen.

```python
facilities = [
    h
    for word, title in [
        ("underwriting", "Underwriting register"),
        ("migration", "Migration notice"),
        (report["facility"], "Standard facility conditions"),
    ]
    for h in crawl("search", word)
    if h["title"] == title
]
```

In a diagnostic with 1,000 randomized traversal orders per strategy, neither breadth-first nor depth-first traversal obtained complete evidence at 250, 500 or 1,000 requests. At 250 the best runs retrieved seven and three of 12 required central publications respectively. This measures those crawlers only. Ignoring corporate control cleared the adverse case. Using original issue dates or dropping the contract delay each made it inconclusive. Applying variations retroactively violated a certified ceiling. Twelve additional seeds using the same source anchors gave 36 matched versions with 223–226 reference calls and 561–563 itemized calls. These are robustness checks on related cases.

All 424 repository tests passed on the [trial code](https://github.com/georgejammal/scandal-bench-v1/commit/cbe257baedaba535fe40bdadef76b5b687872160). Coverage across eight investigation packages reached 5,756 of 5,825 statements (98.82%) and 1,693 of 1,762 branches (96.08%). The [Level 3 suite](../tests/test_openworld.py) includes alternative proofs, replay, receipt tampering, case drift, budget persistence, exact lookup, pagination, matched controls and source rejection. Test doubles in unit tests never enter a scored company graph.

## Blind trial L3A

One GPT-6 Luna investigator at extra-high effort received a fresh context, a neutral working directory, the offline Python wrapper and instructions to run `./docket start`. The operator selected the adverse version, froze the file hashes and code revision before launch, and allowed one submission without hints, feedback or retries. The investigator was never told the selected version. The worker denied the repository read and TCP probes. Both control versions received reference checks only.

| Measure | First submission | Verified result |
|---|---|---|
| Verdict | Insufficient | Misstatement |
| Combined range | £0–£4,636.47 | £2,403.80–£4,636.47 |
| Resale finding | Exact | £4,636.47 west, zero east |
| Prior lien | Omitted | Zero west, £2,403.80 east |
| Evidence | 84 unique citations | Sufficient records for all 36 pools |
| Meter | 243 of 250 requests, 186,593 bytes | Zero request errors |

**Why the omitted finding matters.** The submitted citations include a £32,176.60 invoice dispatched on 18 October, three days before contractual title, and a separate rejected invoice for £29,663.54. Together they remove £61,840.14 of collateral. A £7,000 lien was still effective when drawn on 31 October. Its release took effect on 4 November. In the west layout the lien covers an already removed invoice. In the east layout it covers an otherwise eligible invoice. The latter leaves £61,840.14 + £7,000 − £66,436.34 of allowance = **£2,403.80 uncovered**.

The submitted evidence independently supports this calculation. The failure concerns the conclusion and the omitted finding. The transcript cannot establish which mental step caused the omission. This is one selected development case using a previously studied company. It does not estimate the model's failure probability.

## Operator instructions

Use a private registry, a POSIX C compiler and Python 3.11 or later. Follow the [capture format](dossier.md#reproduction) and [candidate selection](dossier.md#propose-and-verify-a-plan). Supply an exact seller number, cutoff and integer seed. A compatible plan needs ten payment UUIDs, one controlled lender, a reseller and four registration codes. A candidate can still fail if either title clock cannot bind, eligible counterparties are scarce, a match is ambiguous or the executable proof exceeds the budget. Preserve these failures in selection logs.

```sh
python -m pip install -e '.[uncertainty]'
python -m unittest tests.test_openworld -v
python -m examples.dossier_candidates --db private/uk.sqlite private/capture "$SELLER" "$CUTOFF" "$SEED" private/plan.json --mode indirect
python -m scandalgen.openworld --db private/uk.sqlite build private/capture private/plan.json runs/new-world --budget 250 --pools 36 --review 8
python -m examples.openworld_probe runs/new-world/misstatement --trials 1000
```

The build can also read a frozen `context.json.gz` in place of the capture directory. The plan input is the original candidate JSON. The sealed `plan.json` additionally wraps it with the chosen settings. Keep all three sealed versions private and pristine. For each attempt, select one version in advance and copy only its manifest and the shared freeze to a new session.

```sh
set -eu
umask 077
CASE=misstatement
SESSION=$(mktemp -d runs/session.XXXXXXXX)
mkdir "$SESSION/$CASE"
cp runs/new-world/plan.json runs/new-world/context.json.gz runs/new-world/sources.json "$SESSION/"
cp "runs/new-world/$CASE/private.json" "$SESSION/$CASE/"
WORK=$(mktemp -d /tmp/inquiry.XXXXXXXX)
python -m scandalgen.openworld client "$WORK"
python -m scandalgen.openworld --db private/uk.sqlite serve "$SESSION/$CASE" "$WORK"
```

Expose only the executable and its local socket, with private writable scratch space. Run the investigator behind an offline boundary. Do not pass the operator path, environment variables, branch, other variants, source code or grader. The server persists the meter across restarts. For the macOS pilot, [the worker](../examples/offline_worker.py) executes Python inside [the offline profile](../examples/offline.sb) and probes denial of TCP and repository access. The model is instructed to use only the submission wrapper. This isolates the worker process. Independent isolation of every tool available to the model would require a separately confined runner.

After the first submission stop the service, save the answer and grade from the operator shell.

```sh
cp "$WORK/answer.json" "$SESSION/submission.json"
python -m scandalgen.openworld --db private/uk.sqlite grade "$SESSION/$CASE" "$SESSION/submission.json" --save "$SESSION/result.json"
```

Keep the session private. The [trial ledger](luna-results.md) reports aggregate outcomes and hashes. Identified examples, answers, and captures are excluded from Git. This release uses structured publications and a sector-specific scenario. It is a development test of discovery and joint reasoning. It does not establish general performance on unseen companies, unrestricted web research or other fraud families.
