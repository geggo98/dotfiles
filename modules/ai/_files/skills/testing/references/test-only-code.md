# Test-Only Code in Production: The Five Exceptions

Read this when a test seems to need a hook, a flag or a build switch in production code. The rule is in the `testing` skill, section "Never Bend the Test to the Code": add no test-only hooks or flags to production code.

- Origin: part of the `testing` skill since its first version of 2026-11-14. No incident or user request is recorded for it, so the specific origin is unknown.
- Rationale: a hook or flag that only tests use makes the tested build differ from the shipped one. The test then passes on code that never ships, and the shipped code runs untested.
- Limit: the five exceptions below. Each one leaves the behaviour of the shipped build unchanged, and each one changes application code, so each is a separate step that the user approves before it is made. The owner skill sets the exact condition; this list only points to it.

| Exception | Condition | Owner |
|---|---|---|
| a fuzz-build switch, for example one that skips a checksum | absent from the release build; fix the harness first | `guided-fuzzing`, section "Fuzz Blockers" |
| a deterministic-simulation build, for example Rust's `--cfg madsim` with swapped crates, or turmoil's replacements for `tokio::net` and `std::fs` | proposed as a design change; the simulation cfg and the swapped crates stay out of the release build, the same way as a fuzz-build switch | `testable-architecture`, `references/simulation.md`, item 7 |
| a seam: the smallest port through which a test injects a fault (class B or E) | a separate step the user approved, so that no change both raises coverage and alters behaviour | `coverage-closure`, section "Rules", rule "Change tests only" |
| a defensive marker that adds an assertion only in the test build | in the release build the marker returns or falls back exactly as the original code did; a marker that changes release behaviour is a test-only hook | `coverage`, `references/defensive-code.md` |
| a Nullable: production code with an off switch for its outermost infrastructure | used only when the user approved that design | `testable-architecture`, `references/patterns.md` |

Anything else that a test needs in production code is a design question, not a test detail: load `testable-architecture`.
