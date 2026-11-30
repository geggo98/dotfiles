---
audience: user
kind: manual
lang: en
---

# Free standard shipping

This chapter of the shop manual tells you when standard shipping is free and what you see
during checkout. All names, prices and addresses in this example are invented.

When my basket is near 50 euros, I want to see what is missing for free shipping, so I can
still add an item.

## Goals and non-goals

- Goal: before you pay, you see whether standard shipping is free and how much is still missing.
- Goal: a discount code never hides from you that shipping now costs money.
- Non-goal: the prices of the price list; this specification does not set them.

## How free standard shipping works

Standard shipping to an address in Germany is free when your goods value after discount is
50.00 euros or more. Your goods value is the total price of the items in your basket, without
shipping. A discount code lowers your goods value after discount. Express shipping and
deliveries to other countries always cost shipping. The basket shows the **free-shipping bar**
with the amount that you still need. Until you enter your address, the basket calculates the
shipping costs for Germany.

## F-01 Check out with shipping

Dana A. orders tea things for her flat in Leipzig. Her checkout shows each step that you
see.

### Main success scenario

1. Dana A. puts a teapot for 34.00 euros and a tea tin for 26.00 euros into her basket. The
   basket shows a goods value of 60.00 euros.
2. Dana A. enters the discount code TEA10. The basket deducts 10.00 euros and shows a goods
   value after discount of 50.00 euros.
3. The basket shows "Free standard shipping" and shipping costs of 0.00 euros. Without an
   address, the basket calculates them for Germany.
4. Dana A. enters her delivery address in Leipzig, Germany. The checkout calculates the
   shipping costs again; they stay at 0.00 euros.
5. Dana A. chooses standard shipping. The checkout shows shipping costs of 0.00 euros and a
   total of 50.00 euros.
6. Dana A. pays 50.00 euros.
7. The shop confirms the order on screen and sends a confirmation to dana@example.com.

Every other way through this checkout, and how it ends, is in the
[checkout flow catalogue](flows-checkout.md#f-01-check-out-with-shipping).

### If something goes wrong

These are the frequent problems, and the rare ones that can cost you money or your order.

- Shipping costs 4.95 euros, although the items cost 55.00 euros: your discount took the goods
  value after discount below 50.00 euros. Add an item until the free-shipping bar is full.
  See [F-01/2b](flows-checkout.md#f-01-check-out-with-shipping).
- Free shipping is gone after you removed an item: the goods value after discount is now below
  50.00 euros. Add an item, or accept the shipping costs. See [F-01/3a](flows-checkout.md#f-01-check-out-with-shipping).
- Shipping costs appear after you enter your address: your address is in another country that
  the shop delivers to, and free standard shipping applies only inside Germany.
  See [F-01/4a](flows-checkout.md#f-01-check-out-with-shipping).
- Shipping costs appear after you choose a method: you chose express shipping. Choose standard
  shipping. See [F-01/5a](flows-checkout.md#f-01-check-out-with-shipping).
- Your discount code is not accepted: the code is not valid or has expired. Check the code; your
  goods value stays the same. See [F-01/2a](flows-checkout.md#f-01-check-out-with-shipping).
- The checkout says that the shop does not deliver to your country: enter an address in a country
  that the shop delivers to. See [F-01/4b](flows-checkout.md#f-01-check-out-with-shipping).
- Your payment is declined: choose another payment method; your basket and address stay.
  See [F-01/6a](flows-checkout.md#f-01-check-out-with-shipping).
- No confirmation e-mail arrives: do not order again. Your order stands, and your customer account
  shows the confirmation. See [F-01/7a](flows-checkout.md#f-01-check-out-with-shipping).

### Rules that apply

- [BR-01](reference-rules.md#rules): the free-shipping threshold of 50.00 euros.
- [BR-02](reference-rules.md#rules): the threshold applies to the goods value after discount.
- [BR-03](reference-rules.md#rules): free shipping applies only to standard shipping inside Germany.
- [BR-04](reference-rules.md#rules): until you enter your address, the basket calculates the shipping costs for Germany.

### Quality

- The basket shows new shipping costs quickly: [Q-01](quality.md#q-01-the-basket-shows-new-shipping-costs-quickly).

## Open questions

- Does a gift voucher count as a discount, so that it lowers your goods value after discount? [owner: product]
