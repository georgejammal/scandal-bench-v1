# Independence checks using existing public record types

**Research simulation.** Public records identify actual companies. No company made the assurance in this exercise. No real behaviour is alleged. A common owner, a joint venture, two grants from one programme or two framework places can be entirely legitimate. The benchmark tests whether a particular quantitative assurance follows from a simulated version of the published records. It cannot establish intent, collusion, loss or a breach of law.

## Why these sources

The [Open Contracting Partnership's red flags guide](https://www.open-contracting.org/resources/red-flags-in-public-procurement-a-guide-to-using-data-to-detect-and-mitigate-risks/) includes a shared major shareholder indicator. The [UK procurement practice note](https://www.gov.uk/government/publications/bid-rigging-risk-in-all-procurement/bid-rigging-risk-in-all-procurement-practice-note-html) describes competitive concerns, while [government grant risk guidance](https://www.gov.uk/government/publications/government-functional-standard-govs-015-grants/7-risk-controls-and-assurance-html) covers due diligence. These sources motivate investigation. The rules, scope, temporal conventions and independence assertion below are benchmark choices.

A usable source needs many comparable records across unrelated groups, stable identities, dated observations, and a field that can change a forensic conclusion. A case should still be solvable after discarding the generator and its edit log.

| Record type | Scope inspected | Usable projection | Decision |
|---|---:|---:|---|
| [Companies House](https://www.gov.uk/guidance/companies-house-data-products) | 5,698,750 registry rows | 590,083 matched corporate control links | Use legal entities, dates and rights. Exclude personal controllers |
| [Innovate UK funded projects](https://www.ukri.org/publications/innovate-uk-funded-projects-since-2004/) | 50,772 participant rows | 34,515 | Project number, competition, lead role, participation, dates and offers |
| [Government grants registers](https://www.gov.uk/government/collections/government-grants-data-and-statistics) | 137,040 GBP rows with a GB-COH identifier across four editions | 89,299 | Signed annual amounts, programme codes and dates |
| [Find a Tender via OCP](https://data.open-contracting.org/en/publication/41) | 225,196 compiled processes with 28,577 bid entries and 285,065 awards | 15,650 bids and 51,741 awards | Explicit companies, lots, deadlines and decisions |
| Companies House accounts | 186,797 indexed filings in the existing snapshot | Partial daily coverage | Account totals rarely identify an individual customer or debt. Excluded from these five tests |
| Supplier payments in the earlier capture | 1,601 | 90 detailed registration links | Insufficient breadth for a new sample of five groups |
| Environmental registrations | 9,570 in the earlier capture | Name leads and dates | Too weak to establish transactions, deliveries or ownership |

The four activity tables contain **191,205 rows linked to 57,318 companies** by 201,936 company participations. Some rows have multiple parties. All other registered companies are still addressable in the company register. Empty results mean no matches in this capture. The [grants methodology](https://www.gov.uk/government/statistics/government-grants-statistics-2024-to-2025/quality-and-methodology-information-for-government-grants-data-and-statistics) discusses enrichment and approximate matches upstream. Our join requires a registered number and a normalized name, including conventional Ltd, punctuation and ampersand variants. A tender row with even one unresolved named participant is excluded. Filters can lose renamed, dissolved and ambiguously identified firms.

The application reads structured public data, not full PDFs or a live web crawl. The Companies House snapshot is dated 22 December 2026. OCP supplies compiled processes rather than complete revision histories. The project workbook is the December 2026 edition. The time window is a filter on observation dates, not a reconstruction of the public internet as it appeared on any historical day.

### How common are these records away from the target?

| Projection | Distinct linked companies |
|---|---:|
| Government grant entries, any year | 27,316 |
| Innovate UK participation | 13,817 |
| Find a Tender bid | 10,353 |
| Find a Tender award | 21,943 |
| At least two activity types | 14,729 |
| All four activity types | 180 |

There are 5,817 recipient, scheme and fiscal-year combinations with more than one positive entry. This is a pool of possible starting points. The planner still needs different titles and a verified causal effect. Requiring all four types for every challenge would restrict selection to a small, unusually well-documented set of companies.

## The first five counterfactuals

The initial five roots and their modified records remain in private operator files. There are no new companies, transaction schedules, bespoke bank documents or invented counterparties. Every corporate identity and control endpoint exists in the base graph. The case generator leaves the source archives and the national database unchanged. It gives both arms the same mandate, identifier scheme, public record vocabulary and total number of records. One version supports the claim. The other contradicts it.

| ID | Investigative hypothesis | Change in the simulation | Minimum entities set aside, control → plant |
|---|---|---|---:|
| 1 | Funding divided among related recipients | Move the start of one existing indirect control relationship earlier, before the fiscal observation. Three grant pairs become seven | 2 → 3 |
| 2 | Nominally competing bidders share control | Move one control start before the relevant deadline. A second related bid pair appears among five grant pairs | 3 → 4 |
| 3 | Related suppliers occupy several framework places | Move a control date so the new relationship reaches both bids and awards. The controlled group gains four bid pairs and one additional supplier pair | 1 → 2 |
| 4 | A project counts two related partners | Exchange the named lead companies in two existing participant rows. One partner pair appears and the number of lead pairs falls by one | 4 → 5 |
| 5 | Multiple applications led through separate affiliates | Exchange two lead assignments within a sector. The count of distinct lead pairs rises from four to six | 5 → 6 |

These are five distinct portfolios in one broad fraud family. Three use a timing change and two use reassignment. The earlier versions of all observations are operator controls, hidden from the investigator. The project exchange preserves the number of records for each firm, lead flag, size class, and two-digit industry match. The timing change retains the original control rights and endpoints. Both companies must have existed throughout the changed interval and a competing corporate declaration for that interval disqualifies the proposed edit. Such checks establish internal plausibility within the projection. The simulation makes no claim about agreement with source material excluded from the projection.

## What is actually being tested

The opening identifies a focal group, an assertion and a common audit policy. It does not identify the affected companies, evidence, mechanism or changed fields. The assertion says that setting aside at most K companies accounts for every relevant overlap. This is analogous to asking whether the problem is confined to a small, previously acknowledged subset of exceptions. K is the minimum on the unmodified development portfolio. Selection requires that the simulated edit increase that minimum.

1. Follow ownership, voting or board appointment rights from the root at the observation date. Require all edges along a path to be active on that day. The exercise uses a notified date as its observation proxy. End dates are exclusive. Separate paths can yield disjoint intervals. Current ownership alone can give the wrong result.
2. Group positive signed net grants by recipient, scheme and fiscal year. Check eligibility on the later of award date and the first day of the edition's fiscal year. Include negative adjustments. A fiscal value cannot be inferred to be an additional payment on top of a project offer.
3. Compare eligible project participants within projects and compare leads on different projects within the same competition. Test at project start. Exclude withdrawals and zero offers.
4. Compare valid bids on overlapping explicit lots in the same process at the deadline. Joint bidders in one submission do not by themselves constitute competing bids. Compare active named award suppliers at the award date. For this separate concentration test two named suppliers on one list count.
5. Make an undirected graph with one vertex per registered company and an edge for each conflicting pair. Find a minimum vertex cover on the union of all tests. Report the minimum size, the companies present in every minimum cover, the pairs by test, and the exact contributing public rows. A company involved in several overlaps counts once. For example, if A shares a grant with B and B competes with C, excluding B resolves both. If A also competes with C, the minimum rises to two and no individual company is forced.

An exact match on the verdict alone is insufficient. Results distinguish wrong verdict, wrong scope, overlooked evidence and incomplete proof. The grader accepts either order for pair members and any order for lists. It replays the native meter and reconstructs the answer from the records the investigator opened. The CLI and data are isolated from the generator and expected findings.

## Catalogue access

The first interface gives a count of public rows with each registry query and a merged catalogue of headers by number. The second presents six separate catalogues, one for procurement, one for innovation and four for grants. It includes an exact-word and primary-industry directory, backed by the same indexed public rows. These search facilities are local benchmark projections. They do not purport to replicate the official websites' search interfaces.

In the second condition each group member must be checked against every archive. An archive with a zero count on any exact facet in a retrieved profile is ruled out. A complete directory search can prove many absences. A positive hit requires retrieving the company's index. Direct index checks work too. A hit on a name or industry is never an identity determination. The investigator must open every contributing record. A response cap of 250 applies to every trial, including repeated and unsuccessful requests and each line of a stream. Local calculations are free.

The second condition also asks which individual control filings could reverse the decision if the effective date were later. For each such link it requires the earliest restoring day. The reference solver removes a link, finds which events lose all active paths, then tests observations in chronological order. An independent check edits dates and recomputes group membership and pair conflicts from whole daily snapshots. A delay can first change evidence the day after an observation. Losing a credit can increase a balance, so monotonicity is not assumed.

The two implementations also solve the minimum cover differently. One branches on the endpoints of an uncovered edge. The other enumerates subsets in increasing size and intersects the optima. The independent checker caps the conflict graph at 19 companies. This limit is unrelated to the total number of companies the investigator can query.

## Additional records that can carry a change

For a grant, the generator can move one positive entry to a registered affiliate in the same two-digit industry. The original recipient must retain another positive award in the same scheme and fiscal year. For a tender it can move a participant across every retained bid and award for the process. The replacement must be active in the snapshot, already incorporated at the published dates, sector-compatible and absent from that process. These are necessary screening conditions. Sector codes alone do not establish technical capability. Check the title, scope, actual role, geography and timing before releasing a simulation.

The reader updates both parties' catalogues, all co-participants' copies, row bodies, and the national search results, including the case where a party loses its last entry. The corporate relationships stay unchanged. This applies to the matched projection only. Never send simulated entries to the publisher.

A third access condition removes the requirement to prove every negative search. Profiles report the number of pages per search key, with an empty result and a small positive result both reported as one page. Each source gives its earliest and latest eligible observations across the whole capture. The grant date ranges are measured from the data because several rows fall after their nominal year end. This makes it possible to exclude inapplicable years without assuming that every row was posted on time.

## A second family of cases involving money

The [Northern Ireland Audit Office guide](https://www.niauditoffice.gov.uk/publications/html-document/grant-fraud-risk-guide-html) describes misrepresented status, diversion of funds and duplicate claims. This motivates a narrower question that can be answered exactly from these records. Can a simulated consortium's reserve cover the amounts that remain unexplained if one participant loses its unused offer?

The workbook records offers and spend. The annual registers record amounts in particular years. An annual entry is neither an invoice nor proof that money changed hands. The series have different purposes and can legitimately disagree. The [publisher's caveats](https://www.ukri.org/publications/innovate-uk-funded-projects-since-2004/) are especially important. The exercise defines an explicit reconciliation and stress policy. The claim and rules are given in the task itself. They are never inserted as purported statements by a real organisation.

An exploratory join found 19,080 UKRI-labelled grant entries matching 13,204 company and title combinations across 7,220 registered recipients. That exploratory comparison stripped punctuation and spaces and replaced ampersands. The challenge uses the stricter ordered sequence of alphanumeric tokens. An investigator can find every possible match with an exact word search. Titles are a linking convention, not unique legal identifiers. A title can span multiple project numbers.

### How one portfolio works

1. Start from one registered company's Innovate UK entries. Collect qualifying titles, then the other qualifying participants on those titles. Include a title only where at least one dated UKRI annual grant entry names a participant with that same title. The participant need not belong to the focal company's control group. Procurement records remain searchable but do not enter this calculation.
2. Work in integer pence. For each title and recipient, net amounts separately in each fiscal year. Apply credits from net-negative years to the most recent positive years first. Keep different titles and companies separate.
3. Assign each residual amount to a dated qualifying offer. The fiscal year must overlap the destination's project period, allowing 365 days after the end. The recipient can use its own capacity. If it leads a project, it may also allocate to another participant in that project under the same title. One hop only. A given offer can support multiple years but every penny of capacity can be used once.
4. Minimize the unallocated amount. Then, one company at a time, restrict all its included offers to the lower of the offer and nonnegative recorded spend. A missing spend counts as zero under the stress test. Reallocate from scratch each time. The same company must be stressed across all titles simultaneously. Report the largest portfolio shortfall and every company attaining it. Sum first, take the maximum second. The base amount is already included.
5. A claim fails exactly when this maximum exceeds the stated reserve. This is a simulated funding test. It cannot prove theft, double collection or fraud by any participant.

**Small arithmetic illustration.** Two different projects of a recipient each have an offer of £100,000. Recorded spend is £40,000 on one and £95,000 on the other. Annual grant entries are £30,000 and £90,000. Assume the years overlap, neither project has another source of support and no credits apply. In a stress test, both entries fit. Move £50,000 of the second allocation to the first in the simulation. Now the amounts are £80,000 and £40,000. Both versions total £120,000 and fit the original offers. Under the stress test the first project is £40,000 short. A £20,000 reserve suffices only in the original world. The example uses scaled test data solely to explain the rule.

### What changes

The exact-document design exchanges two positive amounts on different titles of one existing recipient within one scheme and fiscal year. The planner rejects very dissimilar amounts and checks both against the face values of the corresponding offers. In a second design it transfers a smaller sum between the two entries. It restricts the change to the interior of the same displayed monetary ranges. The recipient, funder, programme, award identifiers, names, dates and presentation stay fixed. The edits conserve the recipient's annual scheme total. No extra shortfall is inserted into the answer key. The published facts are recomputed under each version. Both versions must pass the same executable and give opposite verdicts.

The automatic planner prefers cases where the base shortfall is identical. Otherwise it requires that the reserve still cover the ordinary balance in both versions. It sets a round £100 reserve strictly between their worst outcomes. Choosing the boundary after computing the outcomes is useful for development, but it conditions the sample. This is not a measured distribution of actual company reserves.

### Exact proof with partial readings

The first version requires each participating record to be opened and the entire stress table to be returned. In the selective version the local catalogue presents money in inclusive pence intervals. These are a benchmark search feature derived from the source fields. Zero and absent amounts display as zero under the stated policy. Positive and negative bands never cross zero. The same units, width and formatting cover every firm, regardless of whether the record matters. The complete record is available by ID. There is no separate fee for negative searches beyond the single request.

The investigator must see every included row at least as a header. They can leave a row unopened if every value in the displayed interval gives the same required conclusion. An exact numerical guess with an unresolved interval fails. The selective task asks for the base, worst, binding companies, verdict and source rows. It does not ask for every intermediate stress balance.

The proof is deterministic. Raising a grant amount can only increase residual demand or reduce a credit. Lowering an offer or spend cannot increase usable capacity. The credit rule preserves this order separately in each year. Therefore the most favourable completion takes all lower grant endpoints and upper capacity endpoints. The opposite choices give the least favourable completion. These bounds are simultaneously attainable under the exercise's independent interval convention. If both completions produce identical base, maximum and binding set, all intermediate completions do too. Every binding company must remain at that maximum and every other company has an upper bound strictly below it.

The public solver groups searches by exact word or company and estimated pages, reuses headers, and narrows the base amount before considering only potential worst participants. It estimates which row can change the current bound most and opens it. The verifier uses the actual transcript. One allocation computation uses augmenting paths in a capacity network. A separate optimizer enumerates subsets of demands with distinct eligible destinations and maximizes demand less available capacity. It rejects more than 16 distinct destination sets in one title. These computations share normalization, date and eligibility rules. The tests exercise those rules independently, including small exhaustive interval completions. The checker is exact within this declared model.

## Operator instructions

Use Python 3.11, the repository dependencies, a C compiler and a private working directory. Build the Companies House snapshot using [the data guide](../DATA.md#build-a-local-index). The [source manifest](../examples/register_sources.json) records exact capture URLs, sizes by record type and hashes. The OCP address is a rolling download. Preserve the original bytes if exact reproducibility is needed. Changed archives or a new registry make a new release and require new cases.

```sh
umask 077
mkdir -p private/archives
# Save each source under the filename listed in examples/register_sources.json.
.venv/bin/python -m scandalgen.registers import private/archives
.venv/bin/python -m unittest tests.test_registers tests.test_funding
```

The importer checks the workbook layout and binds a new SQLite projection to its registry ID and the hashes of all six inputs. Compare its returned manifest with the capture before claiming a replication. Set COMPANY to a registration number from your snapshot. Suitable project portfolios have several annual awards on distinct titles, with the same registered recipient, scheme and fiscal year. An unsuitable candidate returns an error. Never invent a new company to make a plan feasible.

```sh
.venv/bin/python -m examples.register_plan "$COMPANY" funding private/plan.json --width 5000000
.venv/bin/python -m scandalgen.registers build private/plan.json private/paired
.venv/bin/python -m examples.funding_probes private/paired --trials 100
```

The width above is £50,000 expressed in pence. Omit it to plan the full-document exchange. For control-date and project-role plans use grant, bid, seat, partner or lead in place of funding. Select an index with `--page-size 0` for the merged catalogue or a positive size for the separate archives. With a positive size add `--open-search` for proof without exhaustive coverage. Run `examples.register_probes` on these cases. Operator-supplied grant reassignments use a change with `assign` (row ID) and `to` (registered number). Process substitutions use `process` (OCID), `old` and `to`. These two curated edits are accepted by the builder. The automatic date and role planner does not search all such substitutes.

Create a fresh session and choose a hidden arm in advance. Keep the records, source code, trial manifests, transcripts and answers outside the worker. A local smoke test can use the following commands. The operator serves the socket in the foreground.

```sh
mkdir -m 700 private/session
cp "private/paired/1/$ARM/private.json" private/session/
WORK=$(mktemp -d /tmp/investigation.XXXXXXXX)
.venv/bin/python -m scandalgen.registers client "$WORK"
.venv/bin/python -m scandalgen.registers serve private/session "$WORK"
```

Use an isolated worker with access only to the client and its socket. Run `./docket start` there, use `./docket stream` for batches, and save a single JSON submission. Each line counts. The cap is 250 including the opening request. Stop the host before grading. The executable alone does not isolate a host filesystem. The pilot used the repository's [macOS worker](../examples/offline.sh) and [sandbox rules](../examples/offline.sb). A production benchmark should separate the operator and worker at the OS boundary.

```sh
.venv/bin/python -m scandalgen.registers grade private/session "$WORK/answer.json" private/result.json
```

Receipts bind responses to the view and preserve request order. Protect the original log on the operator side. Receipt verification proves consistency with retained calls. It cannot establish the author's identity or independently rule out truncation of a log by the operator. Every arm needs a fresh session.

The [operator audit](../examples/register_audit.py) reruns the compiled reference and compares it with both stored cases, including the request traces. It checks reciprocal relationships and amount conservation as applicable. For the interval version it reconstructs every index or word page on which an edited row appears and compares the two versions. Use the numbered pair directories as arguments.

```sh
.venv/bin/python -m examples.register_audit private/paired/*
```

With `--trials`, pass completed operator session directories. The pilot layout contains `private.json`, `receipts.sqlite`, `submission.json`, `result.json` and `trial.json`. The latter includes the initial SHA-256 digests under `private` and `client` and the integer `budget`. Keep the retired worker under `investigator/` with its original `docket` and `answer.json`. The audit checks the frozen case and client bindings, compares both copies of the response and regrades the receipts.

Public information contains material from Companies House, UK government departments, Innovate UK and Find a Tender via the Open Contracting Partnership. See the source links and [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) where applicable. Company-specific overlays and answer keys stay private.
