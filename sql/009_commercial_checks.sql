/* Read-only acceptance checks. Every reconciliation difference must be zero.
   Run after 008, on the same validated snapshot; inspect exclusions separately. */
SELECT COUNT_BIG(*) - COUNT_BIG(DISTINCT order_id) AS duplicate_commercial_orders
FROM analytics.vw_commercial_order;

SELECT commercial_exclusion, COUNT_BIG(*) AS orders
FROM analytics.vw_commercial_order GROUP BY commercial_exclusion;

SELECT
 (SELECT COALESCE(SUM(merchandise_value),0) FROM analytics.vw_commercial_order)
 - (SELECT COALESCE(SUM(merchandise_value_brl),0) FROM reporting.vw_commercial_category)
 AS category_merchandise_difference,
 (SELECT COALESCE(SUM(freight_value),0) FROM analytics.vw_commercial_order)
 - (SELECT COALESCE(SUM(freight_value_brl),0) FROM reporting.vw_commercial_category)
 AS category_freight_difference,
 (SELECT COUNT_BIG(*) FROM analytics.vw_order_delivery)
 - (SELECT COALESCE(SUM(all_orders),0) FROM reporting.vw_commercial_monthly)
 AS order_count_difference;

SELECT * FROM reporting.vw_customer_purchase_cohort
WHERE active_customers > cohort_size OR month_offset < 0
   OR (month_offset = 0 AND active_customers <> cohort_size);

-- Missing customer identities remain visible; do not infer customer identity.
SELECT COUNT_BIG(*) AS commercially_eligible_orders_without_customer_identity
FROM analytics.vw_commercial_order
WHERE commercial_exclusion IS NULL
AND NULLIF(LTRIM(RTRIM(customer_unique_id)),N'') IS NULL;

-- Do not interpret the last observed month as a complete demand period.
SELECT MIN(purchase_month) AS first_observed_month,
       MAX(purchase_month) AS last_observed_month
FROM analytics.vw_commercial_order WHERE commercial_exclusion IS NULL;
