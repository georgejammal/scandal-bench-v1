# Uncertainty in the investigation graph

**Research simulation.** Every company comes from the Companies House snapshot. Its dated control records and the filing balance are read-only. The service histories, appointments, losses of information, terms and all attendant claims are fictional. No real transaction, wrongdoing or intent is inferred.

[Offline trial results, controls and limitations](uncertainty-pilot.md)

## What remains unknown

The [selective confirmation track](linkage.md) lets an investigator obtain every authoritative attachment. In this extension a hypothetical service provider lost the crosswalk from signing desks to legal offices during a migration. Two legal offices are known. Codes in mandate histories repeat across the book. A desk has one legal office throughout the period, including when it appears as an issuer in one record and a ratifier in another.

An export lists each desk's team and system. Two independent summaries give exact counts assigned to office one, by team and by system. These are counts of distinct desks. Each admissible completion assigns every desk to one office and respects both summaries. Graphs have the same documents, corporate vertices, confirmations and totals. Their appointment edges differ. A confirmation can certify a filing without resolving a single anonymous appointment. Every version of the same history is masked, including superseded versions.

For a small example consider four desks.

| | System 1 | System 2 | Desks at office one |
|---|---|---|---:|
| Team A | a | b | 1 |
| Team B | c | d | 1 |
| Desks at office one | 1 | 1 | |

Either a and d go to office one, or b and c do. If an endorsement depends on independence from the seller, these choices can change whether an instruction was effective. Choosing an assignment separately for each endorsement or contract reading would introduce impossible graphs.

## What the investigator must establish

The executable supplies the full rules through `start` and six named terms, including `terms migration`. The remaining [retrieval and confirmation protocol](linkage.md#selecting-external-confirmations) is unchanged. Requests consume one server-side call per line, including streams, errors and repeats. Asking for a confirmation also consumes one confirmation. The graph schedules and confirmation allowances are independent of the intended verdict.

For each admissible graph G and each reading r, let m(G,r) be the least GBP correction needed to make all remaining invoices supportable. A correction withdraws whole invoices. One master setting must be used consistently within a given graph and reading.

1. Reconcile and cite the notices, dispatch logs, inspections, schedules and accepted filings.
2. Count distinct graphs in four categories according to whether m is zero for both readings, original alone, revised alone, or neither. These are combinatorial counts. No prior probability is assumed.
3. Return the minimum and maximum of m over graphs for each reading. Supply an attaining mapping, withdrawal and master assignment at each endpoint. The maximum is the worst **optimal** correction, so an arbitrarily expensive withdrawal is insufficient.
4. Return the cheapest fixed set of invoices to withdraw **before** learning the graph or the reading. This one set must work for all combinations. Master settings and allocations may change after the uncertainty is resolved.

The verdict is `misstatement` when full support fails for both readings on every graph, `consistent` when it always succeeds, and `insufficient` otherwise. Describing one possible graph cannot establish a universal verdict.

In an exhaustive unit test, separate scenarios require £11 or £13 to resolve. The advance decision costs £24 because the two corrections concern different invoices. In another, either reading can be supported, but never in the same graph. Counting marginal successes cannot establish the joint answer.

## Verifier

The [reader](../scandalgen/uncertainty/investigate.py) records the effect of each uncertain appointment on each index. Repeated flips cancel in pairs. The operator enumerates assignments by team, pruning overdrawn system counts. It also substitutes literal office numbers back into the affected histories and compares reconstructed constraints. The small fixture checks every admissible mapping this way.

An independent visit-first allocation check validates that each packet is neutral or excludes one combination of three master settings. It verifies that removing any one local invoice frees a blocked packet. Positive costs then allow the optimizer to charge the cheapest invoice in that packet. This reduction applies only to validated packets.

The [pointwise solver](../scandalgen/uncertainty/bounds.py) shares constraints across worlds and tests lower prices before accepting a single withdrawal. It uses weighted MaxSAT for more complex repairs. The [common solver](../scandalgen/uncertainty/robust.py) checks a candidate across scenarios, extracts a conflicting subset when it fails, then branches on the packets it must hit. Conflict cuts apply to every later candidate. The generator rejects expensive drafts after 160 conflict refinements. The grader runs to completion.

The [grader](../scandalgen/uncertainty/score.py) recomputes the answer from the served evidence and the frozen register. It needs neither a secret mapping nor an answer file. It checks endpoint attainability with direct visit and clearance allocation and tests the fixed action in each scenario. Any optimal tie is accepted. Coverage and exhaustive tiny-instance tests complement the native executable replay. This is deterministic recomputation, not a claim of a constant-time verifier.

## Reproduce

Use Python 3.11, a POSIX C compiler and the operator packages in the existing pinned requirements. Install operator dependencies before isolating the investigator.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-discovery.lock
mkdir -p runs/uncertain
.venv/bin/python -m scandalgen.demo runs/uncertain/g.sqlite --fixture data/investigation.json
.venv/bin/python -m unittest tests.test_uncertainty tests.test_uncertain_crosscheck tests.test_bounds tests.test_robust
.venv/bin/python -m scandalgen.uncertainty --db runs/uncertain/g.sqlite build 01069525 runs/uncertain/dev --span 3 --seed 7 --lower 6 --upper 16
```

This builds a small development example. For an ambiguity control add `--mode stable` and select any source arm with `--variant`. The two candidate offices then have equal independence status. Under live masking the source arm describes what was generated **before** redaction. Its verdict can change. Keep controls separate from the screened challenge draws.

```sh
.venv/bin/python -m examples.release_uncertainty runs/uncertain/g.sqlite 01069525 runs/uncertain/challenge --sector 71 --span 11 --lower 150 --upper 500 --attempts 30
```

The release command runs the full suite with Python coverage thresholds of 95% statements and 90% branches over discovery, linkage and uncertainty combined. It rejects weak retrieval plans, instances with fewer than 40 possible mappings, insufficiently dispersed ambiguity, and cases where either reading has a constant correction or the common correction equals the largest pointwise minimum. These selected cases are a stress test. They cannot estimate the prevalence of any verdict. A failed search produces no challenge. The private verification file records the rejected draws when a candidate passes.

Use an isolated scratch directory for the client. Run the server separately, keeping the case directory and whole snapshot inaccessible to the investigator. The macOS launch example uses the existing local sandbox.

```sh
work=$(mktemp -d /private/tmp/desk.XXXXXXXX)
cp examples/offline.sh examples/offline.sb "$work/"
.venv/bin/python -m scandalgen.uncertainty client "$work"
.venv/bin/python -m scandalgen.uncertainty --db runs/uncertain/g.sqlite serve runs/uncertain/dev "$work"
```

Start the investigator with `sh /absolute/work/path/offline.sh ./docket start`. Hosts which prohibit nested sandbox profiles can start [one offline worker](../examples/offline_worker.py) in the isolated directory with `offline.sh python3.11 -I -u offline_worker.py /absolute/repository/README.md`. Copy that worker and [the submitter](../examples/submit_offline.sh) into the directory first. Use the submitter only for one job at a time. It accepts Python source on stdin and the worker runs it inside the offline profile. Keep any separate control channel outside the work folder. For untrusted use, isolate the entire agent host and deny unrelated tools at the host level.

After submission stop the server and run these commands from the operator environment.

```sh
.venv/bin/python -m scandalgen.uncertainty --db runs/uncertain/g.sqlite grade runs/uncertain/dev "$work/answer.json" --save runs/uncertain/dev/result.json
.venv/bin/python -m examples.audit_linkage runs/uncertain/g.sqlite runs/uncertain/dev --uncertain
```

## Checking a result a second way

The optional [certificate checker](../examples/certify_uncertainty.py) reads the frozen public graph and an operator key. It shares the reconstruction code with the grader. It uses a different SAT engine and a different price calculation. For a single withdrawal it chooses a breakpoint in the list of packets sorted by price. For multiple withdrawals it tests affordable subsets. To certify a fixed withdrawal it checks every scenario, then finds a counterexample to each maximal strictly cheaper alternative. If even a larger withdrawal fails, each of its subsets fails too. That implication follows because restoring an invoice adds constraints. The search can grow exponentially.

Run this on the private case folder before starting a model. The ordinary grader still works with the private answer deleted.

```sh
.venv/bin/python -m examples.certify_uncertainty runs/uncertain/g.sqlite runs/uncertain/dev
```

## Testing verdicts without a majority-label shortcut

The [control sweep](../examples/uncertainty_sweep.py) compares three source arms, three journal families and two masking modes. It refuses any change in call budget, confirmation budget, reference cost or number of mappings within a matched group. In stable mode the result must remain exactly the source outcome. In live mode the original assignment is always feasible, so a definite outcome can become inconclusive. It cannot switch to the opposite definite outcome.

Selecting for a nonzero range of corrections rules out the fully consistent verdict. Use the stress track to evaluate evidence and decisions under uncertainty. Use [matched triplets](../examples/uncertainty_controls.py) to test detection. Every member uses offices with different control relationships. In every member at least one packet changes its restriction across graphs under each reading. The triplet must have one verified case per final verdict. The release checks identical non-attachment evidence, aliases at identical locations, affected packets, links, office schedules and retrieval statistics. A failed check discards the whole staged group.

```sh
.venv/bin/python -m examples.uncertainty_sweep runs/uncertain/g.sqlite 01069525
.venv/bin/python -m examples.uncertainty_controls runs/uncertain/g.sqlite 01069525 runs/uncertain/trio --family mandate --seed 1 --width 2
```

Each control group contains three privately named case folders and an operator-only label map. Randomize which member is served in each fresh context. Keep the other two out of that investigation. Use the same service, client, grading and audit commands as above with one of the case folders. These compact controls evaluate label balance. Their query costs and ambiguity can be much smaller than the stress cases. Keep the two sets separate when reporting results.

### Development results

The unscreened sweep used seeds 7, 12 and 33 on the portable fixture. All 54 cases passed reconstruction and grading. The reference used 5,514 native requests. Stable masking preserved all 27 source outcomes. Live masking produced the following final verdicts.

| Before live masking | Consistent | Misstatement | Insufficient |
|---|---:|---:|---:|
| Consistent | 0 | 0 | 9 |
| Misstatement | 0 | 2 | 7 |
| Insufficient | 0 | 0 | 9 |

Always guessing insufficient succeeds on 25 of the 27 live cases at the verdict alone. It supplies none of the required graph counts, evidence, allocations or common withdrawal. This is why a single accuracy number on the unscreened data would be misleading.

For a separate balanced check we accepted six triplets with six cases per final label and 1,809 native reference requests. Use one output directory per combination in the control command.

| Family | Width | Fixture seeds | Possible mappings per case |
|---|---:|---|---:|
| mandate | 2 | 1, 20 | 2 |
| acknowledgment | 2 | 2 | 2 |
| acknowledgment | 3 | 10 | 5 |
| release | 2 | 7 | 2 |
| release | 3 | 15 | 5 |

A candidate with mandate seed 14 and width 3 had all three verdicts, but the masked positions varied across siblings. The check rejected it. We retained the check and used a second width-2 mandate triplet. This deliberately selected suite limits the constant-label baseline to 6/18. It tests the release procedure on one fixture seller. The seeds are public and should stay in development. A model evaluation needs its own held-out groups.
