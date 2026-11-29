# Stateful and Model-Based Property Tests

Read this when the code under test keeps state across calls (a store, a queue consumer, a cache, a state machine) and a property of one call is not enough.

A stateful property test generates a random sequence of operations, applies each one to the system and to a small model, and compares the two after every step. On a failure the tool shrinks the sequence to the shortest one that still fails.

## The Model Is the Oracle

Rule: build the model from the specification, never from the code under test.

- Origin: rule set by the user on 2026-11-27; the rule itself and the list of allowed sources: skill `coverage-closure`, section "Two Notes on Every Test".
- Rationale: a model copied from the implementation shares its defects, so every comparison agrees. A model written from the requirement ("a redelivered message is processed once", "a balance never goes negative") disagrees exactly where the code is wrong.
- Limit: the model need not be fast or complete. A dictionary, a list or a counter is usually enough. It covers only the operations the specification describes; leave the rest out and say so.

Name the source of the model in the test, like any other expected value: a path in the same repository and a section.

## How to Write One

1. **Operations** are the public calls: `add`, `remove`, `deliver`, `redeliver`, `expire`. Each has a precondition on the model state (no `remove` on an empty store).
2. **Postconditions** after each step compare the system's answer with the model's.
3. **Invariants** hold after every step: the size matches, no key appears twice, the balance stays at or above 0.
4. **Faults** can be operations too: a timeout, a duplicate delivery, a failed write. The model says what must hold afterwards.
5. **Seed and shrink.** Log the seed of every run and keep each shrunk failure as a fixed regression test (`testing`, section "Property-Based Testing and Fuzzing").

Run the same test against the fake and the real adapter: then it is also a contract test (skill `testable-architecture`, `references/contract-tests.md`). A verified fake can itself serve as the model for the real adapter, because the contract suite already checks it against the specification.

## Tools

APIs read on 2026-11-27. Versions and release dates: [tools.md](tools.md), section "Property-Based Testing".

| Language | Tool and API | Notes |
|---|---|---|
| Python | Hypothesis `RuleBasedStateMachine` (`@rule`, `@precondition`, `@invariant`, `Bundle`) | <https://hypothesis.readthedocs.io/en/latest/stateful.html> |
| Java, Kotlin | jqwik `ActionChain` | still marked experimental; <https://jqwik.net/docs/current/user-guide.html>, section "Stateful Testing" |
| Scala | ScalaCheck `org.scalacheck.commands.Commands` (`newSut`, `genCommand`, `property`) | with `property(threadCount = n)`, n > 1, it runs commands in parallel and passes if some interleaving's end state satisfies the last postcondition (doc comment in `Commands.scala`); <https://github.com/typelevel/scalacheck/blob/main/doc/UserGuide.md> |
| JavaScript, TypeScript | fast-check `fc.commands` with `fc.modelRun` (`fc.asyncModelRun` for async) | <https://fast-check.dev/docs/advanced/model-based-testing/> |
| Rust | `proptest-state-machine` (`ReferenceStateMachine`, `StateMachineTest`) | on top of proptest; <https://docs.rs/proptest-state-machine/latest/proptest_state_machine/> |
| Go | `pgregory.net/rapid`: `t.Repeat` with an action map, or `rapid.StateMachineActions` | maintained (<https://github.com/flyingmutant/rapid>); <https://pkg.go.dev/pgregory.net/rapid> |
| Clojure | none found: the `clojure.test.check` README names no stateful API | generate a vector of operations and fold it over system and model; the library `stateful-check` (<https://github.com/czan/stateful-check>, last push 2026-09-02) exists, not evaluated |

Not run here: the per-tool APIs above were read in their documentation or source, not executed. A runnable Hypothesis example (an idempotent consumer against SQLite, with the shrunk two-step counterexample) is in skill `formal-verification`, `references/lightweight.md`.

## Limits

- **Interleavings.** Most of these tools run one operation at a time. They find functional divergence, not races. For races use a deterministic scheduler (skill `coverage-closure`, `references/seams-and-faults.md`) or ScalaCheck's parallel mode.
- **Not a proof.** The test samples sequences up to a length. A model checker explores all of them up to a bound (skill `formal-verification`, which treats stateful property tests as its lightest rung).
- **Real engine for semantics.** A model of a database does not show the engine's locking or isolation; run the stateful test against the production engine in a container for that (`testing`, section "Never Bend the Test to the Code").
