-- Phase 3: Post-Load Data Validation Queries

-- 1. Row counts per table
SELECT 'stores' AS table_name, COUNT(*) AS row_count FROM stores
UNION ALL SELECT 'riders', COUNT(*) FROM riders
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'experiment_assignments', COUNT(*) FROM experiment_assignments
UNION ALL SELECT 'cost_sheet', COUNT(*) FROM cost_sheet
UNION ALL SELECT 'city_mapping', COUNT(*) FROM city_mapping
UNION ALL SELECT 'orders_all_cleaned', COUNT(*) FROM orders
UNION ALL SELECT 'orders_delivered', COUNT(*) FROM orders WHERE status = 'DELIVERED'
UNION ALL SELECT 'orders_refunded', COUNT(*) FROM orders WHERE status = 'REFUNDED'
UNION ALL SELECT 'orders_cancelled', COUNT(*) FROM orders WHERE status = 'CANCELLED';

-- 2. Verify no test orders remain
SELECT COUNT(*) AS remaining_test_orders FROM orders WHERE is_test = TRUE;

-- 3. Verify city standardization
SELECT city, COUNT(*) AS cnt FROM orders GROUP BY city ORDER BY cnt DESC;

-- 4. Verify night/day and launch split on delivered orders
SELECT
    is_since_launch,
    is_night,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv)::numeric, 2) AS total_gmv
FROM orders
WHERE status = 'DELIVERED'
GROUP BY is_since_launch, is_night
ORDER BY is_since_launch, is_night;
