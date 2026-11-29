# Modelling a Queue Honestly

Read this before you put a message broker, an outbox or a consumer into a design model or a property test.

## The Environment Does Everything the Guarantee Allows

Do not model broker internals (replication, leader epochs). Model what the documented guarantee permits, as nondeterministic actions the checker may take at any time:

| Action | Why it must be in the model |
|---|---|
| `Redeliver(m)` | at-least-once: a message stays in flight until its ack arrives; a consumer crash between side effect and ack causes a second delivery |
| `Reorder` | a queue as a set (bag), not a sequence, unless the broker guarantees order for that key and you partition by it |
| `Crash` of producer or consumer | between any two steps that are not in one transaction |
| `DeadLetter(m)` | after N failed attempts, if the broker has a DLQ |

"Exactly once" is almost always at-least-once plus deduplication or idempotence, and holds only inside one system. Jepsen's Bufstream analysis found aborted reads and torn transactions "due to process pauses in Kafka as well" and opened KAFKA-17754: "The Kafka transaction protocol is fundamentally broken and must be revised" (https://jepsen.io/analyses/bufstream-0.1.0, 2024-11-12, checked 2026-11-27).

## Example: Idempotent Consumer, TLA+

```tla
---- MODULE Queue ----
EXTENDS Naturals, FiniteSets
CONSTANTS Msgs, Dedup             \* Dedup = TRUE: consumer records processed ids
VARIABLES inflight, processed, effects
vars == <<inflight, processed, effects>>

Init == inflight = Msgs /\ processed = {} /\ effects = 0

\* Side effect and the processed record commit in one DB transaction (ledger row!).
Process(m) ==
    /\ m \in inflight
    /\ IF Dedup /\ m \in processed
         THEN UNCHANGED <<processed, effects>>
         ELSE /\ processed' = processed \cup {m}
              /\ effects' = effects + 1
    /\ UNCHANGED inflight

Ack(m) ==                         \* may never happen for a given delivery: crash
    /\ m \in inflight /\ m \in processed
    /\ inflight' = inflight \ {m}
    /\ UNCHANGED <<processed, effects>>

Next == \E m \in Msgs : Process(m) \/ Ack(m)
Spec == Init /\ [][Next]_vars
        /\ \A m \in Msgs : WF_vars(Process(m)) /\ WF_vars(Ack(m))

Bound == effects <= 3                                  \* state constraint, keeps TLC finite
EffectOncePerMsg == effects = Cardinality(processed)   \* safety
AllAcked == <>(inflight = {})                          \* liveness
====
```

Save the module as `Queue.tla`. Redelivery is implicit: until `Ack(m)` runs, `m` stays in `inflight` and `Process(m)` stays enabled. Config `Queue.cfg`:

```text
CONSTANTS Msgs = {m1, m2}
  Dedup = FALSE
SPECIFICATION Spec
INVARIANT EffectOncePerMsg
PROPERTY AllAcked
CONSTRAINT Bound
CHECK_DEADLOCK FALSE
```

Measured with TLC 2.18 (`tlaplus18`) on 2026-11-27:

| Variant | Result | Exit |
|---|---|---|
| `Dedup = FALSE` | `Invariant EffectOncePerMsg is violated`: `m1` processed twice, `effects = 2` | 12 |
| `Dedup = TRUE`, fairness on both actions | no error, 9 distinct states | 0 |
| `Dedup = TRUE`, fairness only on `Ack` | `Temporal properties were violated`, trace ends in `Stuttering`: `m2` is never processed | 13 |
| `Dedup = TRUE`, no fairness | temporal violation | 13 |

`WF_vars(A)` is weak fairness: if `A` stays enabled, it eventually happens; `Stuttering` means the trace ends with the system doing nothing forever. The third row is the lesson on liveness: "every message is eventually handled" needs the assumption that a consumer that can run eventually runs. That fairness is a ledger row, checked by monitoring consumer lag, not by the model.

The comment on `Process` is the other row: the dedup record and the side effect must commit atomically. If they are two writes, model them as two actions with a crash between them, and the invariant fails again.

## The Outbox

Writing the business row and an outbox row in one transaction, then publishing from the outbox, gives at-least-once delivery: a crash after publish and before "mark as sent" publishes again. Model the relay as `Publish(m)` and `MarkSent(m)` as separate actions; the consumer then needs the dedup above.

## Ledger Rows a Queue Model Creates

| Assumption | Check |
|---|---|
| broker redelivers unacked messages, and may reorder | consumer test that delivers each message twice and in swapped order; `../lightweight.md` shows the redelivery rule, add a rule that delivers two pending messages in reverse order |
| producer and broker settings (`acks`, idempotence, consumer `isolation.level`) | read the deployed config; a test that asserts it |
| dedup record and effect commit atomically | test that kills the consumer between the two (fault injection, skill `testable-architecture`) |
| fairness: consumers keep running | lag monitoring |
| model size `Msgs = {m1, m2}` | none: small scope only |

Sources, checked 2026-11-27: https://jepsen.io/analyses/bufstream-0.1.0, https://lamport.azurewebsites.net/tla/high-level-view.html.
