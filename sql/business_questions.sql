-- Phase 4: All 12 Business Questions (Zippto Night Owl)
-- Definitions:
--   Night = 00:00-04:00 IST (order_hour_ist IN (0,1,2,3), is_night = TRUE)
--   Day   = all other hours (is_night = FALSE)
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (is_since_launch = TRUE)
--   Delivered orders = status = 'DELIVERED' AND is_test = FALSE
--   Net Revenue = 0.22 * (GMV - discount) + delivery_fee (per cost_sheet.json)

-- Q1: How many delivered orders are there after cleaning across all 16 weeks?
-- [Q1]
SELECT COUNT(*) AS delivered_orders
FROM orders
WHERE status = 'DELIVERED' AND is_test = FALSE;

-- Q2: Calculate net GMV (GMV minus refunds) by city since launch. Rank cities from highest to lowest.
-- [Q2]
SELECT
    city,
    ROUND(SUM(gmv)::numeric, 2) AS gross_gmv,
    ROUND(SUM(refunded_gmv)::numeric, 2) AS refunded_gmv,
    ROUND(SUM(net_gmv)::numeric, 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM v_delivered_orders_enriched
WHERE is_since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Calculate the percentage of orders since launch that are night orders.
-- [Q3]
SELECT
    COUNT(*) AS total_delivered_since_launch,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM v_delivered_orders_enriched
WHERE is_since_launch = TRUE;

-- Q4: Calculate average order value (GMV) for night and day orders since launch.
-- [Q4]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS time_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv)::numeric, 2) AS avg_order_value_gmv
FROM v_delivered_orders_enriched
WHERE is_since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: Calculate on-time delivery percentage for night and day orders since launch.
-- [Q5]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS time_band,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct
FROM v_delivered_orders_enriched
WHERE is_since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: Calculate contribution margin per order for night and day orders since launch.
-- Includes ALL night-enabled store-nights (even those with 0 orders).
-- [Q6]
WITH store_nights AS (
    SELECT
        s.store_id,
        s.city,
        d::date AS night_date,
        2300.00 AS night_store_cost
    FROM stores s
    CROSS JOIN generate_series('2026-09-28'::date, '2026-11-22'::date, '1 day'::interval) d
    WHERE s.night_enabled = TRUE
),
total_night_store_cost AS (
    SELECT SUM(night_store_cost) AS fixed_night_cost FROM store_nights
),
order_agg AS (
    SELECT
        is_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost_per_order) AS total_packaging_cost
    FROM v_delivered_orders_enriched
    WHERE is_since_launch = TRUE
    GROUP BY is_night
)
SELECT
    CASE WHEN o.is_night THEN 'Night' ELSE 'Day' END AS time_band,
    o.orders,
    ROUND(o.total_net_revenue::numeric, 2) AS net_revenue,
    ROUND(o.total_rider_cost::numeric, 2) AS rider_cost,
    ROUND(o.total_packaging_cost::numeric, 2) AS packaging_cost,
    ROUND(CASE WHEN o.is_night THEN t.fixed_night_cost ELSE 0.00 END::numeric, 2) AS night_store_cost,
    ROUND((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - CASE WHEN o.is_night THEN t.fixed_night_cost ELSE 0.00 END)::numeric, 2) AS total_contribution,
    ROUND(((o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost - CASE WHEN o.is_night THEN t.fixed_night_cost ELSE 0.00 END) / o.orders)::numeric, 2) AS contribution_per_order
FROM order_agg o
CROSS JOIN total_night_store_cost t
ORDER BY o.is_night DESC;

-- Q7: Identify the city with the most negative contribution margin per night order.
-- [Q7]
WITH city_store_nights AS (
    SELECT
        s.city,
        COUNT(*) * 2300.00 AS night_store_cost
    FROM stores s
    CROSS JOIN generate_series('2026-09-28'::date, '2026-11-22'::date, '1 day'::interval) d
    WHERE s.night_enabled = TRUE
    GROUP BY s.city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost_per_order) AS packaging_cost
    FROM v_delivered_orders_enriched
    WHERE is_since_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - c.night_store_cost)::numeric, 2) AS total_contribution,
    ROUND(((o.net_revenue - o.rider_cost - o.packaging_cost - c.night_store_cost) / o.night_orders)::numeric, 2) AS contribution_per_night_order
FROM city_night_orders o
JOIN city_store_nights c ON o.city = c.city
ORDER BY contribution_per_night_order ASC;

-- Q8: Night repeat rate (% of night customers since launch with 2+ night orders).
-- [Q8]
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM v_delivered_orders_enriched
    WHERE is_since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate for night and day orders since launch (Refunded GMV / GMV * 100).
-- [Q9]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS time_band,
    ROUND(SUM(gmv)::numeric, 2) AS gross_gmv,
    ROUND(SUM(refunded_gmv)::numeric, 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refunded_gmv) / SUM(gmv), 4) AS refund_rate_pct
FROM v_delivered_orders_enriched
WHERE is_since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: How many duplicate order rows were removed?
-- [Q10]
SELECT
    issue,
    rows_affected AS duplicate_rows_removed
FROM data_quality_report
WHERE issue ILIKE '%Duplicate%';

-- Q11: How many raw rows have timestamps in UTC?
-- [Q11]
SELECT
    issue,
    rows_affected AS raw_utc_rows
FROM data_quality_report
WHERE issue ILIKE '%UTC%';

-- Q12: Experiment analysis: night orders per assigned user (free_delivery vs control) and % lift.
-- [Q12]
WITH assigned_users AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users
    FROM experiment_assignments
    GROUP BY experiment_group
),
night_orders_by_group AS (
    SELECT
        experiment_group,
        COUNT(*) AS night_orders
    FROM v_delivered_orders_enriched
    WHERE is_since_launch = TRUE AND is_night = TRUE
    GROUP BY experiment_group
),
rates AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0)::numeric / a.assigned_users AS night_orders_per_user
    FROM assigned_users a
    LEFT JOIN night_orders_by_group n ON a.experiment_group = n.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
            - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
        ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
        4
    ) AS pct_lift_free_delivery_vs_control
FROM rates
ORDER BY experiment_group DESC;
