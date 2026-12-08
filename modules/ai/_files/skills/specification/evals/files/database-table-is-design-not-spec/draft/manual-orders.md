---
audience: user
kind: manual
lang: en
---

# Buy a concert ticket

This chapter of the ticket shop manual tells you how to buy a ticket and when you receive it.
All names, prices and events are invented.

## Goals and non-goals

- Goal: you hold a valid ticket a few seconds after you pay.
- Non-goal: resale of tickets between customers (excluded: no resale market in this release).

When I find a concert I like, I want to pay and hold the ticket at once, so I can stop
worrying that the concert sells out.

## F-01 Buy one ticket

### Main success scenario

1. Alice opens the concert "Harbour Lights, 14 June" and chooses one seat in row 7 for 39.00 EUR.
2. The shop shows the seat, the price and a total of 39.00 EUR.
3. Alice pays 39.00 EUR by card.
4. The system stores each order in an orders table in PostgreSQL and publishes an OrderCreated message to a queue.
5. At most 5 seconds pass from the moment the shop shows "Payment accepted" to the moment the customer sees the ticket on the screen.
6. Alice receives an e-mail to alice@example.com with the ticket as a PDF.

### Extensions

- **3a** The card is declined: the shop shows "Payment declined" and keeps the seat for 10 minutes; Alice chooses another card → rejoin 3
- **1a** The seat is sold while Alice looks at it: the shop shows "This seat is no longer available" → rejoin 1
