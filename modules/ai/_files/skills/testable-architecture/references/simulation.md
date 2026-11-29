# Fault Injection and Deterministic Simulation

Read this when the error handling or recovery of a whole operation needs testing (not one gap), or when you consider running a system under a simulator that controls time, network, disk and scheduling. Sources read on 2026-11-27.

## Fault Injection at the N-th Call

The loop comes from SQLite's OOM and I/O-error tests: fail at call N for N = 1, 2, … until the operation completes, once with "fail once" and once with "fail continuously" from N on (https://www.sqlite.org/testing.html §3.1–3.2, page dated 2026-04-21). The steps for application code, and how each N closes a gap, are in `coverage-closure`, `references/seams-and-faults.md`, section Fail the N-th Call. This file adds what a suite needs beyond one gap.

- **Where the counter sits.** Put the counting wrapper (`coverage-closure`, `references/seams-and-faults.md`, section Example: Counting Wrapper Around a Real Connection) on the port, not on the driver: one wrapper per port (`ReservationStore`, `EventPublisher`, `BlobStore`) covers every operation that uses it. A verified fake with a fault knob is the cheapest wrapper (`contract-tests.md`).
- **The invariant after each N.** SQLite runs `PRAGMA integrity_check` after each I/O error and each crash (§3.2–3.3); after an out-of-memory fault it checks that the error was handled correctly (§3.1). The application equivalent is a function that checks the state the specification promises: no order without its reservation, every committed event in the outbox (a table written in the same transaction as the state change and published afterwards), no file half written. Write it once and call it after every N.
- **Crash between two ports.** Stop the operation after call N and restart it from the stored state, as SQLite's crash tests do with a child process that "randomly crashes somewhere in the middle of a write operation" (§3.3). Typical target: the gap between a database commit and a queue publish.
- **Compound failures.** "tests are run to ensure correct behavior when an I/O error or OOM fault occurs while trying to recover from a prior crash" (§3.4). Run the loop again inside the recovery path.

## Deterministic Simulation Testing (DST)

A simulator runs the whole system in one process, takes time, network, disk and scheduling from a seed, and injects faults. A failing seed replays exactly.

| System | What it controls | What it demands | Source |
|---|---|---|---|
| FoundationDB | "a _deterministic_ simulation of an entire FoundationDB cluster within a single-threaded process" | written in Flow, which "supports both production execution and deterministic simulated execution" | https://apple.github.io/foundationdb/testing.html |
| TigerBeetle VOPR | "the clock, network, and disk operations" are stubbed; drops and reorders packets, partitions the network, corrupts disk reads and writes | "the seed and Git commit hash can be used to replay back the exact simulation and bug"; assertions crash the simulation | https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/internals/vopr.md |
| turmoil 0.7.2 (Rust) | many hosts in one thread; latency, drops, partitions, crashes, torn writes, manual or seeded | use `turmoil::net` in place of `tokio::net`, and `turmoil::fs::shim` (feature `unstable-fs`) in place of `std::fs` and `tokio::fs`. The separate crates `turmoil-net` and `turmoil-fs` (0.1.0, published 2026-05-04 and 2026-10-19, after 0.7.2) are not dependencies of 0.7.2 | https://github.com/tokio-rs/turmoil, https://crates.io/crates/turmoil/0.7.2 |
| madsim 0.2.34 (Rust) | a Tokio-like runtime under `RUSTFLAGS="--cfg madsim"` | replace tokio, tonic, etcd-client, rdkafka, aws-sdk-s3 with madsim versions; patched `getrandom` and `quanta` | https://github.com/madsim-rs/madsim |
| Antithesis (commercial) | a hypervisor "which emulates a deterministic computer", so any binary runs inside | external dependencies must still be "mocked or otherwise plugged to ensure determinism" | https://antithesis.com/blog/deterministic_hypervisor/, https://antithesis.com/docs/resources/deterministic_simulation_testing/ |

Versions checked on crates.io, 2026-11-27. madsim's last crates.io release is from 2025-10-11. turmoil row checked on 2026-11-28 against the crates.io API (versions and dependency list of 0.7.2) and the 0.7.2 source (`src/lib.rs`: `pub mod net` always, `pub mod fs` only under `unstable-fs`).

### What DST Demands of the Code

Synthesised from the sources above and from Joshi's article on DST (https://martinfowler.com/articles/deterministic-simulation-testing.html, 2026-11-17), which lists six coding rules: "No system clock calls", "No unseeded randomness", "No threads or standard futures", "No direct network or disk I/O", "No iteration over unordered collections", "No cross-thread callbacks across the seam".

1. Network, file system, clock and random source are ports, and they are the only way out of the core.
2. Execution is single-threaded or cooperative, and the seed drives the scheduler. Joshi uses a `tick()` loop: "Every process, in both testing and production, runs on a single thread."
3. The deterministic side never blocks. Production adapters behind the seam may use threads if they hand results back to the loop.
4. Neither the core nor its libraries make direct system calls, start threads or use a global random source. One library that reads the system clock breaks replay.
5. Dense invariant assertions are the oracle; the simulator only finds a state, the assertions decide whether it is wrong.
6. Choose the boundary: messages (simpler, misses encoding bugs) or bytes (finds framing bugs, needs a sans-I/O protocol layer, `patterns.md`).
7. Adopting DST changes production code and the build: new ports, a `--cfg madsim` build with swapped crates, turmoil's replacements for `tokio::net` and `std::fs`. Propose it as a design change and do it only after the user approves (`../SKILL.md`, the approval paragraph in Decide First). Keep the simulation cfg and the swapped crates out of the release build. That keeps it within the exception for a simulation build in `testing`, section Never Bend the Test to the Code, whose conditions are in `testing`, `references/test-only-code.md`.

Rationale: every source of nondeterminism that bypasses the ports turns a replayable seed into a flaky test. Limit: these rules cost the most in an existing system; the Antithesis docs note that swappable components are often impractical for systems already in production. For one critical component, a fake-based simulation of that component alone is cheaper than whole-system DST.

### JVM, Python, JavaScript, Go

- **JVM:** no mature open-source DST runtime was found in a web search on 2026-11-27. Two young projects exist, both checked on GitHub on 2026-11-27: OpenDST 0.1.1 (Apache-2.0, Java 25 or later; rewrites bytecode and schedules virtual threads; its README lists file I/O as a known gap and thread subclassing as experimental, https://github.com/pingidentity/opendst) and TickLoom 0.1.0-alpha.7 (a framework you build the system on, by the author of the article above, https://github.com/unmeshjoshi/tickloom). Fray and Lincheck control thread interleavings inside one test, not the clock, network and disk of a system (`coverage-closure`, `references/seams-and-faults.md`).
- **Go:** `testing/synctest` gives a fake clock and deterministic blocking inside a bubble (the goroutines that `synctest.Test` starts, `lang/go.md`) but does not explore interleavings, and its docs say "Avoid using the network. Use a fake network implementation as needed" (https://pkg.go.dev/testing/synctest).
- **Python, JavaScript/TypeScript:** no DST runtime is known to this skill; none was searched for specifically (unverified). Build a simulation from verified fakes, a seeded scheduler and an invariant check, or run the binary under Antithesis.
