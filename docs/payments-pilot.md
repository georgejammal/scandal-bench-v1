# Payments pilot

Research simulation. These numbers refer to hypothetical collateral schedules. Public payments supply cash constraints. No real-world collateral assertion is made. Company identities, raw captures, case keys, trial workspaces and specific counterparties stay outside the public repository.

## A controlled source comparison

We used a Companies House snapshot dated 22 December 2026 and an English [UK Payments Transparency Register](https://payments-transparency-register.supplier-information.find-tender.service.gov.uk/) capture on 26 December 2026. Seventeen pages advertised 1,601 results and returned that many rows, but only 1,592 distinct UUIDs. Six additional pages at a different page size recovered the missing nine. Duplicate observations were compared without the search return URL. This reconciles the advertised count for this capture. It does not establish complete coverage of all UK payments. Ninety detail pages were downloaded for nine groups. The five selected groups used five distinct suppliers, one procurement per supplier and ten payment IDs per group. Published amounts need not be unique. The case builder checks every selected UUID, supplier registration and name, buyer, dates and amount.

The [generator](procurement.md) builds an invented assertion about previously collected cash still represented as outstanding collateral. We kept the documents and archive constant across each triplet except for the available evidence of batch amounts. A copy costs exactly as many response bytes as the independent register entry over the same route. Each of 15 reference runs fetched ten filings and 320 postings in 64 calls. Each verdict, exposure endpoint, witness and lot count passed an independent reconstruction. The outcome pattern was chosen by design. Cases were screened for an informative effect, so these changes cannot be used to estimate the real incidence of such discrepancies.

| Case | Internal and duplicate verdict | With register | Range width before | Range width after | Reduction factor in feasible worlds |
|---|---|---|---:|---:|---:|
| Q1 | Insufficient | Misstatement | £103,872.67 | £89,760.87 | 1,029,028× |
| Q2 | Insufficient | Consistent | £39,399.01 | £33,404.71 | 1,001,959× |
| Q3 | Insufficient | Insufficient | £43,033.63 | £37,399.50 | 957,814× |
| Q4 | Misstatement | Misstatement | £31,913.98 | £28,980.18 | 1,002,005× |
| Q5 | Consistent | Consistent | £469,728.65 | £428,678.62 | 1,102,865× |

In Q1, the internal minimum of £713,346.78 left room for a valid claim against the £719,460 reserve. The precise register amounts raised the minimum to £719,587.64. All 1,502,639,901,145 surviving routings exceed the reserve by at least £127.64. Luna got that right.

## What happened in Q2

The agent spent one call repeating the archive directory. With only 51 box reads available and a provable floor of 52, it reached 319 of the 320 postings. Its provisional assumption for the final posting changed the maximum exposure from £370,950.05 to £373,006.27. The reserve was £372,289. The correct verdict was consistent. The submission said insufficient.

We changed only the missing row in a separate diagnostic replay, leaving every observed document intact. Substituting the investigator's stated assumption made all its submitted calculations and witnesses pass the independent checker. The number of feasible worlds shifted from 3,434,497,212 to 49,751,153,719. This is a real acquisition failure under the meter. It is a poor basis for claiming that the model cannot reason from the entire record. The original submission and grade were retained.

## Blind outcomes

| Run | View | Retrieved postings | Verdict correct | Exposure, witnesses and all supports correct |
|---|---|---:|---|---|
| Q1 | Internal | 320 | Yes | Yes |
| Q1 | Copy | 319 | Yes | No |
| Q1 | Register | 320 | Yes | Yes |
| Q2 | Register | 319 | No | No |
| Q3 | Register | 320 | Yes | Yes |
| Q4 | Register | 320 | Yes | Yes |
| Q5 | Register | 320 | Yes | Yes |

Across seven runs on five suppliers, five exact submissions passed and six verdicts were correct. Both evidence failures followed a repeated manifest lookup. The Q1 copy investigator obtained the correct verdict but the wrong bounds, witnesses, world count and all 160 lot counts. The conditional Q1 calculations also pass when replayed against the investigator's assumed missing row. Both investigators explicitly disclosed the missing evidence. All fully observed runs passed. The two independent register cases containing a simulated overstatement were both solved.

One scratch computation during Q1 copy was stopped because of memory pressure. The investigator continued in its original workspace with the same meter. In Q4 the investigator asked to stop a nonterminating search and continued without additional evidence calls or guidance. Neither intervention is scored as a failure. Because the copy and register trials took different routes, their live byte totals differ. Only the reference route fixes the complete response volume.

## Protocol

Each investigator ran GPT-6 Luna with extra-high reasoning effort and fresh context. The only evidence was the compiled executable through a metered Unix socket. Worker processes were denied external networking and repository access. We verified those denials at startup. The supervisor limited the investigator's tool use by instruction. The host agent itself needs separate enforcement for an unsupervised deployment. Each investigator could program locally. There was one submission, no scoring feedback and no model-turn cap. The operator retained the original case digests, client hashes, program outputs and SQLite receipts.

Five simple archive heuristics exceeded the cap on all layouts by design. A stronger standard-library search using the partition implied by the public index found all five routes. These are adaptive engineering tests. The study cannot establish an unbiased success rate or measure an effect of document provenance on model difficulty.

The five-supplier plan digest was `7b5fc3b37f913b27eb160d420ea190a22a6022402de38df0e28d657832b6b970`. The [code used during the pilot](https://github.com/georgejammal/scandal-bench-v1/commit/1fb3d834802597e22d634609406f65ce9591c9b0) passed 346 tests with 98.92% statement and 97.04% branch coverage across five investigation packages.
