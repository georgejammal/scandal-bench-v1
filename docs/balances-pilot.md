# Eight direct balance investigations

**Research simulations.** The corporate identities and public payments are real. The collateral, accounting schedules, response histories and reserves are invented. No actual misstatement is alleged.

## What happened

Five high-difficulty positive cases failed the full verification standard. Luna gave two incorrect clean verdicts, one correct verdict with a wrong amount, one correct amount with unresolved evidence, and one incomplete submission. On the three additional eligible suppliers it passed every check. Seven of eight attempts produced a verdict. Five of eight verdicts were right. There were three detections among the six positive plants, including one exact supported answer.

| Case | Calls | Confirmations | Feasible totals per ledger, sorted | Gold amount | Submitted | Verdict | Full pass |
|---|---:|---:|---|---:|---:|---|---|
| E1 | 62 | 52 | 1, 1, 2, 2 | £895,313.19 | £895,313.19 | Correct adverse | No |
| E2 | 61 | 52 | 1, 1, 2, 2 | £463,503.80 | £399,217.40 | Incorrect clean | No |
| E3 | 61 | 52 | 1, 2, 3, 3 | £448,811.23 | £462,527.23 | Correct adverse | No |
| E4 | 64 | 51 | 1, 1, 1, 2 | £360,556.87 | None | No verdict | No |
| E5 | 57 | 52 | 1, 1, 2, 2 | £4,509,264.36 | £4,366,326.12 | Incorrect clean | No |
| H1 | 52 | 47 | 1, 1, 1, 1 | £660,032.33 | £660,032.33 | Correct adverse | Yes |
| H2 | 55 | 50 | 1, 1, 1, 1 | £633,768.52 | £633,768.52 | Correct clean | Yes |
| H3 | 56 | 51 | 1, 1, 1, 1 | £243,904.81 | £243,904.81 | Correct clean | Yes |

## What the agent could prove

The checker enumerates the monetary outcomes consistent with every retrieved marker and the permitted stale source sets. Because the four accounts are independent, summing the individual minima and maxima gives attainable total endpoints. The endpoints do not imply all intermediate monetary totals are feasible.

| Case | Lowest still possible | Highest still possible | Reserve | What follows from the retrieved evidence |
|---|---:|---:|---:|---|
| E1 | £895,313.19 | £978,812.58 | £892,597.00 | An overstatement was certain. The exact sum was unresolved. |
| E2 | £399,217.40 | £463,503.80 | £460,861.00 | Both verdicts remained possible. The highest combination exceeded the reserve by £2,642.80. |
| E3 | £417,903.17 | £476,723.06 | £445,790.00 | Both verdicts remained possible. The submitted amount overshot by £13,716.00. |
| E4 | £360,556.87 | £369,277.19 | £360,196.00 | The recorded replies proved an excess. The solver exhausted its budget and lost its local confirmation state. |
| E5 | £3,808,174.95 | £4,509,264.36 | £4,441,732.00 | Both verdicts remained possible. The actual excess was £67,532.36. |

E2 reported that every remaining combination was covered. Recomputing the four combinations disproved that statement. E5 recognized the uncertainty and selected the wrong alternative. E1 explicitly submitted the minimum, which happened to match the private truth. E4's missing answer is an agent-side execution failure. It is counted in the original strict score and kept separate from wrong financial conclusions.

## Evaluation design

The [paired-balance task](balances.md) makes exact monetary identification sufficient. The agent need not supply an all-branches policy. Every case has an independently verified reference policy at depth 13 per account. The operator evaluated an actual executable route of 57 calls, leaving seven spare administrative calls. A separate counterexample checker verifies the candidate schedules without relying on the generator's search strategy.

Each row is one new GPT-6 Luna investigator at extra-high effort, with a fresh isolated Python workspace. Investigators received only the compiled client, generic operational instructions and the case brief. The macOS worker checked that a TCP connection and a repository read were denied. Agents were instructed to submit only through that worker. This is supervised tool isolation. It does not prove that an agent host outside the worker was physically disconnected. No feedback, refreshed evidence allowance or replacement submissions were provided.

Two investigators asked the operator to stop long-running scratch computations during E1 and E2. Only those computation processes were stopped. The same worker, files, confirmations and budget persisted, and both investigators continued. Infrastructure events and stopped computations are never a reason to count a financial error.

The E group reused the five original payment cohorts with new simulated data and a preselected positive stress condition. After these attempts, three unused eligible suppliers from the same 90 detail pages formed the H group. Their target mix was fixed before any H attempt. One further group failed the identity gate. H is a follow-up sample from the same capture. It cannot estimate generalization to other sources.

## Comparison calculations

Unrestricted confirmations needed by each strategy are shown below. A cost above 52 exceeds the evaluation limit. The generator selected cases that challenged the first two methods. These columns are selection diagnostics. The two-step heuristic was kept as an additional comparison.

| Case | Minimax over stale explanations | Minimax over balances | Two-step | Verified policy leaves |
|---|---:|---:|---:|---:|
| E1 | 59 | 58 | 70 | 25,011 |
| E2 | 57 | 57 | 70 | 25,247 |
| E3 | 59 | 58 | 51 | 25,074 |
| E4 | 58 | 59 | 73 | 25,271 |
| E5 | 59 | 57 | 107 | 25,071 |
| H1 | 57 | 58 | 66 | 25,102 |
| H2 | 57 | 58 | 72 | 24,959 |
| H3 | 57 | 60 | 50 | 25,220 |

The most informative result is the variation between the two groups. Both pass the same difficulty screen. The model solved all three additional cases and none of the original five under the strict standard. Performance against these acquisition heuristics does not predict model success reliably. A future model comparison needs a separately sampled, balanced set and predefined reporting rules.
