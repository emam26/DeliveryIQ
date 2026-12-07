# KPI definitions

All percentages require a visible numerator and denominator. Unless a visual states
otherwise, filters apply before the numerator and denominator are calculated.

| KPI | Definition | Denominator / cohort | Null and exclusion behavior |
|---|---|---|---|
| All orders | Distinct canonical `order_id` count | Canonical orders | Duplicate raw keys are quality findings, not extra orders |
| Delivered orders | Orders whose trimmed, case-normalized status is `delivered` | All orders | Does not imply delivery timestamps are usable |
| Delivery-eligible orders | Delivered orders with valid actual and estimated delivery timestamps | All orders | Missing, invalid, or non-delivered status is excluded |
| On-time orders | Eligible orders where actual calendar date <= estimated calendar date | Delivery-eligible orders | Never inferred from order status alone |
| Late orders | Eligible orders where actual calendar date > estimated calendar date | Delivery-eligible orders | Same-date delivery is on time |
| On-time rate | On-time orders / delivery-eligible orders | Delivery-eligible orders | Null when denominator is zero |
| Late rate | Late orders / delivery-eligible orders | Delivery-eligible orders | Null when denominator is zero |
| Delivery-status excluded orders | All orders - delivery-eligible orders | All orders | Reported as a count and reason distribution |
| Days early or late | Actual delivery date - estimated delivery date in whole calendar days | Delivery-eligible orders | Negative = early; positive = late |
| Duration-eligible orders | Orders with valid purchase and delivery timestamps and nonnegative interval | All orders | Evaluated independently of delivery-status eligibility |
| Duration-excluded orders | All orders - duration-eligible orders | All orders | Reported separately from delivery-status exclusions |
| Delivery duration days | `(delivered timestamp - purchase timestamp) / 86,400 seconds` | Duration-eligible orders | Fractional days retained; invalid/negative is null |
| Average delivery days | Arithmetic mean of delivery duration | Duration-eligible orders | Null when cohort is empty |
| Median delivery days | Continuous 50th percentile | Duration-eligible orders | SQL definition uses `PERCENTILE_CONT(0.50)` |
| P90 / P95 delivery days | Continuous 90th / 95th percentile | Duration-eligible orders | Tail metrics require denominator disclosure |
| Reviewed orders | Orders with one selected valid review score from 1 to 5 | Canonical orders | Missing/invalid review remains unreviewed |
| Average review score | Mean selected review score | Reviewed orders | Descriptive only |

## Grouped KPI rules

- Monthly grouping uses the purchase timestamp's calendar month.
- Geography uses customer state via the order's `customer_id`.
- Seller and category use distinct order-group bridges and are not additive across
  groups.
- Category nulls are retained as `(Missing category)` for transparency.
- Ranked group comparisons require at least 30 delivery-eligible attributed orders
  unless a documented analysis changes the threshold.
- Any changed threshold must be reported alongside the result; it must not be tuned
  to obtain a preferred ranking.

## Required reconciliation identities

For every applicable filter context:

```text
on_time_orders + late_orders = delivery_eligible_orders
delivery_eligible_orders + delivery_status_excluded_orders = all_orders
on_time_rate + late_rate = 1, subject only to numeric tolerance
```

Duration-eligible orders need not equal delivery-eligible orders because the two
cohorts require different timestamp pairs.

## Proposed v2 commercial definitions (source implemented, runtime verification pending)

| Measure | Definition / scope |
| --- | --- |
| Commercial-eligible order | Delivered canonical order, valid purchase timestamp, at least one canonical item and all item prices/freight valid nonnegative exact cents; invalid or duplicate items exclude the entire order |
| Merchandise value (BRL) | Sum of eligible item prices; not Olist recognized revenue |
| Freight value (BRL) | Sum of eligible item freight charges; not actual carrier cost |
| Gross order value | Merchandise + freight; not net revenue or settlement |
| Merchandise AOV | Merchandise / commercial-eligible orders; null when denominator zero |
| MoM growth | Current merchandise / prior consecutive month minus one; null for missing/zero baseline; boundary months may be incomplete |
| Repeat purchase rate | Distinct identified customers with >=2 eligible orders / identified customers; first observed, not lifetime behavior |
| RFM | Historical as-of last observed valid purchase date; 90-day recency, one versus repeat orders, monetary band relative to median |
| Retention | Active distinct customers in cohort offset / original first-observed cohort size; observed interior months, unavailable future months blank; minimum 30 for public cohort matrix |
| Stage duration | Hours between purchase, approval, dispatch and customer delivery among complete monotonic sequences; exclusions separate |
| Demand | Placed orders by purchase month, including later cancellations; first/last observed month excluded from backtesting |
| Target scenario | Minimum extra historical late orders converted to on-time to reach a selected percentage at fixed eligible volume; not a causal effect |

The new BI export retains separate validation run and matching source snapshot
identity; raw-source exact-cent and cross-engine checks are required before
publishing. See [BI v2 handoff](BI_V2_HANDOFF.md).

### v2 review corrections

- Pareto: all categories of equal merchandise value share the cumulative endpoint (sum of all selected categories with value at least the current value divided by total). Zero denominator is null.
- Raw gate rejects duplicate order/customer identities and orphan order/customer or item/order references. Typed item collisions still exclude the affected order. No silent first-row selection.
- Monthly AOV, freight ratio, MoM and Pareto shares are independently reconciled to six-decimal SQL outputs, with null checks.
- Public cohort cells: minimum cohort size 30; post-M0 cells with nonzero active or inactive counts below 30 are withheld (JSON null). Observed zero and full retention remain visible. Missing periods have no row. This is not a comprehensive anonymization guarantee; release review still applies to other aggregates.
