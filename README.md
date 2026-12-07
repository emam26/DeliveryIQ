# DeliveryIQ

**E-Commerce Delivery, Logistics & Customer Experience Analytics**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![SQL Server](https://img.shields.io/badge/SQL_Server-Microsoft-CC2927)
![Power BI](https://img.shields.io/badge/Power_BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![Data Analysis](https://img.shields.io/badge/Data_Analysis-Analytics-2E8B57)

### [**Live Dashboard ↗**](https://emam26.github.io/DeliveryIQ/)

DeliveryIQ is a large-scale e-commerce delivery, logistics, and customer experience analysis of **99,441 orders** from the Brazilian Olist dataset. I used **Python and SQL Server** for data preparation, validation, and analysis, and developed a **four-page Power BI dashboard** alongside an interactive public web dashboard to explore delivery trends, regional differences, seller performance, and customer reviews.

The analysis found that **93.23% of eligible orders arrived on time**, while late orders were delayed by **10.62 days on average**. São Paulo and Rio de Janeiro together accounted for **50.73% of late orders**. Late deliveries were also associated with substantially more one-star customer reviews.

> [!TIP]
> **What I Learned**
>
> - How to clean, transform, and validate large datasets using Python and SQL Server.
> - How to define business KPIs, identify delivery bottlenecks, and turn data into actionable operational insights.
> - How to build interactive Power BI reports and web dashboards to communicate business findings effectively.

### Key Performance Highlights

![On-time delivery](https://img.shields.io/badge/On--Time_Delivery-93.23%25-2E7D32?style=for-the-badge)
![Late delivery](https://img.shields.io/badge/Late_Delivery-6.77%25-C62828?style=for-the-badge)

![Average lateness](https://img.shields.io/badge/Avg._Days_Late-10.62-EF6C00?style=for-the-badge)
![Regional concentration](https://img.shields.io/badge/SP_%2B_RJ-50.73%25_of_Late_Orders-1565C0?style=for-the-badge)

## DeliveryIQ 2.0 development (not yet released)

The draft [BI expansion](https://github.com/emam26/DeliveryIQ/pull/4) adds
commercial sales and freight analysis, product concentration, customer repeat
purchases/RFM/cohorts, workflow-stage analysis, historical demand forecasting,
a delivery-target simulator, optional separately sourced payment analysis and a
Soft UI dashboard. The current verified Snapshot #1 delivery results below
remain unchanged. The new modules must pass local source/SQL and raw
reconciliation before public commercial numbers appear.

- [Local completion and verification handoff](docs/BI_V2_HANDOFF.md)
- [Power BI v2 model and measure sources](powerbi/bi_v2/README.md)
- [Executive recommendations using existing verified evidence](docs/EXECUTIVE_RECOMMENDATIONS.md)

Excel is intentionally outside this project's scope. Native v2 Power BI
integration and real-data verification remain pending.

## Verified Snapshot #1 KPIs

| Metric | Reconciled value |
| --- | ---: |
| Source orders | 99,441 |
| Delivered orders | 96,478 |
| Delivery-eligible orders | 96,470 |
| On-time orders | 89,936 |
| Late orders | 6,534 |
| On-time rate | 93.23% |
| Late rate | 6.77% |
| Average delivery duration | 12.56 days |
| Median delivery duration | 10.22 days |
| P90 delivery duration | 23.10 days |
| Delivery-status exclusions | 2,971 |
| Duration exclusions | 2,965 |

The generated `reports/metric_reconciliation.json` records 15 passing Python-to-SQL
KPI checks for this snapshot. The dashboard's State Detail and Category Detail
global benchmark totals were also verified in Power BI Desktop by the project
operator. See the [detailed findings](docs/ANALYSIS_FINDINGS.md) for definitions,
evidence paths, and limits.

## Public dashboard (GitHub Pages)

The first static public dashboard presents documented Snapshot #1 aggregate findings, with interactive promise-window and selected state comparisons. It complements rather than replaces Power BI. See the [public dashboard and deployment guide](docs/PUBLIC_DASHBOARD.md). [Open the DeliveryIQ dashboard](https://emam26.github.io/DeliveryIQ/).

## Power BI dashboard

The editable PBIP/PBIR/TMDL report has four implemented pages:

- **Overview** — order-level KPIs, separate exclusion cohorts, and monthly snapshot
  summaries.
- **Regions & Sellers** — thresholded state and seller comparisons at their proper
  grains.
- **Customer Experience** — selected-review outcome distributions and local
  category comparison.
- **Data Quality** — active snapshot, validation status, provenance, and
  exclusions.

The following operator-produced screenshots are from the validated Snapshot #1
report. They show the report's rendered content, not a claim that every interaction
has been retested after subsequent edits. See the
[screenshot checklist](docs/SCREENSHOT_CHECKLIST.md) for the capture and privacy
requirements.

### Overview

The overview combines the reconciled order-level KPI cards with purchase-month
rate/volume summaries and separate delivery-status and duration exclusion reasons.

![Overview dashboard with delivery KPIs, monthly summaries, slicers, and exclusion reasons](docs/images/olist-snapshot-1-overview.png)

### Regions & Sellers

This page compares thresholded state and seller late rates, state volume versus
median delivery hours, and a State Detail table whose total row is the global
order-level benchmark rather than a state roll-up.

![Regions and Sellers dashboard with ranked rate comparisons, state scatter plot, and benchmark table](docs/images/olist-snapshot-1-regions-sellers.png)

### Customer Experience

This page shows selected-review distributions by delivery outcome, the local
category comparison, and the Category Detail global benchmark. Its review cards use
an all-order scope, which is distinct from the delivery-eligible review cohort used
for the one-star findings.

![Customer Experience dashboard with review outcome distribution and category comparison](docs/images/olist-snapshot-1-customer-experience.png)



The report uses intentionally disconnected monthly, state, seller, category,
review, quality, and provenance summaries. Page-1 order-level slicers do not filter
the monthly snapshot charts; local state, seller-state, and category slicers affect
only their designated disconnected comparisons. State and Category Detail total
rows are explicit global order-level benchmarks, not sums of summary rows. The
screenshots show page-tab visuals, but native page navigation and Clear all slicers
controls remain runtime-unverified and are not presented as working functionality.

## Key findings

- **Reliable but not uniform:** 93.23% of eligible orders met the estimated
  calendar-date commitment; 6,534 did not.
- **Late orders are often material delays:** the late-order median is 7 calendar
  days and P90 is 22 days, alongside a 10.22-day median total delivery duration.
- **Very short promise windows have the highest observed late rate:** 25.65% for
  fewer than three promised days (49 of 191), versus 6.77% overall. This is
  descriptive, not proof of optimal promise calibration.
- **Late volume is concentrated but rates differ:** SP and RJ account for 50.73% of
  distinct late orders; their late rates are 4.49% and 12.11%, respectively.
- **Exclusions are material context:** 2,971 delivery-status and 2,965 duration
  exclusions are reported separately instead of becoming zero values.
- **Reviews differ descriptively by delivery outcome:** among selected usable
  reviews, 3,431 of 6,381 late orders (53.77%) had one star, versus 5,920 of 89,443
  on-time orders (6.62%). This is an association, not a causal estimate.

## Evidence-bounded recommendations

1. **Track late-order severity as well as rate:** use the 7-day median and 22-day
   P90 to focus on material misses, not only marginal lateness.
2. **Start geographic investigation with SP and RJ,** balancing their combined
   50.73% late-volume share with their different late rates.
3. **Review short promised-window cohorts first,** then test policy changes
   prospectively rather than inferring causality from the historical bands.
4. **Keep delivery-status and duration exclusions visible** in every performance
   view and retain non-additive seller/category warnings.
5. **Use review differences as a diagnostic signal,** then evaluate interventions
   with product, geography, and service confounders in mind.

## Data and architecture

The analysis uses six public Olist source CSVs (**446,802** staged records). Raw
files and generated outputs are intentionally Git-ignored; provenance, row counts,
and hashes are recorded in each snapshot artifact.

```mermaid
flowchart LR
    A[Six source CSVs] --> B[Python inventory and transactional load]
    B --> C[SQL Server staging and immutable snapshot]
    C --> D[Analytical and reporting views]
    D --> E[Validation and Python-to-SQL reconciliation]
    E --> F[Manifest-bound CSV export]
    F --> G[Power BI PBIP report]
```

The primary grain is one canonical order. Seller and category outputs use distinct
order-group bridges and must not be summed into global order totals. Full design:
[architecture](docs/ARCHITECTURE.md),
[data dictionary](docs/DATA_DICTIONARY.md), and
[KPI definitions](docs/KPI_DEFINITIONS.md).

## Reproducibility and quality

Snapshot #1 has a `Warning` validation status with no failed checks and three
warnings: missing product-category labels, multiple source reviews for an order,
and orders without items. The model preserves these limitations explicitly. The
operator supplied current verification evidence: Ruff lint passed, Ruff formatting
passed for 45 files, and the offline suite reported **72 passed, 1 deselected**.

Follow the [manual runbook](docs/MANUAL_RUNBOOK.md) for the real sequence:

```text
source CSV → Python inventory/load → SQL Server validation/reconciliation
→ reporting export → Power BI refresh and Desktop checks
```

The tracked PBIP contains machine-specific CSV partitions. A new machine must
create or select one complete export directory and update all eight TMDL partition
paths before refreshing. Never mix files from two snapshots or commit credentials,
raw data, exports, or local Power BI state.

## Technology stack

| Area | Technologies |
| --- | --- |
| Data preparation and analysis | Python 3.13, pandas |
| Relational analysis | Microsoft SQL Server, T-SQL, pyodbc |
| Business intelligence and reporting | Power BI Desktop, DAX, PBIP, PBIR, TMDL |
| Public dashboard | HTML, CSS, JavaScript, SVG, JSON |
| Hosting and automation | GitHub Pages, GitHub Actions |
| Version control | Git, GitHub |

## Repository guide

| Start here | Contents |
| --- | --- |
| [`docs/ANALYSIS_FINDINGS.md`](docs/ANALYSIS_FINDINGS.md) | Evidence, findings, limitations, and pending analyses |
| [`docs/MANUAL_RUNBOOK.md`](docs/MANUAL_RUNBOOK.md) | Environment, SQL Server, validation, export, and Power BI workflow |
| [`sql/`](sql/) | Ordered database objects and read-only analysis queries |
| [`src/olist_delivery/`](src/olist_delivery/) | Inventory, loading, validation, reconciliation, and export code |
| [`powerbi/`](powerbi/) | Editable PBIP/PBIR/TMDL project, model notes, and reconciliation checklist |
| [`tests/`](tests/) | Offline and opt-in SQL Server test coverage |

