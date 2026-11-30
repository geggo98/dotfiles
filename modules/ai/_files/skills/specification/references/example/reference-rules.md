---
audience: internal
kind: reference
lang: en
---

# Shipping rules

Complete rule reference for free standard shipping. The [manual chapter](manual-shipping.md)
explains the same rules to the customer with one worked example. Terms are defined in the
[glossary](glossary.md). Each rule carries one or more sentences in the Easy Approach to
Requirements Syntax (EARS). This file declares no conformance language of Request for Comments (RFC) 2119, so every rule is mandatory.
All values and decisions are invented for this example.

## Assumptions

- Assumption: the parcel carrier charges the shop one price for a standard parcel to any
  address inside Germany ([BR-01](#rules)). Origin: invented for this example.

## Rules

**BR-01** Free-shipping threshold: standard shipping within Germany costs 0.00 euros when the [qualifying value](glossary.md)
is 50.00 euros or more. Below 50.00 euros the price list applies.

- EARS (state-driven): While the qualifying value is 50.00 euros or more, the shop shall show
  standard shipping to a German address at 0.00 euros. While the qualifying value is below
  50.00 euros, the shop shall show standard shipping to a German address at the price of the price list.
- Origin: invented product decision for this example. Rationale: an assumed average order
  that covers the shipping costs. Limits: the threshold is inclusive; 50.00 euros qualifies.

**BR-02** Basis of the threshold: the threshold of BR-01 applies to the [qualifying value](glossary.md),
not to the [goods value](glossary.md). A discount lowers the qualifying value; the goods value stays.

- EARS (event-driven): When a discount code lowers the qualifying value below 50.00 euros, the shop
  shall show standard shipping to a German address at the price of the price list.
- Origin: invented product decision for this example. Rationale: free shipping requires that the
  customer pays at least 50.00 euros for goods; a discount must not lower that amount below
  50.00 euros and keep free shipping. Limits: gift vouchers are open, see the open question in
  the manual chapter.

**BR-03** Scope: free shipping applies only to [standard shipping](glossary.md) and only to a delivery
address inside Germany.

- EARS (state-driven): While the delivery address is in another country that the shop delivers to, or the
  shipping method is express, the shop shall show the shipping costs of the price list.
- Origin: invented product decision for this example. Rationale: express and foreign
  deliveries cost more than the threshold assumes. Limits: the price list itself is not part
  of this specification; a country that the shop does not deliver to has no price (F-01/4b).

**BR-04** Shipping costs before an address: until the customer enters a delivery address, the [basket](glossary.md)
shows the shipping costs for a delivery address in Germany.

- EARS (state-driven): While no delivery address is entered, the shop shall show the shipping
  costs for a delivery address in Germany.
- EARS (event-driven): When the customer enters a delivery address, the shop shall calculate the
  shipping costs again for that address.
- Origin: invented product decision for this example. Rationale: most customers of the invented
  shop order to Germany, so the basket shows the likely costs before the address step. Limits:
  the free-shipping bar uses the same costs; an address in another country changes the costs at
  the address step (F-01/4a).

## Key examples

All amounts are in euros. Shipping prices from the price list are invented: standard Germany
4.95, standard Austria 9.95, express Germany 9.95.

### Threshold and basis

This table is a requirement, not a runnable test: no test code exists for it.

| Rule | Goods value | Discount | Qualifying value | Free standard shipping |
|---|---|---|---|---|
| BR-01 | 49.99 | 0.00 | 49.99 | no |
| BR-01 | 50.00 | 0.00 | 50.00 | yes |
| BR-02 | 55.00 | 10.00 | 45.00 | no |
| BR-02 | 60.00 | 10.00 | 50.00 | yes |

### Delivery country and method

This table is a requirement, not a runnable test: no test code exists for it.

| Rule | Qualifying value | Delivery country | Shipping method | Shipping costs |
|---|---|---|---|---|
| BR-04 | 60.00 | not entered yet | standard | 0.00 in the basket, calculated for Germany |
| BR-03 | 60.00 | Germany | standard | 0.00 |
| BR-03 | 60.00 | Germany | express | 9.95 |
| BR-03, BR-04 | 60.00 | Austria, entered at the address step | standard | 9.95, calculated again |

### The basis as a scenario

Not runnable as written: a requirement, not a test; no step definitions exist for it.

```gherkin
Feature: Free standard shipping

  Rule: BR-02 The threshold applies to the qualifying value

    Example: A discount takes the order below the threshold
      Given a basket with a goods value of 55.00 euros
      And a delivery address in Germany
      When the customer redeems a discount of 10.00 euros
      And chooses standard shipping
      Then the shipping costs are 4.95 euros

    Example: A discount keeps the order at the threshold
      Given a basket with a goods value of 60.00 euros
      And a delivery address in Germany
      When the customer redeems a discount of 10.00 euros
      And chooses standard shipping
      Then the shipping costs are 0.00 euros
```
