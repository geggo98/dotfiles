# Reservations

`reserve(conn, reservation_id, sku, qty)` stores one row in the SQLite table
`reservations(id TEXT PRIMARY KEY, sku TEXT, qty INTEGER)`.

- `qty` must be 1 or more. Otherwise it raises `ValueError("qty must be >= 1")`.
- It returns `"reserved"` when it stored the row.
- It is idempotent. When a reservation with the same `id` already exists, nothing changes and
  the call returns `"duplicate"`.
- When another connection holds a lock and SQLite answers `database is locked`, the call
  retries **exactly once**, immediately and without sleeping. When the second attempt is
  locked too, it raises `Busy`. When the retry succeeds, it returns `"reserved"`.
- Any other database error propagates unchanged.
