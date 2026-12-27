# Data and reproducibility

The repository contains selected facts from the UK Companies House public register and clearly labelled research simulations. All additional management schedules, claims, discrepancies, payment allocations and account roles are fictional. Do not use these exercises to assess any actual company or person.

## Existing public records for independence and grant tests

The [register guide](docs/registers.md) describes the Companies House control graph, Find a Tender via the Open Contracting Partnership, four annual government grants registers and the Innovate UK participant workbook. The [capture manifest](examples/register_sources.json) includes six input URLs and SHA-256 digests. The local search interface can show rounded monetary bands. These bands, the portfolio policies and the assurance under test are benchmark choices. All edited records are counterfactual, stored separately from public inputs.

## Additional sources for the resale exercise

The [dossier guide](docs/dossier.md#source-handling) identifies the UK procurement, payments and Environment Agency sources, attribution and data conditions. The raw captures, company-specific simulated overlays, destinations, answer keys and private transcripts are excluded. Rebuild the capture under the applicable source terms. The national file covers England. Company data cover the UK.

## Included material

| Path | Scope |
|---|---|
| `data/investigation.json` | Real-company projection from the same national build, containing 32 companies, 24 corporate control notifications and one filing. Rebuild with [the exporter](examples/investigation_fixture.py). The exercise does not imply a business relationship between the selected companies. |
| `data/demo.json` | Portable projection with ten companies, four account filings, seven corporate control notifications and the source snapshot ID |
| `docs/review/` | Three solved examples with control variants. Each `private.json` is a published development answer key. |
| `examples/luna/` | Recorded prompt and response pairs for the three examples. No credentials are required. |
| `logs/` | Selected reference-build records, input checksums, coverage measurements, test results and example traces |
| `data/uk.json` | Earlier two-company pilot. Officer names and personal profile IDs are replaced by stable labels. Company keys use registration numbers. Non-account titles are reduced to form and filing date. |

The source of corporate data is [Companies House](https://www.gov.uk/guidance/companies-house-data-products). The pilot includes selected paraphrases and public filing references. No complete accounts PDFs, raw PSC dumps, address lists or production database are distributed. See [source information](https://www.gov.uk/government/publications/companies-house-accreditation-to-information-fair-traders-scheme/public-task-copyright-and-crown-copyright) for the register’s reuse guidance.

## Build a local index

The [portable path](README.md#run-all-three-examples) is sufficient for development. For an independent snapshot, select a matching register date and PSC part count from the [company](https://download.companieshouse.gov.uk/en_output.html) and [PSC](https://download.companieshouse.gov.uk/en_pscdata.html) listings. Select [daily accounts](https://download.companieshouse.gov.uk/en_accountsdata.html) dated on or before that snapshot. Listings rotate, so the original release may no longer be downloadable.

Use the actual dates and part count for your run. With Python 3.11, curl, sufficient local space and a fresh database path, the following shell commands build a snapshot from one account release.

```sh
.venv/bin/python -m scandalgen.fetch private/downloads \
  --register "$REGISTER_DATE" --psc-parts "$PSC_PARTS" --accounts "$ACCOUNTS_DATE"
.venv/bin/python -m scandalgen.bulk private/uk.sqlite private/downloads/*.zip --seal
.venv/bin/python -m examples.coverage private/uk.sqlite
.venv/bin/python -m examples.eligibility private/uk.sqlite
```

Dates use YYYY-MM-DD. The [full reference build](summary.md#refreshing-or-expanding-the-data) documents the original seven releases and expansion procedure. The import is a projection of company records, corporate controls and selected undimensioned GBP facts. The national company count is distinct from the number with linked filings or supported scenarios.

Keep downloaded archives and generated databases under `private/`. New simulations and logs go under `runs/`. Both paths are ignored by Git. Do not submit personal records or live prompt logs in issues or pull requests.

## Interpreting the reference data

The archived logs refer to the national snapshot. The portable exercise independently binds the same plan choices to its own fixture ID, checks the exact source facts and compares ledgers and verdicts. A different national snapshot is suitable for new scenarios. It will have a different ID, so the original replay cannot silently target a new graph. The example reviewer files and the public solver code should remain outside any future blind evaluation.
