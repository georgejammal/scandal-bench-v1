# Active confirmation with stale source files

**Research simulation.** The Companies House supplier and ten published UK receipts are real context. The collateral claim, subledgers, files, disputed schedules, test markers and staleness are invented. There is no allegation against a real supplier or payer.

## Why run a second experiment?

In the [payment experiment](procurement.md), a single repeated directory request could make a case unsolvable. The new experiment allows seven administrative calls beyond a sufficient plan. Its scarce resource is a choice of 52 confirmations. A marker copied into two places may depend on one stale original. Counting disagreements as independent votes can discard the true allocation.

Assume a system migration left several proposed versions of a schedule. One version per subledger controls. Each schedule gives the amount of each public payment that was applied to invoices still reported as unpaid collateral. Four independent subledgers split the payments. Every possible combination fits within each real receipt. Any remainder is unpledged. The assertion is contradicted if their total exceeds the simulated reserve. An actual controls investigation would need separate evidence on whether the invoices, claims, timing and reserve existed.

A simple example illustrates the dependence. If three observations rely on files AB, AC and AD, one stale file A could explain all three contradictory replies. Observations based on AB, CD and EF have disjoint origins, so even two stale files cannot explain three contradictions. A missing prediction is compatible with either reply. A stale record can also happen to agree with the truth.

## Public protocol

* A single start supplies the company, ten register records, assertion, reserve, instructions and four ledger IDs. One filing per ledger supplies 58 proposed schedules and 42 available marker tests. Each test lists one or two files and a prediction per schedule.
* Each ledger has its own unknown fixed set of zero, one or two stale files. A test touching any of them may return either value. Otherwise a known sign binds. A question mark allows both values. All responses are frozen before the trial. No adaptive opponent writes new records.
* The investigator can request any of the 168 markers through the compiled docket. Each confirmation spends one total call and one confirmation. The caps are 64 calls and 52 confirmations. Repeats return the original answer and spend calls. The live investigation may divide confirmations among ledgers however it chooses.
* The live answer must establish one schedule per ledger, the total paid against still-listed collateral in pence, and the binary verdict. Replaying the retrieved answers must leave a single compatible schedule per ledger.
* A separate contingency plan gives an adaptive binary tree per ledger. Each tree must identify the correct schedule under every permitted combination of staleness and replies in at most 13 tests. The live route need not match a tree. The grader returns the first reachable counterexample for a bad tree. Score the live decision and the guarantee separately. A missing tree does not by itself imply that a planted discrepancy went undetected.

The schedule list, reserve and marker predictions are identical under both outcomes for the same seed. The published receipts constrain monetary scale. They do not authenticate any simulated schedule. The reserve is 61.5% of gross cash rounded to whole pounds. A private selection step freezes admissible response vectors yielding the requested outcome. Cases are screened for at least three raw discrepancies per ledger and unresolved ambiguity after two simple fixed query orders. Those checks are construction criteria, not population statistics.

## Why 13 tests?

Fix one of 58 schedules. Even ignoring ambiguous predictions, responses can deviate on any two test positions. One can choose a source at each position to be stale, and all other tests may still report their expected answers. For a depth-12 strategy this gives at least 1 + 12 + 66 = 79 possible response paths for that schedule, including paths padded after an early decision. Distinct schedules must occupy disjoint paths. The required 4,582 paths exceed the 4,096 binary paths available. Every released catalogue has an independently checked depth-13 strategy. This proves a worst-case bound per ledger. Some individual histories can be resolved with fewer calls.

The [reference search](../scandalgen/confirmation/strategy.py) retains every possible stale pair compatible with an option's history. It uses the remaining response capacity to prune the search. The [independent checker](../scandalgen/confirmation/check.py) instead extends minimal sets of files explaining observed disagreements. It follows both replies, rejecting ambiguous leaves, wrong decisions, excess depth, repeated queries and incomplete reachable branches. Exhaustive tests compare these sets with explicit stale pairs on small catalogues. An operator search timeout is an unqualified candidate, never a proof of impossibility.

## Reproduction

Use the [same captured payment inputs and operator isolation](procurement.md#operator-workflow). The private plan contains ten UUIDs in `ids`, `close`, an integer `seed` and a `target` of either `consistent` or `misstatement`.

```sh
python -m unittest tests.test_confirmation
python -m scandalgen.confirmation --db private/uk.sqlite build private/capture private/plan.json runs/response
work=$(mktemp -d /tmp/desk.XXXXXXXX)
python -m scandalgen.confirmation client "$work"
python -m scandalgen.confirmation --db private/uk.sqlite serve runs/response "$work"
# After the single submission and stopping the service
python -m scandalgen.confirmation --db private/uk.sqlite grade runs/response "$work/answer.json"
```

Only expose the compiled client and evidence socket to an isolated investigator. Large trees should be written programmatically to the answer file. The grader never executes submitted code. A reference strategy is built from the offered filing, exercised through the real client, and checked on every reachable branch before the operator seals a case. The investigator receives no feedback from that check.

## Diagnosing an inadequate plan

The [operator witness tool](../examples/confirmation_witness.py) looks for two possible financial histories that cannot be distinguished along a submitted path. It holds the other three ledgers fixed, supplies the same answers to every test the plan chose in the disputed ledger, and completes all other responses subject to the two-source rule. It independently checks every prediction and the submitted branch. A valid certificate must produce a covered amount on one side and an excess on the other. This establishes that an ambiguous plan can matter to the conclusion. It does not mean that the agent got its original live verdict wrong. An omitted plan or a failure to find a certificate is reported separately.

```sh
python -m examples.confirmation_witness runs/response --save runs/witness.json
```

This diagnostic expects the original single submission in `submission.json` in the private case directory. The input and the full alternative histories must remain private. For live-only trials see the [direct evaluation](balances.md#direct-financial-evaluation).
