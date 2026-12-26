# ScandalBench development plan

## Unresolved appointment edges

The [uncertainty track](docs/uncertainty.md) implements the multi-graph evaluation described below, including invariant controls and a decision that must survive any remaining ambiguity. Keep the development fixtures, screened stress cases and unscreened control evaluation separate. Report the verdict, joint counts, per-reading bounds and common decision independently. Retain all trial results even when the protocol stops at the first failure.

## Selective confirmation follow-up

The [confirmation study](docs/linkage-pilot.md) measures source selection and proof quality separately. For a further difficulty study, hold the evidence-call protocol constant and vary observability. Compare unique linkage, several feasible links that imply the same correction, and multiple interpretations that imply different corrections. Require independently checkable witnesses for the extremes. Include new sellers and unseen evidence families. Freeze all cases before model evaluation and report detection separately from proof construction.

## Budgeted investigation study

The [linkage track](docs/linkage.md) adds implicit matching and an executable with persistent evidence accounting. Keep the three matched arms isolated. Freeze the company split, case digests, model configuration and request budgets before a run. Separate detection, source linkage, retrieval coverage and proof verification in the report. Compare a reference solver with naive crawls and independent blind investigations. Future work should isolate the contributions of query planning and computational proof burden under equal access to local tools.

## Sparse discovery research

The [sparse track](docs/discovery.md) includes three endorsement families, matched controls, a point-query executable and independent replay. Next evaluate holdouts split by ultimate owner, compare whole-archive and point-query access, measure false positives on clean controls, and audit whether retrieval or computation limits each trial. Prespecify metrics before touching the holdout. Treat single-model calibration runs as pilot data.

## Real-company investigations

The [new track](docs/investigation.md) implements company resolution, dated controls, deposit tracing, security notices, an unmetered offline reader and independent verification. The [release workflow](docs/investigation.md#release-a-challenge) now requires code coverage, evidence sensitivity and successful reader reconstruction. The recovery extension has automated verification only. Preserve the original Luna result and evaluate future changes with fresh, separately authorized trials. The original plan below documents the earlier reconciliation generator. Next steps are a blinded multi-company study, independent review of the hypothetical facility rules and broader source coverage. Preserve the company-only-from-source invariant for every later policy.

## Goal and scope

Given a real company, a frozen graph and a proposed scenario, generate a plausible research exercise with a verifiable answer. Preserve the original corporate graph, keep simulated evidence distinguishable from source material, and return a useful reason when the scenario lacks support.

The current generator supports linear reconciliations over one sourced balance. It can model cutoff, eligibility, aging and concentration claims. It does not yet establish deception, execute transactions or infer undisclosed real-world events.

## Baseline

- [x] Ingest Companies House company, control and selected accounts data into a read-only SQLite graph.
- [x] Select grounded options, accept a provider-neutral plan, reject invalid proposals and bound repair.
- [x] Render reversible overlays with a matched consistent case and an insufficient-evidence control.
- [x] Check monetary bounds and source links independently, then prove the verdict with Z3 and test schedule removal.
- [x] Provide three manually reviewed examples and offline reproduction from a fresh checkout.

The [summary](summary.md) records measured coverage, the four scenario definitions, source limitations, verification details and stress runs. The milestones below are proposed work. They are not promises of measured model performance.

## First sprint for two developers

Each developer can start from the same [portable walkthrough](README.md#run-all-three-examples). Keep the existing graph profile and planner JSON boundary stable until both changes have tests.

| Workstream | First pull request | Completion check |
|---|---|---|
| A · Data and graph | Extend [eligibility.py](examples/eligibility.py) to report reasons for exclusions. Derive candidate concepts from the installed catalogue. | Every screened company has a recorded outcome. Counts reconcile with the input population. Adding a new recipe requires no SQL edit. |
| B · Generation and verification | Add an optional adapter in a separate module and test [the planner interface](scandalgen/planner.py) using a local fake provider. | Successful plans, invalid output, a provider decline, timeout and replay have tests. No secret or network call is needed in the default suite. |
| Joint review | Run both changes against the same fixture and compare the selected source facts and produced ledgers. | The three recorded choices still reproduce. New exclusions are explained. Changes to prompts or fixture identity have an explicit migration test. |

## Next milestones

### 1. Improve real-data coverage

Expand supported iXBRL contexts and account periods conservatively. Preserve the issuer, reporting period, unit, dimensions, source digest and release for every new fact. Add tests for amendments, consolidated versus company-only values and duplicate releases. Keep a count of unresolved records. Never create an extra company to repair an unresolved identity.

**Exit check** — Independently inspect source context and unit for each newly supported concept. Rebuilding the same input twice must produce the same graph identity, with no future facts used.

### 2. Review semantics and expand the economic model

Pair each new recipe with a short explanation of the policy, its economic assumptions and the smallest evidence set required for a conclusion. Have a second person derive the answer from the rendered schedules before seeing the key. Reject a design when the English rule and its equations disagree.

For scenarios involving several counterparties or periods, first define the evidence needed to support dated events, entity identities and balance conservation. Record unsupported requests explicitly until the required data and proofs exist.

**Exit check** — Each accepted family has positive, consistent and insufficient controls, plus at least one example rejected for missing evidence. Source records remain unchanged.

### 3. Measure difficulty independently

Build a fresh held-out corpus outside Git. Group all controls for a case together when splitting the data. Evaluate through the bounded reader, with no answer files or direct database access. Record the agent version, seed, query budget, verdict, cited evidence and cost. Compare against simple baselines that use metadata, filenames or one schedule alone.

**Exit check** — Report accuracy by family and evidence regime, false-positive rate on consistent controls, appropriate abstention on incomplete cases, and performance of shortcut baselines. Document any unresolved information leak before interpreting results.

### 4. Verify deployment

Test the isolated reader image with a read-only database and one mounted view, networking disabled and no access to generator files. Compare reader outputs with the local protocol for a fixed request sequence.

**Exit check** — A clean machine reproduces the test suite, portable examples and reader smoke test. Document any runtime-specific limitations.
