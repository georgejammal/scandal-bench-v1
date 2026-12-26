# Pilot study

**Luna passed all 13 checks on seven of seven attempts across three builds.** On the two newest cases it used 439 of 462 and 425 of 452 evidence calls. It resolved all 24 weekly manifests and fetched the correct 332 attachments with zero superseded filings opened. The tested shortcuts failed, but we did not demonstrate a failure by Luna. The seven attempts include a paired repeat, so they are not seven independent draws.

These runs measure a simulated assurance task. They cannot establish fraud, accounting error or culpability at any real company. Generated evidence and identities of the live cases remain private. The solver did not see the release metrics, any sibling, the repository, or feedback from a judge.

## First two versions

Five separate fresh-context GPT-6 Luna investigations used extra-high reasoning effort, a compiled client, a private scratch directory and no network access through the macOS wrapper. Each sandbox was checked for denial of repository reads and outbound TCP. The solver could write programs with standard Python 3.11 and local system tools. We instructed it to use the wrapper for every command and only the documented executable for evidence. These were supervised local pilots. A production evaluation should enforce isolation at the tool host as well. The meter counted requests reaching the evidence service, including duplicate and failed requests. There was no simulated-day clock and no independent model-turn cutoff.

Each investigator received one case. The arms were deliberately selected to test positive and negative outcomes. The cases use separate sellers and fresh seeds. The first qualifying draw was used in each run, and each was sealed before its model attempt. We chose two positive cases and one inconclusive control for the [first build](https://github.com/georgejammal/scandal-bench-v1/commit/0524dd446d7c284a1b50268fb0de756057609f02). After finding a frequency shortcut, we kept those trials unchanged and chose a positive and a clean control for the [second build](https://github.com/georgejammal/scandal-bench-v1/commit/a80f5330f98a294e2247ee58414f0efdcbf73cfa). D and E test the revised routing before the addition of external confirmations. This small targeted sample cannot estimate population accuracy.

| Case | Simulated outcome | Invoices | Correct packet links | Reference calls | Luna calls / cap | Proof sizes | Checks |
|---|---|---:|---:|---:|---:|---:|---:|
| A | misstatement | 5,464 | 683 / 683 | 133 | 135 / 147 | 405 / 429 | 13 / 13 |
| B | misstatement | 5,736 | 717 / 717 | 140 | 148 / 154 | 461 / 455 | 13 / 13 |
| C | insufficient | 5,544 | 693 / 693 | 129 | 136 / 142 | 0 / 451 | 13 / 13 |
| D | misstatement | 5,920 | 740 / 740 | 139 | 140 / 153 | 488 / 481 | 13 / 13 |
| E | consistent | 5,608 | 701 / 701 | 134 | 135 / 148 | 0 / 0 | 13 / 13 |

The two proof sizes are for the original and revised readings. Zero means that the whole pool can be supported under that reading. The checker accepts any inclusion-minimal conflict. A different proof size from the operator's example is legitimate.

### What changed in the paired replay

We reprojected the underlying records from the first three cases using the revised routing generator, keeping the same seller, seed, terms, underlying claim and target verdict. The regenerated service calendars, filing locations and allowances can differ. Both minimum corrections were unchanged for each pair. The table counts evidence calls including the same reference overhead within each version. This comparison used automated plans only.

| Case | Original frequency / cap | Revised exact / cap | Revised frequency | Recount uncovered work | Recount distinct pairs |
|---|---:|---:|---:|---:|---:|
| A | 138 / 147 | 139 / 153 | 175 | 175 | 175 |
| B | 145 / 154 | 148 / 163 | 186 | 184 | 181 |
| C | 139 / 142 | 132 / 146 | 168 | 168 | 162 |

For the two new cases the corresponding greedy costs were 175, 175 and 169 against 153 available calls, and 170, 170 and 170 against 148. The simple reference-following crawler had zero document addresses to follow from the opening mandate in all five cases. The best of 1,000 random scans missed at least 78 log citations on each case, even given all non-tray information for free.

### Automated controls on the second version

The revised release suite passed 229 tests. Python coverage for discovery and linkage combined reached 1,373 of 1,398 statements and 347 of 358 branches. A separate [development sweep](../examples/linkage_sweep.py) used the five seller profiles, three journal families, three development seeds and three arms. It exercised 135 smaller cases, including 7,560 native requests. All produced the correct verdict and checkable evidence at equal cost within each triplet. Counting each triplet once, 2,182 of 4,245 packets initially had more than one candidate notice. Taking the first candidate produced 1,190 wrong links. These are development checks using the same seller profiles and separate seeds. They supply no additional model trials.

Run the portable check on the corresponding commit on a single fixture seller with the command below. Use a new output folder each time.

```sh
.venv/bin/python -m examples.linkage_sweep runs/linkage/g.sqlite runs/linkage/grid --seller 01069525 71 --seeds 12 33 71 --span 3
```

## Selective confirmation

We ran two additional fresh investigations on the [confirmation build](https://github.com/georgejammal/scandal-bench-v1/commit/efe4d22611dcc39f93921917ca43c2d6204602da) with the same offline rules. Both were targeted positives. F reuses A's underlying case and seed to test the added investigation step under an unchanged claim. G uses a different seed on C's seller profile with a different critical journal family. Neither solver received earlier solutions. For G the generator rejected one candidate for a successful simple confirmation strategy and one at the source checks. It took the first qualifying draw. The two positive outcomes give no specificity estimate for this version.

| Case | Simulated outcome | Invoices | Correct packet links | Reference calls | Luna calls / cap | Proof sizes | Checks |
|---|---|---:|---:|---:|---:|---:|---:|
| F | misstatement | 5,464 | 683 / 683 | 433 | 439 / 462 | 412 / 399 | 13 / 13 |
| G | misstatement | 4,680 | 585 / 585 | 424 | 425 / 452 | 376 / 368 | 13 / 13 |

The service issued an independent confirmation allowance within the overall call cap. Neither solver could read all 664 alternative submissions. The decision tree was evaluated over both outcomes of every question before either run. The number of allocations in the table sums separate weekly counts. It does not count combinations across weeks.

| Case | Weekly allocations summed | First informative strategy | Confirmation cap | Reference confirmations | Luna confirmations | Weeks resolved | Accepted / other filings opened |
|---|---:|---:|---:|---:|---:|---:|---:|
| F | 12,132 | 139 | 131 | 116 | 117 | 12 / 12 | 166 / 0 |
| G | 10,791 | 132 | 129 | 115 | 113 | 12 / 12 | 166 / 0 |

The updated suite passed 232 tests and covered 1,525 of 1,550 Python statements and 401 of 412 branches in the two packages. The native client also completed all 27 cases in a separate portable grid using the command above, making 2,748 requests. No real allegations, keys, identities of trial sellers or case records are included in this report.

### Interpretation

The receipt audit verifies that the confirmation runs identified every operative attachment without opening superseded copies. Blind scans and several greedy rules were inadequate, but the concise public rules let a capable agent write an effective reconciliation program. Counting calls cannot distinguish a quick script from a long computation after retrieval. A future study should separate the time to establish evidence from the time spent finding a minimal conflict. Test an unseen family of evidence problems with the same grading criteria before drawing a conclusion about general investigative ability.
