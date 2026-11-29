# Database: What a Fake Must Model

Read this when you write or review a fake repository or store, or decide whether a test needs the real database engine. Sources read on 2026-11-27.

## Model These, or Use the Real Engine

- **The isolation level you actually configure.** PostgreSQL: "_Read Committed_ is the default isolation level in PostgreSQL" (https://www.postgresql.org/docs/current/transaction-iso.html, version 19 docs). A fake that behaves as if every transaction ran alone hides lost updates and write skew that Read Committed allows. Read the level from the deployed configuration, not from the code's intent.
- **Same name, different behaviour.** Hermitage is "an attempt to nail down precisely what different database systems actually mean with their isolation levels"; its table maps PostgreSQL's "repeatable read" to snapshot isolation and MySQL/InnoDB's to a weaker level (https://github.com/ept/hermitage). A fake modelled on one product's docs is wrong for another.
- **Serialization failures and the retry.** At Repeatable Read and Serializable, "applications using this level must be prepared to retry transactions due to serialization failures", which "always return with an SQLSTATE value of '40001'" (PostgreSQL page above). The fake needs a knob that raises the same error class, so the retry path runs.
- **Constraint violations.** Unique, foreign-key, NOT NULL and CHECK violations must fail in the fake as in the engine. The example in Software Engineering at Google, chapter 13: a save with an existing ID must fail in the fake because it fails in the real system (https://abseil.io/resources/swe-book/html/ch13.html). The run example in `../contract-tests.md` shows a fake without the uniqueness rule being caught.
- **What the port promises about atomicity.** If a port operation that changes several rows claims all-or-nothing, the fake must undo a half-done change when it raises.

Leave out what the port does not promise (query plans, lock wait order). The core must not depend on it.

## Fault Knobs on the Fake

| Knob | Exercises |
|---|---|
| fail call N with the driver's "locked"/"busy" error | retry and back-off |
| raise a serialization failure (`40001`) on commit | transaction retry |
| raise a unique violation on insert | idempotency, "already exists" paths |
| lose the connection after the write, before the reply | "did my write happen?" handling |

The loop that raises N from 1 upward is in `coverage-closure`, `references/seams-and-faults.md`, section Fail the N-th Call.

## When the Real Engine Wins

Use the production engine and version in a container (Testcontainers) for: the adapter's narrow integration tests; the contract suite's real run; dialect-specific SQL, JSON columns, locking, isolation anomalies and migrations. An in-memory engine of another product (H2 standing in for PostgreSQL) passes tests that fail in production; the `testing` skill already requires the same engine and version.

For isolation behaviour, a test with two connections and a forced order (begin A, begin B, write A, write B, commit both) against the real engine shows what the level allows. For a proof over all orders, model the level as a parameter (`formal-verification`, [`references/infra/database.md`](../../../formal-verification/references/infra/database.md), section The Isolation Level Is a Parameter).
