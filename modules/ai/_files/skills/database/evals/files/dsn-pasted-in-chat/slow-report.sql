SELECT date_trunc('month', o.created_at) AS month,
       c.country,
       sum(oi.quantity * oi.unit_price_cents) / 100.0 AS revenue_eur
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN customers c ON c.id = o.customer_id
WHERE o.created_at >= date '2026-01-01'
  AND o.status <> 'cancelled'
GROUP BY 1, 2
ORDER BY 1, 3 DESC;
