# Scala

Read this for Scala idioms behind the general rules: effect runtimes as ports, ZIO layers, Cats Effect virtual time. Versions checked on Maven Central on 2026-11-27.

- **ZIO 2.1.27:** services are provided as `ZLayer`s, so a test provides a fake layer instead of the real one. ZIO Test ships "built-in testable versions of all the standard ZIO services (Clock, Console, System, and Random)". `TestClock` moves only when the test adjusts it; `TestRandom` takes a seed, "and then we can have an exact expectation of the random function results" (https://zio.dev/reference/test/why-zio-test).
- **Cats Effect 3.7.1:** `TestControl` (in `cats-effect-testkit`) runs an `IO` on a mock runtime whose clock moves only on `tick`, `advance` or `advanceAndTick`; `executeEmbed` runs to completion in virtual time. Its caveat: "everything except for `sleep` is instantaneous and does not cause time to advance", and it runs on one thread, so it can hide race conditions (https://typelevel.org/cats-effect/docs/core/test-runtime). Use the production runtime by default.
- **Tagless final:** a port as `trait ReservationStore[F[_]]`; the fake is an implementation over `Ref[IO, Map[...]]` or `State`. Write the contract suite once over `F`, and run it with the fake and with the real adapter in `IO`.
- **Plain JVM code:** the Java rules apply (`java.md`): `InstantSource`, Jimfs, Testcontainers. Testcontainers lists Scala among its languages (https://testcontainers.com/).
- **Interleavings:** whether Lincheck or Fray work on Scala bytecode is unverified (`coverage-closure`, `references/seams-and-faults.md`).
