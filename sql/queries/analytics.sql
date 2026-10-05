-- ============================================================================
-- E-Commerce Analytics: Business Queries
-- ============================================================================
-- Each query answers a specific business question and is self-contained.
-- Run against the ecommerce.db SQLite database.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. MONTHLY REVENUE & ORDER VOLUME
--    How are revenue and order count trending month-over-month?
--    avg_order_value = mean over orders of (items + freight); line items are
--    summed per order first so multi-item orders aren't split up.
-- ----------------------------------------------------------------------------
WITH order_totals AS (
    SELECT
        o.order_id,
        o.order_purchase_date_id,
        SUM(i.price)                    AS items_value,
        SUM(i.freight_value)            AS freight_value,
        SUM(i.price + i.freight_value)  AS order_value
    FROM fact_orders o
    JOIN fact_order_items i
        ON o.order_id = i.order_id
    GROUP BY o.order_id
),
monthly AS (
    SELECT
        d.year,
        d.month,
        d.month_name,
        COUNT(*)                          AS total_orders,
        ROUND(SUM(ot.items_value), 2)     AS gross_revenue,
        ROUND(SUM(ot.freight_value), 2)   AS total_freight,
        ROUND(AVG(ot.order_value), 2)     AS avg_order_value
    FROM order_totals ot
    JOIN dim_date d
        ON ot.order_purchase_date_id = d.date_id
    GROUP BY d.year, d.month, d.month_name
)
SELECT
    year,
    month,
    month_name,
    total_orders,
    gross_revenue,
    total_freight,
    avg_order_value,
    ROUND(
        gross_revenue - LAG(gross_revenue) OVER (ORDER BY year, month),
        2
    ) AS revenue_change_mom
FROM monthly
ORDER BY year, month;


-- ----------------------------------------------------------------------------
-- 2. TOP 10 PRODUCT CATEGORIES BY REVENUE
--    Which categories drive the most revenue, and what % of total?
-- ----------------------------------------------------------------------------
WITH category_revenue AS (
    SELECT
        c.product_category_name_english AS category,
        ROUND(SUM(i.price), 2)          AS revenue,
        COUNT(DISTINCT o.order_id)      AS order_count,
        COUNT(i.product_id)             AS units_sold
    FROM fact_order_items i
    JOIN dim_product p   ON i.product_id = p.product_id
    JOIN dim_category c  ON p.product_category_name = c.product_category_name
    JOIN fact_orders o   ON i.order_id = o.order_id
    GROUP BY c.product_category_name_english
),
total AS (
    SELECT SUM(revenue) AS overall_revenue FROM category_revenue
)
SELECT
    cr.category,
    cr.revenue,
    cr.order_count,
    cr.units_sold,
    ROUND(100.0 * cr.revenue / t.overall_revenue, 2) AS revenue_pct,
    ROUND(SUM(cr.revenue) OVER (ORDER BY cr.revenue DESC), 2) AS running_total,
    ROUND(
        100.0 * SUM(cr.revenue) OVER (ORDER BY cr.revenue DESC)
        / t.overall_revenue, 2
    ) AS running_pct
FROM category_revenue cr
CROSS JOIN total t
ORDER BY cr.revenue DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- 3. CUSTOMER SEGMENTATION BY PURCHASE FREQUENCY
--    How do customers break down by number of purchases?
--    NOTE: customer_unique_id (not customer_id) is the true customer key.
-- ----------------------------------------------------------------------------
WITH customer_orders AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS order_count
    FROM fact_orders o
    JOIN dim_customer c ON o.customer_id = c.customer_id
    GROUP BY c.customer_unique_id
),
segments AS (
    SELECT
        customer_unique_id,
        order_count,
        CASE
            WHEN order_count = 1 THEN 'one-time'
            WHEN order_count = 2 THEN 'repeat (2x)'
            WHEN order_count BETWEEN 3 AND 5 THEN 'loyal (3-5x)'
            ELSE 'power (6+)'
        END AS segment
    FROM customer_orders
)
SELECT
    segment,
    COUNT(*)                  AS customer_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_total,
    ROUND(AVG(order_count), 1) AS avg_orders,
    SUM(order_count)           AS total_orders_from_segment
FROM segments
GROUP BY segment
ORDER BY MIN(order_count);


-- ----------------------------------------------------------------------------
-- 4. SELLER PERFORMANCE SCORECARD
--    Which sellers are top performers across revenue, speed, and quality?
-- ----------------------------------------------------------------------------
WITH seller_metrics AS (
    SELECT
        i.seller_id,
        COUNT(DISTINCT i.order_id)          AS orders_fulfilled,
        ROUND(SUM(i.price), 2)              AS total_revenue,
        ROUND(AVG(i.freight_value), 2)      AS avg_freight,
        ROUND(AVG(o.delivery_days_actual), 1) AS avg_delivery_days,
        ROUND(AVG(r.review_score), 2)       AS avg_review_score
    FROM fact_order_items i
    JOIN fact_orders o     ON i.order_id = o.order_id
    LEFT JOIN fact_order_reviews r ON o.order_id = r.order_id
    WHERE o.is_delivered = 1
    GROUP BY i.seller_id
)
SELECT
    sm.*,
    s.seller_state,
    RANK() OVER (ORDER BY total_revenue DESC) AS revenue_rank
FROM seller_metrics sm
JOIN dim_seller s ON sm.seller_id = s.seller_id
WHERE orders_fulfilled >= 10  -- filter out sellers with too few orders
ORDER BY total_revenue DESC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- 5. DELIVERY PERFORMANCE BY STATE
--    Which states have the fastest and most reliable deliveries?
-- ----------------------------------------------------------------------------
SELECT
    c.customer_state,
    COUNT(*)                                    AS delivered_orders,
    ROUND(AVG(o.delivery_days_actual), 1)       AS avg_delivery_days,
    ROUND(AVG(o.delivery_days_estimated), 1)    AS avg_estimated_days,
    ROUND(
        100.0 * SUM(o.is_delivered_on_time) / COUNT(*), 1
    )                                           AS on_time_pct,
    ROUND(
        AVG(o.delivery_days_actual - o.delivery_days_estimated), 1
    )                                           AS avg_deviation_days
FROM fact_orders o
JOIN dim_customer c ON o.customer_id = c.customer_id
WHERE o.is_delivered = 1
GROUP BY c.customer_state
HAVING COUNT(*) >= 100
ORDER BY avg_delivery_days;


-- ----------------------------------------------------------------------------
-- 6. PAYMENT METHOD TRENDS BY MONTH
--    How has payment method preference changed over time?
-- ----------------------------------------------------------------------------
WITH monthly_payments AS (
    SELECT
        d.year,
        d.month,
        p.payment_type,
        COUNT(*)                    AS payment_count,
        ROUND(SUM(p.payment_value), 2) AS total_value
    FROM fact_order_payments p
    JOIN fact_orders o      ON p.order_id = o.order_id
    JOIN dim_date d         ON o.order_purchase_date_id = d.date_id
    GROUP BY d.year, d.month, p.payment_type
),
monthly_totals AS (
    SELECT
        year,
        month,
        SUM(payment_count) AS month_total
    FROM monthly_payments
    GROUP BY year, month
)
SELECT
    mp.year,
    mp.month,
    mp.payment_type,
    mp.payment_count,
    ROUND(100.0 * mp.payment_count / mt.month_total, 1) AS pct_of_month
FROM monthly_payments mp
JOIN monthly_totals mt
    ON mp.year = mt.year AND mp.month = mt.month
ORDER BY mp.year, mp.month, mp.payment_count DESC;


-- ----------------------------------------------------------------------------
-- 7. REVIEW SCORE DISTRIBUTION
--    What does the overall review score distribution look like?
-- ----------------------------------------------------------------------------
SELECT
    review_score,
    COUNT(*)                    AS review_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_total,
    ROUND(
        AVG(LENGTH(review_comment_message)) FILTER (
            WHERE review_comment_message IS NOT NULL
        ), 0
    )                           AS avg_comment_length_chars
FROM fact_order_reviews
GROUP BY review_score
ORDER BY review_score DESC;


-- ----------------------------------------------------------------------------
-- 8. REPEAT PURCHASE RATE (MONTHLY COHORT)
--    Of customers acquired in a given month, what % came back?
--    NOTE: customer_unique_id is the true customer key.
-- ----------------------------------------------------------------------------
WITH first_purchase AS (
    SELECT
        c.customer_unique_id,
        MIN(o.order_purchase_date_id) AS cohort_month
    FROM fact_orders o
    JOIN dim_customer c ON o.customer_id = c.customer_id
    GROUP BY c.customer_unique_id
),
all_purchases AS (
    SELECT DISTINCT
        c.customer_unique_id,
        o.order_purchase_date_id
    FROM fact_orders o
    JOIN dim_customer c ON o.customer_id = c.customer_id
),
cohort_analysis AS (
    SELECT
        f.cohort_month,
        COUNT(DISTINCT f.customer_unique_id) AS cohort_size,
        COUNT(DISTINCT a.customer_unique_id) FILTER (
            WHERE a.order_purchase_date_id > f.cohort_month
        ) AS retained_customers
    FROM first_purchase f
    LEFT JOIN all_purchases a ON f.customer_unique_id = a.customer_unique_id
    GROUP BY f.cohort_month
)
SELECT
    cohort_month,
    cohort_size,
    retained_customers,
    ROUND(100.0 * retained_customers / cohort_size, 1) AS retention_pct
FROM cohort_analysis
ORDER BY cohort_month;


-- ----------------------------------------------------------------------------
-- 9. AVERAGE ORDER VALUE BY STATE
--    How does spending vary geographically?
-- ----------------------------------------------------------------------------
SELECT
    c.customer_state,
    COUNT(DISTINCT o.order_id)                AS order_count,
    COUNT(DISTINCT c.customer_unique_id)      AS unique_customers,
    ROUND(SUM(i.price), 2)                    AS total_revenue,
    ROUND(SUM(i.price) / COUNT(DISTINCT o.order_id), 2)  AS aov,
    ROUND(
        SUM(i.price) / COUNT(DISTINCT c.customer_unique_id), 2
    )                                         AS revenue_per_customer
FROM fact_orders o
JOIN dim_customer c     ON o.customer_id = c.customer_id
JOIN fact_order_items i ON o.order_id = i.order_id
GROUP BY c.customer_state
HAVING COUNT(*) >= 100
ORDER BY aov DESC;


-- ----------------------------------------------------------------------------
-- 10. ORDER COMPOSITION: SINGLE-ITEM vs MULTI-ITEM
--     What % of orders contain only one item, and how does that affect AOV?
-- ----------------------------------------------------------------------------
WITH order_composition AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(price) AS order_value
    FROM fact_order_items
    GROUP BY order_id
)
SELECT
    CASE
        WHEN item_count = 1 THEN '1 item'
        WHEN item_count = 2 THEN '2 items'
        WHEN item_count BETWEEN 3 AND 5 THEN '3-5 items'
        ELSE '6+ items'
    END AS basket_size,
    COUNT(*)                                    AS order_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_orders,
    ROUND(AVG(order_value), 2)                  AS avg_order_value,
    ROUND(SUM(order_value), 2)                  AS total_revenue
FROM order_composition
GROUP BY basket_size
ORDER BY MIN(item_count);
