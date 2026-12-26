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

## Difficulty and honest evaluation

A normal build with no seed or variant chooses both privately. For a deliberately hard positive trial use `python -m examples.prepare_investigation DB COMPANY NEW_DIRECTORY --depth 3 --sector 71`. It uses the first random draw passing [published structural filters](../examples/investigation_check.py). It requires at least 10,000 assignments, at least ten nominated invoices, all three risk mechanisms, and strict separation between both tight bounds and the two naive sums. It saves the selection record privately. This is a targeted challenge, not a random estimate of accuracy. Do not tell a player which selection method was used.

For a benchmark score use unseen company groups and seeds, randomize controls, start with fresh context, separate siblings, and measure incorrect accusations and appropriate uncertainty. Treat a single model trial as a case study. No implementation can guarantee that a particular model fails a fair, solvable task.
