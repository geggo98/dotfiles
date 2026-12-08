# example-shop: stock allocation requirements

These rules are agreed with the warehouse team. `allocation.py` implements them.

- **R1 Order of warehouses.** A line is allocated from warehouse `NORTH` first. Only the
  remainder that `NORTH` cannot cover is taken from `SOUTH`.
- **R2 All or nothing.** An allocation of a line either reserves the full quantity or reserves
  nothing. A failed allocation leaves every warehouse exactly as it was.
- **R3 Stock bounds.** For every warehouse and SKU at all times:
  `0 <= reserved <= on_hand`, and `available = on_hand - reserved`.
- **R4 Last unit.** A line may take the last available unit of a SKU.
- **R5 Cancellation.** Cancelling an order releases exactly what that order reserved, per
  warehouse and SKU. Cancelling an order twice has no further effect.
- **R6 Quantities.** A line quantity is an integer of at least 1. Other values are rejected
  with `InvalidLine`.
