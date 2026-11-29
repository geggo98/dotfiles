---
name: testable-architecture
description: "Decide how to separate logic from a database, queue, cache, HTTP API, clock, file system or random source for tests, fuzzing, coverage and model checking, and what a fake of that infrastructure must model to stay honest. Covers ports and adapters, functional core, imperative shell, sans-I/O (bytes in, events out, no I/O), Nullables (an off switch for infrastructure in production code; only with the user's approval) and effect systems; the order of doubles; contract tests for the fake and the real adapter; fault injection; deterministic simulation; seams in legacy code. Use before testing, fuzzing or modelling code that touches infrastructure. Triggers: test double, fake, mock, Testcontainers, port, hexagonal, inject the clock, contract test, verified fake, deterministic simulation, seam, legacy code. Not for closing one coverage gap: use `coverage-closure`. Not for what makes a test trustworthy: use `testing`. Not for a design model (TLA+, Alloy, P, SMT) or its environment model: use `formal-verification`."
---

# Testable Architecture

Code that touches infrastructure can only be tested, fuzzed or model-checked once its decisions are separate from its I/O.
This skill decides where that separation goes and what the stand-in for the infrastructure must model.
It applies to every test built on the separation, whichever skill asked for it: `coverage-closure` (a gap reached only when a dependency fails, or only under one thread interleaving, needs a seam; its classes B and E), `guided-fuzzing` (a harness needs a pure entry point), `formal-verification` (a model sits behind a port; it owns the environment models, this skill owns the fakes: [`references/infra/`](../formal-verification/references/infra/), and [`references/lightweight.md`](../formal-verification/references/lightweight.md) for a fake used as an executable model).
All sources quoted in this skill were read on 2026-11-27.

## Decide First: Abstract Only at the Process Boundary

Put a port only where the code leaves the process (database, queue, cache, network, clock, file system, random source), and only where a test needs to control it.
Do not wrap every class.

- Origin: over-abstraction is a known pitfall. DHH calls it "test-induced design damage": "Code that is warped out of shape solely to accomodate [sic] testing objectives" (https://dhh.dk/2014/test-induced-design-damage.html, 2014-04-29). This is his opinion, debated in https://martinfowler.com/articles/is-tdd-dead.
- Rationale: inside the process, the real collaborator is fast and deterministic, so a double adds indirection and buys nothing. At the boundary the real thing is slow, shared or nondeterministic, and that is where control pays.
- Limit: an existing seam (a parameter, a factory, a DI binding) is always cheaper than a new port; look for it first (`coverage-closure`, `references/seams-and-faults.md`). In code with no seam at all, start with `references/legacy-seams.md`.

**A seam in application code is a separate step that needs the user's approval**, whichever skill sent you here: `coverage-closure` for a class B or E gap ([`SKILL.md`](../coverage-closure/SKILL.md), section Rules), `guided-fuzzing` for a harness entry point that needs a code change ([`SKILL.md`](../guided-fuzzing/SKILL.md), section Fuzz Blockers, and [`references/blockers-and-plateaus.md`](../guided-fuzzing/references/blockers-and-plateaus.md)). The same holds for adopting deterministic simulation (`references/simulation.md`). Rationale: a change that adds a seam and a test together hides any change in behaviour. Limit: where no one can be asked, do not add the seam; leave the gap open and report the seam as a proposal with its diff.

## Default Structure

1. **A pure core** takes values and returns values: a decision, a new state, or a list of commands for the shell to carry out. It reads no clock, no file and no global random source.
   Bernhardt: testing the functional pieces "often naturally allows isolated testing with no test doubles" (https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell).
2. **A thin shell** reads, calls the core, and writes. Seemann calls this the impureim sandwich (impure, pure, impure). He finds it "conspicuously often possible", and he adds: "I never claimed that you can _always_ do this" (https://blog.ploeh.dk/2020/03/02/impureim-sandwich).
3. **Ports belong to the application.** The interface is named in the application's terms (`ReservationStore.add`), not in the driver's (`execute(sql)`). Origin: "Mock Roles, not Objects" (OOPSLA 2004), quoted in `references/test-doubles.md`, section Mock Only Types You Own.
4. **One adapter per infrastructure** implements the port against the real thing. It holds the driver code and almost no decisions, so its own tests are narrow integration tests against the real system.

The core is the target for property-based tests, fuzzing and proofs. The adapter is the target for contract tests. The shell has few branches; cover it with a small number of end-to-end tests.
Patterns in detail, with their testing consequences: `references/patterns.md`.
**Nullables** (Shore: production code with an off switch for its infrastructure) put test support into production code, which `testing` forbids except for named exceptions. Use one only when the user approved that design; Shore states the trade-off himself ("do you want that in your production code?", https://www.jamesshore.com/v2/projects/nullables/testing-without-mocks).

## Which Double: Real, Then Fake, Then Mock

Origin of the order: Software Engineering at Google, chapter 13 (quoted in `references/test-doubles.md`). This section owns the order; `testing`, section Never Bend the Test to the Code, links here. It adds what makes a fake verified (the contract suite in the next section) and when a mock is allowed.

1. **Real infrastructure**, same engine and version as production (for example in a container, Testcontainers), for adapter tests and the infrastructure's own semantics: SQL dialect, locking, isolation, the broker's delivery rules.
2. **The real dependency behind a recording wrapper** when it cannot be made to fail on cue otherwise: the wrapper passes every call through, only counts calls or releases a lock on cue, and never changes a result. Rules and example: `references/test-doubles.md`, section Recording Wrapper Around the Real Dependency.
3. **A verified fake** (passes the same contract tests as the real adapter) for core logic: the core's tests, property-based tests, fuzzing and simulation, where thousands of runs per second matter.
4. **A mock (or spy) only on a port you own**, never on a third-party type, and never assert on the mock's own canned behaviour. Use it for a fault the fake cannot produce yet, or to assert an interaction that the specification itself states (a call count or an order, for example "retries exactly once"), and for no other interaction.

Taxonomy, "don't mock what you don't own", Pact and record/replay: `references/test-doubles.md`.

## A Fake Is Honest Only With a Contract Suite

Rule: every fake runs one shared contract suite, and the same suite runs against the real adapter.

- Origin: Software Engineering at Google, chapter 13: "a fake should return the same output and perform the same state changes of its corresponding real implementation"; the Google Testing Blog adds that a fake "needs its own tests to ensure that it conforms to the behavior of the real implementation" (https://testing.googleblog.com/2024/02/increase-test-fidelity-by-avoiding-mocks.html).
- Rationale: a fake without that suite drifts towards the happy path. An in-memory store without the uniqueness check passes every test of the core, and the duplicate-key branch is never reached.
- Limit: the suite checks the contract that the port documents, not every behaviour of the real system. What the port does not promise, the fake need not model, and the core must not rely on.

Minimal pattern: one abstract test class whose fixture is the store; one subclass per implementation. The run against the real adapter may be slower; run it on every change to the adapter or the fake, and nightly.
A complete, run example with a fake that the suite catches: `references/contract-tests.md`.

## Every Test on These Seams Names Its Oracle and Its Contribution

A seam controls what the code sees but never supplies the expected result; the oracle source and the contribution note follow `coverage-closure`, section Two Notes on Every Test (rule set by the user on 2026-11-27).

## Routing

| If you need … | Load |
|---|---|
| hexagonal, functional core, sans-I/O (bytes in, events out, no I/O of its own), Nullables (only with the user's approval, see Default Structure), effect systems, clean/onion | `references/patterns.md` |
| test-double kinds, "mock only types you own", Pact, record/replay | `references/test-doubles.md` |
| the contract-test pattern, run example | `references/contract-tests.md` |
| what a fake must model: database, queue, cache, HTTP, clock, file system, randomness | `references/infra/database.md`, `queue.md`, `cache.md`, `http.md`, `clock.md`, `filesystem.md`, `randomness.md` |
| fault injection beyond one gap, deterministic simulation | `references/simulation.md` |
| a seam in code that has none; characterisation tests | `references/legacy-seams.md` |
| Java, Kotlin, Scala, Clojure | `references/lang/java.md`, `kotlin.md`, `scala.md`, `clojure.md` |
| JavaScript/TypeScript, Python, Rust, Go | `references/lang/javascript-typescript.md`, `python.md`, `rust.md`, `go.md` |
| the smallest seam for one gap, an N-th-call failure, a forced interleaving | `coverage-closure`, `references/seams-and-faults.md` |
| threads, semaphores, locks in one process (queued, fair, timeouts); CPU count, properties, `@Value` | `references/concurrency-and-environment.md` |
| a model of the infrastructure; checking it against the real system | `formal-verification`: [`references/infra/`](../formal-verification/references/infra/); [`conformance.md`](../formal-verification/references/infra/conformance.md) |
| a fuzz harness on the core | `guided-fuzzing`: [`references/harness-design.md`](../guided-fuzzing/references/harness-design.md) |
| mutation testing, test data, determinism | skill `testing` |
