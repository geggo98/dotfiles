# Conformance: Closing the Gap Between Model and Reality

Read this when a ledger row needs a check: does the real database, broker, cache or service behave the way the model or the `extern` contract assumes?

Every tool below checks one link of the chain *assumption → documentation → behaviour in your configuration → your client code*. None checks all of them.

## What Each Tool Sees

| Tool | Checks | Sees | Does not see |
|---|---|---|---|
| Hermitage | one database product and isolation level, by hand-written transaction interleavings | G0, G1a–c, OTV, PMP, P4, G-single, G2-item, G2 per level (glossed in `database.md`) | your schema, your queries, load |
| Elle (Jepsen) | a recorded history of client transactions, by inferring a dependency graph between transactions in the style of Adya's isolation formalism | "every non-predicate anomaly" (README); sound: a reported anomaly is real or something worse exists | predicates: "Our approach ignores predicates and deals only in individual objects"; Elle "is not complete" |
| Porcupine (Go), Knossos (Clojure) | linearizability of a single-object history against a sequential model | lost or reordered operations on one key, one lock, one register | multi-key transactions |
| Jepsen analyses | published fault-injection studies per product and version | what broke in that version and configuration | your version, unless you rerun |
| Stateful property tests (jqwik, Hypothesis, fast-check, proptest-state-machine) | your code against an executable model, over random operation sequences | functional divergence, including injected faults you generate | interleavings you do not schedule |
| Trace validation (TLC) | logs of the real system against the TLA+ spec | whether each observed behaviour is allowed by the spec | behaviours that did not occur in the logs |
| Deterministic simulation (FoundationDB, TigerBeetle VOPR) | the whole system under injected faults, replayable by seed | rare interleavings and faults, at scale | anything outside the simulated environment |

Sources, checked 2026-11-27: https://github.com/ept/hermitage; https://github.com/jepsen-io/elle and https://arxiv.org/abs/2003.10554 (Elle paper, Kingsbury and Alvaro, VLDB 2020); https://github.com/anishathalye/porcupine (last commit 2026-09-21); https://github.com/jepsen-io/knossos (last commit 2026-11-24).

## Details Worth Knowing

- **Elle versus Knossos on size.** The Elle paper reports that Knossos "often timed out or ran out of memory after a few hundred transactions", while Elle "was able to check histories of hundreds of thousands of transactions in tens of seconds". Use Elle for transactional histories, Porcupine or Knossos for one key.
- **Porcupine** "takes a sequential specification as executable Go code" and writes an HTML visualisation of the history (README, `pkg.go.dev`).
- **Jepsen findings as ledger evidence.** NATS 2.12.1: "By default, NATS only flushes data to disk every two minutes, but acknowledges operations immediately"; simulated power failures lost "131,418 out of 930,005 messages" (https://jepsen.io/analyses/nats-2.12.1, 2025-12-08). Kafka transactions: KAFKA-17754 (`queue.md`). A finding applies to its version; cite the version with it.
- **Trace validation** (Cirstea, Kuppe, Loillier, Merz, SEFM 2024, https://arxiv.org/abs/2404.16075) was shown with an instrumentation API for Java programs; https://github.com/etcd-io/raft keeps a working setup in `tla/`. It pays off when the implementation already logs structured events at the spec's level of abstraction. AWS PObserve does the same for P specifications against service logs (https://p-org.github.io/P/advanced/pobserve/pobserve/).
- **Deterministic simulation.** FoundationDB: "Simulation is able to conduct a deterministic simulation of an entire FoundationDB cluster within a single-threaded process" (https://apple.github.io/foundationdb/testing.html). TigerBeetle's simulator, the VOPR, runs "an entire cluster, running real code" in the VOPR under "network, storage and process faults, at 1000x speed" (https://docs.tigerbeetle.com/concepts/safety/). Both require that the code reaches time, network, disk and randomness only through injectable interfaces; skill `testable-architecture` covers that design.

Stateful property test docs, checked 2026-11-27: jqwik 1.10.2 `ActionChain` (still marked experimental), https://jqwik.net/docs/current/user-guide.html, section "Stateful Testing"; Hypothesis `RuleBasedStateMachine`, https://hypothesis.readthedocs.io/en/latest/stateful.html; fast-check `modelRun`, https://fast-check.dev/docs/advanced/model-based-testing/; Rust `proptest-state-machine` 0.9.0, https://docs.rs/proptest-state-machine/latest/proptest_state_machine/. A runnable Hypothesis example is in `../lightweight.md`.

## Choosing the Check for a Ledger Row

| Ledger row says | Cheapest check |
|---|---|
| the DB runs isolation level X and prevents anomaly Y | read the deployed setting; one Hermitage case for Y against your version |
| a conditional update or constraint holds under concurrency | stateful property test against the real engine in a container, with parallel sessions forced by a barrier |
| the broker redelivers and reorders | consumer test that delivers each message twice and in swapped order |
| a key in the cache is linearizable | record a concurrent history, check it with Porcupine |
| the running system follows the design model | trace validation on structured logs, in CI on test runs |
| the whole system survives faults | deterministic simulation; a large investment, worth it for storage and consensus code |

A row whose check you cannot build stays in the report as "unchecked", with the reason.
