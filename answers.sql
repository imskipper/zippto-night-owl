-- Zippto Night Owl - the 12 answers in SQL (Postgres / DuckDB)
-- Tables assumed, both built by analysis/analysis.py:
--   orders_clean  (order_id, customer_id, store_id, rider_id, city, ts_ist, status, gmv,
--                  discount, delivery_fee, promised_minutes, delivered_minutes,
--                  net_revenue, rider_cost, packaging_cost, store_night_cost)
--   refunds_clean (order_id, base_order_id, city, ts_ist, gmv)   -- gmv is negative
-- Cleaning: UTC rows (+5:30), drop is_test, dedupe order_id, refunds split out,
-- 13 city spellings -> 4 cities. Night = hour(ts_ist) between 0 and 3. Launch = 2026-09-28.

-- Q1
SELECT COUNT(*) AS delivered_orders
FROM orders_clean
WHERE status = 'DELIVERED';

-- Q2
SELECT o.city,
       SUM(o.gmv) AS gmv,
       COALESCE(SUM(r.gmv), 0) AS refunds,
       SUM(o.gmv) + COALESCE(SUM(r.gmv), 0) AS net_gmv
FROM orders_clean o
LEFT JOIN refunds_clean r ON r.base_order_id = o.order_id AND r.ts_ist >= '2026-09-28'
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28'
GROUP BY o.city
ORDER BY net_gmv DESC;

-- Q3
SELECT 100.0 * AVG(CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_share_pct
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28';

-- Q4
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       AVG(gmv) AS aov
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;

-- Q5
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_pct
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;

-- Q6
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       AVG(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_per_order,
       COUNT(*) AS orders,
       SUM(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_total
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;

-- Q7
SELECT city, AVG(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_per_night_order,
       COUNT(*) AS night_orders
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28' AND hour(ts_ist) BETWEEN 0 AND 3
GROUP BY city
ORDER BY cm_per_night_order ASC;

-- Q8
WITH n AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM orders_clean
  WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28' AND hour(ts_ist) BETWEEN 0 AND 3
  GROUP BY customer_id)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_rate_pct
FROM n;

-- Q9
SELECT CASE WHEN hour(o.ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       SUM(o.gmv) AS gmv,
       -SUM(COALESCE(r.gmv, 0)) AS refunded_gmv,
       100.0 * -SUM(COALESCE(r.gmv, 0)) / SUM(o.gmv) AS refund_rate_pct
FROM orders_clean o
LEFT JOIN refunds_clean r ON r.base_order_id = o.order_id
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28'
GROUP BY 1;

-- Q10
SELECT COUNT(*) FROM (
  SELECT order_id FROM orders_raw
  WHERE is_test = FALSE
  GROUP BY order_id HAVING COUNT(*) > 1) d;

-- Q11
SELECT source_system, COUNT(*) AS rows_stamped_utc
FROM orders_raw
WHERE created_at LIKE '%Z'
GROUP BY source_system;

-- Q12
SELECT e.experiment_group,
       COUNT(*) * 1.0 / COUNT(DISTINCT e.customer_id) AS night_orders_per_assigned_user
FROM orders_clean o
JOIN experiment_assignment e ON e.customer_id = o.customer_id
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28' AND hour(o.ts_ist) BETWEEN 0 AND 3
GROUP BY e.experiment_group;

