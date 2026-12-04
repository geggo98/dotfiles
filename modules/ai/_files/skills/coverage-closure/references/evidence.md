# Evidence per Class and Deselecting Red Tests

Read this when you write down what proves a step of the loop, or when a gating run must leave out a red test. This file owns the evidence rule for each gap class. Skill `coverage`, "Honesty Rules", defines gating run and diagnostic run; SKILL.md, "The Loop", keeps the red suite and the definition of incomplete evidence.

## Evidence per Class

| Class | Evidence |
|---|---|
| A, B, E | a gating run before and after plus `+supercov diff <before> <after>`, where `<after>` is the gating run of this step's re-run (SKILL.md, "The Loop", step 5); without Supercov (Scala, Clojure, any tool without a diff), the tool's report lines before and after |
| A with MC/DC | the tool named; where the tool cannot see conditions (coverage.py `--branch` sees one decision per line), the **independence pairs** in the note |
| F | the plateau report of `guided-fuzzing` (its `references/blockers-and-plateaus.md`, "Report and Hand-Over"), with coverage before and after. A branch the corpus covers stays F with that report. A branch it returns reads "F, then A" (or B, E, C, D) and takes that class's evidence. A hand-over gets a time share of the budget; in a budget counted in gaps, one hand-over counts as one gap (`guided-fuzzing`, "The Stopping Rule") |
| C, D | the proof or the reason (`prove-unreachable.md`); reported as "marked" or "proposed for deletion", never as a coverage gain, because Supercov ignores `# pragma: no cover` (`coverage`, `references/defensive-code.md`) |

An **independence pair**, for one condition, is two cases that differ only in that condition and give different decision outcomes. Origin: the table, origin unknown; the independence pairs, the trial-run agents tested the operands of an `or` chain but listed no pairs (`trial-run.md`, "What Was Missing", item 4).

**A coverage gain shows that the branch ran, not that the test checks it.** The manual mutation of each gap test shows that; it is reported in the final report, item 7 (`final-report.md`), and is no part of a step's evidence. One case has its own evidence: a **red gap test**, a test that closes a gap and is itself red against the code. Its evidence is the diagnostic run with the red tests included, which shows that the test reaches the branch; the gap table lists the gap with the action `finding, open` (`final-report.md`, "Gap Table").

Rationale: a test that runs a branch and asserts nothing about its outcome raises the figure all the same; a red test is a finding to report, not a reason to stop the other gaps. Limit: for C and D there is no new test, so there is nothing to mutate. Origin: decisions of 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored.

Why F is booked as F and not as A: class A means you constructed the input by hand or with a solver. A fuzzer find that covers something new is a fuzz result, and `guided-fuzzing` books it by whether it covers something new (its SKILL.md, "Findings Become Tests").

## Deselecting Red Tests per Runner

A gating run leaves out exactly the red findings, the red tests derived from the specification or traced to it, and names them (SKILL.md, "A red suite"); the run of a surviving mutant with the complete coverage suite does the same (`testing`, "Mutations", "Which mutants must be killed"). Each form below keeps the rest of the complete coverage suite:

| Runner | How to leave out one test |
|---|---|
| pytest | `--deselect closure/test_frames_gaps.py::test_int_list_frame_is_decoded_big_endian_and_signed` (repeat the option per test) |
| Go | `go test -skip '^TestY$' ./...` (Go 1.20 or later) |
| unittest | it has no exclude option: list the remaining test ids (`python3 -m unittest pkg.mod.T.test_a pkg.mod.T.test_b`) and name the omitted one |
| Gradle | `--tests` only includes. Exclude with an init script outside the project, passed with `-I`, so the build script stays unchanged: `gradle test -I $TMPDIR/exclude-red.init.gradle`, where the init script holds `allprojects { tasks.withType(Test).configureEach { filter { excludeTestsMatching 'ShipTest.redFinding' } } }` (Gradle 5.0 or later for `excludeTestsMatching`) |

Sources: pytest, run on 2026-11-28 in a scratch copy of `worked-cases/frames` with the little-endian variant (`classify-gaps.md`, "Broken Variants"): `4 passed, 1 deselected`. Gradle, run on 2026-12-03 with Gradle 9.6.1 and OpenJDK 25.0.5.1 in a scratch project with one green and one red JUnit 4 test: with the init script, exit 0 and a test report with `tests="1"`, only the green test; without it, `BUILD FAILED`, exit 1. Go: https://go.dev/doc/go1.20 ("The `go test` command now accepts `-skip <pattern>`"). Gradle: https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/TestFilter.html (`excludeTestsMatching`, since 5.0). unittest: https://docs.python.org/3/library/unittest.html, "Command-Line Interface" (test modules, classes or methods as arguments). The pytest and Gradle lines were run; the others are from the documentation.

Origin: deselecting by name, decisions of 2026-12-02 and 2026-12-03 after the cold reviews named above; the forms, the sources above. Rationale: a test left out by name keeps the rest of the suite a working gate and keeps the finding visible. Limits: only these four runners are covered; for another runner, check its documentation first.
