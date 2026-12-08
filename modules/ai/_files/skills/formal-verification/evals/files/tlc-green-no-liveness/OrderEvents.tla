---------------------------- MODULE OrderEvents ----------------------------
(* example-orders: at-least-once order events.                              *)
(* A producer publishes order events, a broker redelivers every event that  *)
(* is not acknowledged, and consumers write the effect to the orders table. *)
EXTENDS Naturals

CONSTANTS Consumers, Messages

VARIABLES
    produced,   \* events the producer has published
    inflight,   \* deliveries <<event, consumer>> handed out and not yet acknowledged
    acked,      \* events acknowledged to the broker
    applied     \* event -> number of times its effect was written to the table

vars == <<produced, inflight, acked, applied>>

TypeOK ==
    /\ produced \subseteq Messages
    /\ inflight \subseteq (Messages \X Consumers)
    /\ acked \subseteq produced
    /\ applied \in [Messages -> Nat]

Init ==
    /\ produced = {}
    /\ inflight = {}
    /\ acked = {}
    /\ applied = [m \in Messages |-> 0]

Produce(m) ==
    /\ m \notin produced
    /\ produced' = produced \cup {m}
    /\ UNCHANGED <<inflight, acked, applied>>

\* The broker hands an unacknowledged event to a consumer; redelivery is allowed.
Deliver(m, c) ==
    /\ m \in produced
    /\ m \notin acked
    /\ <<m, c>> \notin inflight
    /\ inflight' = inflight \cup {<<m, c>>}
    /\ UNCHANGED <<produced, acked, applied>>

\* The consumer writes the effect only if the table has no row for the event
\* (idempotency check), then acknowledges.
Consume(m, c) ==
    /\ <<m, c>> \in inflight
    /\ applied' = IF applied[m] = 0 THEN [applied EXCEPT ![m] = 1] ELSE applied
    /\ acked' = acked \cup {m}
    /\ inflight' = inflight \ {<<m, c>>}
    /\ UNCHANGED produced

\* A delivery is lost (consumer crash before the ack, network); the broker may redeliver.
Drop(m, c) ==
    /\ <<m, c>> \in inflight
    /\ inflight' = inflight \ {<<m, c>>}
    /\ UNCHANGED <<produced, acked, applied>>

Next ==
    \/ \E m \in Messages : Produce(m)
    \/ \E m \in Messages, c \in Consumers :
          Deliver(m, c) \/ Consume(m, c) \/ Drop(m, c)

Spec == Init /\ [][Next]_vars

AppliedAtMostOnce == \A m \in Messages : applied[m] <= 1
AckedImpliesApplied == \A m \in acked : applied[m] = 1
=============================================================================
