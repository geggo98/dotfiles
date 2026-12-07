CREATE TABLE stock_item_price (
  stock_item_id    TEXT PRIMARY KEY,
  price_net_cents  BIGINT NOT NULL,
  discount_rate_bp INTEGER,
  currency         CHAR(3) NOT NULL,
  updated_at       TIMESTAMP NOT NULL
);
