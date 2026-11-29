# Modelling a Cache Honestly

Read this before you put a cache into a design model, or before you decide that a cache needs no model.

## First Question: Does Correctness Depend on the Cache?

If every decision that matters (a booking, a payment, a permission) reads the database and the cache serves only display reads, the cache needs no model: a stale value costs freshness, not correctness. Record "no decision reads the cache" as a ledger row. Model the cache when a decision reads it.

## Actions the Model Must Allow

| Action | Meaning |
|---|---|
| `Fill` | a reader that missed writes the value it read from the DB, possibly much later |
| `Invalidate` | a writer deletes the key after it updates the DB |
| `Evict` | the cache drops any key at any time (memory pressure, restart, TTL) |
| `Expire` | TTL, driven by an injected clock, not by wall time |

Eviction is always permitted in the model: a correct design must stay correct when any key disappears at any moment. If an invariant fails only after an `Evict`, the design depends on the cache keeping data, which no cache promises.

## The Stale-Set Race

Cache-aside with "write the DB, then delete the key":

1. Reader misses, reads value 0 from the DB.
2. Writer writes 1 to the DB and deletes the key.
3. Reader writes its old 0 into the cache. The cache now holds 0 until eviction or TTL.

Facebook's memcache paper names this a "stale set" and introduces leases: "We introduce a new mechanism we call leases to address two problems: stale sets and thundering herds." The cache hands a token on a miss, "a 64-bit token bound to the specific key the client originally requested", and a delete invalidates it, so the late set is rejected. The paper prefers deletes to updates "because deletes are idempotent" (Nishtala et al., NSDI 2013, sections 2 and 3.2.1, https://www.usenix.org/system/files/conference/nsdi13/nsdi13-final170_update.pdf, checked 2026-11-27).

## Example: Stale Set and Lease, TLA+

```tla
---- MODULE Cache ----
EXTENDS Naturals
CONSTANTS Leases, None
VARIABLES db, cache, rpc, rval, lease, wpc
\* rpc, wpc: program counters of reader and writer; rval: value the reader read;
\* lease: the reader holds a valid lease token
vars == <<db, cache, rpc, rval, lease, wpc>>

Init == db = 0 /\ cache = None /\ rpc = "start" /\ rval = None /\ lease = FALSE /\ wpc = "start"

RMiss    == rpc = "start" /\ cache = None /\ rpc' = "miss" /\ lease' = TRUE
            /\ UNCHANGED <<db, cache, rval, wpc>>
RReadDb  == rpc = "miss" /\ rpc' = "read" /\ rval' = db /\ UNCHANGED <<db, cache, lease, wpc>>
RSet     == rpc = "read" /\ rpc' = "done"
            /\ cache' = (IF Leases /\ ~lease THEN cache ELSE rval)
            /\ UNCHANGED <<db, rval, lease, wpc>>
WWriteDb == wpc = "start" /\ wpc' = "written" /\ db' = db + 1 /\ UNCHANGED <<cache, rpc, rval, lease>>
WDelete  == wpc = "written" /\ wpc' = "done" /\ cache' = None /\ lease' = FALSE
            /\ UNCHANGED <<db, rpc, rval>>
Evict    == cache /= None /\ cache' = None /\ UNCHANGED <<db, rpc, rval, lease, wpc>>

Next == RMiss \/ RReadDb \/ RSet \/ WWriteDb \/ WDelete \/ Evict

\* Once everyone is done, the cache never holds a value the DB no longer has.
NoStaleAfterQuiescence == (rpc \in {"start", "done"} /\ wpc = "done") => cache \in {None, db}
====
```

Save the module as `Cache.tla`. Config `Cache.cfg`: `CONSTANTS Leases = FALSE` and `None = None` (a TLC model value: an opaque constant equal only to itself), `INIT Init`, `NEXT Next`, `INVARIANT NoStaleAfterQuiescence`, `CHECK_DEADLOCK FALSE`.

Measured with TLC 2.18 on 2026-11-27:

- `Leases = FALSE`: `Invariant NoStaleAfterQuiescence is violated`, exit 12. The trace is the race above: `RMiss`, `RReadDb` (reads 0), `WWriteDb` (`db = 1`), `WDelete`, `RSet` (`cache = 0`).
- `Leases = TRUE`: `No error has been found`, 23 distinct states, exit 0.

Keep the parentheses around the `IF` (`../tools/tla-plus.md`, section Limits).

The model has one reader, one writer and one key. A lease that expires by time, or clock skew between cache nodes, is not in it: each is a ledger row or a model extension.

## Staleness Models to Copy

For bounded staleness and session guarantees of replicas and caches, the Azure Cosmos DB TLA+ specifications are a template: https://github.com/Azure/azure-cosmos-tla (last push 2023-12-14) and `specifications/azure-cosmos-tla` in https://github.com/tlaplus/Examples (both checked 2026-11-27 for existence only; check that they parse with your TLC before you copy).

## Ledger Rows a Cache Model Creates

| Assumption | Check |
|---|---|
| the cache supports leases or compare-and-set as modelled | contract test against the real cache in a container |
| no decision reads the cache (if you skipped the model) | code review or architecture test |
| TTL bounds staleness | test with an injected clock (skill `testable-architecture`) |
| one key, one reader, one writer | none: small scope only |
| linearizable single-key operations | Porcupine or Knossos on a recorded history (`conformance.md`) |
