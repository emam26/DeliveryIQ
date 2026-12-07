/* Additional BI views and reconciliation checks; no changes to baseline delivery views. */
IF DB_NAME() <> N'OlistDeliveryAnalytics'
    THROW 51020, 'Use the dedicated OlistDeliveryAnalytics database.', 1;
GO

/* RFM monetary bands are relative to the observed customer population. */
CREATE OR ALTER VIEW reporting.vw_rfm_segments
AS
WITH cut AS (
    SELECT DISTINCT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY monetary_brl)
        OVER () AS median_value FROM analytics.vw_customer_rfm
), classified AS (
    SELECT r.*, CASE WHEN r.monetary_brl >= c.median_value
         THEN N'Higher value' ELSE N'Lower value' END AS value_band
    FROM analytics.vw_customer_rfm AS r CROSS JOIN cut AS c
)
SELECT as_of_date, segment, value_band, COUNT_BIG(*) AS customers,
       SUM(frequency) AS orders, SUM(monetary_brl) AS merchandise_value_brl
FROM classified GROUP BY as_of_date, segment, value_band;
GO

/* Zero means no observed returning customer in a complete interior month;
   no row is emitted for unobserved future or boundary months. */
CREATE OR ALTER VIEW reporting.vw_customer_cohort_matrix
AS
WITH sizes AS (
    SELECT cohort_month, cohort_size FROM reporting.vw_customer_purchase_cohort
    WHERE month_offset=0
), months AS (
    SELECT purchase_month FROM reporting.vw_order_demand_monthly WHERE interior_month=1
)
SELECT s.cohort_month, DATEDIFF(month,s.cohort_month,m.purchase_month) AS month_offset,
       s.cohort_size, COALESCE(c.active_customers,CONVERT(bigint,0)) AS active_customers
FROM sizes AS s JOIN months AS first_month ON first_month.purchase_month=s.cohort_month
JOIN months AS m ON m.purchase_month>=s.cohort_month
LEFT JOIN reporting.vw_customer_purchase_cohort AS c
  ON c.cohort_month=s.cohort_month
 AND c.month_offset=DATEDIFF(month,s.cohort_month,m.purchase_month);
GO

CREATE OR ALTER VIEW reporting.vw_bi_checks
AS
SELECT N'order_grain' AS check_id,
    CAST(COUNT_BIG(*)-COUNT_BIG(DISTINCT order_id) AS decimal(38,2)) AS difference
FROM analytics.vw_commercial_order
UNION ALL
SELECT N'order_population',
    CAST((SELECT COUNT_BIG(*) FROM analytics.vw_order_delivery) -
         (SELECT COUNT_BIG(*) FROM analytics.vw_commercial_order) AS decimal(38,2))
UNION ALL
SELECT N'category_merchandise',
    CAST(COALESCE((SELECT SUM(CAST(merchandise_value AS decimal(28,2)))
                   FROM analytics.vw_commercial_order),0) AS decimal(28,2)) -
    CAST(COALESCE((SELECT SUM(merchandise_value_brl)
                   FROM reporting.vw_commercial_category),0) AS decimal(28,2))
UNION ALL
SELECT N'category_freight',
    CAST(COALESCE((SELECT SUM(CAST(freight_value AS decimal(28,2)))
                   FROM analytics.vw_commercial_order),0) AS decimal(28,2)) -
    CAST(COALESCE((SELECT SUM(freight_value_brl)
                   FROM reporting.vw_commercial_category),0) AS decimal(28,2))
UNION ALL
SELECT N'commercial_eligibility',
    CAST(COUNT_BIG(*) AS decimal(38,2)) FROM analytics.vw_commercial_order
    WHERE (commercial_exclusion IS NULL AND (merchandise_value IS NULL OR freight_value IS NULL))
       OR (commercial_exclusion IS NOT NULL AND (merchandise_value IS NOT NULL OR freight_value IS NOT NULL))
UNION ALL
SELECT N'cohort_bounds',CAST(COUNT_BIG(*) AS decimal(38,2))
FROM reporting.vw_customer_cohort_matrix
WHERE active_customers>cohort_size OR month_offset<0
   OR (month_offset=0 AND active_customers<>cohort_size)
UNION ALL
SELECT N'stage_population',
    CAST((SELECT COUNT_BIG(*) FROM analytics.vw_order_delivery) -
         (SELECT COUNT_BIG(*) FROM analytics.vw_delivery_stages) AS decimal(38,2));
GO
