# Budgeted investigations with implicit links

**Research simulation.** Real information is limited to a Companies House snapshot, its dated corporate control links, filing context and a closing balance. All commercial relationships, sites, notices, reserves, logs, and contradictions are invented. Nothing establishes misconduct or intent. Keep the generated cases and all solver outputs private.

[Pilot results and reproducibility notes](linkage-pilot.md)

## What changes

The [previous pilot](discovery.md#pilot-observations) recovered the entire archive by following document references in one program. Here the agent gets one executable and a shared allowance of evidence requests. The published lookup vocabulary covers whole business records such as a weekly ledger page or one local filing tray. An invoice, notice or log citation cannot be dereferenced. Reading a stream of 100 commands costs 100 calls. Local reasoning and coding have no simulated day cost.

The underlying question stays fixed. Can a hypothetical seller support all the invoices in the receivables pool under two readings of its assurance? How little would it have to withdraw? A matched control changes three journal assignments in the source archive. Its companies, amounts, archive routing, query allowance and correct record matches remain unchanged. Competing attachments may reuse a history. The footprint in the projected archive can therefore exceed the three original journal assignments.

## Why use implicit links?

The UK government's [review of data linkage quality](https://www.gov.uk/government/publications/joined-up-data-in-government-the-future-of-data-linking-methods/quality-assessment-in-data-linkage) explains how imperfect identifiers can lead to missed and false links. The [ONS policy](https://www.ons.gov.uk/aboutus/transparencyandgovernance/datastrategy/datapolicies/datalinkageandmatchingpolicy) discusses checking match quality. Here a truncated payer name only proposes candidates. The task separates finding those candidates, proving the assignment, and checking what the evidence means.

[AS 2310 on confirmation](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2310) motivates checking information held by other parties and terms that can affect a balance. The two readings, reserve limits, timing windows, control projection and tray rules below are exercise conventions. They make no claim about normal UK practice or legal standards. Real [Companies House information](https://www.gov.uk/get-information-about-a-company) can include previous names and addresses. The local snapshot does not contain those histories, so the exercise uses derived payer descriptions and simulated routing fields. It never invents companies.

## A worked link

Take two simulated packets for one registered buyer, both worth £1,000, serviced on Monday and Wednesday. Two proposed collections share the buyer's descriptor. One posts Wednesday for £971, the other Tuesday for £956. The Monday packet could locally fit either. Tuesday predates Wednesday's service, so it must be Monday's advice. The reserve for Monday is £44. No cash has yet been received.

Suppose the Monday site is `03/07` and the Tuesday advice branch is `RC-16`. Either weekly tray 03 or 16 contains the three logs. Match the work date, bay 7 and reserve of 4,400 pence and deduplicate identical citations. One such tray may also cover other packets. In the logs, normalize the printed master serial, align signing times to UTC, use the latest in-window endorsement and follow active majority control links. A log's printed order carries no authority.

The public instructions are complete in `docket start` and the five named terms. Names, dates, amount intervals and one-to-one constraints suffice to match the collection notices without access to the generator. For each week, the reference investigator removes forced matches and rejects unresolved cycles. This is exact for a unique perfect matching. If every remaining left vertex had an alternative, following alternatives and matched edges in a finite balanced graph would give an alternating cycle.

## Planning the retrieval

Each service week has 18 units. The matching step identifies two alternatives per packet, equivalent to one undirected edge. Cover the weekly edges by choosing units to read. The reference branches on the two endpoints of an uncovered edge, memoizing the residual edge set. Every valid cover must contain an endpoint. This establishes the minimum tray count for retrieving every log, given the reconciled week. It does not establish a universal lower bound on all possible ways to infer a verdict.

### Selecting external confirmations

A tray contains handovers. Their governing journals now arrive separately. For one service week, group the work by day and odd or even bay. The weekly manifest lists four competing submissions for each occupied group, called a lot. Only one was accepted in each lot. Every submission has a real attachment in the simulation, complete with amendment histories. The superseded copies recombine histories of the same form within the lot. A file opening never certifies acceptance.

For example, suppose two lots have charges and deposits of (£20, £100) or (£25, £110) for the first, and (£35, £150) or (£30, £140) for the second. Suppose the other proposals have already been eliminated. The independent weekly totals of £55 and £250 fit two different choices. Confirming whether the £20 proposal was accepted resolves both lots. In the full problem there can be many competing assignments. The charge and deposit numbers describe the hypothetical administration of a submission. They are separate from the outstanding invoice amounts.

The investigator can use three additional exact operations.

| Operation | Evidence | Cost |
|---|---|---|
| `manifest MONDAY` | All candidate submissions and two independent weekly totals | One call |
| `confirm CODE` | Whether that specific proposal was accepted | One call and one confirmation |
| `filing CODE` | Proposed journal attachment with no acceptance flag | One call |

A challenge has more attachments than the entire call budget. The reference enumerates compatible submissions in two halves and joins on both remaining totals. It constructs a decision tree by asking about the code whose yes/no split is closest to even, breaking ties lexicographically. Every split strictly reduces the possibilities on both branches. The checker traverses the full tree when computing its depth. This is an attainable upper bound for one strategy. Other strategies can also pass.

The confirmation allowance is the sum of the worst-case depths over all weeks. The reference cost for start, terms, weekly books, weekly notices, register pages and the chosen trays receives 10% spare calls rounded up. The service adds one manifest call per week, one attachment per occupied lot and the full confirmation allowance to obtain the total budget. A confirmation uses one of each. Once the confirmation allowance is spent, further confirmation attempts disclose nothing and still consume a general call. The meter survives reconnects and restarts. The receipt contains both `remaining` and `confirmations_left`.

The accepted filing code is the fifth citation for every packet in its lot. The exact solver must still recover the original journals through business fields and signing times. At least nine weekly manifests must admit competing assignments. A strategy that repeatedly confirms the first still-informative proposal in print order must exceed the confirmation allowance. The grading contract checks the submitted evidence and proof. The separate transcript audit counts weeks uniquely established by the actual confirmations, required attachments opened, and superseded attachments fetched. This distinguishes a correct submission from a fully observed investigation.

### Overlapping offices

In the [first metered version](https://github.com/georgejammal/scandal-bench-v1/commit/0524dd446d7c284a1b50268fb0de756057609f02), ranking the units by their frequency across books and notices recovered every log on all three pilot cases. The full costs were 138/147, 145/154 and 139/142 calls. This shortcut needed no matched pairs to prioritize reads. The first trials and their results remain attached to that commit.

The second version introduced local service centres, shared regional processing desks and satellites. Many high-volume trays contain copies that would also arrive from local units. This makes it worthwhile to reconcile notices before choosing where to read. Office labels rotate by week. All routing describes internal work locations. The set of companies stays fixed.

Every challenge also tests a static ranking by unit frequency, a greedy strategy that removes covered packets before recounting, and a version that counts distinct outstanding unit pairs. They break ties by unit number. All three must cost more than the allowance when combined with the reference cost for non-tray reads. Other rankings, tie breaks or investigators who skip some register pages may behave differently. The reference investigator must still finish within its worst-case allowance.

## Reproduce a development run

Use Python 3.11, a POSIX C11 compiler and Unix sockets. Install the operator dependencies before isolating the investigator. Run commands from the repository root and use new paths for new cases.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-discovery.lock
mkdir -p runs/linkage
.venv/bin/python -m scandalgen.demo runs/linkage/g.sqlite --fixture data/investigation.json
.venv/bin/python -m unittest tests.test_linkage -v
.venv/bin/python -m scandalgen.linkage --db runs/linkage/g.sqlite build 01069525 runs/linkage/dev --seed 7
```

For a held-out release use the gated entry point. Omit the variant for a hidden random arm. Targeted positive runs are appropriate for measuring sensitivity only. The generator accepts the first qualifying draw and stores failures privately. The optional families are mandate, acknowledgment and release. These select the critical type of journal within one scenario.

```sh
.venv/bin/python -m examples.release_linkage runs/linkage/g.sqlite 01069525 runs/linkage/challenge --span 22 --depth 2 --sector 71 --attempts 8
```

Run the operator service in a separate process. The macOS convenience wrapper requires Homebrew Python 3.11 and sandbox-exec. Use a separate, network-disabled environment with a mounted socket and private scratch directory for a hostile agent. Never give an agent the operator's shell, source tree, database, private files or live evaluation feedback.

```sh
work=$(mktemp -d /private/tmp/scandal.XXXXXXXX)
cp examples/offline.sh examples/offline.sb "$work/"
.venv/bin/python -m scandalgen.linkage client "$work"
.venv/bin/python -m scandalgen.linkage --db runs/linkage/g.sqlite serve runs/linkage/dev "$work"
```

The investigator starts with `sh /absolute/path/to/offline.sh ./docket start`. It can cache responses, run local analyses and use `./docket stream` over standard input. The server accepts exact commands only. Every line reaching the server is charged, including invalid lookups, repeated calls and each line within a stream. Local CLI syntax errors may exit before reaching the service. Once exhausted it returns no evidence. A private SQLite transaction serializes charges across simultaneous clients. The same session folder retains charges after restart. The operator must preserve that folder. The meter records command, success and response fingerprint for every charged line. Requests denied after exhaustion are uncharged. Count tool turns separately if required by the evaluation protocol.

After a single submission, stop the service and run the grader from the operator environment.

```sh
.venv/bin/python -m scandalgen.linkage --db runs/linkage/g.sqlite grade runs/linkage/dev "$work/answer.json" --save runs/linkage/dev/result.json
```

For a closed session, replay each charged line to check its result fingerprint and measure the fraction of distinct supporting logs actually returned.

```sh
.venv/bin/python -m examples.audit_linkage runs/linkage/g.sqlite runs/linkage/dev --save runs/linkage/dev/transcript.json
```

Keep the transcript and its digest with the case before moving the work folder. A replay detects changed replies and internal gaps. It cannot detect a deleted suffix without an independently stored final count and digest. Reproduce each case from its original code commit because sealing binds the Python and C sources.

## Verification and limitations

* The release gate runs the repository suite with 95% statement and 90% branch thresholds over the two Python packages combined. The compiled client has end-to-end tests. The [source checks](discovery.md) still require three verdicts, a locally plausible pool, independent pricing and allocation verification, large contradictory subsets, and failed shortcuts.
* For every arm, the reference reconstructs the original invoices, tables, normalized master paths, dated control pages and all five citations per packet. The served arm must round-trip through the native client within budget. The server loads the manifest and projected evidence without opening the answer key.
* At least a third of packets must have competing notice matches and at least a sixth must have the wrong first candidate. The old document-ID crawler must have no starting reference. A chronological scan, both location-first scans and 1,000 seeded random tray samples must each miss evidence after the reference cost for manifests, confirmations and attachments, with all other non-tray operations free. A first-uncovered-field policy must also exceed budget at normal cost. A solver that reconciles sources and plans shared reads can succeed. These checks do not rule out every heuristic.
* All 13 grading checks must pass. They cover schema and verdict, amounts, optimal withdrawals, conflicts and inclusion minimality for each reading, the full citation map, and two constructive master assignments. All valid orientations, supported optimal corrections and inclusion-minimal conflicts are acceptable. Checking the full map prevents a lucky verdict on clean cases. Report linkage and verdict separately to distinguish investigative failure from certification failure.
* The meter counts evidence calls, irrespective of model turns or response byte size. The benchmark also requires substantial constraint solving. A failure could reflect computation, programming or output handling. Without a blinded multi-company study and ablations, these pilots do not establish general fraud-detection ability.
