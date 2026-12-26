# Paired settlement schedules

This is a stress version of [active confirmation](confirmation.md). It uses the same real ten-payment cohorts with a new counterfactual overlay. No real supplier is alleged to have overstated collateral. The private schedule variants, source markers, reported reserve and staleness are invented.

## What is identifiable?

A migration can retain a received-date ledger and a value-date ledger that agree on the amount applied to a pool but assign the amount to different receipts. In a hypothetical example one export assigns £40 to payment X and £60 to payment Y. Another assigns £43 and £57. Both imply £100. An investigator can establish £100 without determining which export controlled. The operative export is fixed for the entire history. It is invalid to borrow one prediction from the first export, another from the second and count them as one internally consistent explanation.

The operator builds four subledgers. For each, there are 78 monetary balances with two distinct schedules apiece. Each pair shifts part of an application between two of the ten public receipts. Even the most expensive combination of applications across the four subledgers fits inside each receipt. All 156 schedules have predictions on 60 markers. Each marker relies on one or two source files. The same up-to-two-stale-files rule applies independently in each ledger. Reaching a unique total for each ledger is sufficient. Identifying each schedule may be impossible.

Use the [confirmation commands](confirmation.md#reproduction) with `"mode": "balance"` in the private plan. Each payment must be at least £100. The executable specifies the exact output contract. In this mode `selected` contains integer pence by ledger, and a policy leaf is an integer ledger amount. The 64-call ceiling, 52-confirmation ceiling, evidence-only executable, single submission and separate live and all-branches checks stay unchanged. No unsupported conclusion is required. A verified policy exists before release.

## Acceptance and proof

The generator samples admissible reply vectors before the investigator starts. It rejects vectors that either of two adaptive minimax baselines can solve within 13 confirmations for the ledger. One counts surviving schedules, the other counts schedule and stale-pair explanations. Both stop as soon as all surviving schedules agree in money. This means that neither can resolve all four selected ledgers under the pooled cap. The two-step and random orders are separate comparisons. Publish the selection rule along with the outcomes, since success against the screening methods alone is guaranteed by design.

The operator forms a pool of four qualified response vectors per ledger. This supplies 256 possible live combinations for the same public catalogues. It chooses an interior whole-pound reserve and selects one of the twelve closest qualifying combinations on the requested side. A control built with the same seed preserves the public starting records, catalogue and reserve. It chooses from the opposite side, changing only responses and their private audit information. The small-margin selection is a stress condition. It says nothing about the prevalence of real overstatements.

For each version, the search tracks all stale pairs still capable of explaining the history. The number of distinct answer paths needed for a balance is bounded below by the greatest requirement of any surviving version of that balance. Adding the requirements of the two versions would incorrectly reject overlapping decision paths. Summing over distinct balances remains valid because different monetary answers cannot use the same leaf. A second checker traverses the submitted tree, tracking minimal sets of stale sources per individual schedule. A reachable leaf must give the exact total of every survivor.

A depth-12 guarantee is impossible since 78 balances each require at least 79 possible paths. Their product exceeds 4,096. A verified depth-13 plan is sufficient on every released ledger. Some live answer histories take fewer requests. The offline tests include small paired catalogues checked against all reply sequences and a full executable replay at sealing time.

The [baseline CLI](../examples/confirmation_baseline.py) reports the remaining choices or unrestricted acquisition costs. The [path analysis script](../examples/confirmation_paths.py) measures shuffled acquisition orders. Its retrospective certificate helper is for short, already observed histories only. A small certificate discovered in hindsight need not imply a comparably short worst-case plan.

## Direct financial evaluation

For a study of live identification alone, use the following operator command before opening the investigator workspace.

```sh
python -m scandalgen.confirmation --db private/uk.sqlite live runs/response runs/direct
```

Serve and grade `runs/direct` as usual. The operator retains the entire contingent proof and verifies it again before release. The direct mandate asks for three fields, the established balance per ledger, exposure in pence and the verdict. The investigator must still retrieve the filings and enough confirmations to prove every balance. Guessing a correct number without adequate evidence fails the support check. The operator can compare this view with its parent by removing the mandate, answer instructions and live flag. All actual observations and budgets must be byte-equivalent in canonical JSON.

For an evaluation, precommit which mode is scored. Keep paired views in the same split. The direct mode is a different assessment from the all-branches task, and should be reported separately.
