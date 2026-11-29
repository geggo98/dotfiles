# Harness Design

Read this before you write or change a fuzz harness: which entry point to fuzz, how to give the input structure, how to fuzz stored state, and how to keep the harness deterministic. "Worked example" means the runs in `blockers-and-plateaus.md`, section "Worked Example (2026-11-27)".

## Entry Point

Fuzz a **pure function with bytes or typed values in**: a parser, a decoder, a validator, a state transition. A good entry point:

- needs no network, database, clock or file system (otherwise create a seam first, skill `testable-architecture`);
- runs in microseconds, because guidance needs millions of executions (the worked example ran about 0.8 million per second in Atheris and 0.34 million per second in Go);
- rejects bad input with a documented error, so the harness can tell a rejection from a finding.

Rationale: every millisecond of setup divides the number of executions. Limit: a slow entry point (a whole request handler) is still worth fuzzing for crashes, but expect a plateau caused by the budget, not by a blocker.

If a production check exists only in a file-based method (a `read(Path)` that verifies a checksum the stream method skips), add a second target that writes each input to a scratch file in a private directory, and state its lower rate in the report. Run on 2026-11-28 with Jazzer 0.30.0 for 15 s each: 7,656 executions per second through the file target against 557,230 through the stream method of the same class.

If the interesting code sits behind a gate the fuzzer cannot pass (a checksum, a signature), consider a second harness on the **inner function** behind the gate. Keep the outer harness too, so the gate itself stays fuzzed.

## Structure-Aware Input

Raw bytes suit binary formats. For typed input, let the tool build values:

| Tool | Mechanism |
|---|---|
| Atheris | `atheris.FuzzedDataProvider` (`ConsumeBool`, `ConsumeIntInRange`, `ConsumeUnicodeNoSurrogates`) |
| Jazzer | typed `@FuzzTest` parameters with annotations such as `@InRange`, `@NotNull`, `@WithSize` (github.com/CodeIntelligenceTesting/jazzer, docs/mutation-framework.md, read 2026-11-27) |
| Jazzer.js | `FuzzedDataProvider` |
| cargo-fuzz | `#[derive(Arbitrary)]` input types; `fuzz_mutator!` for a custom mutator (rust-fuzz book, "Structure-Aware Fuzzing", read 2026-11-27) |
| `go test -fuzz` | several parameters of primitive types, `string` and `[]byte`; nothing else (go.dev/doc/security/fuzz) |
| HypoFuzz | Hypothesis strategies; the generator rules in `testing` apply |

A harness that **builds a valid frame from typed values** removes length and checksum blockers without changing the code under test. In the worked example, the Go harness `FuzzBuilt(kind byte, payload []byte)` wrote length and CRC itself and reached the integer-decoding loop that the raw-bytes harness never reached (`references/lang/go.md`). It can no longer reach the rejection branches for a bad length or checksum, so keep the raw harness as well.

## Fuzz Stored State with the Input

Many defects need a stored state that the current code would never write: an old cache format, a row from before a constraint, a corrupt file. SQLite's dbsqlfuzz mutates the SQL **and** the database file together (sqlite.org/testing.html, page dated 2026-04-21). Transfer:

- Split the input: the first part is the stored state (a serialised cache entry, a row, a message), the rest is the request. `FuzzedDataProvider.ConsumeBytes(n)` or a typed parameter does the split.
- Load the state through the same decoder production uses, then run the request.
- Take seed inputs for both halves from realistic samples (anonymised, see `testing`).

Rationale: the corrupt-data rules in `testing` list such states; a fuzzer explores combinations a person does not write down. Limit: the decoder must accept the state without a running database; this needs the seam from `testable-architecture`.

## Deterministic Harness

The fuzzer replays an input and expects the same path. A harness that reads the clock, a random source, the environment or global state produces findings that do not reproduce, and guidance learns from noise.

- Inject clock and randomness; draw their values from the input if they matter.
- Reset global state (caches, singletons, registries) at the start of each call.
- No threads in the harness. Concurrency needs a scheduler (`coverage-closure`, class E).
- Keep the harness's own checks cheap; a property that costs more than the target halves the rate.

Origin: the libFuzzer documentation says of the fuzz target: "It must be as deterministic as possible. Non-determinism (e.g. random decisions not based on the input bytes) will make fuzzing inefficient." (llvm.org/docs/LibFuzzer.html, read 2026-11-27). Rationale as above. Limit: a harness that forks a process or uses a server is not deterministic; move it to an integration suite.

## Infrastructure

A harness never talks to a real database, queue, cache or HTTP service: the rate drops by orders of magnitude and the service's state leaks between inputs. Use the in-memory fake or the pure core from `testable-architecture`. Fault injection (the N-th call fails) can be driven by the fuzzer: take N from the input.
