# example-billing: pricing rules

Agreed with finance. Amounts are integer cents.

## 1. Inputs

`price_cents` and `discount_cents` are per unit and never negative. `quantity` is the number of
units ordered; a quantity of 0 or below is billed as 1 unit (legacy behaviour of the shop
frontend).

## 2. Discount

The unit price is `price_cents - discount_cents`. For tiers `standard` and `silver`, a discount
larger than the unit price is rejected as an error.

## 3. Gold tier

For tier `gold`, a discount larger than the unit price makes the unit free: the unit price is 0,
never negative and never a minimum charge. The line total is unit price times quantity.

## 4. Silver volume rebate

For tier `silver` and a quantity of 10 or more, the unit price after discount is reduced by 5 %,
rounded down to whole cents.
