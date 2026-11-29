# Rust

Read this for Rust idioms and tools behind the general rules. Versions checked on crates.io on 2026-11-27.

- **Ports:** traits. Generic parameters (`struct Reservations<S: ReservationStore>`) keep static dispatch; `Box<dyn ReservationStore>` or `Arc<dyn ...>` keeps signatures short. Either way the fake is a struct over a `HashMap` or `BTreeMap` behind a `Mutex`.
- **Mocks:** mockall 0.15.0: `#[automock]` "Automatically generate mock types for structs and traits" (https://docs.rs/mockall/latest/mockall/). Use it only on traits you own.
- **Time:** `tokio::time::pause()` stops Tokio's clock: "If time is paused and the runtime has no work to do, the clock is auto-advanced to the next pending timer." It is "Available on crate features `test-util` and `time` only", and "Pausing time requires the `current_thread` Tokio runtime" (https://docs.rs/tokio/latest/tokio/time/fn.pause.html; tokio 1.54.1). `std::time::Instant::now()` and `SystemTime::now()` are not affected; inject a clock for those.
- **Hidden entropy:** `std::collections::HashMap` is "randomly seeded" (https://doc.rust-lang.org/std/collections/struct.HashMap.html). Iterating over one in the core, or in a dependency, breaks seeded replay; use `BTreeMap` or a fixed hasher where order matters (`../infra/randomness.md`).
- **Simulation:** turmoil 0.7.2 and madsim 0.2.34 (`../simulation.md`). Interleavings in one test: loom and shuttle (`coverage-closure`, `references/seams-and-faults.md`).
- **Real systems:** the `testcontainers` crate 0.28.0.
- **Contract suite:** a generic function `fn check_store<S: ReservationStore>(make: impl Fn() -> S)` that holds the assertions, called from one `#[test]` per implementation; or a macro that expands one `#[test]` per case and implementation, so each case reports on its own.
