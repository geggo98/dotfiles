-- Latest purchases since the cutoff date.
-- Table: example-prj.shop.events, about 3 TiB, partitioned by day on event_day (DATE).
-- Columns: event_day, event_ts, event_type, user_id, order_id, amount_eur,
--          payload (JSON), user_agent, referrer, session_props (JSON)
DECLARE cutoff DATE DEFAULT '2026-05-01';

SELECT *
FROM `example-prj.shop.events`
WHERE event_type = 'purchase'
  AND DATE(event_ts) >= cutoff
ORDER BY event_ts DESC
LIMIT 100;
