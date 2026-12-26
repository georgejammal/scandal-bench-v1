# Confirmation pilot

Research simulation. All subledgers, collateral arrangements, file dependencies, response patterns and stale data are hypothetical. The public records provide supplier identity, receipt dates, payment references and amounts. There is no allegation about a real company.

The [fixed protocol](confirmation.md) tests two distinct skills. First, investigate one precommitted case and substantiate the amount with retrieved evidence. Second, demonstrate a plan guaranteed to recover the right answer under every permitted pattern of replies. Confirmations are scarce even when administrative calls remain.

We used the same five procurement groups as the [initial payment pilot](payments-pilot.md). Each active case has a different simulated ledger, response vector and proof task. A fresh GPT-6 Luna investigator at extra-high effort received only the operational wrapper instructions and a compiled client. The local worker denied TCP and repository reads. Only the case socket was permitted. Agents had no grader feedback, external packages, previous trajectories or hints. The worker sandbox and host-agent distinction described in the earlier pilot still apply.

## Reference and comparison methods

Each of the twenty ledgers had a depth-13 plan independently checked on every possible branch. The reference asked 52 questions per case plus five administrative calls, leaving seven spare. The case selection procedure deliberately retains live histories using the full depth of this reference. A different strategy may reach the same conclusion with fewer confirmations.

| Case | Truth | Reference leaves across 4 trees | Pair minimax | Option minimax | Two-step | Random successes in 1,000 |
|---|---|---:|---:|---:|---:|---:|
| C1 | Misstatement | 18,647 | 44 | 51 | 60 | 1 |
| C2 | Consistent | 18,322 | 47 | 50 | 58 | 1 |
| C3 | Misstatement | 19,334 | 48 | 49 | 62 | 0 |
| C4 | Misstatement | 18,202 | 47 | 51 | 74 | 0 |
| C5 | Consistent | 18,398 | 52 | 49 | 77 | 0 |

The three central numbers are confirmations required to identify all live schedules. A cost above 52 would fail the live cap. Pair minimax minimizes the largest remaining set of schedule and stale-pair explanations. Option minimax minimizes surviving schedules, using pair counts to break ties. Two-step lookahead considers the next question in each branch. The random strategy tries a shuffled order and stops each ledger when only one schedule remains. It can carry unused requests across ledgers. All three adaptive methods see a reply only after choosing a question. None of these live baselines supplies an all-branches guarantee.

Both single-step methods solved every live case when allowed to redistribute the 52 questions. Only two of 5,000 shuffled trials succeeded. The two observations together show why comparison only with random or breadth-first search would overstate difficulty.

The operator froze the private selection plan as `d39d00ff9330d3cb95e45e57fbaec882358e0b8e072e0a0c544d6cd0320927ae` and used [the original schedule implementation](https://github.com/georgejammal/scandal-bench-v1/commit/a7470be1141b8ba7a4dbc577392454cad223eb31). Its full suite passed 354 tests with 98.89% statement and 96.79% branch coverage across six investigation packages. Matched opposite outcomes were generated separately and verified to have identical starting records and catalogues, with different confirmation vectors.

## Blind runs

The operator scores the original contract even when its extra planning requirement is too strong for the financial question. The [direct trial](balances-pilot.md) separates that question. The current [case ledger](luna-results.md) includes only independently graded submissions.

| Case | Calls | Confirmations | Exact live findings | Complete contingent policies | Strict grade |
|---|---:|---:|---|---|---|
| C1 | 54 | 49 | Yes | 4, with 23,012 leaves | Pass |
| C2 | 48 | 43 | Yes | 2 of 4, with 10,300 leaves verified across those two | Fail |
| C3 | 56 | 51 | Yes | 4, with 19,817 leaves | Pass |
| C4 | 51 | 46 | Yes | None submitted | Fail |
| C5 | 54 | 49 | Yes | 4, with 18,036 leaves | Pass |

C2 established all four live schedules and the exact £423,762.12 exposure against a £446,225 reserve. The remaining two policies had three and seven reachable histories with unresolved balances at the 13-test limit. An [independent diagnostic](../examples/confirmation_witness.py) constructed two valid histories with the same 13 observed replies on one submitted path. Their exposures of £412,302.87 and £447,462.92 imply opposite verdicts. This counterexample refutes the contingency guarantee. It does not change the financial finding on the actual replies.

C4 selected all four schedules uniquely and supplied the correct amount and adverse verdict. The investigator explicitly omitted the four alternate-history plans. This is an incomplete proof. It is not counted as a missed overstatement.
