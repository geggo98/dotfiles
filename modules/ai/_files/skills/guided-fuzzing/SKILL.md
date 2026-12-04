---
name: guided-fuzzing
description: "Drive a coverage-guided fuzzer until its coverage stops growing: write the harness, give it seed inputs, run it with a budget, measure corpus coverage, find the fuzz blocker (checksum, magic bytes, length field, deep nesting, state that must exist first), remove it, and run again. Then report the plateau and hand every branch left to `coverage-closure`. Covers harness design, seed inputs and dictionaries, corpus minimising, oracles beyond crashes, triage and regression replay, for Java, Kotlin, Scala, Clojure, JavaScript and TypeScript, Python, Rust and Go. Triggers: fuzzing, fuzz harness, fuzz target, Atheris, Jazzer, Jazzer.js, cargo-fuzz, go test -fuzz, HypoFuzz, corpus coverage, fuzz blocker, fuzzer stuck, fuzz plateau, custom mutator, crash triage. Not for the rules on generators, seeds and shrinking: use `testing`. Not for closing a single gap by hand: use `coverage-closure`."
---

# Guided Fuzzing

A coverage-guided fuzzer keeps each input that reaches new code and mutates it. It stalls at the first condition that mutation rarely satisfies. This skill finds that condition, removes it, and decides when to stop.

The rules on generators, dictionaries, shrinking and fuzzing builds in `testing`, section "Property-Based Testing and Fuzzing", apply.

**Fuzzing secures existing code; it is not the first tool to find logic bugs.** It raises coverage and drives unusual data and call sequences through the code. To find logic bugs, start with `testing`, `references/finding-bugs.md`: an agentic code review, then an informal correctness proof. Origin: the user's decision of 2026-12-04, after the first article in that reference's section "Sources". Rationale: in that article, a large language model (LLM) wrote asserts as the fuzzing oracle. This found 0 of 21 logic bugs blind and 1 informed; the agentic code review found 11 blind. A fuzzing variant with control over seeds and harnesses found 15 of 21 informed, all 15 because the LLM spotted the bug in the source. Limits: the article did not measure what fuzzing adds to coverage and boundaries; that role is the user's decision. A fuzz harness with a property (section "The Oracle") still finds wrong answers.

Two words for "seed": a **seed input** is a file in the starting corpus; the **random seed** fixes the fuzzer's random choices (libFuzzer: `-seed=1`).

**Worked example** means runs made on 2026-11-27 on the frame parser in `coverage-closure`, `references/worked-cases/frames/`, which has a CRC-32 gate, with Atheris 3.0.0 and `go test -fuzz` (Go 1.27.3, port in `references/go-port/`). Numbers: `references/blockers-and-plateaus.md`.

## The Loop

| Step | Do | Measure and record |
|---|---|---|
| 1. Harness | One entry point, bytes or typed values in, no infrastructure (`references/harness-design.md`) | the harness checks a property, not only crashes |
| 2. Seed inputs | Examples from the specification, a dictionary of constants from the code (`references/corpus-and-seeds.md`) | number of seed inputs, their source |
| 3. Run | A random seed, a time limit and a memory limit | executions, wall time, executions of the last new coverage |
| 4. Corpus coverage | Replay the corpus under the coverage tool of `coverage` | line and branch coverage of the target |
| 5. Blockers | List the uncovered branches and the condition in front of each | the condition, in words |
| 6. Remove one | One blocker per run (`references/blockers-and-plateaus.md`) | which fix, and where it lives |
| 7. Run again | Same budget, same random seed, the old corpus as input | coverage before and after |
| 8. Stop | A plateau, or the loop budget is used (The Stopping Rule) | the report below |
| 9. Hand over | Every branch left goes to `coverage-closure` | branch and the reason it is left |

Origin: rule set by the user on 2026-11-27. Rationale: one blocker per run makes each gain attributable to one fix. Limit: two blockers that guard the same branch (magic and CRC) can only show a gain together; remove them in one run and say so.

## The Stopping Rule

A fuzzer cannot show that nothing is left. This skill stops at a **plateau**, when all hold (notes: `references/blockers-and-plateaus.md`):

- The corpus was merged; coverage was measured on the merged corpus in the normal build.
- The last new coverage lies far before the end of the run: state both execution counts.
- A second random seed gives the same coverage (where the tool takes one; `go test -fuzz` does not), or the difference is explained.
- Each uncovered branch has a named blocker that was removed, or a reason why it cannot be.

Origin: worked example; its CRC plateau ended a 60 s run with 38,651,685 executions without new coverage. Rationale: without that window, "stuck" and "too short" look the same. Limit: scale the window to the rate. A plateau is not proof of absence.

It also stops when the **loop budget** is used: blocker removals or total time, agreed with the user before step 3. A hand-over from `coverage-closure` gets a time share of its budget; in a closure budget of gaps, one hand-over is one gap. Report "budget used" and each blocker left. Origin: a trial on 2026-11-28 stopped two of three targets on time, an exit the rule lacked. Rationale: each run had a limit, the loop none.

**Report** each run with the template in `references/blockers-and-plateaus.md`.

## The Oracle

A fuzzer knows that a run crashed, hung or ran out of memory. It does not know that an answer is wrong.

To find wrong answers, give the harness a property: a round trip (`decode(encode(x)) == x`), a differential check against an independent implementation, or an invariant. The expected value comes from a source on the list in `coverage-closure`, section "Two Notes on Every Test", never from the code under test (rule set by the user on 2026-11-27); name it in the harness. The harnesses in `references/lang/` are crash-only; round trips: `lang/python.md`, `go-port/`.

Origin: worked example. With a signedness fault planted in the integer decoder, the crash-only harness ran 17,615,291 inputs without a finding; the round-trip harness failed after 13 (rerun 2026-11-28): the fault returns a wrong value, not an exception.

## Fuzz Blockers

**Comparison feedback** means that the fuzzer records the operands of comparisons and writes the expected value into the next input (libFuzzer: on by default, off with `-use_cmp=0`; `go test -fuzz` has none). Measure before you remove anything: it solved the worked example's CRC.

| Blocker | Usual fix, harness-only first |
|---|---|
| Checksum, CRC, hash, MAC | Custom mutator or harness that repairs it, plus a raw twin target; or fuzz the inner function behind it; last, a switch in the target code (below) |
| Magic bytes, version field | Dictionary entry; seed inputs from the specification |
| Length field | Harness or mutator writes the length; structure-aware input |
| State that must exist first | Fuzz the stored state with the input (`references/harness-design.md`) |
| Deep nesting, large size | Guidance does not help: add explicit worst-case cases (`testing`) and size parameters |
| Computed comparison | Keep comparison feedback on (not in Go); else solve a seed input (`references/corpus-and-seeds.md`) |
| Time, randomness | Inject them (`testable-architecture`) |

**A switch in the target code is application code**: ask the user first, make it a separate step as `coverage-closure` requires, and keep it out of the release build (`testing`, rule on test-only code). Rationale: a harness-only fix leaves the code under test unchanged; a Go build-tag corpus covered 63.2 % in the normal build.

## Resources and Safety

- **Every run, replay and merge has a time limit and a memory limit**: the fuzzer's own flags plus an outer `gtimeout` (GNU `timeout`, g-prefixed on macOS). Without a memory flag (`go test -fuzz`, Jazzer under JUnit), say so in the report; on the JVM always set `-Xmx` (`references/lang/java.md`). Origin: rule set by the user on 2026-11-27. Rationale: a foreground call blocks until the tool's timeout; the outer limit holds when the fuzzer ignores its flag.
- **Run in a scratch copy.** Commit shrunk findings, never the generated corpus, crash files or coverage data. Hand-written seed inputs from the specification may sit beside the harness. Rationale: the corpus changes on every run.
- **Fix the random seed where the tool allows, log it always.** libFuzzer-based tools (Atheris, Jazzer, Jazzer.js, cargo-fuzz): `-seed=N`, not reproducible with `-jobs` or `-workers`. `go test -fuzz` has none: log the Go version, `-parallel` and the starting corpus. Rationale: an unrepeatable run cannot show that a fix helped.
- **Real data from a production system**, corpus files and shrunk findings included, never enters a commit without the user's explicit approval, asked each time (`testing`, section "Test Data"; origin: global rule `third-party-data.md`).

## Findings Become Tests

Every finding is shrunk to a minimal input and becomes a regression test in the fast suite, run on every commit (`testing`, `references/test-suites.md`). Origin: SQLite's fuzzcheck (sqlite.org/testing.html). It carries the two notes of `coverage-closure`, section "Two Notes on Every Test" (rule set by the user on 2026-11-27), and is a regression pin unless it covers something new. On code you were not asked to change, it stays red, heads the report, and gating runs deselect it by name (`coverage-closure`, "A red suite"). Details: `references/triage.md`.

## Routing

| If you need | Load |
|---|---|
| to choose the entry point, structure-aware input, stored state | `references/harness-design.md` |
| seed inputs, a dictionary, a solved seed input, minimising, corpus coverage | `references/corpus-and-seeds.md` |
| to find and remove a blocker, decide a plateau, the report template | `references/blockers-and-plateaus.md` |
| to triage a crash, timeout or out-of-memory finding | `references/triage.md` |
| the tool for a language | `references/lang/<language>.md` (java, kotlin, scala, clojure, javascript-typescript, python, rust, go) |
| C or C++ | not covered; candidates without a recipe: libFuzzer (llvm.org/docs/LibFuzzer.html), AFL++ |
| to measure coverage or choose the criterion | skill `coverage` |
| to hand back a branch the fuzzer left (classified again as A, B, E, C or D) | skill `coverage-closure` |
| the solver helper `scripts/z3-solve.py` | skill `formal-verification` |
| a pure entry point, injected clock, fault injection | skill `testable-architecture` |
