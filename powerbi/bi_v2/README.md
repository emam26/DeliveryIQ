# DeliveryIQ 2.0 — Power BI semantic-model handoff

**Status: authored source, not yet executed in Power BI Desktop.** The original
validated PBIP remains intact. Build a separate local v2 PBIP (or a new branch-local
copy) and do not overwrite the existing report until all v2 reconciliations pass.

## Model

Use Import mode. Read one reviewed, manifest-bound BI export directory through the
named Power Query blocks in `power_query.m` (each commented block is an individual
query; the file is a source catalog, not one pasteable query). Define the
`BIExportFolder` text parameter first. Run the Python raw and aggregate gates before
importing. Load facts and dimensions, not helper queries or the manifest record.
Create measures in `measures.dax` individually, using the annotated table assignments.

| Dimension (one) | Fact (many) | Columns |
| --- | --- | --- |
| DimDate | FactOrder | Date / purchase_date |
| DimDate | FactItem | Date / purchase_date |
| DimState | FactOrder | customer_state |
| DimState | FactItem | customer_state |
| DimCategory | FactItem | category |
| DimSeller | FactItem | seller_id |
| DimProduct | FactItem | product_id |

Use single-direction filtering from dimension to fact, active relationships, no
fact-to-fact or bidirectional relationship. Mark DimDate as date table and sort
YearMonth by YearMonthSort. Disable automatic date/time for the new model.
CustomerCohort, CustomerSegments, OrderDemand, BIChecks and DeliveryTarget are
disconnected snapshot/context tables. Create DeliveryTarget with GENERATESERIES
as specified in the DAX source. Add a reviewable provenance label with both the
baseline and BI validation runs, source hash, and source period.

FactOrder is one row per canonical order, including excluded orders. FactItem
contains only commercially eligible canonical items. Its category, product and
seller filters do not filter FactOrder. Use item-grain measures on those pages.
Do not sum distinct attributed order counts across categories or sellers.

## Report page specification

| Page | Visuals, filters and measures |
| --- | --- |
| Executive | Order and delivery cards; merchandise, freight, AOV; monthly trends; separate evidence strip. Date/state filters where connected. |
| Sales & products | Monthly merchandise, MoM/YoY/YTD; category and product value; Pareto line + bars; freight share; category/seller drill-through using FactItem measures. |
| Logistics & sellers | Eligible/late/on-time rates, stage exclusions and weighted timings; seller item performance; preserve existing delivery seller comparisons at distinct order-seller grain. |
| Customer intelligence | Selected-period repeat rate from FactOrder; fixed snapshot RFM matrix; retention matrix by first observed purchase month and offset. Label disconnected scope. |
| Forecast & scenarios | Historical demand forecast/holdout outputs from the reviewed aggregate candidate; single-select DeliveryTarget; required recoveries, remaining late orders and share. |
| Data quality | BIChecks, raw reconciliation summary, commercial and delivery exclusions, source manifest and validation run. |

Use report tooltips showing definitions and denominators; create drill-through on
category and state where valid; dynamic titles and field parameters only after
testing in Desktop. Do not imply that disconnected tables follow date/state
slicers. The forecast page can import reviewed candidate forecast tables as
separate disconnected queries after the model is built.

## Acceptance checks

- FactOrder rows equal canonical orders; FactItem item count and money reconcile
  to the private commercial export. Test a multi-category order explicitly.
- Unfiltered order-level delivery measures reproduce Snapshot #1: 99,441 total,
  96,470 eligible, 89,936 on time, 6,534 late, 93.23% on-time rate, if the same
  manifest is active.
- Order value uses exact fixed-decimal currency. Freight is a charge, not carrier
  cost; gross order value is not net revenue or profit.
- Date/state filters recalculate both facts; category/seller filters affect only
  FactItem. Verify that rate denominator changes in intended context.
- Retention offset totals are suppressed when multiple offsets are in scope.
  First observed purchase is not necessarily lifetime acquisition.
- Scenario at 95% requires 1,711 additional on-time orders on the documented
  unfiltered baseline. The scenario is not a forecast or intervention effect.
- No native page navigation, drill-through, DAX or Power Query behavior is
  claimed verified until exercised in Desktop. Capture privacy-reviewed
  screenshots and update docs only after verification.

### v2 review correction

Equal-value categories share one Pareto endpoint in SQL, DAX and the public web calculation. The native model imports private cohort counts; apply the public cohort cell policy and broader disclosure review before exposing a report externally. The public site withholds nonzero active or inactive counts below 30, while preserving true zero/full retention and distinguishing unobserved cells.
