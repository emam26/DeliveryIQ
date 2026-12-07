# DeliveryIQ — executive recommendations (documented delivery snapshot)

Historical Brazilian Olist marketplace data, September 2016–October 2018.
This briefing uses already documented Snapshot #1 delivery findings; it does
not claim that the new commercial pipeline has been executed.

## Decision summary

| Evidence | Operational recommendation | Measure |
| --- | --- | --- |
| 93.23% of 96,470 eligible orders on time; 6,534 late | Track late volume and severity together | On-time rate, late orders, median/P90 days late |
| Median late delay 7 days; P90 22 days | Prioritize material delays over marginal SLA misses | Median and P90 lateness |
| SP + RJ represent 50.73% of distinct late orders | Investigate high-volume and high-rate states separately | State volume, rate and severity |
| Under-3-day promises: 49/191 late (25.65%) | Review promise calibration and run a prospective controlled pilot | Promise-window cohort counts, actual delivery and rate |
| One-star share 53.77% late vs 6.62% on time among usable reviews | Review operational and product confounders alongside complaints | Review coverage and one-star share |

A fixed-volume 95% on-time target requires at least 91,647 on-time orders
(1,711 additional relative to the documented 89,936), or about 26.19% of
historical late orders. It is arithmetic, not a causal prediction or ROI estimate.

## Next decisions after commercial reconciliation

Review category and seller merchandise concentration, order values and freight
charges; investigate workflow stage timings; measure observed repeat purchases;
and compare historical demand forecast accuracy. No commercial amounts, causal
effects, profit or current forecasts are asserted before execution.

Generate a refreshed private briefing from the reviewed aggregate snapshot with
`python -m scripts.build_executive_report --snapshot <reviewed-candidate.json> --output reports/executive-v2.md`.
See [the baseline evidence](ANALYSIS_FINDINGS.md) and [KPI definitions](KPI_DEFINITIONS.md).
