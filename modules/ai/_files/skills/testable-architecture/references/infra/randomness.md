# Randomness: What a Fake Must Model

Read this when code draws random numbers, generates IDs, shuffles, samples, or adds jitter, or when a test is flaky and you suspect hidden entropy. Sources read on 2026-11-27.

## Model These

- **A seeded source, passed in.** The core takes a random generator (or an ID generator) as a port, never a global one. ZIO's `TestRandom` shows the effect: "We can provide seed number to the TestRandom, and then we can have an exact expectation of the random function results" (https://zio.dev/reference/test/why-zio-test).
- **The seed in the log.** Every run prints its seed; a failure is replayed with that seed. The `testing` skill requires this for property-based tests and fuzzing; it holds for every seeded fake (queue reordering, cache eviction, simulated faults).
- **Hidden entropy.** Randomness that does not come through the port breaks replay: hash-map iteration order (Rust's `HashMap`: "The algorithm is randomly seeded", https://doc.rust-lang.org/std/collections/struct.HashMap.html; Python seeds the hashes of `str` and `bytes` randomly per process unless `PYTHONHASHSEED` is set, https://docs.python.org/3/using/cmdline.html#envvar-PYTHONHASHSEED), UUID generation inside a library, thread scheduling, the system clock used as a seed. Joshi's rule list for deterministic simulation includes "No iteration over unordered collections" next to "No unseeded randomness" (https://martinfowler.com/articles/deterministic-simulation-testing.html, 2026-11-17).
- **Values a fuzzer can drive.** If the port returns bytes or integers, a fuzz harness can replace it and steer the "random" choices towards new branches (`guided-fuzzing`).

## Oracle Caution

A seed fixes the input, not the expected result. Do not record what the code produced under seed 42 and assert it later; that is a snapshot. Assert the property the requirement states: the ID is unique, the jitter stays within the bound the design names, the shuffle is a permutation.

## Fault and Edge Knobs

| Knob | Exercises |
|---|---|
| return the minimum and the maximum of the range | boundary handling |
| return the same value twice | collision handling for generated IDs |
| replay a logged sequence | reproduction of a failure |
