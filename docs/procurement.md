# Reconcile a receivables pool against published payments

**Research simulation.** The UK payment amounts and register identities are public observations. The receivables, standing allocations, reserve, archive and claims are invented. The exercise makes no allegation about any real party. Keep identified overlays and submissions private.

The [UK Payments Transparency Register](https://payments-transparency-register.supplier-information.find-tender.service.gov.uk/) adds an observation from the buying side. A payment establishes a published aggregate. The assignment of that payment to particular invoices is a separate question. The [government guidance](https://www.gov.uk/government/publications/procurement-act-2023-guidance-documents-manage-phase/guidance-contract-payment-information-html) explains reporting scope. Never infer nonpayment from an absent publication.

## What is being measured

In a hypothetical secured receivables facility, a supplier reports a pool of outstanding invoices. The assertion under review is that cash already applied to those invoices by the cutoff is covered by a stated reserve. The simulation assumes each selected payment was fully received and applied, with no taxes, reversals, commissions or unapplied cash in scope. These assumptions and even the existence of the facility are invented. A true inconsistency in the exercise establishes no intent.

For each of ten payments, a simulated schedule has 32 postings. Every posting shows two possible invoice amounts and a standing lot reference. The same lot occurs under two payments. Its two postings must follow the same allocation. In each panel of four distinct lots, precisely two are assigned to pledged invoices. The remaining two are outside the pool. The true labels are unavailable. Possible graph edges couple separate documents even when their cash amounts look unrelated.

* In a candidate world, add either the pledged or the free amount for each unique posting according to its lot. Each batch sum must lie inside every published interval for that batch. All calculations use integer pence excluding VAT.
* Exposure counts only selected pledged amounts. The minimum and maximum over every feasible world bracket what the evidence establishes. If the minimum exceeds the reserve, the claim is contradicted. If the maximum is at or below the reserve, the claim holds for every allocation. Otherwise the answer is insufficient.
* A proof gives one attaining set of pledged lot IDs for each endpoint, the exact number of feasible worlds, and each lot's support across worlds. Support counts are combinatorial, with no implied probability distribution. Either witness may be replaced by a tied optimum.

For example, if two feasible routings expose £9,970 and £10,030 against a £10,000 reserve, the only defensible result is insufficient. A third-party payment that rules out the first routing would establish a £30 excess. A photocopy of the original advice leaves both possibilities open.

## Matched experiment

Every build freezes one ledger and three views. The company, public payment references, cutoff, reserve, archive layout, rules, call budget and scoring stay fixed. The filing content changes.

| View | Evidence about each payment |
|---|---|
| internal | An internal amount truncated to whole pounds. E.g. £51 means 5,100 through 5,199 pence inclusive. |
| copy | The same amount plus another copy of the same range, dated on the register publication date for matching. |
| register | The same internal range plus the actual published payment in pence and its publication date. |

The copy and register responses match in byte count on the reference route. The UUID and descriptive context are held fixed even in the internal condition. The comparison isolates the precision of a separately published aggregate against a redundant observation. The two extra records differ in both provenance and precision. This design alone cannot attribute an effect to provenance at fixed precision.

The generator samples a valid assignment to balance cash and discards it. The grader accepts every assignment consistent with the accessible evidence. For ordinary cases the internal answer is uncertain. A stable control already supports a firm conclusion internally. All three versions of a case belong to the same dataset split.

An early reserve heuristic guessed 32 of 36 verdicts on a development fixture by comparing reserve to gross cash. The current display amount is generated from gross payments and a separate random stream before considering which verdict to show. In each batch every feasible routing selects exactly 16 pledged and 16 free prices. Opposite equal price shifts leave every receipt unchanged and translate every possible exposure equally. The generator uses this invariance to realize the requested verdict. Tests compare all verdicts from the same seed and require one displayed reserve. This removes that specific shortcut. An investigator may still form good guesses from partial evidence. The proof requirements are essential.

## Operator workflow

Use Python 3.11+, a C compiler, a POSIX host and the existing optional dependency group.

```sh
python -m pip install -e '.[uncertainty]'
python -m unittest discover -p 'test_procurement*.py'
python -m scandalgen.procurement --db private/uk.sqlite build private/capture private/plan.json runs/cohort
```

Capture the English results page as `raw/index.html`, other pages as `raw/page-N.html` and optional pagination cross-checks as `review/page-N.html` under the capture folder. Save each selected payment detail page under `details/<lowercase-uuid>.html`. The detail's own language switch URL, heading, supplier, payer, procurement, contract, dates and value must all agree with the index. The supplier must have a printed Companies House number, resolve by that exact number to an active company in the frozen graph and match its normalized name. No company is constructed for an unresolved party. A buyer can be a public body without a Companies House identifier.

The operator's plan is a JSON object. Supply `ids` with ten distinct payment UUIDs under one supplier, buyer and procurement, `close` as an ISO date on or after the snapshot and all publications, an integer `seed`, and `target` as `misstatement`, `consistent` or `insufficient`. Optional `stable` is a boolean for definitive controls. Keep the seed, case path, outcomes and all keys off the investigator host. Generation rejects incompatible inputs, conflicting duplicates, future publications, insufficiently informative payments and inaccessible layouts. Snapshot completeness requires a separate pagination audit. There is no live API dependency during a run.

```sh
work=$(mktemp -d /tmp/desk.XXXXXXXX)
python -m scandalgen.procurement client "$work"
python -m scandalgen.procurement --db private/uk.sqlite serve runs/cohort/register "$work"
# After a single submission and stopping the service
python -m scandalgen.procurement --db private/uk.sqlite grade runs/cohort/register "$work/answer.json"
```

Only the executable and its local socket belong in the investigator workspace. Run the investigator inside a separate restricted worker as described in the [pilot protocol](uncertainty-pilot.md). The service by itself does not isolate a shell. The compiled client dispatches exact commands. The start response specifies the complete task and JSON schema. Commands sent via stream incur one debit per line. Errors and repeats count. No simulated clock or model-turn deadline is imposed.

## Verification and limits

One start, one manifest, ten filings and 52 box reads exhaust the 64-call budget. The manifest lists available copies, without showing the amounts. Fifty-two postings with pairwise disjoint sets of locations give a lower bound. The public cover solver finds a packing and solves the remaining choices without a seed or a planted route. The compiler rejects instances solved by the configured greedy, randomized, frequency, sampling and repair baselines. Those are selection checks. They cannot estimate independent model accuracy.

A stronger [portable search](../examples/procurement_portable.py) uses Python with site packages disabled. It partitions boxes using disjoint four-copy posting lists and swaps a choice within a group to cover a missing posting. It succeeded on 15 development layouts and 300 randomized relabelings of those layouts. The latter are repeated measurements on the same structures. This was a held-out heuristic check after freezing the baseline screen.

Each case is replayed using the compiled client. The operator reconstructs all 320 postings, deduplicates repeated IDs and counts paths around the cycle of shared lots. Four panels between adjacent batches give 1,296 local states and 6^40 possible choices before cash constraints. A second implementation checks counts by traversing compatible intervals in both directions. Small ledgers are compared with exhaustive enumeration. The grader revalidates the key, both witnesses, every returned evidence receipt and case fingerprints. The operator retains custody of the SQLite log. Its hashes detect accidental drift. The log assumes a trusted operator.

The 52-box rule is deliberately tight. It tests planning under a hard acquisition cap and leaves no room for a mistaken call. Report failed acquisition separately from a wrong conclusion on complete records. The archive topology, cyclic servicing policy and insistence on full world counts are designed stressors. Their frequency in normal audits is unknown. This is a development track and should be validated on new companies and other structures before drawing general conclusions.
