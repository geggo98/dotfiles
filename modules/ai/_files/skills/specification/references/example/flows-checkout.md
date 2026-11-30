---
audience: user
kind: flows
lang: en
---

# Checkout flow catalogue

This catalogue, a file of kind flows placed as a separate document, lists every extension of
the checkout, each with its ending. The main success scenario with the worked example of
Dana A. is in the [manual chapter](manual-shipping.md). Prices come from the invented price
list in the [rule reference](reference-rules.md).

## F-01 Check out with shipping

Steps 1 to 7 and the worked example: [F-01 in the manual chapter](manual-shipping.md#f-01-check-out-with-shipping).

### Extensions

- **1a** Goods value below 50.00 euros: Dana A. puts only the teapot for 34.00 euros into the basket. The free-shipping bar shows 16.00 euros still needed. Standard shipping costs 4.95 euros → rejoin 2
- **2a** Discount code not valid or expired: the basket rejects the code and keeps the goods value after discount unchanged → rejoin 3
- **2b** The discount takes the goods value after discount below 50.00 euros: a code worth 10.00 euros on 55.00 euros leaves 45.00 euros. The basket shows standard shipping at 4.95 euros. The free-shipping bar shows 5.00 euros still needed → rejoin 3
- **2c** The customer has no discount code and goes on: the basket shows the goods value unchanged → rejoin 3
- **3a** Goods value after discount falls below 50.00 euros after an item is removed: Dana A. removes the tea tin. 34.00 euros minus 10.00 euros leaves 24.00 euros. The basket shows standard shipping at 4.95 euros. The free-shipping bar shows 26.00 euros still needed → rejoin 4
- **4a** The delivery address is in a country other than Germany that the shop delivers to: Dana A. enters an address in Vienna, Austria. Until this step the basket calculated the shipping costs for Germany; the checkout now calculates them again. Free standard shipping does not apply, and the checkout shows standard shipping to Austria at 9.95 euros → rejoin 5
- **4b** The delivery address is in a country that the shop does not deliver to: the checkout says so and offers to change the address → rejoin 4
- **4c** The customer leaves the checkout at the address step instead of entering an address: the shop keeps the basket for 30 days (invented value) and places no order → failure
- **5a** Customer chooses express shipping: free shipping does not apply to express, and the checkout shows 9.95 euros → rejoin 6
- **6a** Payment declined: the checkout keeps the basket and the address and asks for another payment method → rejoin 6
- **6b** Customer leaves the checkout without paying: the shop keeps the basket for 30 days (invented value) and places no order → failure
- **7a** The confirmation e-mail cannot be delivered: the order stands, and the confirmation is shown in the customer account → success
