# Public Olist intelligence dashboard — first release

The existing SQL Server pipeline and four-page editable Power BI report remain
unchanged. The new static website publishes only an allowlisted aggregate JSON
and dependency-free browser assets. It does not need Render, a database,
secrets, paid hosting, or Power BI Service.

## Evidence and scope

The first release uses documented Snapshot #1 (export date 2026-11-05), including
the reconciled order-level KPIs and operator-supplied Q7–Q9 output already
recorded in ANALYSIS_FINDINGS.md. It does not independently rerun the SQL Server
database or claim to represent current operations. The snapshot JSON records the
source commit and manifest identity. Its 15/15 reconciliation checks and
validation Warning refer to that recorded snapshot, not a new validation run.

Charts cover delivery outcomes and durations, promise-window comparison,
selected regional examples, late-order concentration, qualified seller
aggregates, selected review scores, and data quality. Each rate has an explicit
denominator or scope. Seller attribution is not additive to the global order
count. No order IDs, customer records, seller IDs, raw CSVs, or database
credentials are published. The website does not imply that the three regional
examples are a full ranking; scores 2–4 are grouped because individual counts are
not documented in this evidence slice.

## Preview and verify

From a local checkout on the feature branch:

```bash
node --check site/assets/app.mjs
node --test tests/public_dashboard.test.mjs
python -m http.server 8000 --directory site
```

Open http://localhost:8000/ and verify each section, the promise sorting and
regional metric controls, mobile layout, and evidence/report links. The server
is a local static-file preview, not an application backend.

## Deploy

1. Review the pull request and wait for its validation job to pass.
2. In this repository, open Settings > Pages and set Build and deployment >
   Source to GitHub Actions. Do not publish the entire repository.
3. Merge the reviewed pull request to main.
4. In Actions, open "Validate and deploy Olist Pages". Confirm both validate and
   deploy succeed. If necessary, manually run the workflow on main after Pages
   is configured.
5. Open the deployment URL reported by the github-pages environment. Confirm
   that the actual dashboard, not the README, loads; compare the headline KPIs
   with the existing Power BI report. Only then advertise the live link.

The workflow publishes site/ only. Tests reject unexpected files in that directory.

## Next increments (not implemented)

- Extend the existing manifest-bound export with reviewed, aggregate-only
  monthly/state/category summaries and an export validator; preserve order-grain
  denominators, missing cohorts, and seller/category non-additivity.
- Add logistics stage analysis using validated purchase, approval, carrier and
  customer-delivery timestamps; report missing/non-monotonic timestamps rather
  than treating them as zero. Do not invent carrier-level data.
- Add item-grain product/freight-value reporting with distinct order counts and
  explicit scope; do not treat item value as net revenue or profit.
- Extend the Power BI semantic model and report with these analyses, then
  reconcile the new report against SQL and the public aggregate export.
- Review source-data redistribution terms before publishing any additional
  dataset-derived detail. Keep raw and generated private exports Git-ignored.

All Power BI Desktop and SQL Server runtime checks must be run in the local
operator environment. No new SQL or Power BI verification is claimed here.

## v2 development branch

The v2 source uses eight separately routed pages and a soft teal/slate bento design.
The optional `bi` extension is null until the raw and aggregate reconciliation gates
pass. Never substitute synthetic fixture values. Sales filters are local to the
sales page; historical review, cohort, stage, forecast and quality scopes are
separate. See [the v2 handoff](BI_V2_HANDOFF.md) for commands and release gates.
The baseline GitHub Pages deployment is unchanged until reviewed changes merge.

The v2 cohort matrix labels observed small active/inactive counts as Withheld, rather than displaying them or implying missing data. Zero means a measured zero; a dash means an unobserved cell. Equal-value product categories share a Pareto endpoint.
