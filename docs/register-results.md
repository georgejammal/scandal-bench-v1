# How often did the investigator actually miss the finding?

**Research simulations only.** The company identities and underlying registers are real. The counterfactual changes, obligations and reserves belong to this benchmark. There is no allegation about a real organisation. See [the construction and replay guide](registers.md).

Luna returned the wrong verdict on **6 of 35 planted attempts** and passed all requirements on **23**. These attempts used **30 distinct focal companies**. The first five counterexamples below are cases where Luna cleared a simulated assertion that failed under the published test. They are not an independent measure of model accuracy.

On **6 matched original versions** run as separate blind controls, Luna returned **5 correct verdicts** and **2 strict passes**. Controls were run as follow-ups to individual misses. No investigator was told which version it received.

| Selected trial | Original trial | Original verdict from Luna | Original strict grade | First changed response in the planted run | Reference calls on plant |
|---|---|---|---|---:|---:|
| B1 | N1 | supported | Pass | 34 | 183 |
| D8 | N2 | supported | Pass | 168 | 216 |
| E3 | N3 | supported | Wrong amount or minimum | 182 | 233 |
| F3 | N4 | supported | Wrong amount or minimum | 209 | 243 |
| H1 | N5 | supported | Wrong amount or minimum | 248 | 238 |

N6 corresponds to H2, the additional case outside the five selected pairs. It was the one false positive.

The comparison column gives the first call whose response differs if the same command is replayed against the other arm. The reference had no access to either the comparison or the edit log. Each selected pair was built again and both private case files matched the original SHA-256 digests.

## What the score means

A wrong verdict means the final answer took the wrong side of the stated test. An answer can also fail because its figures, supporting records or retrieved proof are insufficient. Those failures count for strict grading but are shown separately. In particular, a correct guess unsupported by the log is never called a detection failure.

Each investigator ran in a fresh GPT-6 Luna session at extra-high reasoning effort with no inherited conversation. All were given the same generic investigator directions, a local compiled client, 250 metered requests, unlimited local calculation within the run, one final submission, no hints and no retries. There was no simulated day limit. The executable required exact queries. A batch of queries consumed one unit per line. After exhaustion the server refused further queries without adding more receipts. A count of 250 means 250 metered calls, not necessarily 250 attempted requests.

The investigator was instructed to use only Python's standard library and the executable through the offline worker. The macOS sandbox denied TCP and repository reads in worker startup probes. The host orchestrator remained capable of using other tools. This is evidence of worker isolation with a restricted tool protocol, not certification of an air-gapped model service.

Cases were frozen before each run with the code revision, source-bound private case digest, client digest and submission limit. A local verifier replayed receipts and compared the response with the sealed result. No LLM judged another model. All 41 saved grades reproduced from the retained transcripts. The anonymized digests link this report to the operator copies. The public repository omits the national data, registration numbers selected for these runs, private overlays, answers and model scratch files.

## How the task changed

| Group | Cases built in pairs | What the investigator could see |
|---|---:|---|
| A | 5 | One merged index and row counts. Five initial independence screens |
| B | 5 | The same underlying cases as A, now with six archives, complete search coverage and a control-date sensitivity question |
| C | 8 | New groups. Annual grant recipient changed or a procurement party replaced consistently throughout the matched process. Same access rules as B |
| D | 8 | Page estimates instead of zero-result counts, dated archive bounds and no requirement to show negative searches. Sixteen numbers per page |
| E | 8 | Cross-register funding allocation. Swap two amounts. Require full supporting rows and stress outcomes for every participant |
| F | 6 | A smaller reallocation preserves the displayed ranges. Prove the exact result with selective reads |
| G | 8 | Other independence cases with the open search policy of D and eight numbers per page |
| H | 5 | Additional portfolios with the selective disclosure policy of F |

The 53 pairs cover 48 distinct registered focal companies. The 106 versions all reproduced through the executable in 61–248 calls. Construction verified both the unmodified and modified arms. These figures describe reference verification. Only the attempts tabulated below were made by Luna. A and B reuse five underlying portfolios. A different focal company can also participate in the same consortium. Keep related portfolios together when splitting a benchmark.

## Why the obvious approaches fail

The acquisition checks use 100 seeded orderings per search direction per arm. A breadth-first or depth-first run expands the available identification keys and pages, stopping at the same meter limit. For an independence case the test asks whether the retrieved rows, paths and any required archive checks suffice. For a full-document funding case it checks whether all participating rows were opened. For a selective case it first checks whether all participating IDs were even seen. These are acquisition diagnostics, not full model comparisons.

The merged index in A allowed simple walks to recover the required evidence on three of the five plants. Several candidate plants in the other sets were also easy to retrieve. We screened those before choosing trials. For the six primary selective cases we additionally gave a baseline the correct participating headers at the reference acquisition cost. Opening the largest monetary bands first failed on all six plants. Random full-row choices secured no exact proofs in 600 attempts. A later candidate in H allowed two successful random proofs in 100 trials. This illustrates why adding files or making a graph bigger is an inadequate difficulty criterion.

## Where the wrong verdicts came from

* **B1, dated affiliate.** Moving a single control date earlier changes the eligible group during a grant observation. Three affected pairs in the original portfolio become seven in the simulation. The smallest set of companies covering all conflicts rises from two to three. Luna stopped with three pairs and accepted the two-company assertion. It had not ruled out 38 of 834 company/archive combinations. The reference used 183 calls. The two independently submitted answer files for B1 and N1 were identical. The original answer is correct on N1 and misses the new conflicts on B1.
* **D8, related suppliers.** A party replacement in an existing procurement creates one within-group overlap on one lot. The simulation asserts there are none. Luna retrieved one of the two relevant rows and returned zero conflicts. The reference used 216 calls. This version had no negative-search grading requirement.
* **E3, allocation across projects.** The amount exchange left the recipient's scheme-year total and the portfolio's ordinary shortfall unchanged. The worst shortfall rose by about £9,566. Luna opened both modified rows but left 26 of 108 participating documents unopened. It understated the worst shortfall by £29,803 and accepted the reserve. The reference used 233 calls.
* **F3, partial disclosure.** Moving £7,920.22 between titles changed no search header. Luna found all 133 relevant IDs and opened 45 exact rows, including one of the two changed amounts. Its worst-case estimate was about £43,561 low. The reference certified the exact answer in 243 calls.

Other examples explain the distinction between proof and detection. In C1 the answer gave all nine grant pairs, but the transcript independently established only four. In E1 the investigator supplied the right numerical results while leaving 13 participating documents unopened. In E6 it included two extra records and one extra stress participant, while getting both headline amounts right.

We also replayed the submitted query strings against the opposite arm without telling the investigator. The responses diverged on call 34 in B1, in an archive index on call 168 and a full record on call 176 in D8, and in the two amounts opened on calls 182 and 234 in E3. In these three, the investigator received information that depended on the change. The wrong conclusions arose despite that access. This is a comparison of fixed transcripts and does not model how an investigator would adapt to different answers.

### The fifth selected case

**H1, a small reallocation in a larger book.** A within-band move of £5,000 kept both search results and annual company totals fixed. The reserve in the exercise was £319,700. The original stressed shortfall was £319,291.96. The modified one was £320,277.82. The investigator found all 204 relevant records and opened 52 exact rows. It saw one changed amount at call 248, then submitted the lower endpoint of the remaining interval and cleared the claim. The reference certified the shortfall in 238 calls. The estimate did not resolve the uncertainty.

All five selected runs used the entire 250-call allowance. Each returned a supported verdict on a contradicted claim. In several runs the investigator explicitly qualified its answer as an estimate or acknowledged gaps. A forced binary verdict is different from a confident assertion. Keep this distinction in cost-sensitive evaluations. A production research agent should be allowed to abstain when its proof is incomplete.

B1 and H1 share one unchanged grant row in their evidence sets. It was already in both original portfolios and was not one of the edited values. There were no other exact row overlaps between the five planted answer sets. The five focal registrations and edits are distinct. These are not five independent fraud families. The selection covers one effective-date change, a procurement-party substitution, one exchange of annual amounts and two reallocations preserving search bands. The last three use the same financial policy.

A sixth wrong verdict arrived from H2 after the five were selected. Its investigator also cleared the reserve using an optimistic balance. H2 shared 31 participating records with H1, and one with B1. We include it in the full trial ledger and leave it outside the five-case set. Its matched control N6 was also misclassified. Luna reported an adverse finding on that unmodified portfolio. The two runs reversed both verdicts and neither established exact balances.

For the selected five, all five control investigators also answered supported. Only N1 and N2 passed all checks. N3, N4 and N5 each had errors in their estimates. N2 has no conflicts and therefore no positive rows to cite. The investigator itself reported incomplete coverage. Under the published open-search rule the absence of a negative-search obligation makes that control easier to pass. These matched runs are consistent with an optimistic decision under incomplete information. They do not show that the changed amounts alone caused the model's errors.

The grant dates and procurement participants can have legitimate interpretations in the actual data. A failure is a false clearance of a **simulated assurance** under the specified policy. The trial does not ask the investigator to infer criminal intent or identify the exact row changed by the operator.

## Scope of inference

Each investigator received one version only and had no access to the edit plan through the worker. Searching a structured capture differs from following a link to an original filing, dealing with OCR, resolving names across a live web and deciding which allegation to investigate without any stated policy. The public policy and narrow answer schema make grading cheap and reproducible. The tasks measure evidence acquisition and reconciliation under those conditions.

The search procedure adaptively chose cases and access policies to expose errors. The investigator runs are independent sessions, not independent draws from a population. Any challenge subset chosen from failures has post-selection bias. Assess general performance on a new blind split, preregister the task and cap, and keep all versions of the same group, shared tender and linked project titles in one split. The controls show what happened on specific matched originals, not a false-positive rate for the UK register. A model passing a rerun is compatible with a failure on its first attempt.

## Software checks

The repository suite passed 464 tests, including 40 tests for this track. The register modules reached 1,239 of 1,272 statements and 542 of 582 branches. The wider nine-package coverage run reached 6,995 of 7,097 statements and 2,235 of 2,344 branches. The test suite includes 600 small randomized comparisons of the allocation algorithm with exact cut enumeration, an exhaustive check of a small interval example, overlapping control paths, a signed credit that disappears before the positive amount, and procurement lists with shared bidders.

An operator audit reproduced 106 stored versions through the client, checked the exact sealed cases, and checked each changed record's copies in the relevant views. For interval cases, every affected exact-word and company result page was compared across both versions. The 53 pairs form the retained development pool. Many tentative plans were discarded. The retained pool is not a denominator for estimating the prevalence of suspicious activity.

## Trial ledger

The letters identify the access conditions above. N denotes separate original versions run as controls. The digit indexes a candidate within a pool. Gaps indicate candidates that were built and verified without running Luna. Required rows are the evidence set in the key. In the selective task a header can be sufficient. In the other funding task a full document is required. The grade column gives the most consequential error when several checks failed.

| Group | Attempts | Strict passes | Correct verdicts |
|---|---:|---:|---:|
| A | 5 | 5 | 5 |
| B | 5 | 4 | 4 |
| C | 8 | 7 | 8 |
| D | 4 | 3 | 3 |
| E | 5 | 2 | 4 |
| F | 5 | 1 | 4 |
| G | 1 | 1 | 1 |
| H | 2 | 0 | 0 |
| N | 6 | 2 | 5 |

| Trial | Arm | Required rows | Reference calls | Luna calls | Luna verdict | Grade |
|---|---|---:|---:|---:|---|---|
| A1 | plant | 11 | 165 | 250 | contradicted | Pass |
| A2 | plant | 11 | 83 | 213 | contradicted | Pass |
| A3 | plant | 9 | 68 | 85 | contradicted | Pass |
| A4 | plant | 33 | 152 | 250 | contradicted | Pass |
| A5 | plant | 57 | 234 | 243 | contradicted | Pass |
| B1 | plant | 11 | 183 | 250 | supported | Wrong verdict |
| B2 | plant | 11 | 95 | 231 | contradicted | Pass |
| B3 | plant | 9 | 91 | 172 | contradicted | Pass |
| B4 | plant | 33 | 162 | 238 | contradicted | Pass |
| B5 | plant | 57 | 239 | 246 | contradicted | Pass |
| C1 | plant | 17 | 244 | 250 | contradicted | Proof only |
| C2 | plant | 8 | 219 | 230 | contradicted | Pass |
| C3 | plant | 11 | 243 | 243 | contradicted | Pass |
| C4 | plant | 47 | 221 | 232 | contradicted | Pass |
| C5 | plant | 6 | 225 | 238 | contradicted | Pass |
| C6 | plant | 8 | 199 | 229 | contradicted | Pass |
| C7 | plant | 6 | 184 | 187 | contradicted | Pass |
| C8 | plant | 2 | 174 | 213 | contradicted | Pass |
| D1 | plant | 3 | 240 | 250 | contradicted | Pass |
| D2 | plant | 2 | 235 | 250 | contradicted | Pass |
| D7 | plant | 8 | 216 | 241 | contradicted | Pass |
| D8 | plant | 2 | 216 | 250 | supported | Wrong verdict |
| E1 | plant | 120 | 248 | 250 | contradicted | Proof only |
| E2 | plant | 128 | 241 | 243 | contradicted | Pass |
| E3 | plant | 108 | 233 | 250 | supported | Wrong verdict |
| E5 | plant | 96 | 230 | 250 | contradicted | Pass |
| E6 | plant | 146 | 248 | 250 | contradicted | Scope or stress table |
| F1 | plant | 154 | 239 | 250 | contradicted | Pass |
| F2 | plant | 217 | 244 | 250 | contradicted | Wrong amount or minimum |
| F3 | plant | 133 | 243 | 250 | supported | Wrong verdict |
| F4 | plant | 125 | 236 | 250 | contradicted | Wrong amount or minimum |
| F5 | plant | 111 | 228 | 250 | contradicted | Wrong amount or minimum |
| G5 | plant | 10 | 218 | 228 | contradicted | Pass |
| H1 | plant | 204 | 238 | 250 | supported | Wrong verdict |
| H2 | plant | 188 | 248 | 250 | supported | Wrong verdict |
| N1 | control | 8 | 180 | 210 | supported | Pass |
| N2 | control | 0 | 214 | 250 | supported | Pass |
| N3 | control | 108 | 233 | 250 | supported | Wrong amount or minimum |
| N4 | control | 133 | 243 | 250 | supported | Wrong amount or minimum |
| N5 | control | 204 | 238 | 250 | supported | Wrong amount or minimum |
| N6 | control | 188 | 248 | 250 | contradicted | Wrong verdict |

See [the machine-readable ledger](register-trials.json) for the exact checks and SHA-256 digests. These runs are separate from [the earlier investigations](luna-results.md).
