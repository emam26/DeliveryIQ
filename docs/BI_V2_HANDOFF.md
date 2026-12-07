# DeliveryIQ 2.0 — local completion and verification handoff

Repository: emam26/DeliveryIQ. Branch: `feature/ecommerce-bi-v2`. Draft PR #4.
The existing `main` dashboard and original four-page PBIP remain untouched.
The scope is an e-commerce BI portfolio, not a production system or an Excel project.

## Implemented source

- SQL 008/010/011: commercial order/item facts, monthly growth, category and
  state reporting, Pareto, repeat customers, RFM, complete-month cohorts,
  delivery stage timing, placed-order demand, seven reconciliation checks.
- SQL 009: readable commercial acceptance queries.
- `scripts/export_business_intelligence.py`: separate private manifest-bound
  export; refuses failed BI reconciliation. Original eight-file export stays unchanged.
- `scripts/validate_bi_raw.py`: verifies six raw hashes against the baseline export
  and checks canonical order eligibility, customer attribution and exact cents independently.
- `scripts/build_bi_snapshot.py`: reconciles private facts against SQL summaries and
  builds an aggregate-only candidate, gated on the matching raw reconciliation report.
- `scripts/bi_forecast.py`: naive, three-month moving average, seasonal naive when
  sufficiently supported; prior-fold model selection and three untouched temporal
  holdout folds. One-step historical forecast only.
- `scripts/payment_analysis.py`: optional separately pinned seventh source;
  matched/unmatched payment records, split-payment grain, installment distribution.
  This is a private candidate; not silently merged into the six-file snapshot.
- `scripts/build_executive_report.py`: evidence-based management recommendations.
- `powerbi/bi_v2/`: authored Power Query, DAX and star-schema/report specification.
  Native v2 PBIP integration and Desktop verification are pending.
- Public site: eight separately navigable pages, teal/slate Soft UI bento panels,
  local commercial period filtering, category Pareto, review/retention matrices,
  stage summaries, forecast model comparison, delivery target simulator, evidence.
  Published snapshot still has `bi: null` until actual data is reconciled.
- Synthetic regression tests and updated Pages CI. No Excel workbook or ML chatbot.
  Portuguese review sentiment is optional P2 and intentionally deferred: review scores
  already support the customer-experience question; unvalidated NLP is not an upgrade.

## Status and boundaries

Source code is authored and committed, not proof that SQL Server, Power BI or
the actual Olist data has run. The checkout environment used for this work
could not resolve github.com for cloning; the GitHub connector was used instead.
The existing snapshot and synthetic BI JavaScript calculations were exercised
with a V8 adapter; do not call this a full Node/Playwright/Python or SQL pass.
Never present synthetic fixtures as observed metrics.

## Gate A — checkout and offline verification

Confirm the local working directory and uncommitted changes first. Preserve
operator changes; do not reset, clean, delete files or force-push.

```bash
git status --short
git fetch origin
git switch feature/ecommerce-bi-v2
git pull --ff-only origin feature/ecommerce-bi-v2
```

If the branch has not been created locally, use
`git switch -c feature/ecommerce-bi-v2 --track origin/feature/ecommerce-bi-v2`.
Do not overwrite an existing uncommitted checkout.

Use the project Python 3.13 environment (see MANUAL_RUNBOOK.md). From the root:

```bash
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
python -m pytest -q -m "not sqlserver"
python -m unittest discover -s tests -p 'test_bi_analysis.py'
node --check site/assets/app.mjs
node --check site/assets/metrics.mjs
node --test tests/public_dashboard.test.mjs
```

Resolve lint, formatting and test failures without weakening assertions or
removing existing checks. Review the new SQL for SQL Server syntax and decimal
precision. Run browser smoke tests using the existing CI procedure:

```bash
npm install --no-save --no-package-lock --prefix /tmp/deliveryiq-browser playwright@1.56.1
/tmp/deliveryiq-browser/node_modules/.bin/playwright install chromium
PLAYWRIGHT_MODULE=/tmp/deliveryiq-browser/node_modules/playwright/index.mjs node --test tests/public_dashboard.browser.mjs
```

On Windows use the equivalent local Playwright module path and environment
variable. If Chromium dependencies are unavailable, report the precise blocker.
Preview with `python -m http.server 8000 --directory site` and inspect 1280px,
1440px and 390px widths. Check keyboard focus, deep links and back/forward,
screen-reader labels, horizontal overflow, table scrolling, contrast, real data
and unavailable states. The synthetic fixture must never be published.

## Gate B — local source/SQL prerequisites

Use the existing six original CSVs in `data/raw/` and configured dedicated
`OlistDeliveryAnalytics` database. Follow MANUAL_RUNBOOK.md for inventory,
load, baseline validation and Python-to-SQL delivery reconciliation if not
already available. Do not assume the SQL server, credentials or local paths.
Do not load or change another database. Do not print the .env.

Confirm active snapshot ID and source manifest hash. To extend the currently
published delivery snapshot, the underlying six-file manifest and snapshot
ID must match `site/data/snapshot.json`. A later validation run for that same
snapshot is allowed and is recorded separately in BI provenance. If data
identity changes, stop; a new baseline must be independently generated,
reconciled and approved rather than attaching incompatible commercial data.

Deploy scripts in the dedicated database, stopping on any error:

1. Existing 000–007 only if not deployed/validated already.
2. `sql/008_commercial_analytics.sql`
3. `sql/010_business_intelligence.sql`
4. `sql/011_bi_validation_and_cohorts.sql`
5. `sql/009_commercial_checks.sql` (read-only acceptance queries).
6. `SELECT check_id, difference FROM reporting.vw_bi_checks;`
   All seven differences must be zero. Review exclusions rather than
   treating excluded orders as zero sales.

Run configured SQL Server integration tests. Verify typed key collisions,
duplicate item exclusion, multi-category totals, exact BRL cent reconciliation,
customer identity joins, stage exclusions, incomplete boundary months and
right-censored cohorts. No destructive cleanup or silent changes to audit data.

## Gate C — validated exports and candidate

Choose fresh output paths. If a complete baseline export from the same source
snapshot already exists (for example `reports/exports/olist_snapshot_1`),
use it after checking its manifest. Otherwise create a new eight-file baseline:

```bash
python -m scripts.export_dashboard_data --output-directory reports/exports/baseline_v2
python -m scripts.export_business_intelligence --output-directory reports/exports/bi_v2
python -m scripts.validate_bi_raw --raw-directory data/raw --baseline-export reports/exports/baseline_v2 --bi-export reports/exports/bi_v2 --output reports/bi_v2_raw_reconciliation.json
python -m scripts.build_bi_snapshot --export reports/exports/bi_v2 --raw-reconciliation reports/bi_v2_raw_reconciliation.json --output reports/bi_v2_snapshot_candidate.json
python -m scripts.build_executive_report --snapshot reports/bi_v2_snapshot_candidate.json --output reports/bi_v2_executive.md
```

Use the actual chosen baseline directory in the raw command. Never overwrite an
existing export, mix directories, skip hash checks, or copy raw CSVs into site/.
Inspect the candidate and evidence; verify money totals and order counts in SQL,
Python, Power BI and the browser. Missing/unavailable values are not measured
zeros. Only after the source license/redistribution and aggregate privacy review
is explicitly approved, copy the reviewed candidate to `site/data/snapshot.json`,
bump the single asset revision consistently if needed, and rerun tests.
All IDs, raw review text, raw payment records, credentials and local paths stay private.

Optional payment analysis: only after obtaining the verified Olist payment CSV
from the same release and recording its independently trusted SHA-256:

```bash
python -m scripts.payment_analysis --payments data/raw/olist_order_payments_dataset.csv --sha256 <verified-payment-sha256> --export reports/exports/bi_v2 --output reports/payment_analysis.json
```

Review unmatched orders, source identity and split-payment accounting before
integrating a payment page. Payment amounts are not settlement or profit.
Keep optional payment output private until publication review.

## Gate D — Power BI Desktop and portfolio evidence

Read `powerbi/bi_v2/README.md`, `power_query.m` and `measures.dax`.
Build a separate native v2 PBIP with the documented star schema and six report
pages. Preserve the existing v1 PBIP and screenshots. Set one reviewed
BIExportFolder; use single-direction dimension-to-fact relationships. Ensure
category/seller filters use FactItem measures, not FactOrder totals.
Build the forecast table from reviewed candidate data. Add native page
navigation, drill-through, report tooltips, field parameters and clear/reset
controls, then verify in Power BI Desktop; source-authored controls are not
proof of runtime function.

Reconcile baseline delivery and new commercial counts/values; test date/state
filters, item-grain measures, repeat customer denominators, cohort totals,
stage timing and scenario targets. The known 95% unfiltered baseline target
requires 1,711 additional on-time orders. Record actual tests, screenshots,
run IDs, metrics and limitations. Update README and analysis findings with
observed results only. Do not invent revenue, profit, churn or causal claims.

## Gate E — review, PR and release

Review every changed file, preserve the branch and original main. Use the draft
PR #4 for review; no force pushes, automatic merges or Pages deployment before
all relevant offline, database and browser gates pass and the operator has
approved public data. Power BI-dependent items must be clearly marked pending
if Desktop is unavailable. Return actual command results, changed files,
remaining blockers and explicit approval needs. Do not report a percentage of
completion without a defined checklist.

## Review corrections after CI run #28

Redeploy 008 and 010 before the BI export. Verify tied Pareto categories share one cumulative endpoint across SQL, DAX and browser. Test exact/null derived metrics; raw duplicate and orphan order/customer/item references now block the raw gate instead of silently choosing a first record. Resolve any legitimate source exceptions explicitly rather than bypassing the check. Public retention uses null for observed withheld cells (nonzero active or inactive counts below 30); no row means unobserved. Verify zero and full retention remain distinct. This rule does not establish aggregate privacy for all tables: review small RFM/category/state groups, complementary disclosures and source redistribution before publication. Native private Power BI cohorts remain unsuppressed and must not be published without the same review.


## Offline Git checkout recovery (when GitHub DNS fails in Codex)

The PR #4 CI workflow includes a same-repository recovery job that generates
a full Git bundle of the exact PR head and its main base, verifies it, and
performs a test clone. Download the `DeliveryIQ-v2-recovery-<head-sha>`
artifact from the matching Actions run only after the recovery job succeeds.
Extract the ZIP on the host. It includes `DeliveryIQ-v2.bundle`, its SHA-256
and `revision.txt`. This contains tracked Git history, **not** local raw files,
SQL configuration, credentials, or installed tools. No artifact is sent to Pages.

In ordinary PowerShell, after confirming the intended workspace is empty:

```powershell
$bundle = "$env:USERPROFILE\Downloads\DeliveryIQ-v2-recovery\DeliveryIQ-v2.bundle"
$expectedHash = ((Get-Content "$bundle.sha256") -split '\s+')[0]
if ((Get-FileHash $bundle -Algorithm SHA256).Hash.ToLower() -ne $expectedHash.ToLower()) { throw "Bundle checksum mismatch" }
git clone --branch feature/ecommerce-bi-v2 $bundle F:\DeliveryIQ
if ($LASTEXITCODE -ne 0) { throw "Bundle clone failed" }
Set-Location F:\DeliveryIQ
$expected = (Get-Content (Join-Path (Split-Path $bundle) "revision.txt")).Trim()
if ((git rev-parse HEAD).Trim() -ne $expected) { throw "Wrong branch revision" }
git remote set-url origin https://github.com/emam26/DeliveryIQ.git
git status --short
```

Adjust only the downloaded artifact path. Never overwrite a nonempty checkout.
When network is restored, fetch from origin and verify the branch head before
committing. Restore the verified raw sources and local .env separately;
do not import configuration from another repository. The CI browser tests now
include 1440px, 1280px and 390px widths plus back/forward and keyboard link
activation; manual screen-reader and full accessibility checks still apply.
