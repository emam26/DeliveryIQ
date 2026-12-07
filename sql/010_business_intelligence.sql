/* Additive BI views. Run after 008; do not replace the existing delivery report. */
IF DB_NAME() <> N'OlistDeliveryAnalytics'
    THROW 51020, 'Use the dedicated OlistDeliveryAnalytics database.', 1;
GO
CREATE OR ALTER VIEW reporting.vw_commercial_growth
AS
WITH previous AS (
 SELECT *, LAG(purchase_month) OVER (ORDER BY purchase_month) AS previous_month,
 LAG(merchandise_value_brl) OVER (ORDER BY purchase_month) AS previous_value
 FROM reporting.vw_commercial_monthly WHERE purchase_month IS NOT NULL
)
SELECT purchase_month, all_orders, commercial_orders, excluded_orders,
 merchandise_value_brl, freight_value_brl, gross_order_value_brl, merchandise_aov_brl,
 CAST(CAST(freight_value_brl AS decimal(28,2)) / NULLIF(CAST(merchandise_value_brl AS decimal(28,2)),0) AS decimal(18,6)) AS freight_to_merchandise,
 CASE WHEN DATEDIFF(month,previous_month,purchase_month)=1
      THEN CAST((CAST(merchandise_value_brl AS decimal(28,2))-
                 CAST(previous_value AS decimal(28,2)))/NULLIF(CAST(previous_value AS decimal(28,2)),0)
                AS decimal(18,6)) END AS mom_merchandise_growth
FROM previous;
GO

CREATE OR ALTER VIEW reporting.vw_category_pareto
AS
WITH amounts AS (
 SELECT category, SUM(merchandise_value_brl) AS merchandise_value_brl,
 SUM(freight_value_brl) AS freight_value_brl, SUM(item_count) AS item_count
 FROM reporting.vw_commercial_category GROUP BY category
), shares AS (
 SELECT *, SUM(merchandise_value_brl) OVER () AS total,
 -- RANGE includes equal-value peers, matching DAX.
 SUM(merchandise_value_brl) OVER (ORDER BY merchandise_value_brl DESC
      RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_value
 FROM amounts
)
SELECT category, merchandise_value_brl, freight_value_brl, item_count,
 CAST(CAST(merchandise_value_brl AS decimal(28,2))/NULLIF(CAST(total AS decimal(28,2)),0) AS decimal(18,6)) AS value_share,
 CAST(CAST(cumulative_value AS decimal(28,2))/NULLIF(CAST(total AS decimal(28,2)),0) AS decimal(18,6)) AS cumulative_value_share
FROM shares;
GO

/* Private customer grain; aggregate before public publication. RFM uses fixed
   business rules, not arbitrary NTILE splits across a population with tied counts. */
CREATE OR ALTER VIEW analytics.vw_customer_rfm
AS
WITH cutoff AS (
 SELECT CAST(MAX(order_purchase_timestamp) AS date) AS as_of_date
 FROM analytics.vw_orders_typed
), amounts AS (
 SELECT customer_unique_id, COUNT_BIG(*) AS frequency,
 MIN(order_purchase_timestamp) AS first_purchase,
 MAX(order_purchase_timestamp) AS last_purchase, SUM(merchandise_value) AS monetary_brl
 FROM analytics.vw_commercial_order
 WHERE commercial_exclusion IS NULL
 AND NULLIF(LTRIM(RTRIM(customer_unique_id)),N'') IS NOT NULL
 GROUP BY customer_unique_id
), scored AS (
 SELECT a.*, c.as_of_date, DATEDIFF(day,CAST(a.last_purchase AS date),c.as_of_date) AS recency_days
 FROM amounts AS a CROSS JOIN cutoff AS c
)
SELECT *, CASE WHEN frequency>=2 AND recency_days<=90 THEN N'Active repeat'
 WHEN frequency>=2 THEN N'Lapsed repeat'
 WHEN recency_days<=90 THEN N'Recent single purchase'
 ELSE N'Older single purchase' END AS segment
FROM scored;
GO

CREATE OR ALTER VIEW reporting.vw_customer_segments
AS
SELECT as_of_date, segment, COUNT_BIG(*) AS customers,
 SUM(frequency) AS orders, SUM(monetary_brl) AS merchandise_value_brl,
 AVG(CONVERT(decimal(18,2),recency_days)) AS average_recency_days
FROM analytics.vw_customer_rfm GROUP BY as_of_date,segment;
GO

CREATE OR ALTER VIEW reporting.vw_customer_repeat_summary
AS
SELECT as_of_date, COUNT_BIG(*) AS identified_customers,
 COUNT_BIG(CASE WHEN frequency>=2 THEN 1 END) AS repeat_customers,
 CAST(COUNT_BIG(CASE WHEN frequency>=2 THEN 1 END)*1.0/
      NULLIF(COUNT_BIG(*),0) AS decimal(18,6)) AS repeat_purchase_rate
FROM analytics.vw_customer_rfm GROUP BY as_of_date;
GO

/* All three stage durations require a monotonic, complete sequence.
   Missing or non-monotonic records stay visible in a separate exclusion cohort. */
CREATE OR ALTER VIEW analytics.vw_delivery_stages
AS
WITH stages AS (
 SELECT d.order_id,d.purchase_month,d.customer_state,d.is_late,d.is_delivery_eligible,
 o.order_purchase_timestamp AS purchased,o.order_approved_at AS approved,
 o.order_delivered_carrier_timestamp AS dispatched,
 o.order_delivered_customer_timestamp AS delivered,
 CASE WHEN d.is_delivered=0 THEN N'not_delivered'
 WHEN o.order_purchase_timestamp IS NULL OR o.order_approved_at IS NULL
   OR o.order_delivered_carrier_timestamp IS NULL OR o.order_delivered_customer_timestamp IS NULL
 THEN N'missing_stage_timestamp'
 WHEN o.order_purchase_timestamp>o.order_approved_at
   OR o.order_approved_at>o.order_delivered_carrier_timestamp
   OR o.order_delivered_carrier_timestamp>o.order_delivered_customer_timestamp
 THEN N'non_monotonic_stage_timestamp' ELSE NULL END AS stage_exclusion
 FROM analytics.vw_order_delivery AS d
 JOIN analytics.vw_orders_typed AS o ON o.order_id=d.order_id
)
SELECT order_id,purchase_month,customer_state,is_late,is_delivery_eligible,stage_exclusion,
 CASE WHEN stage_exclusion IS NULL THEN DATEDIFF_BIG(second,purchased,approved)/3600.0 END AS approval_hours,
 CASE WHEN stage_exclusion IS NULL THEN DATEDIFF_BIG(second,approved,dispatched)/3600.0 END AS dispatch_hours,
 CASE WHEN stage_exclusion IS NULL THEN DATEDIFF_BIG(second,dispatched,delivered)/3600.0 END AS transit_hours
FROM stages;
GO

CREATE OR ALTER VIEW reporting.vw_delivery_stage_summary
AS
SELECT purchase_month,
 CASE WHEN is_delivery_eligible=0 THEN N'Unclassified'
      WHEN is_late=1 THEN N'Late' ELSE N'On time' END AS delivery_class,
 COUNT_BIG(*) AS all_orders, COUNT_BIG(approval_hours) AS stage_eligible_orders,
 COUNT_BIG(*)-COUNT_BIG(approval_hours) AS stage_excluded_orders,
 AVG(approval_hours) AS mean_approval_hours, AVG(dispatch_hours) AS mean_dispatch_hours,
 AVG(transit_hours) AS mean_transit_hours
FROM analytics.vw_delivery_stages
GROUP BY purchase_month,CASE WHEN is_delivery_eligible=0 THEN N'Unclassified'
 WHEN is_late=1 THEN N'Late' ELSE N'On time' END;
GO

CREATE OR ALTER VIEW reporting.vw_delivery_stage_exclusions
AS
SELECT stage_exclusion,COUNT_BIG(*) AS orders
FROM analytics.vw_delivery_stages GROUP BY stage_exclusion;
GO

/* Forecast inputs: orders placed, not hindsight-filtered delivered orders.
   First/last observed calendar months are conservatively marked incomplete. */
CREATE OR ALTER VIEW reporting.vw_order_demand_monthly
AS
WITH bounds AS (
 SELECT MIN(purchase_month) AS first_month, MAX(purchase_month) AS last_month
 FROM analytics.vw_order_delivery WHERE purchase_month IS NOT NULL
)
SELECT d.purchase_month, COUNT_BIG(*) AS orders_placed,
 CAST(CASE WHEN d.purchase_month>b.first_month AND d.purchase_month<b.last_month
 THEN 1 ELSE 0 END AS bit) AS interior_month
FROM analytics.vw_order_delivery AS d CROSS JOIN bounds AS b
WHERE d.purchase_month IS NOT NULL
GROUP BY d.purchase_month,b.first_month,b.last_month;
GO
