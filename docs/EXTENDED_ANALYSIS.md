# Expanded Olist analysis — Phase 1

## Purpose

Build a deeper analysis from the same validated, eight-file SQL Server export
used by the current Power BI report. The extension reads immutable local CSVs
and the manifest, verifies file hashes, row counts, source/validation identity,
canonical order uniqueness, delivery cohort identities, monthly and state
counts against the SQL summaries, and review-score counts against SQL.
It writes an aggregate-only JSON review artifact; it never modifies the export,
database, Power BI files or public website.

## Run locally (WSL Bash)

After the pull request is merged, go to your confirmed Olist repository checkout.
The project does not need Power BI Desktop or a running SQL Server for this step
if the prior export is still present.

```bash
git pull --ff-only
source .venv/bin/activate
ls reports/exports/olist_snapshot_1/manifest.json
python -m unittest discover -s tests -p 'test_extended_analysis.py'
python scripts/build_extended_analysis.py \
  --export-directory reports/exports/olist_snapshot_1 \
  --output reports/extended/olist_snapshot_1.json
```

Run each command separately; stop at the first failure. If the manifest is
missing, stop and follow MANUAL_RUNBOOK.md to locate or regenerate one complete
validated export. Do not combine snapshots or download a different source.
Choose a fresh output filename for a repeated build. The output lives under
Git-ignored reports/ and does not contain canonical order or seller IDs.
Review it before sharing; no raw data, credentials, or full private exports
should be committed. The extension does not independently execute SQL, verify
redistribution terms, or recalculate the original 15 reconciliation checks.

## Additional charts and observations enabled by Phase 1

| Analysis | Suggested chart | Business question |
| --- | --- | --- |
| Purchase-month trends | Eligible order count and late rate on separate aligned charts | Are shifts concentrated in large cohorts, and which months lack a usable denominator? |
| Regional performance | Ranked bars, volume versus rate scatter | Where should operational investigation start? |
| Month-state comparison | Matrix/heatmap of late rate, with eligible count and late count | Which adequately sized regional cohorts show recurring delay? |
| Severe late delivery | Delay band bars (1–3, 4–7, 8–13, 14–30, 31+ calendar days) | What is the extent of material misses beyond headline rate? |
| Duration analysis | Median and P90 versus mean by month and state | Which cohorts have a long delivery-time tail? |
| Customer reviews | Full 1–5 distribution by delivery outcome, plus review coverage | How do historical scores differ descriptively? |
| Order-status composition | Bar chart | How many canonical orders are outside delivered status? |
| Category comparisons | Qualified category late counts and rates | Where should product-mix investigation start? |
| Seller concentration | Qualified seller totals, share of top ten late attributions | Are delays concentrated among qualified seller groups? |

Apply minimum 30 delivery-eligible orders when ranking comparisons; show
counts/denominators and mark small cells rather than implying their rates are
stable. For publication, review/suppress small cells as appropriate. Do not
sum seller/category attributions into global distinct-order totals. The
14-day severe-delay threshold is an explicitly chosen analytical definition,
not an existing Olist SLA. Missing rates remain null. The historical
review comparisons do not establish causality.

## Phase 2: additions that need the local SQL Server/source data

The existing detail export does not include approval/carrier timestamps,
item prices, freight amounts or customer unique IDs. Review the staging
and typed views and add separately validated data contracts before computing:

1. Fulfillment-stage durations: purchase-to-approval, approval-to-carrier,
   carrier-to-customer; report valid interval counts and exclusions separately.
2. Item value and freight analysis by month/category/region, at item grain.
   Distinguish item value from realized revenue, profit or payment receipts.
3. Repeat-customer analysis using customer_unique_id locally; publish only
   qualified aggregates and do not equate order-specific customer_id with
   a unique buyer.

Add optional payment data only after source verification, license review and
schema/grain validation. No payment, revenue, or additional results are
asserted here.

## Phase 3: Power BI and public website

Once Phase 1 results reconcile locally, review the current Power BI report
in Desktop. Build a dedicated Date dimension, and state/category/bridge
models only where grain and filter direction are correct. Preserve
disconnected benchmark tables until the replacement is independently
reconciled. Author new report pages for operations, delivery severity and
regional trends, then the commercial and logistics-stage pages after Phase 2.

Refresh in Desktop, test slicer behavior, totals, drill-through and
zero-denominator cases, and save/export screenshots. Publish a minimized
reviewed JSON snapshot and add public visualizations only after parity with
the verified SQL/Power BI results. The existing deployed website and current
four-page report stay unchanged during this phase.
