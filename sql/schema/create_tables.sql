-- ============================================================================
-- E-Commerce Analytics: Star Schema DDL
-- ============================================================================
-- Grain:
--   fact_orders          : 1 row per order
--   fact_order_items     : 1 row per line item within an order
--   fact_order_payments  : 1 row per payment installment
--   fact_order_reviews   : 1 row per review
-- ============================================================================

-- ============================================================================
-- DIMENSION TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id              TEXT PRIMARY KEY,
    customer_unique_id       TEXT    NOT NULL,
    customer_zip_code_prefix INTEGER NOT NULL,
    customer_city            TEXT    NOT NULL,
    customer_state           TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_category (
    product_category_name         TEXT PRIMARY KEY,
    product_category_name_english TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id                 TEXT PRIMARY KEY,
    product_category_name      TEXT,
    product_name_length        REAL,
    product_description_length REAL,
    product_photos_qty         REAL,
    product_weight_g           REAL,
    product_length_cm          REAL,
    product_height_cm          REAL,
    product_width_cm           REAL,
    FOREIGN KEY (product_category_name) REFERENCES dim_category (product_category_name)
);

CREATE TABLE IF NOT EXISTS dim_seller (
    seller_id              TEXT PRIMARY KEY,
    seller_zip_code_prefix INTEGER NOT NULL,
    seller_city            TEXT    NOT NULL,
    seller_state           TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_id      TEXT PRIMARY KEY,   -- YYYY-MM-DD format
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    day          INTEGER NOT NULL,
    day_of_week  INTEGER NOT NULL,   -- 0=Monday … 6=Sunday
    day_name     TEXT    NOT NULL,
    month_name   TEXT    NOT NULL,
    quarter      INTEGER NOT NULL,
    is_weekend   INTEGER NOT NULL    -- 0/1 boolean
);

CREATE TABLE IF NOT EXISTS dim_geolocation (
    geolocation_zip_code_prefix INTEGER NOT NULL,
    geolocation_lat             REAL    NOT NULL,
    geolocation_lng             REAL    NOT NULL,
    geolocation_city            TEXT    NOT NULL,
    geolocation_state           TEXT    NOT NULL
);

-- ============================================================================
-- FACT TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id                      TEXT PRIMARY KEY,
    customer_id                   TEXT    NOT NULL,
    order_status                  TEXT    NOT NULL,
    order_purchase_date_id        TEXT    NOT NULL,
    order_approved_date_id        TEXT,
    order_delivered_carrier_date_id TEXT,
    order_delivered_customer_date_id TEXT,
    order_estimated_delivery_date_id TEXT    NOT NULL,
    -- Derived measures
    delivery_days_actual          REAL,     -- delivered_customer - purchase (days)
    delivery_days_estimated       REAL,     -- estimated_delivery - purchase (days)
    is_delivered                  INTEGER NOT NULL,  -- 0/1
    is_delivered_on_time          INTEGER,           -- 0/1 (NULL if not yet delivered)
    FOREIGN KEY (customer_id) REFERENCES dim_customer (customer_id),
    FOREIGN KEY (order_purchase_date_id) REFERENCES dim_date (date_id),
    FOREIGN KEY (order_approved_date_id) REFERENCES dim_date (date_id),
    FOREIGN KEY (order_delivered_carrier_date_id) REFERENCES dim_date (date_id),
    FOREIGN KEY (order_delivered_customer_date_id) REFERENCES dim_date (date_id),
    FOREIGN KEY (order_estimated_delivery_date_id) REFERENCES dim_date (date_id)
);

CREATE TABLE IF NOT EXISTS fact_order_items (
    order_id            TEXT    NOT NULL,
    order_item_id       INTEGER NOT NULL,
    product_id          TEXT    NOT NULL,
    seller_id           TEXT    NOT NULL,
    price               REAL    NOT NULL,
    freight_value       REAL    NOT NULL,
    shipping_limit_date_id TEXT NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    FOREIGN KEY (order_id)   REFERENCES fact_orders (order_id),
    FOREIGN KEY (product_id) REFERENCES dim_product (product_id),
    FOREIGN KEY (seller_id)  REFERENCES dim_seller (seller_id),
    FOREIGN KEY (shipping_limit_date_id) REFERENCES dim_date (date_id)
);

CREATE TABLE IF NOT EXISTS fact_order_payments (
    order_id             TEXT    NOT NULL,
    payment_sequential   INTEGER NOT NULL,
    payment_type         TEXT    NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value        REAL    NOT NULL,
    PRIMARY KEY (order_id, payment_sequential),
    FOREIGN KEY (order_id) REFERENCES fact_orders (order_id)
);

CREATE TABLE IF NOT EXISTS fact_order_reviews (
    review_id              TEXT PRIMARY KEY,
    order_id               TEXT    NOT NULL,
    review_score           INTEGER NOT NULL,
    review_comment_title   TEXT,
    review_comment_message TEXT,
    review_creation_date_id TEXT   NOT NULL,
    review_answer_date_id  TEXT   NOT NULL,
    FOREIGN KEY (order_id) REFERENCES fact_orders (order_id),
    FOREIGN KEY (review_creation_date_id) REFERENCES dim_date (date_id),
    FOREIGN KEY (review_answer_date_id) REFERENCES dim_date (date_id)
);

-- ============================================================================
-- INDEXES
-- ============================================================================

-- fact_orders lookups
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer
    ON fact_orders (customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_purchase_date
    ON fact_orders (order_purchase_date_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status
    ON fact_orders (order_status);

-- fact_order_items lookups
CREATE INDEX IF NOT EXISTS idx_fact_order_items_product
    ON fact_order_items (product_id);
CREATE INDEX IF NOT EXISTS idx_fact_order_items_seller
    ON fact_order_items (seller_id);

-- fact_order_payments lookups
CREATE INDEX IF NOT EXISTS idx_fact_order_payments_type
    ON fact_order_payments (payment_type);

-- fact_order_reviews lookups
CREATE INDEX IF NOT EXISTS idx_fact_order_reviews_order
    ON fact_order_reviews (order_id);
CREATE INDEX IF NOT EXISTS idx_fact_order_reviews_score
    ON fact_order_reviews (review_score);

-- dim_geolocation lookups (wide table, frequently filtered)
CREATE INDEX IF NOT EXISTS idx_dim_geolocation_zip
    ON dim_geolocation (geolocation_zip_code_prefix);
CREATE INDEX IF NOT EXISTS idx_dim_geolocation_state
    ON dim_geolocation (geolocation_state);
