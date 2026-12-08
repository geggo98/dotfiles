# example-shop billing

Helpers that turn gross prices into net prices for the example shop.

## Net price

`net_price(gross, rate)` takes a gross price and a VAT rate in percent and returns the net
price, rounded half up to whole cents. Example: a gross price of 119 at 19 % gives 100.00.

## Validation

A negative VAT rate is rejected.
