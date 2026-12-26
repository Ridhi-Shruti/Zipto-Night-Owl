
WITH standardized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
        END AS city_clean,
        CASE
            WHEN created_at LIKE '%Z'
                THEN (created_at::TIMESTAMPTZ AT TIME ZONE 'Asia/Kolkata')
            ELSE created_at::TIMESTAMP
        END AS created_at_ist,
        source_system,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at) AS rn
    FROM orders
),
deduped AS (
    SELECT *
    FROM standardized
    WHERE rn = 1 AND is_test = FALSE
),
delivered AS (
    SELECT
        d.*,
        EXTRACT(HOUR FROM d.created_at_ist) AS hour_ist,
        CASE WHEN EXTRACT(HOUR FROM d.created_at_ist) IN (0, 1, 2, 3)
             THEN TRUE ELSE FALSE END AS is_night,
        DATE_TRUNC('day', d.created_at_ist) AS date_ist,
        CASE WHEN d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
             THEN TRUE ELSE FALSE END AS since_launch,
        (0.22 * (d.gmv - d.discount) + d.delivery_fee) AS net_revenue,
        rc.rider_cost_per_order,
        7.0 AS packaging_cost,
        (0.22 * (d.gmv - d.discount) + d.delivery_fee) - rc.rider_cost_per_order - 7.0 AS cm_before_store,
        (d.delivered_minutes <= d.promised_minutes) AS on_time
    FROM deduped d
    LEFT JOIN cost_rider_by_hour rc
        ON EXTRACT(HOUR FROM d.created_at_ist) = rc.hour
    WHERE d.status = 'DELIVERED'
),
refunds AS (
    SELECT
        *,
        CASE WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
             THEN TRUE ELSE FALSE END AS is_night,
        CASE WHEN created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
             THEN TRUE ELSE FALSE END AS since_launch
    FROM deduped
    WHERE status = 'REFUNDED'
)

-- Q1: Total delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS q1_delivered_orders_16w FROM delivered;

-- Q2: Net GMV by city since launch, ranked
-- SELECT d.city_clean,
--        SUM(d.gmv) + COALESCE(r.refund_gmv, 0) AS net_gmv
-- FROM delivered d
-- LEFT JOIN (
--     SELECT city_clean, SUM(gmv) AS refund_gmv
--     FROM refunds WHERE since_launch = TRUE
--     GROUP BY city_clean
-- ) r ON d.city_clean = r.city_clean
-- WHERE d.since_launch = TRUE
-- GROUP BY d.city_clean, r.refund_gmv
-- ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%)
-- SELECT 100.0 * AVG(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_share_pct
-- FROM delivered WHERE since_launch = TRUE;

-- Q4 & Q5: AOV and On-Time % for night vs day since launch
-- SELECT is_night,
--        AVG(gmv) AS aov_gmv,
--        100.0 * AVG(CASE WHEN on_time THEN 1 ELSE 0 END) AS on_time_pct
-- FROM delivered WHERE since_launch = TRUE
-- GROUP BY is_night;

-- Q8: Night repeat rate (% of night customers with 2+ orders since launch)
-- WITH cust_cnt AS (
--     SELECT customer_id, COUNT(*) AS n_orders
--     FROM delivered WHERE since_launch = TRUE AND is_night = TRUE
--     GROUP BY customer_id
-- )
-- SELECT 100.0 * AVG(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) AS night_repeat_rate_pct
-- FROM cust_cnt;

-- Q10: Duplicate order rows removed
-- SELECT COUNT(*) - COUNT(DISTINCT order_id) AS q10_duplicates_removed FROM orders;

-- Q11: Raw rows with timestamps in UTC
-- SELECT COUNT(*) AS q11_utc_rows FROM orders WHERE created_at LIKE '%Z';

-- Q12: Experiment night orders per assigned user & % lift
-- WITH user_night AS (
--     SELECT e.customer_id, e.experiment_group,
--            COUNT(d.order_id) AS night_orders
--     FROM experiment_assignment e
--     LEFT JOIN delivered d
--         ON e.customer_id = d.customer_id
--        AND d.since_launch = TRUE
--        AND d.is_night = TRUE
--     GROUP BY e.customer_id, e.experiment_group
-- )
-- SELECT experiment_group,
--        COUNT(*) AS assigned_users,
--        SUM(night_orders) AS total_night_orders,
--        AVG(night_orders::FLOAT) AS night_orders_per_user
-- FROM user_night
-- GROUP BY experiment_group;
