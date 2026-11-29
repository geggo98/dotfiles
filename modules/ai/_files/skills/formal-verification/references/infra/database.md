# Modelling a Database Honestly

Read this before you write a database into a design model or an `extern` contract, and before you assume an isolation level.

## Constraints First

An invariant over one table belongs in the schema: `UNIQUE (seat_id)`, `CHECK (sold <= capacity)`, an `EXCLUDE` constraint for overlapping ranges in PostgreSQL, a foreign key. The database then enforces it for every writer and at every isolation level.
A conditional update makes check and write one statement: `UPDATE stock SET sold = sold + 1 WHERE sold < capacity` and test the affected row count. `../lightweight.md` runs exactly that against SQLite.

Model the database only for rules a constraint cannot hold: across tables with read-then-write logic, across services, across messages.

## The Isolation Level Is a Parameter

Do not model "the database" as linearizable or serializable unless the deployment runs that level. Make the level a constant of the model and check the design under the level you actually run, plus the next stronger one, to see what the upgrade would buy.

- PostgreSQL: "Read Committed is the default isolation level" (https://www.postgresql.org/docs/current/transaction-iso.html, checked 2026-11-27). Read the deployed setting (`SHOW transaction_isolation`) and any per-transaction override in the code.
- Under Read Committed, lost updates and write skew are possible. A model that assumes serializability makes them impossible in the model, not in production.

## What Hermitage Shows

Hermitage (https://github.com/ept/hermitage, last commit 2026-01-23, checked 2026-11-27) runs hand-written test cases per database and level for the anomalies G0, G1a, G1b, G1c, OTV, PMP, P4, G-single, G2-item and G2 (names from Adya's formalism; the README glosses them: G0 write cycles (dirty writes), G1a aborted reads, G1b intermediate reads, G1c circular information flow, OTV observed transaction vanishes, PMP predicate-many-preceders, P4 lost update, G-single read skew, G2-item write skew on disjoint read, G2 write skew on predicate read). Its table classifies:

| Product and level | Hermitage classification |
|---|---|
| PostgreSQL "read committed" (default) | monotonic atomic view (above Read Committed in Bailis et al., "Highly Available Transactions", VLDB 2014, section 5.1.2, https://www.vldb.org/pvldb/vol7/p181-bailis.pdf; in the table, unlike "repeatable read", it allows PMP, P4 and G-single) |
| PostgreSQL "repeatable read" | snapshot isolation (G2-item and G2 possible) |
| PostgreSQL "serializable" | serializable |
| Oracle "serializable" | snapshot isolation |

So a PostgreSQL "repeatable read" must be modelled as snapshot isolation, not as ANSI repeatable read. The table is per version; rerun the relevant cases against your version and configuration and keep them as a test (the ledger check for the row "DB runs level X").

## Reference Specs to Copy

- `ClientCentric.tla` defines isolation levels as checks on an operation log, after Crooks et al. (PODC 2017). It lives in https://github.com/cwi-swat/tla-ci (Soethout et al., ASYDE 2020) and in https://github.com/tlaplus/Examples under `specifications/KeyValueStore/`.
- `KVsnap.tla` in the same directory is a snapshot-isolation key-value store that instantiates it: `CC == INSTANCE ClientCentric WITH Keys <- Key, Values <- TxId \union {NoVal}`.
- Both files extend `Util.tla` from the same directory, which extends `Functions` from the TLA+ CommunityModules (https://github.com/tlaplus/CommunityModules, directory `modules/`), and `Functions.tla` extends `Folds`. `tla2tools.jar` contains neither. Copy `ClientCentric.tla`, `KVsnap.tla`, `Util.tla`, `Functions.tla` and `Folds.tla` next to your model (or put the CommunityModules jar on the classpath instead of the last two; not tried here) and check that they parse. Measured on 2026-11-28 with `tlasany` from `tlaplus18`, files from both repositories' `master`: `nix shell nixpkgs#tlaplus18 -c tlasany KVsnap.tla` exited 255 with `Cannot find source file for module Functions imported in module Util.` until `Functions.tla` and `Folds.tla` were present, then exited 0. They are research artefacts without releases.

## What These Models Cannot See

Crooks' model covers "the traditional transactional/read/write model" over individual keys (paper, section Limitations, https://www.cs.cornell.edu/lorenzo/papers/Crooks17Seeing.pdf). It has no predicate read, so a model built on `ClientCentric.tla` cannot show a phantom. This is an inference from the model; the paper does not name phantoms.
Elle says the same of itself: "Our approach ignores predicates and deals only in individual objects" (`conformance.md`).
If your logic decides on `SELECT count(*) … WHERE …`, model the predicate read yourself (for example as a read of every key that matches) or move the rule into a constraint.

## SQL Query Equivalence

When a refactoring or an ORM change rewrites a query, a checker can compare old and new.
VeriEQL (OOPSLA 2024, https://github.com/VeriEQL/VeriEQL) is SMT-based: it proves or disproves equivalence for relations up to a size bound and returns a counterexample database. A bounded "equivalent" says nothing about larger tables.

SQLSolver (SIGMOD 2024, https://github.com/SJTU-IPADS/SQLSolver) translates the question into linear integer arithmetic with unbounded sums (LIA*, then plain LIA for an SMT solver), so an "equivalent" holds for database instances of every size; its decision procedure "is sound but incomplete". In its evaluation it proved 384 of 400 equivalent pairs (96 %, section 6.2 of https://www.cs.yale.edu/homes/piskac/papers/2024SIGMOD.pdf; the abstract reports a different subset). Both cover SQL fragments: vendor functions often fall outside, and "unsupported" is then the answer, not "different".

## Ledger Rows a Database Model Creates

| Assumption | Check |
|---|---|
| deployed isolation level | read the setting in the deployed config; Hermitage-style test for the anomalies your design relies on |
| a conditional `UPDATE` is atomic | stateful property test against the real engine in a container (`../lightweight.md`) |
| a constraint exists | a test that reads the catalog or tries the violating insert |
| no predicate reads in the decision | code review; otherwise model them |

Sources, checked 2026-11-27: as linked above.
