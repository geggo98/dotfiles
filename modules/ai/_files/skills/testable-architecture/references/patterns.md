# Patterns That Separate Logic From I/O

Read this when you choose how to restructure code so that its decisions can be tested without the infrastructure, or when you meet one of these patterns in a code base and need to know where its seams are. All sources were read on 2026-11-27.

## Ports and Adapters (Hexagonal Architecture)

Cockburn (2005) states the intent: "Allow an application to equally be driven by users, programs, automated test or batch scripts, and to be developed and tested in isolation from its eventual run-time devices and databases." The data side can run "using an in-memory oracle, or _mock_, database replacement" (https://alistair.cockburn.us/hexagonal-architecture/).

Testing consequence: a driving adapter calls into the application (a UI, an API endpoint), and the test suite is one more of them. A driven port is what the application calls out to (database, queue, clock); each one is a seam where a fake goes. Every port needs a contract suite (`contract-tests.md`).

## Functional Core, Imperative Shell

Bernhardt: pass simple values across component boundaries; a pure core decides, a thin shell does the I/O. Testing the core "often naturally allows isolated testing with no test doubles", and the result is "an imperative shell with few conditionals" (https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell; talk: https://www.destroyallsoftware.com/talks/boundaries).

Testing consequence: the core is the place for property-based tests, fuzzing and proofs. The shell has so few branches that a few end-to-end tests cover it.

## Impureim Sandwich and Dependency Rejection

Seemann: "Dependencies are, by nature, impure", and "Pure functions can't _depend_ on impure functions" (https://blog.ploeh.dk/2017/02/02/dependency-rejection). So the program reads impurely, calls pure functions, then writes impurely: the impureim sandwich (https://blog.ploeh.dk/2020/03/02/impureim-sandwich). The stricter Recawr variant names the layers Read, Calculate, Write (https://blog.ploeh.dk/2025/01/13/recawr-sandwich).

Seemann's own limits: he finds the sandwich "conspicuously often possible", and writes "I never claimed that you can _always_ do this." For a create-if-missing workflow that seems to need a second read after the first, he reads both values up front and keeps the sandwich (https://blog.ploeh.dk/2022/02/14/a-conditional-sandwich-example).

Testing consequence: when the core needs data that depends on an earlier decision, either return a command ("load X, then call me again") or accept a port in the core and fake it. Do not force the sandwich.

## Sans-I/O

A sans-I/O protocol implementation "contains no code that does any form of network I/O or any form of asynchronous flow control" (https://sans-io.readthedocs.io/how-to-sans-io.html). It takes bytes in and gives events out.

Testing consequence: tests "simply shove sequences of bytes in", and "there is no risk of non-determinism in the tests" (same page). Bytes in is exactly the entry point a fuzz harness needs (`guided-fuzzing`). Use it for parsers, wire protocols and state machines driven by messages.

## Nullables (Testing Without Mocks)

Shore: Nullables are "production code with an 'off' switch". A `createNull()` factory turns external communication off; the supporting patterns are Embedded Stub, Configurable Responses and Output Tracking, and infrastructure wrappers get Narrow Integration Tests (https://www.jamesshore.com/v2/projects/nullables/testing-without-mocks, 2023-02-16).

Shore's stated trade-off: "The patterns require you to modify your production code, particularly for infrastructure classes", and the question is "do you want that in your production code?"

Testing consequence: fast tests that run the real collaborators of a class, with only the outermost infrastructure switched off, and no mock library. This conflicts with the `testing` rule "Add no test-only hooks or flags to production code". Use a Nullable only when the user approved that design (`../SKILL.md`, section Default Structure).

## Effect Systems

The effect runtime is the port: time, randomness and services come from the environment, and a test supplies a different environment.

| Library | Test support | Source |
|---|---|---|
| ZIO 2.1 (Scala) | test versions of Clock, Console, System and Random; services as `ZLayer` | https://zio.dev/reference/test/why-zio-test |
| Cats Effect 3.7 (Scala) | `TestControl`: virtual time; "everything except for `sleep` is instantaneous" | https://typelevel.org/cats-effect/docs/core/test-runtime |
| Effect 4 (TypeScript) | `TestClock` from `effect/testing`; moves only on `TestClock.adjust` or `setTime` | https://effect.website/docs/v4/testing/testclock |
| Arrow 2 (Kotlin) | typed errors with `Raise`; for virtual time add `kotlinx-coroutines-test` | https://arrow-kt.io/community/blog/2025/11/01/arrow-2-2 |

Versions checked on Maven Central and npm, 2026-11-27.

Testing consequence: virtual time hides cost. Computation takes zero time, so a timeout that real work would hit never fires; keep one test on the real runtime. The Cats Effect page also notes that `TestControl` runs on a single thread and can therefore hide race conditions.

## Clean Architecture and Onion Architecture

Martin (2012) and Palermo (2008) both let source dependencies point only inward. Martin: "source code dependencies can only point inwards"; Palermo: "all coupling is toward the center" (https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html, https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1). They add more named layers than ports and adapters, but the seam sits in the same place.

Testing consequence: the inner layers compile and run without the infrastructure, so the core needs no container. The extra layers are not extra seams; test through the use case, not through each layer.
