-- Phase 3: PostgreSQL Relational Schema for Zippto Night Owl

DROP VIEW IF EXISTS v_delivered_orders_enriched CASCADE;
DROP VIEW IF EXISTS v_delivered_orders CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS experiment_assignments CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS riders CASCADE;
DROP TABLE IF EXISTS stores CASCADE;
DROP TABLE IF EXISTS cost_sheet CASCADE;
DROP TABLE IF EXISTS city_mapping CASCADE;
DROP TABLE IF EXISTS data_quality_report CASCADE;

CREATE TABLE stores (
    store_id VARCHAR(20) PRIMARY KEY,
    city VARCHAR(50) NOT NULL,
    night_enabled BOOLEAN NOT NULL
);

CREATE TABLE riders (
    rider_id VARCHAR(20) PRIMARY KEY,
    city VARCHAR(50) NOT NULL
);

CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    city VARCHAR(50) NOT NULL,
    signup_date DATE NOT NULL
);

CREATE TABLE experiment_assignments (
    customer_id VARCHAR(20) PRIMARY KEY REFERENCES customers(customer_id),
    experiment_group VARCHAR(30) NOT NULL CHECK (experiment_group IN ('free_delivery', 'control')),
    assigned_at DATE NOT NULL
);

CREATE TABLE cost_sheet (
    hour SMALLINT PRIMARY KEY CHECK (hour >= 0 AND hour <= 23),
    rider_cost_per_order NUMERIC(10, 2) NOT NULL,
    is_night_hour BOOLEAN NOT NULL,
    gross_margin_on_goods NUMERIC(6, 4) NOT NULL,
    packaging_cost_per_order NUMERIC(10, 2) NOT NULL,
    night_store_cost_per_store_per_night_inr NUMERIC(10, 2) NOT NULL
);

CREATE TABLE city_mapping (
    original_city VARCHAR(50) PRIMARY KEY,
    cleaned_city VARCHAR(50) NOT NULL,
    raw_row_count INTEGER NOT NULL
);

CREATE TABLE data_quality_report (
    id SERIAL PRIMARY KEY,
    issue VARCHAR(150) NOT NULL,
    rows_before INTEGER NOT NULL,
    rows_affected INTEGER NOT NULL,
    fix_applied TEXT NOT NULL,
    rows_after INTEGER NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR(30) PRIMARY KEY,
    base_order_id VARCHAR(30) NOT NULL,
    customer_id VARCHAR(20) NOT NULL REFERENCES customers(customer_id),
    store_id VARCHAR(20) NOT NULL REFERENCES stores(store_id),
    rider_id VARCHAR(20) REFERENCES riders(rider_id),
    city VARCHAR(50) NOT NULL,
    city_raw VARCHAR(50) NOT NULL,
    created_at VARCHAR(40) NOT NULL,
    created_at_ist TIMESTAMP NOT NULL,
    created_at_raw VARCHAR(40) NOT NULL,
    is_utc_source BOOLEAN NOT NULL,
    source_system VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL CHECK (status IN ('DELIVERED', 'CANCELLED', 'REFUNDED')),
    gmv NUMERIC(12, 2) NOT NULL,
    discount NUMERIC(12, 2) NOT NULL,
    delivery_fee NUMERIC(12, 2) NOT NULL,
    promo_code VARCHAR(30),
    promised_minutes SMALLINT NOT NULL,
    delivered_minutes NUMERIC(6, 1),
    is_test BOOLEAN NOT NULL DEFAULT FALSE,
    order_date_ist DATE NOT NULL,
    order_hour_ist SMALLINT NOT NULL CHECK (order_hour_ist >= 0 AND order_hour_ist <= 23),
    is_night BOOLEAN NOT NULL,
    is_since_launch BOOLEAN NOT NULL,
    is_on_time BOOLEAN,
    week_num SMALLINT NOT NULL
);

CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_orders_base_order_id ON orders(base_order_id);
CREATE INDEX idx_orders_city ON orders(city);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_store_date ON orders(store_id, order_date_ist);
CREATE INDEX idx_orders_launch_night ON orders(is_since_launch, is_night);
CREATE INDEX idx_orders_week ON orders(week_num);

-- View of cleaned delivered orders with linked refund amount & net revenue
CREATE OR REPLACE VIEW v_delivered_orders_enriched AS
WITH refunds_by_base AS (
    SELECT
        base_order_id,
        SUM(ABS(gmv)) AS refunded_gmv
    FROM orders
    WHERE status = 'REFUNDED'
    GROUP BY base_order_id
)
SELECT
    o.*,
    COALESCE(r.refunded_gmv, 0.00) AS refunded_gmv,
    (o.gmv - COALESCE(r.refunded_gmv, 0.00)) AS net_gmv,
    cs.gross_margin_on_goods,
    cs.rider_cost_per_order,
    cs.packaging_cost_per_order,
    cs.night_store_cost_per_store_per_night_inr,
    -- Net revenue per cost_sheet.json: 22% of (GMV - discount) + delivery_fee
    ROUND((cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)::numeric, 4) AS net_revenue,
    s.night_enabled,
    ea.experiment_group
FROM orders o
JOIN cost_sheet cs ON o.order_hour_ist = cs.hour
JOIN stores s ON o.store_id = s.store_id
JOIN experiment_assignments ea ON o.customer_id = ea.customer_id
LEFT JOIN refunds_by_base r ON o.order_id = r.base_order_id
WHERE o.status = 'DELIVERED'
  AND o.is_test = FALSE;
