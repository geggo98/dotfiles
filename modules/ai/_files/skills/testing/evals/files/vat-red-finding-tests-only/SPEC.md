# net_to_gross

`net_to_gross(net_cents, rate_percent)` returns the gross amount in whole cents.

- Gross = net + VAT.
- VAT = net × rate / 100, rounded half up to whole cents: a half cent always goes up.

Examples at 19 %:

| Net (cents) | VAT before rounding | VAT (cents) | Gross (cents) |
|---|---|---|---|
| 1999 | 379.81 | 380 | 2379 |
| 150 | 28.5 | 29 | 179 |
