# The 12 questions, answered

Every number below comes from `analysis/analysis.py` on the cleaned table
(`build/results.json` holds the machine-readable version, `sql/answers.sql` the SQL).

**Cleaning rules used everywhere:** app rows are already IST, `legacy_pos` rows are UTC (trailing `Z`)
and were moved to IST with +5:30. Test orders (`is_test`) dropped. Duplicate order rows (the same
`order_id` written by both source systems) collapsed to one. Refunds are separate negative rows with
their own `-R` order id and are kept out of the orders table. City spellings mapped to 4 cities.
"Since launch" = 28 Sep 2026 00:00 IST. "Night" = 00:00-03:59 IST.

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** |
| 2 | Net GMV by city since launch, ranked | Bengaluru Rs 3.21 cr > Mumbai Rs 2.92 cr > Gurugram Rs 1.70 cr > Hyderabad Rs 1.68 cr |
| 3 | Night share of orders since launch | **16.89%** |
| 4 | AOV, night vs day | night **Rs 475.08**, day **Rs 575.3** |
| 5 | On-time %, night vs day | night **80.31%**, day **66.58%** |
| 6 | Contribution margin per order, night vs day | night **Rs -21.52**, day **Rs 97.17** |
| 7 | City with the most negative night margin | **Hyderabad**, Rs -52.14 per night order |
| 8 | Night repeat rate (2+ night orders) | **85.72%** of 8,968 night customers |
| 9 | Refund rate, night vs day | night **3.71%**, day **1.66%** of GMV |
| 10 | Duplicate order rows removed | **3,685** |
| 11 | Raw rows stamped in UTC | **102,224** (all `legacy_pos`) |
| 12 | Experiment: night orders per assigned user, free delivery vs control | **0.747** vs **0.65**, lift **+14.85%** |

## Q1. Delivered orders after cleaning
340,249 raw rows -> minus 917 test -> minus 3,685
duplicate order rows -> minus 10,005 refund rows -> minus
8,661 cancelled = **316,981 delivered orders**.

```sql
SELECT COUNT(*) AS delivered_orders
FROM orders_clean
WHERE status = 'DELIVERED';
```

## Q2. Net GMV by city since launch
Net GMV = GMV of delivered orders minus refunded GMV, both since 28 Sep.

| City | GMV (Rs) | Refunds (Rs) | Net GMV (Rs) |
|---|---|---|---|
| Bengaluru | 32,768,929 | -649,040 | 32,119,889 |
| Mumbai | 29,750,190 | -589,165 | 29,161,025 |
| Gurugram | 17,351,667 | -337,753 | 17,013,914 |
| Hyderabad | 17,133,020 | -320,039 | 16,812,981 |

```sql
SELECT o.city,
       SUM(o.gmv) AS gmv,
       COALESCE(SUM(r.gmv), 0) AS refunds,
       SUM(o.gmv) + COALESCE(SUM(r.gmv), 0) AS net_gmv
FROM orders_clean o
LEFT JOIN refunds_clean r ON r.base_order_id = o.order_id AND r.ts_ist >= '2026-09-28'
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28'
GROUP BY o.city
ORDER BY net_gmv DESC;
```

## Q3. Night share of orders since launch
16.89% of the 173,726 orders since launch are night orders.

```sql
SELECT 100.0 * AVG(CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_share_pct
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28';
```

## Q4. Average order value
Night Rs 475.08 vs day Rs 575.3: the night basket is
Rs 100.22 smaller, about
17.4% less. On a 22% gross margin that is
Rs 22.05 of gross profit gone before any cost is paid.

```sql
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       AVG(gmv) AS aov
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;
```

## Q5. On-time %
Night 80.31% vs day 66.58%. Night delivery is
*more* on time, not less: promised minutes are longer at night (and 25% of night orders pay a Rs 25
delivery fee rather than Rs 15), so the night problem is economics, not service.

```sql
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_pct
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;
```

## Q6. Contribution margin per order
**Night Rs -21.52 per order, day Rs 97.17.** Night loses
Rs 631,513 in total across 29,343 orders since launch.

| Per order | Night | Day |
|---|---|---|
| GMV | 475.08 | 575.3 |
| Discount | 10.84 | 11.73 |
| Net revenue (22% of GMV-discount + delivery fee) | 113.71 | 138.99 |
| Rider cost (by hour) | 58.0 | 34.81 |
| Packaging | 7.0 | 7.0 |
| Store-night cost (Rs 2,300 per night-enabled store per night) | 70.23 | 0.0 |
| **Contribution margin** | **-21.52** | **97.17** |

Night store cost: 16 night-enabled stores x 56 nights =
896 store-nights x Rs 2,300 = **Rs 2,060,800**, spread over the
29,343 night orders, i.e. Rs 70.23 per night order.
0 store-nights had no orders at all, so their cost is pure loss.

```sql
SELECT CASE WHEN hour(ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       AVG(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_per_order,
       COUNT(*) AS orders,
       SUM(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_total
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28'
GROUP BY 1;
```

## Q7. Worst city on night margin
- Hyderabad: Rs -52.14 per night order over 5,061 night orders
- Gurugram: Rs -50.65 per night order over 5,239 night orders
- Mumbai: Rs -9.41 per night order over 8,973 night orders
- Bengaluru: Rs -1.77 per night order over 10,070 night orders

**Hyderabad** is worst. Hyderabad and Gurugram together carry
84%
of the night loss on 35% of night orders.

```sql
SELECT city, AVG(net_revenue - rider_cost - packaging_cost - store_night_cost) AS cm_per_night_order,
       COUNT(*) AS night_orders
FROM orders_clean
WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28' AND hour(ts_ist) BETWEEN 0 AND 3
GROUP BY city
ORDER BY cm_per_night_order ASC;
```

## Q8. Night repeat rate
85.72% of the 8,968 customers who
ordered at night since launch placed 2 or more night orders. Night demand is habitual, not a one-off.

```sql
WITH n AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM orders_clean
  WHERE status = 'DELIVERED' AND ts_ist >= '2026-09-28' AND hour(ts_ist) BETWEEN 0 AND 3
  GROUP BY customer_id)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_rate_pct
FROM n;
```

## Q9. Refund rate
Night **3.71%** of GMV refunded vs day **1.66%**.
Night refunds are Rs 517,113 on
Rs 13,940,154 of night GMV. Night goes wrong more than twice as often.

```sql
SELECT CASE WHEN hour(o.ts_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
       SUM(o.gmv) AS gmv,
       -SUM(COALESCE(r.gmv, 0)) AS refunded_gmv,
       100.0 * -SUM(COALESCE(r.gmv, 0)) / SUM(o.gmv) AS refund_rate_pct
FROM orders_clean o
LEFT JOIN refunds_clean r ON r.base_order_id = o.order_id
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28'
GROUP BY 1;
```

## Q10. Duplicate order rows removed
**3,685** rows. Each order written by both systems appears twice: once
from `legacy_pos` with a UTC timestamp and once from `app` with an IST timestamp. After the timezone fix
the two rows are identical apart from city spelling, so keeping the first row per `order_id` removes
exactly the double count.

```sql
SELECT COUNT(*) FROM (
  SELECT order_id FROM orders_raw
  WHERE is_test = FALSE
  GROUP BY order_id HAVING COUNT(*) > 1) d;
```

## Q11. Raw rows stamped in UTC
**102,224** of 340,249 raw rows (30.0%).
All of them are `legacy_pos`; every `app` row is already IST. This matters because a UTC night order read
as IST lands at 05:30-09:30 and looks like a day order: leaving it unfixed moves night volume and night
margin in opposite directions.

```sql
SELECT source_system, COUNT(*) AS rows_stamped_utc
FROM orders_raw
WHERE created_at LIKE '%Z'
GROUP BY source_system;
```

## Q12. Experiment: free delivery vs control
| | Free delivery | Control |
|---|---|---|
| Assigned users | 21,098 | 20,902 |
| Night orders since launch | 15,754 | 13,589 |
| Night orders per assigned user | **0.747** | **0.65** |
| Lift | **+14.85%** | |

Randomisation check: before launch the two groups were the same (pre-launch AOV Rs
575.71 vs Rs 577.87, both 0% night orders
because night delivery did not exist), and the assignment is 50/50 on
42,000
customers. The delivery fee is Rs 0 for the free-delivery arm at night and Rs 25 for control, so the
treatment did what it says.

```sql
SELECT e.experiment_group,
       COUNT(*) * 1.0 / COUNT(DISTINCT e.customer_id) AS night_orders_per_assigned_user
FROM orders_clean o
JOIN experiment_assignment e ON e.customer_id = o.customer_id
WHERE o.status = 'DELIVERED' AND o.ts_ist >= '2026-09-28' AND hour(o.ts_ist) BETWEEN 0 AND 3
GROUP BY e.experiment_group;
```
