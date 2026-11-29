# Evidence per Class and Deselecting Red Tests

Read this when you write down what proves a step of the loop, or when a gating run must leave out a red test. This file owns the evidence rule for each gap class; SKILL.md, "The Loop", keeps the run vocabulary (gating run, diagnostic run, red suite) and the definition of incomplete evidence.

## Evidence per Class

| Class | Evidence |
|---|---|
| A, B, E | a gating run before and after plus `+supercov diff <before> latest`; without Supercov (Scala, Clojure, any tool without a diff), the tool's report lines before and after |
| A with MC/DC | the tool named; where the tool cannot see conditions (coverage.py `--branch` sees one decision per line), the **independence pairs** in the note plus the mutation check |
| F | the plateau report of `guided-fuzzing` (its `references/blockers-and-plateaus.md`, "Report and Hand-Over"), with coverage before and after. A branch the corpus covers stays F with that report. A branch it returns reads "F, then A" (or B, E, C, D) and takes that class's evidence. A hand-over gets a time share of the budget; in a budget counted in gaps, one hand-over counts as one gap (`guided-fuzzing`, "The Stopping Rule") |
| C, D | the proof or the reason (`prove-unreachable.md`); reported as "marked" or "proposed for deletion", never as a coverage gain, because Supercov ignores `# pragma: no cover` (`coverage`, `references/defensive-code.md`) |

An **independence pair**, for one condition, is two cases that differ only in that condition and give different decision outcomes. Origin: the trial-run agents tested the operands of an `or` chain but listed no pairs (`trial-run.md`, "What Was Missing", item 4).

**A coverage gain shows that the branch ran, not that the test checks it.** The mutation of the decision (SKILL.md, Rules, "See each new test fail") completes the evidence for A, B and E. Rationale: a test that runs a branch and asserts nothing about its outcome raises the figure all the same. Limit: for C and D there is no new test, so there is nothing to mutate.

Why F is booked as F and not as A: class A means you constructed the input by hand or with a solver. A fuzzer find that covers something new is a fuzz result, and `guided-fuzzing` books it by whether it covers something new (its SKILL.md, "Findings Become Tests").

## Deselecting Red Tests per Runner

A gating run leaves out exactly the red tests derived from the specification and names them (SKILL.md, "A red suite"). Each form below keeps the rest of the complete suite:

| Runner | How to leave out one test |
|---|---|
| pytest | `--deselect closure/test_frames_gaps.py::test_int_list_frame_is_decoded_big_endian_and_signed` (repeat the option per test) |
| Go | `go test -skip '^TestY$' ./...` (Go 1.20 or later) |
| unittest | it has no exclude option: list the remaining test ids (`python3 -m unittest pkg.mod.T.test_a pkg.mod.T.test_b`) and name the omitted one |
| Gradle | `--tests` only includes; exclude in the test task with `filter { excludeTestsMatching("*.TestY") }` (Gradle 5.0 or later) and remove the line after the run |

Sources: pytest, run on 2026-11-28 in a scratch copy of `worked-cases/frames` with the little-endian variant (`classify-gaps.md`, "Broken Variants"): `4 passed, 1 deselected`. Go: https://go.dev/doc/go1.20 ("The `go test` command now accepts `-skip <pattern>`"). Gradle: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/TestFilter.html (`excludeTestsMatching`, since 5.0). unittest: https://docs.python.org/3/library/unittest.html, "Command-Line Interface" (test modules, classes or methods as arguments). Only the pytest line was run; the others are from the documentation.
