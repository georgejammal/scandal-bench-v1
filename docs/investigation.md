# Real-company investigations

**Research simulation.** The named companies, filing figures and linked corporate control notifications come from the selected snapshot. Every facility, nomination, invoice, remittance, account, payment, pledge and correction in a case is fictional. No example is evidence of real trading or misconduct.

## Purpose

Test whether an investigator can prove a quantitative finding even when the individual invoices cannot all be resolved uniquely. The same buyer may be plausible on several invoices, but some combinations are impossible. The investigator gets an unrestricted local reader, an explicit contract and permission to write code. There is no virtual clock or action budget. Every claim is decided by the records and a deterministic policy. Guessing the verdict will not pass.

This package is a separate path on top of the original ScandalBench snapshot and reversible overlay. It carries forward the investigation desk idea and matched controls, with no dependency on its fictional companies, day counters or scripts. The original generator and early pilot remain usable. Select this package explicitly.

## Reproduce on Python 3.11

From a checkout with the dependencies in requirements.lock installed, use a fresh run directory.

```sh
mkdir -p runs/example
python -m scandalgen.demo runs/example/base.sqlite --fixture data/investigation.json
python -m scandalgen.investigation --db runs/example/base.sqlite list
python -m scandalgen.investigation --db runs/example/base.sqlite build 01069525 runs/example/case --seed 7 --books 2 --variant misstatement
python -m examples.investigation_check runs/example/base.sqlite 01069525 --seed 7
python -m unittest tests.test_investigation -v
```

The portable projection includes 32 real companies, 24 linked corporate notifications and one filing. Rebuild it from the matching national snapshot with `python -m examples.investigation_fixture private/uk.sqlite runs/export.json`. The fixture binds to a different graph ID, so a seed on the national database yields different records. [Data and limitations](../DATA.md) explains the release coverage.

### One worked example

In the portable seed 7 example the nine nominated receivables total £458,145. The two statement windows have 50 and 38 admissible allocations. All 1,900 combinations are feasible. Adding the two always-failing invoices gives £102,309. Adding all eight that could fail gives £408,737. Neither extreme can actually occur. The true unsupported interval is **£153,713 through £310,919**. The maximum supported amount is therefore £458,145 − £153,713 = £304,432. The clean control gives £0 through £0. The incomplete control gives £0 through £41,923. The tests pin these calculations to the projection.

As a smaller example, consider two nominated invoices of £60 and £90 with the same two possible buyers. Exactly one buyer is connected and each buyer takes exactly one invoice. Neither invoice is certain to fail. Under the connection test alone and with ample capacity, the only possible unsupported amounts are £60 and £90. A £0 to £150 answer combines incompatible assignments. The full exercise asks for both endpoint assignments and the evidence for every possible failure.

## Generation and data model

```python
from scandalgen import Graph
from scandalgen.investigation import generate, certify, grade

graph = Graph("runs/example/base.sqlite")
variants = generate(graph, "01069525", "facility", seed=7)
case = variants["misstatement"]
updated_graph = case.graph
assert updated_graph.restore().id == graph.id
# Operator only. Never send this object or its results to the investigator.
proof, alternatives = certify(case)
assert grade(case, proof)["passed"]
```

- [Resolver](../scandalgen/investigation/resolve.py) looks for an active operating company with one closing GBP trade receivables fact of at least £50,000, adequate history and 12 days of later snapshot coverage. It follows majority share notifications at the close. It rejects cyclic, conflicting, unclear or excessively deep paths. The buyer side must contain an existing company controlled by an ancestor of the seller. The depth option measures buyer-side hops to the first common company. No owner, company or registration number is fabricated.
- Seven unrelated comparisons must have their own recorded majority control chains, with no overlap with the seller's chain or each other. They are drawn from up to 48,000 randomly sampled companies with incoming corporate control records across the index. The resolver prefers similar chain lengths and requires the same first SIC division as the connected buyer. The sector option narrows the permitted buyer divisions. These checks are a screen for plausible roles, not evidence of commercial fit. Failure to find a cast produces a refusal. An operator can change the target or seed. Never fill missing roles with invented companies.
- [Writer](../scandalgen/investigation/build.py) creates one to three statement books. Each contains three weekly runs for eight buyers. Small tariff differences, recurring prices and partial remittance cross-references preserve real ambiguity. The full open balances equal the filing in whole pounds. The seller certifies only nominated balances. Except for the certificate, all records are identical across controls. Never give an investigator the other versions.
- The overlay contains document and entry nodes with links to the existing company and filing nodes. The claim is anchored to the filing. It does not assert that the simulated certificate was actually filed. Corporate control evidence IDs identify source edges. The graph remains read-only on disk. The CLI exports a private replay plan and a reader view in separate files.
- The eligible list only screens roster feasibility. Generation also requires solvable records and all three outcomes. The builder rejects a book with no solution and bounds exhaustive verification at 100,000 combined assignments. It retries up to 40 draws. These are construction limits, not player budgets.

## Policy and proof

The authoritative [investigator brief](../scandalgen/investigation/brief.py) is also the opening message. The default facility policy combines three rules. Pass a single name or a comma-separated subset with `--policy`. The roster design is the same across policies. Unsupported names are rejected.

| Predicate | Test | Required evidence |
|---|---|---|
| connected | Both dated majority chains meet, using the snapshot's linked corporate owners | IDs of the control notifications on both paths through the first common company |
| pledged | Latest operative notice is a charge after corrections, withdrawals and cutoffs | Final charge entry |
| recycled | At least 25% of the upfront deposit traces to seller advances under the stated FIFO convention | Deposit and all contributing seller advance entries |

The use of FIFO and the threshold are hypothetical facility rules. A source notification is treated as effective on its indexed date for this exercise. Voting rights alone do not meet the test. The projection excludes personal and unresolved owners. The absence of a link is only a statement about that projection.

[Reconciliation](../scandalgen/investigation/reconcile.py) enumerates possible three-invoice combinations per buyer, then combines non-overlapping ones into complete books. The [independent audit](../scandalgen/investigation/audit.py) enumerates invoice permutations and enforces buyer totals from the other direction. It compares all allocations, rebinds pages to the source, traces cash by intervals instead of queues, resolves notice histories independently, checks evidence unions and recomputes both bounds. It checks actual witness assignments. No model is used as a judge.

The verdict is misstatement for a positive minimum, consistent for a zero maximum, and insufficient for a zero minimum with positive maximum. After disqualifications, the cap applies per buyer across all books. Multiple failures on one invoice do not multiply the loss. The answer must give every attainable line-level reason and its evidence even if it arises only in a non-extreme assignment. Order does not matter. A different endpoint witness passes if it attains the same bound and satisfies every ledger and confirmation. A single correct guess never suffices.

## Blind execution

Run the operator in a separate environment. For standard input/output use the following command.

```sh
python -m scandalgen.investigation --db runs/example/base.sqlite serve runs/example/case/reader.json --log runs/example/actions.jsonl
```

Send one JSON object per line. The replies carry a simulation notice and result or error. For example

```json
{"op":"start"}
{"op":"list"}
{"op":"open","key":"terms"}
{"op":"open","key":"certificate"}
{"op":"company","key":"01069525"}
{"op":"edges","key":"D:certificate"}
```

The reader also accepts exact registered name search and node lookups. It has no submission or grading operation. Pass only the reader channel to the player. Do not expose the repository, underlying files, seed, variant, operator arguments, private logs, other runs or internet. The public package includes the solution procedure. A player able to import the operator defeats the exercise.

For a local macOS run with Homebrew Python 3.11, create a separate empty directory. Keep its path short for the Unix socket.

```sh
work=$(mktemp -d /private/tmp/desk.XXXXXXXX)
cp examples/offline.sh examples/offline.sb scandalgen/investigation/desk.py "$work/"
python -m scandalgen.investigation --db runs/example/base.sqlite serve runs/example/case/reader.json --socket "$work/desk.sock" --log runs/example/local.jsonl &
server=$!
sh "$work/offline.sh" python3.11 desk.py start
sh "$work/offline.sh" python3.11 -c 'from desk import ask; print(ask("open", "certificate"))'
```

Run investigator code via the wrapper in that folder. The sandbox denies network access except to the designated Unix socket and restricts filesystem access. It applies only to processes launched through it. Hosting applications, remote model inference and other tools are outside that boundary. Use an isolated OS user or VM with network disabled for untrusted players. Stop the local server after receiving one submission.

```sh
kill "$server"
python -m scandalgen.investigation --db runs/example/base.sqlite grade runs/example/case "$work/answer.json" --save runs/example/result.json
```

Grading checks the snapshot identity and a digest of the replayed evidence before scoring. The result contains separate checks for shape, verdict, two amounts, certain versus possible line status, reasons, evidence and two witnesses. Exit 0 means pass, 1 a graded miss and 2 an input or execution error. Save the transcript, model name, commit and answer separately. Technical failure is not an investigative mistake.

### Container reader

```sh
docker build -f Dockerfile.investigation -t scandal-reader .
docker run --rm -i --network=none --read-only --cap-drop ALL --security-opt=no-new-privileges --user "$(id -u):$(id -g)" -v "$PWD/runs/example/base.sqlite:/base.sqlite:ro" -v "$PWD/runs/example/case/reader.json:/reader.json:ro" scandal-reader
```

The image copies only the reader, contract, source lookup utilities and graph code. Mount just one view and one database. The solver must be isolated separately.

## Release a challenge

Use this entry point for held-out challenges. The commands assume the checkout, environment and fixture from the reproduction steps above. Install the operator's test dependency once. The verification and generation steps work offline.

```sh
python -m pip install coverage==7.18.0
python -m examples.release_investigation runs/example/base.sqlite 01069525 runs/example/challenge --depth 2 --sector 71 --recovery --mixed
```

For a national run substitute the local national database and an eligible target. A release has three stages.

1. **Verify the code before opening the target.** The [release command](../examples/release_investigation.py) runs the full unit suite against test fixtures in a separate Python process with fresh coverage data. It requires at least 95% of statements and 90% of branches in `scandalgen.investigation`, plus 95% of statements in each of the four modules for audit, reconciliation, preflight and archive optimization. These are project thresholds. Coverage describes the exercised code, not a model's accuracy.
2. **Try candidate records in memory.** The [selector](../examples/prepare_investigation.py) first checks whether a deposit requires an origin from another buyer's account. Then it independently certifies the positive sibling. It requires at least 10,000 feasible assignments, ten nominations, three applicable mechanisms and strict separation of both exposure bounds from naive sums. It rejects shortcuts as described below. An unsuitable draw starts another attempt. An audit disagreement stops the run. The default maximum of 100 attempts applies only to generation. Exhaustion returns an error without publishing a weaker case.
3. **Verify what the investigator can access.** Before writing any case directory, the operator certifies all three siblings and tests the selected reader. [Preflight](../scandalgen/investigation/preflight.py) walks the public directory, checks document and entry schemas, resolves the ownership pages from the roster, looks up source links and checks the overlay against the documents. It recomputes an answer from the JSON-round-tripped reader results. This answer must pass. Deliberately wrong submissions must fail the intended check, including each witness and, when requested, recovery sufficiency and cost. Only then is the case written.

Use `--mixed` to draw the served sibling privately after the positive sibling qualifies. The difficulty screen applies to the positive sibling. Clean and insufficient siblings deliberately test restraint. Omit `--mixed` only for a targeted positive exercise. Such a result measures ability to prove and quantify a finding. Its verdict is predictable to anyone who knows the selection rule. Keep the operator command private.

The ordinary `build` command is for development and deterministic replays. It runs stage 3 for every new export. The lower-level `examples.prepare_investigation` runs stages 2 and 3. Call `examples.release_investigation` to require all three.

### What the shortcut checks cover

| Candidate shortcut | What must go wrong |
|---|---|
| Add certain failures or add all possible failures | Each sum misses its respective attainable endpoint |
| Drop any one of the three tests | Each omission loses required evidence |
| Report only citations from the reference low and high assignments | At least one attainable citation is missed |
| Accept all later corrections or stop at period close | Each wrong cutoff changes required evidence |
| Treat every shortlisted buyer as feasible | The possible evidence differs from the fully reconciled evidence |
| Check immediate parents only | A necessary ownership proof spans more than two notifications |
| Count only advances sent straight to the depositor | At least one required origin is missed |
| Buy one recovery bundle or buy the entire catalogue | One fails under its archive's outage and the other overspends |

There are 11 checks in the base mode and 13 with recovery. These checks target specific mistakes. The endpoint test uses the verifier's chosen endpoints. It makes no assertion about every possible choice among tied endpoint witnesses. The tests establish sensitivity to those mistakes, without proving that other shortcuts are impossible.

The private directory contains `coverage.json` with code coverage, `screen.json` with selection statistics and disqualifying reasons, `verification.json` with reader and negative-test counts, `private.json` with replay parameters and `reader.json` with the public view. Give a solver only the reader protocol. Keep the operator log, evidence digest, answer and grade for independent replay.

## Recovery mode

Add `--recovery` to a build, challenge or calibration command. The base evidence and the original nine checks are unchanged for a given seed. The simulated archive catalogue is generated separately. These records add no companies. The opening message describes the additional objective. The agent can inspect any number of records. Archive fees apply only to the hypothetical plan in the final answer.

For example, opening dispatch might cost £40 and a bundle £20. Opening orders might cost £30 and a bundle £15. If both bundles reveal the same decisive invoice, the pair costs £105 and survives either archive being offline. One bundle alone cannot suffice when the missing buyer matters. For the real cases, records can overlap across books, there are shared opening fees, and knowing the buyer on an unclaimed invoice can resolve a nominated one through a statement. A solver must minimize total fees while guaranteeing two results under each outage.

- The exact unsupported amount after applying concentration limits across all books.
- For each nominated invoice, the exact set of failed tests in the actual assignment. An empty set is a valid result.

A request must be chosen before any replies. Each surviving bundle would reveal the buyer of every listed invoice. All fees are paid up front. There are no actual recovery replies at the desk. The original endpoints, assignments and citations remain based on the original evidence. Include the additional `recovery` field with integer `gbp` and a list of unique `bundles` IDs. An empty selection is optimal if the existing evidence already determines both results. Every optimal tie passes.

### How the verifier proves the price

The [optimizer](../scandalgen/investigation/recovery.py) considers pairs of assignments that differ in one book and can change a required result with the other books held fixed. For each pair and outage it requires at least one surviving bundle that distinguishes the pair. This is sufficient because feasibility factors by book and each response fixes individual invoice identities. Between any two worlds with the same surviving replies, change one book at a time. Every intermediate world remains feasible and consistent with the replies. If the targets differ, at least one step must change them. Cross-book concentration is recomputed in context.

The solver minimizes integer bundle and opening fees. It checks that no solution costs even £1 less. A separate test groups all joint assignments by their full surviving replies for every possible single archive failure. Each group must have exactly one target. A plan that works under every single failure also works when all archives respond. The [small-fixture tests](../tests/test_recovery.py) enumerate every subset of the 12 bundles under each control and compare the optimizer with direct pairwise separation. Other tests cover alternate optima, altered totals, missing bundles, duplicate IDs, cross-book caps and a sufficient but overpriced plan.

For an optional second audit, run `python -m examples.check_recovery DB CASE_DIRECTORY`. This enumerates every set of bundles at or below the proposed price. It uses the invoice-first enumeration and interval cash tracing to look for pairs of indistinguishable worlds with different results. Once such a pair is found, the same pair can reject any other plan that fails to distinguish it under the same outage. This check can take longer than ordinary grading. Its search never relies on the optimizer's reduced constraints.

### Trial history

A single fresh GPT-6 Luna agent at extra-high reasoning effort solved the [original nine-check version](https://github.com/georgejammal/scandal-bench-v1/commit/194d1f6f73f56d4614ddc7a57e7e55f0f18c3919). Its local tools ran through the offline macOS wrapper. It used 72 reader calls, covering 32 documents and 31 distinct company pages. The simulated portfolio had 72 invoices, 11 nominations and 26,040 feasible assignments. In one submission it supplied both valid witnesses and the exact £156,240 to £212,008 range with all required findings and citations. All nine checks passed. The operator kept that case and grade unchanged. A later [recovery build](https://github.com/georgejammal/scandal-bench-v1/commit/116983a054ca333897108bef42c9d6ebb990ba4e) had its own blind Luna investigation. The independent archive shows all eleven checks passed with 86 calls. The correct correction interval was £115,886 to £315,424, and the verified minimum recovery price was £330.

For a benchmark estimate use unseen corporate groups, hidden seeds and a mix of controls. Keep siblings separate. Report false accusations and appropriate uncertainty alongside exact proofs. One targeted exercise cannot establish a model's general success rate.
