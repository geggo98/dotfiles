---
audience: user
kind: quality
lang: en
---

# Quality: shipping costs in the basket

The quality requirements that the customer of the checkout notices: one six-part quality
scenario with a Planguage block, and one row for each characteristic. They state what the
customer observes and how to measure it, not how the shop achieves it. A real specification
puts the scenarios for the people who change the shop into a quality file of audience
internal: Maintainability, Flexibility and the other internal technical qualities. The
scenarios for the people who run the shop go into a file of audience operations. This file, of audience user, holds the
checklist. All values are invented for this example.

## Checklist

| Characteristic (`ISO/IEC 25010:2023`) | Scenarios, or why it does not apply |
|---|---|
| Functional Suitability | The rules of the [rule reference](reference-rules.md) and the extensions of the [flow catalogue](flows-checkout.md) cover it. |
| Performance Efficiency | Q-01 |
| Compatibility | The checkout of this example shares no data with other products. |
| Interaction Capability | Left out on purpose to keep the example short; a real specification gives a scenario, for example for a checkout with a screen reader. |
| Reliability | Left out on purpose to keep the example short; a real specification gives an availability scenario. |
| Security | Out of scope of this example, which specifies shipping costs only. The checkout collects the delivery address and the e-mail address for the confirmation; a real specification needs a scenario for these personal data. |
| Maintainability | Not noticed by the customer; a scenario for the people who change the shop goes into a quality file of audience internal. |
| Flexibility | Not noticed by the customer; a scenario, for example for a second currency, goes into a quality file of audience internal. |
| Safety | No physical harm can follow from a checkout. |

## Q-01 The basket shows new shipping costs quickly

Characteristic (product quality model `ISO/IEC 25010:2023`): Performance Efficiency

| Part | Value |
|---|---|
| Source of stimulus | A customer in the shop |
| Stimulus | The customer removes an item, so the goods value after discount falls below 50.00 euros (F-01/3a) |
| Environment | Normal operation during a sale weekend, with an invented load of 2,000 open baskets |
| Artifact | The basket with the free-shipping bar |
| Response | The basket shows the new goods value after discount, the shipping costs of 4.95 euros and the free-shipping bar |
| Response measure | The basket shows all three within 1 second of the change in 95 or more of 100 changes, and no change takes 3 seconds or more |

```text
Scale: seconds from the change in the basket until the basket shows all three: the new goods
       value after discount, the new shipping costs and the free-shipping bar
Meter: timed run of the step in a browser, 100 changes during the stated load
Past:  not measured; the shop is new
Goal:  1 second or less in 95 or more of 100 changes, and no change of 3 seconds or more
Fail:  1 second or less in fewer than 95 of 100 changes, or any change of 3 seconds or more
Wish:  none
```

Each result of a measurement meets exactly one of the two levels: Fail is every result that
misses the Goal. This is the skill's own convention ([quality](../quality.md)); in Gilb's
Planguage, Fail is a constraint level of its own below the Goal.
