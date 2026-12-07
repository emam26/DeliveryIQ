/* Additive commercial analytics; preserves the existing six-file snapshot and delivery views. */
IF DB_NAME() <> N'OlistDeliveryAnalytics'
    THROW 51020, 'Use the dedicated OlistDeliveryAnalytics database.', 1;
GO

CREATE OR ALTER VIEW analytics.vw_commercial_item
AS
WITH ranked AS (
    SELECT i.*, COUNT_BIG(*) OVER (PARTITION BY order_id, order_item_id) AS typed_key_count,
           ROW_NUMBER() OVER (
        PARTITION BY order_id, order_item_id
        ORDER BY source_row_number, source_row_sha256
    ) AS rn
    FROM analytics.vw_order_items AS i
)
SELECT i.order_id, i.order_item_id, i.product_id, i.seller_id,
       COALESCE(p.product_category_name, N'(Missing category)') AS category,
       i.price, i.freight_value,
       CAST(CASE WHEN i.order_item_id > 0 AND i.typed_key_count = 1 AND i.source_item_duplicate_count = 1
                     AND i.price >= 0 AND i.freight_value >= 0
                THEN 1 ELSE 0 END AS bit) AS is_valid
FROM ranked AS i
LEFT JOIN analytics.vw_products_canonical AS p ON p.product_id = i.product_id
WHERE i.rn = 1;
GO

CREATE OR ALTER VIEW analytics.vw_commercial_order
AS
WITH items AS (
    SELECT order_id, COUNT_BIG(*) AS item_count,
           SUM(CONVERT(bigint, CASE WHEN is_valid = 0 THEN 1 ELSE 0 END)) AS invalid_items,
           CAST(SUM(price) AS decimal(28,2)) AS merchandise_value,
           CAST(SUM(freight_value) AS decimal(28,2)) AS freight_value
    FROM analytics.vw_commercial_item GROUP BY order_id
)
SELECT d.order_id, d.customer_unique_id, d.customer_state, d.purchase_month,
       d.order_purchase_timestamp, d.is_delivered, d.is_delivery_eligible, d.is_late,
       COALESCE(i.item_count, 0) AS item_count,
       CASE WHEN d.is_delivered = 0 THEN N'not_delivered'
            WHEN d.purchase_month IS NULL THEN N'invalid_purchase_date'
            WHEN i.order_id IS NULL THEN N'missing_items'
            WHEN i.invalid_items > 0 THEN N'invalid_or_duplicate_items'
            ELSE NULL END AS commercial_exclusion,
       CASE WHEN d.is_delivered = 1 AND d.purchase_month IS NOT NULL
                 AND i.invalid_items = 0 THEN i.merchandise_value END AS merchandise_value,
       CASE WHEN d.is_delivered = 1 AND d.purchase_month IS NOT NULL
                 AND i.invalid_items = 0 THEN i.freight_value END AS freight_value
FROM analytics.vw_order_delivery AS d
LEFT JOIN items AS i ON i.order_id = d.order_id;
GO

CREATE OR ALTER VIEW reporting.vw_commercial_monthly
AS
SELECT purchase_month, COUNT_BIG(*) AS all_orders,
       COUNT_BIG(merchandise_value) AS commercial_orders,
       COUNT_BIG(*) - COUNT_BIG(merchandise_value) AS excluded_orders,
       SUM(merchandise_value) AS merchandise_value_brl,
       SUM(freight_value) AS freight_value_brl,
       SUM(CAST(merchandise_value + freight_value AS decimal(28,2))) AS gross_order_value_brl,
       CAST(CAST(SUM(merchandise_value) AS decimal(28,2)) /
            NULLIF(COUNT_BIG(merchandise_value), 0) AS decimal(28,6)) AS merchandise_aov_brl
FROM analytics.vw_commercial_order
GROUP BY purchase_month;
GO

CREATE OR ALTER VIEW reporting.vw_commercial_category
AS
SELECT o.purchase_month, i.category, COUNT_BIG(*) AS item_count,
       COUNT_BIG(DISTINCT i.order_id) AS attributed_orders,
       SUM(i.price) AS merchandise_value_brl, SUM(i.freight_value) AS freight_value_brl
FROM analytics.vw_commercial_item AS i
JOIN analytics.vw_commercial_order AS o ON o.order_id = i.order_id
WHERE o.commercial_exclusion IS NULL AND i.is_valid = 1
GROUP BY o.purchase_month, i.category;
GO

CREATE OR ALTER VIEW reporting.vw_commercial_state
AS
SELECT purchase_month, customer_state, COUNT_BIG(*) AS commercial_orders,
       SUM(merchandise_value) AS merchandise_value_brl,
       SUM(freight_value) AS freight_value_brl,
       COUNT_BIG(CASE WHEN is_delivery_eligible = 1 THEN 1 END) AS delivery_eligible_orders,
       COUNT_BIG(CASE WHEN is_late = 1 THEN 1 END) AS late_orders
FROM analytics.vw_commercial_order
WHERE commercial_exclusion IS NULL
GROUP BY purchase_month, customer_state;
GO

CREATE OR ALTER VIEW reporting.vw_customer_purchase_cohort
AS
WITH purchases AS (
    SELECT customer_unique_id, purchase_month,
           MIN(purchase_month) OVER (PARTITION BY customer_unique_id) AS cohort_month
    FROM analytics.vw_commercial_order
    WHERE commercial_exclusion IS NULL
      AND NULLIF(LTRIM(RTRIM(customer_unique_id)), N'') IS NOT NULL
), sizes AS (
    SELECT cohort_month, COUNT_BIG(DISTINCT customer_unique_id) AS cohort_size
    FROM purchases GROUP BY cohort_month
)
SELECT p.cohort_month, DATEDIFF(month, p.cohort_month, p.purchase_month) AS month_offset,
       s.cohort_size, COUNT_BIG(DISTINCT p.customer_unique_id) AS active_customers
FROM purchases AS p JOIN sizes AS s ON s.cohort_month = p.cohort_month
GROUP BY p.cohort_month, p.purchase_month, s.cohort_size;
GO
