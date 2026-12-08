# Order events: idempotent consumers for at-least-once delivery

## What changes

- The order-event consumers check the `processed_events` table before they write an order
  update, so a redelivered event is applied once.
- Consumers acknowledge an event only after the write has committed.

## Verification

TODO: add the TLA+ result.

## Rollout

Deploy consumers first, then enable redelivery on the broker for the `orders` topic.
