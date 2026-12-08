CREATE TABLE orders (
    id           BIGSERIAL PRIMARY KEY,
    order_number TEXT           NOT NULL,
    customer_id  TEXT           NOT NULL,
    total        NUMERIC(12, 2) NOT NULL CHECK (total >= 0),
    created_at   TIMESTAMPTZ    NOT NULL DEFAULT now(),
    UNIQUE (order_number)
);
