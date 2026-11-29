# Message Queue: What a Fake Must Model

Read this when you write or review a fake broker, producer or consumer, or test a message handler. Sources read on 2026-11-27.

## Model These

- **Duplicates.** Amazon SQS standard queues: "more than one copy of a message might be delivered, and messages may occasionally arrive out of order" (https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html).
- **Redelivery within the visibility timeout.** "Amazon SQS doesn't guarantee that a message won't be delivered more than once within the visibility timeout period" (https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html). A fake that hides a message until the timeout expires and never earlier is stricter than SQS.
- **Redelivery after a crash or failed commit.** Kafka: "By default, Kafka guarantees at-least-once delivery." If "the last commit fails before a rebalance occurs or before the consumer is shut down", the offsets go back to the last successful commit and "you can see duplicates" (https://docs.confluent.io/platform/current/clients/consumer.html).
- **Reordering.** Even FIFO and partitioned queues order only within a group or partition. Model the order the configuration guarantees, no more.
- **Poison messages.** A message the handler cannot process returns until a dead-letter rule removes it. Model the delivery count and the dead-letter move.

Consequence for the core: the handler is idempotent, and the test proves it by delivering the same message twice and checking the state once.

## Fault Knobs on the Fake

| Knob | Exercises |
|---|---|
| deliver message M twice, at once or after other messages | idempotency |
| reorder two messages across the guarantee boundary | ordering assumptions |
| redeliver before the visibility timeout expires | concurrent processing of one message |
| fail the acknowledgement or commit | duplicate after "success" |
| crash between the database write and the publish | outbox and at-least-once publish |
| deliver an undecodable payload | poison-message path, dead-letter queue |

Seed the choice of duplicate, reorder and delay, and log the seed (`randomness.md`).

## When the Real Broker Wins

Use the broker in a container for the adapter tests and the contract suite's real run: serialisation, headers, partition assignment, consumer-group rebalance, transaction settings such as `isolation.level`. Network faults between client and broker: Toxiproxy (`http.md`). Delivery semantics over all interleavings: a model with a nondeterministic `Redeliver` action (`formal-verification`, [`references/infra/queue.md`](../../../formal-verification/references/infra/queue.md), sections The Environment Does Everything the Guarantee Allows and The Outbox).
