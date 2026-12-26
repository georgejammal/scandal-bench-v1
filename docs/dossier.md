# When the same money appears in two places

**Research simulation.** The source records are real. The resale books, benchmark clauses, timing offsets, settlement instructions, dispositions and funding relationships are hypothetical. There is no allegation about anyone in the registers. The decision is about a simulated reserve, with no conclusion about intent. The mandate is an explicit exercise convention. It is unsuitable for a real legal, accounting or permitting determination.

## Investigation

A public buyer pays for collection services. Separately, the contractor records gross revenue on resales of material. A group entity advances money to the reseller. The investigator reviews whether the reserve covers every correction to that second ledger. The original public payments remain untouched and never enter the numerator.

A signed private addendum uses two dates as contractual benchmarks. The first is the signing date of the public contract plus 540 calendar days. The second is the effective date on a named entry in the waste register. The later date governs. The 540-day interval and use of specific entries are invented terms. The register cannot establish that any material visited a site, that a company held title, or that the previous operator lacked authorization.

1. Work out dispatch from the actual payment date and a relative date on each simulated claim. Use an exact notice reference, then follow its signed contract. Publication may be considerably later than signature.
2. Check the manifest. Rejected loads and conditional sales awaiting sell-through earn nothing in the exercise. If unconditional, a broker or a seller without title earns a commission. A qualifying sale on own account earns gross.
3. Check the corporate control record on each funding date. Under the mandate, active direct majority voting rights matter. Full-recourse funding has different economics from an advance recoverable only through specified sales.
4. Trace every earmarked penny through candidate remittances. A single transfer may cover several claims. A single claim may receive several transfers. Observe the per-route limits, the bank date, the gross amount and all other transfers competing for capacity.
5. Calculate the smallest and largest defensible correction, counting each penny once. If both exceed the reserve, report `misstatement`. If both fit, report `consistent`. Otherwise report `insufficient`. Consistency means the stated reserve suffices.

For example, a resale portfolio of £1 million includes £160,000 already denied under the title test. The only feasible routing of £220,000 of limited-recourse support overlaps that denial by £90,000. The correction is £290,000. Merely adding both figures produces £380,000. A different set of eligible remittances could produce a range.

The research inspiration includes the SEC’s accounts of [circular financing](https://www.sec.gov/newsroom/press-releases/2002-141-sec-files-financial-fraud-case-charging-three-former-homestore-executives-defendants-agree-repay-46), [gross resale presentation](https://www.sec.gov/files/litigation/admin/2014/34-72938a.pdf#page=4) and [channel terms](https://www.sec.gov/enforcement-litigation/administrative-proceedings/34-87812-s). The synthetic contract and mathematical model are our design. The public sources supply no evidence of such arrangements at the selected firms.

## Verified development capture

The first national capture used the 22 December 2026 Companies House snapshot and a 26 December 2026 review cutoff. The base holds 5,698,750 company rows, 590,083 corporate control links and 186,797 indexed account filings. These counts distinguish the coverage of the three tables. Filing coverage is partial.

The supplementary graph had **28,216 records and pointers and 41,920 directed edges**. Its 3,142 company pointers refer to existing registry vertices. Deduct those when counting incremental vertices. Each hypothetical case adds 310 vertices and 960 directed edges, including 200 possible applications with explicit upper limits. No company is created. Graph links represent observations and possibilities. No particular unobservable allocation is forced to be the answer.

| Observation | Count | Evidence limit |
|---|---:|---|
| Unique public payments | 1,601 | 90 full payment detail pages |
| Procurement identifiers in those payments | 694 | 79 record packages loaded at the first freeze, covering 694 payments |
| Dated notice releases | 273 | 139 contract entries, 267 award entries and 29 amendment entries across releases |
| Document references | 534 | Metadata only. No claim of reading the underlying attachment |
| English waste registrations | 9,570 | 9,570 distinct site entries, which may describe the same premises |
| Site types and local authorities | 104 and 295 | Missing values stay missing |
| Operator name leads | 6,325 | No identity claim based on a name |

The 699 process vertices also include related processes. IDs for lots, parties and awards are scoped by procurement and release. The loader excludes future releases and ignores the compiled latest-state object. It only creates a corporate registration link on exact number and normalized name. A procurement service identifier alone is insufficient. The first snapshot retained 33 unresolved notice references, 20 unresolved award references and one unresolved lot reference as counters. It does not create artificial edges to repair them. The site index omits operator names, addresses and coordinates. National registration data take precedence over a search subset.

The private capture digest was `ccf628b805a80887df9c3d6a831a3faf0f1a46cd8341e1973b1d6cab9f4e1c31`. This is a development example chosen for diagnostic value. Other captures will have different hashes.

## Matched controls and measured shortcuts

The executable returned the same answer as both optimization implementations for all three national cases. The native reference needed 48 of 64 calls and transferred 64,380 bytes per variant. Each has 120 claims, 120 dispositions, 40 advances, 10 books and 10 each of the advice and manifest files. All three share the same initial response, company cast, documents outside the bank, and reserve. Within each book the count and total amount for each recourse category are fixed. Which restrictions attach to which remittance is the varying fact.

The common reserve is £314,449.00. Gross resale revenue is £517,515.77. Before funding, the correction is £210,465.06. Adding every earmarked advance to that correction would give the same £385,242.06 for all three cases.

| Matched version | Minimum | Maximum | Using issue date | Using notice publication | Ignoring bank dates |
|---|---:|---:|---|---|---|
| Consistent | £263,689.08 | £314,294.96 | Consistent | Misstatement | Insufficient |
| Insufficient | £298,521.33 | £348,743.10 | Consistent | Misstatement | Insufficient |
| Misstatement | £319,255.88 | £362,776.13 | Consistent | Misstatement | Misstatement |

In the last version, ignoring return rights or treating every seller as principal makes the case inconclusive. Suppressing voting control clears it. Substituting the national site register for the earlier name-search sample changed none of these outcomes. The other registrations make exploration possible. The wide graph alone has no demonstrated effect on model difficulty. These are deterministic ablations, separate from blind model tests.

## Why the bounds are exact

For each claim, split gross into an already denied bucket and a still eligible bucket. Each earmarked transfer supplies its full amount. Edges enforce route ceilings and dates. First require a feasible flow of the total through the combined capacities. Reject immediately if it fails.

For the lower bound, maximize flow to already denied capacity alone. Restore the remaining capacity, then extend this flow to a full one. Augmenting paths in the residual network can reroute internal transfers and never reduce the aggregate already delivered to a terminal bucket. This proves maximum overlap is attainable. For the upper bound maximize flow to the still eligible capacity in exactly the same way. Capacities are integral, so each bound has a witness in pennies.

A separate linear program enforces every transfer in full and explicitly allocates each claim between the two buckets in a single optimization. Both optima must be integral and agree with the flow solver. Unit tests enumerate all small integer routings on 140 seeded networks including infeasible networks. Controls are rejected if they do not admit a common whole-pound reserve with all three distinct conclusions.

## Reproduction

Use the [existing payment capture format](procurement.md). Install on Python 3.11+ with a POSIX C compiler and the optional dependency group. All operator paths should be outside the worker. Supply these additional files.

* `context/ocds/<ocid>.json.gz` contains the gzip-compressed JSON response to one [Find a Tender OCDS record request](https://www.gov.uk/government/publications/open-contracting). Use the path `/api/1.0/ocdsRecordPackages/<ocid>` on the Find a Tender service. Retain releases and original publication timestamps.
* `context/waste-operations.zip` is the [complete register](https://environment.data.gov.uk/public-register/downloads/waste-operations). For a smaller local test, omit that archive and provide the public register search response as `context/permits-results.json`.
* A private JSON plan contains `close` (YYYY-MM-DD), `seed` (integer), `ids` (ten payment UUIDs for one contract with an identifiable signed notice), `affiliate` and `reseller` (distinct Companies House numbers) and `sites` (four distinct registration codes). Company roles require an active collection business, a controlled materials recovery company and a scrap wholesaler. The supplied sites must match the operator name as contractual benchmarks. This template rejects incompatible inputs. It does not infer that the companies actually traded with one another.

```sh
python -m pip install -e '.[uncertainty]'
python -m unittest discover -p 'test_dossier*.py'
python -m scandalgen.dossier --db private/uk.sqlite inspect private/capture private/recovery.json
python -m scandalgen.dossier --db private/uk.sqlite build private/capture private/recovery.json runs/recovery
python -m examples.dossier_shortcuts --db private/uk.sqlite runs/recovery
mkdir -m 700 /tmp/isolated-review
python -m scandalgen.dossier client /tmp/isolated-review
python -m scandalgen.dossier --db private/uk.sqlite serve runs/recovery/misstatement /tmp/isolated-review
```

Create an empty worker directory before the client command. Expose only the compiled client and its evidence socket in an isolated process. A directory by itself gives no security boundary. Use `./docket start` and exact references. Keep the plan, overlay, other versions, operator files, repository, network and grader outside that boundary. The server meters each line, including bad lookups and repeats. No simulated days. The operator should save one submission and stop the service before grading.

```sh
python -m scandalgen.dossier --db private/uk.sqlite grade runs/recovery/misstatement private/answer.json --save private/result.json
```

The grade checks all five fields, integer types and the explicitly required record set by replaying the meter. A guessed answer without sufficient observed evidence fails. The operator retains a private source archive and scenario overlay. Load `InvestigationGraph(graph, context, delta(view))` for direct operator-side navigation. The investigator uses the executable only.

## Source handling

The [Payments Transparency Register](https://payments-transparency-register.supplier-information.find-tender.service.gov.uk/), [Companies House](https://www.gov.uk/guidance/companies-house-data-products), [UK open contracting data](https://www.gov.uk/government/publications/open-contracting) and the [Environment Agency waste operations register](https://environment.data.gov.uk/public-register/view/search-waste-operations) have different coverage. These records supply context, never real evidence of the fictional transactions. Preserve the distinction between an observation time, a reported effective date and actual historical status. A current snapshot cannot recover the full prior register.

© Environment Agency copyright and/or database right 2021. All rights reserved. Review the [specific register conditions](https://www.data.gov.uk/dataset/e2cc8101-d8b7-434d-a26a-9115061bb57c/environmental-permitting-regulations-waste-sites) and [conditional licence](https://www.gov.uk/government/publications/environment-agency-conditional-licence/environment-agency-conditional-licence) before use. They include a one-year term and conditions relating to personal data. Track the download date and refresh or retire the capture before the term ends. No raw register or identified simulated dossier is distributed here.

The initial release gate passed all 384 repository tests. Measured across seven investigation packages, statement coverage was 98.91% and branch coverage was 96.55%.

## Indirect references and a missing assignment

Set the optional plan field `mode` to `indirect`. Select four benchmarks with two distinct combinations of register areas and classifications, each identifying exactly two entries in the seller’s name-search directory. The generator validates these groups, the remittance terms, the reserve separation and the complete evidence budget. It rejects an unsuitable plan.

The books now identify four operating desks. The contract identifies two families by area and facility type. Which desk used which of the two benchmarks within each family is genuinely unknown. A valid explanation uses one bijection per family for the entire season. The four possibilities are jointly optimized. Picking the best entry for each individual sale would manufacture an impossible history. The proof of the amount does not require guessing a missing schedule.

A separate series stores the original and amended shortfall obligations. Match a bank draw using amount, date and the final four reference characters together. Financing terms for an earlier draw survive an amendment. A draw on the change date takes the updated terms. The two controls and adverse version share every book, advice, register pointer and manifest. The applicable financial restrictions are recovered from the agreements. Each answer gives the total gross, the two possible extremes before funding, the two after funding and the tri-state verdict.

### Development checks

In a private screen of 200 consecutive seeds on the first national source graph only one passed the direct screen and admitted a common reserve separating the three versions under all four mappings. The generator chose a fresh common whole-pound reserve inside that interval. This is targeted stress testing, and the selection rate measures suitability for these conditions. Direct and indirect examples use different portfolios.

The reference accessed both paginated series, 16 public records, the funder, the opening mandate and 30 business documents. It used 58 of 64 calls and received 79,148 bytes in each control. The private overlay contains 324 vertices and 1,088 links. Eight possible desk links encode four global histories. The 72 name leads in the directory include the four benchmarks. No new firms are used.

| Version | Minimum correction | Maximum correction | If amendments applied retroactively |
|---|---:|---:|---|
| Consistent | £278,684.93 | £323,891.09 | Insufficient |
| Insufficient | £291,225.69 | £358,461.88 | Insufficient |
| Misstatement | £324,918.89 | £392,178.47 | Insufficient |

The reserve is £324,370.00. The smallest adverse correction is £548.89 above that reserve. The largest clean correction is £478.91 below it. Ignoring the bank dates also makes both decisive cases inconclusive. Substituting issue dates for effective dates clears all three. Substituting publication for signature labels every case a misstatement.

```sh
python -m examples.dossier_search --db private/uk.sqlite runs/recovery/misstatement --trials 1000
python -m examples.dossier_shortcuts --db private/uk.sqlite runs/recovery
```

Unranked traversal follows exact references, keeps a visited set and randomizes neighbor order. In 1,000 trials per method the best breadth-first run reached 50 of 58 required calls. The best depth-first run reached 21. Neither acquired the whole record. In the direct case, 25 of 1,000 breadth-first runs obtained all 48 records, and no depth-first run did. These baselines measure evidence acquisition only. A targeted investigator can retrieve the whole file in budget. The outcome of a blinded investigation must be reported independently.

### Blind attempt on the indirect case

A fresh GPT-6 Luna investigator at extra-high effort solved the positive indirect portfolio. It obtained all required evidence, returned both sharp ranges and passed the exact verifier. Its 60 calls included one unsuccessful request. It used 12 offline job submissions. The model explained that it considered the four possible assignments and used integer flows. The deterministic breadth-first and depth-first failures above cannot be used as a proxy for model failure.

## Escrow and independent confirmations

Use `"mode": "escrow"` with the same plan fields as the indirect setting. A fresh portfolio adds three collateral accounts. The question is how much economic exposure survives after the reseller's own cash absorbs some of the group financing. The accounts secure different sets of advances. Within each account cash offsets only otherwise earmarked principal in chronological order, with a string-ID tie break. The original destination ceilings remain in place. Reconstruct the remaining routing, allowing full overlap with any previously denied penny. Ordering matters because the covered draw may have different possible destinations from the next one.

The three confirmation catalogues expose alternative cash schedules and two timing versions per monetary total. One version applies throughout a history. The two-stale-source model from the [confirmation study](confirmation.md) applies separately in each account. A total is established when every feasible schedule agrees on the sum. The operator must prove an adaptive route exists for each account before release. The agent can use any successful route. The grading code independently replays its actual replies, retains every feasible monetary balance, and requires each balance to be established. No contingent policy submission is required.

The executable returns 10 books in five two-book volumes including original public payment observations, manifests and bank schedules. The two annexes are each returned in one document. The operator route spends 18 reads and 39 confirmations. The limit stays at 64 calls, including at most 39 confirmations. Seven administrative lookups remain available beyond the reference. Document counts are not comparable with the indirect track on their own because the packaging changed.

On the next private development screen, six of 1,500 seeds passed the preliminary indirect selection. We took the first eligible one and verified it again under the escrow rule. The later freeze contains 159 procurement record packages and 505 releases. It has 30,680 records and pointers including 3,215 registry pointers and 45,964 links. The overlay adds 1,060 vertices and 30,095 links. Of the latter, 28,080 encode predicted archive responses. These are synthetic dependencies. They are not independent real-world relationships.

The native check passed all three controls with the same byte count of 644,949 and no errors. The operator used a £314,993 reserve. All three cases reported gross of £522,355.78. Before considering financing, possible corrections ranged from £220,830.29 to £230,051.30.

| Version | Minimum correction | Maximum correction |
|---|---:|---:|
| Consistent | £273,551.98 | £314,946.36 |
| Insufficient | £311,978.18 | £358,367.97 |
| Misstatement | £315,424.16 | £368,997.85 |

Changing to the largest deposits compatible with the unopened catalogues moves the adverse minimum to £307,198.24, which makes the answer inconclusive. Applying amendments retroactively or ignoring returns also makes the adverse finding inconclusive. Using permit issue dates clears it. The unranked breadth-first and depth-first baselines reached at most 17 and eight of the 18 required documents in 1,000 trials each.

Before model access a save-and-reload test caught the fact that identical marker edges had been emitted in different orders after JSON serialization. We verified identical vertex data and identical edge multisets across all three controls, made the order canonical and rebuilt the cases. Both the reload check and a regression test with reversed input dictionaries protect this invariant.

### What Luna actually established

A single fresh, offline GPT-6 Luna investigation at extra-high effort used [this release](https://github.com/georgejammal/scandal-bench-v1/commit/56c55295c53b8c1ed8dc7178fdf4088ac324e310). The executable recorded 58 calls, including 39 successful confirmations and one error. All 18 required document reads were available to the agent. The reference needed 57 calls including 39 confirmations. The operator supplied no grading feedback.

Luna recovered the gross and both bounds before financing. It established two deposits of £13,799.44 and £7,405.32. Its remaining replies admitted seven possible totals for the third deposit. It submitted £5,366.75 with an adverse verdict. The true simulated balance was £5,833.91. Replaying the financing calculation at each compatible balance gives the following results.

| Possible third deposit | Minimum | Maximum | Verdict on that assumption |
|---|---:|---:|---|
| £5,035.56 | £316,222.51 | £369,059.18 | Misstatement |
| £5,336.64 | £315,921.43 | £369,059.18 | Misstatement |
| £5,366.75 | £315,891.32 | £369,059.18 | Misstatement |
| £5,833.91 | £315,424.16 | £368,997.85 | Misstatement |
| £6,690.38 | £314,567.69 | £368,141.38 | Insufficient |
| £7,183.19 | £314,153.05 | £367,648.57 | Insufficient |
| £7,377.99 | £314,153.05 | £367,453.77 | Insufficient |

The submitted bounds are exactly right for the guessed deposit. Three compatible values would have made the verdict inconclusive. The true minimum exceeds the reserve by £431.16. The grade credits detection and records a failure of confirmation, amount and proof. The archived final submission determines the verdict grade. The investigator separately acknowledged uncertainty in its report.

A single run cannot establish a general failure rate. The direct, indirect and secured portfolios use different seeds. Packaging and confirmation limits also changed. The effect of any single change remains unmeasured. The archival marker replies are generated stress tests for reasoning under shared uncertainty. They provide no empirical estimate of how often real records are wrong.
