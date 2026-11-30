---
audience: internal
kind: glossary
lang: en
---

# Glossary: checkout

This specification covers one bounded context, the checkout; the Context column names it in
every row. Origin `general` marks a term with its everyday meaning, `coined` a term made for
this shop. Visibility `user` marks a term that customer texts may use. `internal` marks a
term only the team uses; its user wording names what customer texts say instead. All entries
are invented for this example.

Owner: product

| Term | Definition | Origin | Visibility | Context | User wording |
|---|---|---|---|---|---|
| Basket | The list of items the customer wants to buy, with quantities and prices. | general | user | Checkout | |
| Goods value | The total price of the items in the basket, before discounts and without shipping costs. A discount does not change it. | general | user | Checkout | |
| Discount code | A code that lowers the qualifying value by a fixed amount or a percentage of the goods value. | general | user | Checkout | |
| Standard shipping | The default shipping method with the delivery time of the price list. | general | user | Checkout | |
| Gift voucher | A prepaid credit that the customer redeems at checkout. Whether it counts as a discount and so lowers the qualifying value is an open question. | general | user | Checkout | |
| Free-shipping bar | The notice in the basket that shows how much qualifying value is still needed for free standard shipping. | coined | user | Checkout | |
| Qualifying value | The value that the threshold of BR-01 compares: the goods value after all discounts, without shipping costs. | coined | internal | Checkout | goods value after discount |
| Shipping zone | A group of delivery countries with one shipping price. Germany is a zone of its own. | general | internal | Checkout | delivery country |
