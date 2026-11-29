# Discount rules

`discounted_price(price_cents, percent)` returns the price in whole cents after a percentage discount.

- `price_cents` must be an `int` that is 0 or more. Otherwise it raises `ValueError("price must be >= 0")`.
- `percent` must be an `int` from 0 to 100. Otherwise it raises `ValueError("percent must be 0..100")`.
- The discount amount is `price_cents * percent / 100`, rounded **down** to whole cents.
  The customer pays `price_cents` minus that amount.

Examples:

| price_cents | percent | result | why |
|---|---|---|---|
| 999 | 10 | 900 | discount 99.9 rounds down to 99 |
| 1000 | 100 | 0 | full discount |
| 1 | 50 | 1 | discount 0.5 rounds down to 0 |
| 500 | 0 | 500 | no discount |
