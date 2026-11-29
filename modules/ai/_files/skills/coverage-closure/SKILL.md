---
name: coverage-closure
description: "Close the remaining branch and MC/DC gaps in code you were not asked to change, one gap at a time, and say for each gap how it was closed: (A) construct an input and a test, (B) create a seam and inject a fault, (E) force an interleaving, (F) hand a fuzzer plateau to guided fuzzing, or, if no caller can reach it, (C) prove it defensive and mark it or (D) prove it dead and propose deleting it. Use when measured coverage still has uncovered decisions. Triggers: close coverage gaps, uncovered branch, unreachable branch, coverage stuck below target, defensive or dead code (keep, mark or delete), 100 % branch coverage, full MC/DC, reach this branch, construct test input, coverage plateau. Not for measuring coverage: use `coverage`. Not for fuzzing itself: use `guided-fuzzing`."
---

# Coverage Closure

Coverage shows which decisions ran; this skill decides why the others did not and what to do. "Trial run" in an origin: three agents with only `testing`, 2026-11-27 (`references/trial-run.md`).

## The Loop

1. **Measure** the complete coverage suite, which receives the gap tests (`testing`, `references/test-suites.md`, "Suites by Purpose"), after recording `git status --short --ignored` (leftovers rule), with `+supercov -- <test command>` (`coverage`, `references/supercov.md`). Note the run ID. `STALE` runs and "no source-coverage evidence" are expected: `coverage`, `references/supercov-messages.md`. Before the session's first Supercov call, follow `coverage`, "How to Measure", "The Jev question"; on `never`, make no `+supercov online` call.
2. **Pick one useful gap**: a requirement describes its behaviour, or it guards error handling, a boundary or a state change. Prefer one that unlocks others. Skip excluded code and measurement limits (`coverage`, `references/supercov.md`).
3. **Classify** it (next section).
4. **Act**: one test, one proof, one proposal, or, for class F, one hand-over to `guided-fuzzing`.
5. **Re-run the complete suite** and prove the gain with `+supercov diff <before> latest` (`latest`: the newest run), or the tool's report lines before and after. Repeat.

**Runs.** A **gating run** is a complete-suite run that exited 0 apart from the named red findings it deselects (next paragraph); it counts as the complete run. A **diagnostic run** is one whose wrapped command failed; Supercov says so (`coverage`, `references/supercov.md`). Only gating runs give figures.

**Evidence** per class (C and D: a proof, never a gain): `references/evidence.md`. Evidence is **incomplete** when the gating run or the comparison is missing, or the run is diagnostic only.

**A red suite.** A test you derived from the specification that fails against the code is a **finding**, not a stop: leave it red, never weaken an assertion (`testing`), put it first in the final report, and do not fix `src` while closing coverage on code you were not asked to change (a fix is a separate step the user approves; this overrides "regression test, then fix" in `testing`). Gating runs then deselect exactly those red tests and name them (per runner: `references/evidence.md`); record one complete run with them included, which is a diagnostic run.

**Stop** when the suite is red for any other reason (broken environment, flaky test, a test that was green before), the evidence for a step is incomplete, no useful gap is left, or the budget is used. Agree on a budget (gaps or time) with the user before step 1, or propose one and wait for the answer; with no user to ask, use the task's budget, else three gaps; list the rest as open. A class F hand-off counts against it (`guided-fuzzing`, "The Stopping Rule"). A path unreachable through public behaviour is not a stop: classify it C or D.

Origin: trial-run agents added cases in bulk with no evidence of what each added; the loop follows `coverage`, `references/supercov.md`, "The Vendor's Agent Loop"; the three-gap default: review of 2026-11-28. Rationale: one gap per step makes each test attributable; a small default keeps an unattended run reviewable. Limit: parallel gaps need separate worktrees, because Supercov's run store `.supercov/` would mix the runs.
The loop holds for every tool; do not adopt a tool's own loop, such as `wallaby improve` (`coverage`, `references/wallaby.md`).

## Classify the Gap

The letters are names, not the order. Ask in this order, cheapest evidence first; stop at the first "yes":

| Ask | Question | Class and action |
|---|---|---|
| 1 | Can you construct, by hand or with a solver, a legal input the tests do not supply that reaches it? | **A**: construct the input, write the test |
| 2 | Is it reached only when a dependency fails (timeout, I/O error, lock)? Arranged rows, file content or replies stay A | **B**: smallest seam, inject the fault |
| 3 | Does it need a particular order of concurrent steps? | **E**: deterministic scheduler |
| 4 | Did hand and solver fail on structured bytes (checksum, length field, nested format), and does a fuzz harness exist or can one be written? | **F**: send it to fuzzing (`guided-fuzzing`) |
| 5 | Is it unreachable from every caller? Then: does it protect something (a future caller, corrupt data, a changed dependency)? | yes: **C**, mark it, keep it; no: **D**, propose deletion as its own change. In doubt, C |

A branch `guided-fuzzing` returns after a plateau is classified again from A, B, E, C or D, never F again.

**Proof or belief.** Class C takes a proof where one can be made, otherwise a stated reason that the report labels "belief". Class D needs a proof at levels 1 to 3 (type, validator at the single entry point, invariant); a solver result or a bounded model check supports only C (`references/prove-unreachable.md`).

## Two Notes on Every Test

Rule set by the user on 2026-11-27. Both notes apply to every test that closes a gap and to every **regression pin**: a test of an already covered branch that pins a behaviour or defect found by a fuzz find or a bug report; its `Criterion:`: `references/contribution-notes.md`.

1. **Contribution note.** A comment states what the test contributes: the code unit (class and method, or module and function; not the gap class A to F), the condition in words, the outcome (for example "`a && b`: `b` false, `a` true"), and the criterion (line, branch, MC/DC independence). No line numbers in the test; they rot. Run IDs and the `diff` go into the commit or pull request text. Rationale: trial-run tests named no branch, so nobody could tell which test to keep.
2. **Oracle source.** The expected value comes only from a source on this list: a requirement, a design document or an API contract (OpenAPI, interface documentation, type contract, domain text); a published standard or test vector (an RFC, a check value); a hand calculation or logical derivation that quotes its definitions, shows each step and names its rule; a reference implementation independent of the code under test. The test names the source so that a reader can open it: a path in the repository or a URL, plus the section. The output of the code under test is never a source. If the source requires a rejection but names no type, assert only that the call fails, write `type not specified` in the Oracle line, and never copy the type the code throws. A solver, debugger or fuzzer supplies the *input* that reaches a branch, never the *expected output*.
   Rationale: an expected value copied from the code confirms the code; coverage rises and nothing is checked.

```python
# Coverage: <module>.<function>, decision `<condition>`: <outcome>. Criterion: <branch | MC/DC>.
# Oracle: <path or URL>, section "<section>".
```

**No snapshots.** A snapshot or golden file closes no gap, because it records the code's output (the oracle rule above); a characterisation test is labelled `characterised, not derived` and never counts as closed.

**No source for a branch?** That is a finding: undocumented behaviour, dead code (D) or defensive code (C). Do not invent the expected value. Collect them under "Open questions" (`references/final-report.md`) and ask them together; if step 2 finds few sources, ask first.

## Rules

- **Change tests only.** Application code changes only for a seam (class B or E), a marker (C), a deletion (D, with its proof) or a fuzzing-build switch absent from the release build (F, `guided-fuzzing`, "Fuzz Blockers"), each as a separate step the user approved, so that no change both raises coverage and alters behaviour.
- **Never delete defensive code to raise a number.** Origin: two trial-run agents proposed deleting an unproven guard; SQLite's answer: `coverage`, "Defensive Code and Exclusions".
- **See each new test fail.** Mutate its decision, see it fail, revert. In Python, delete `__pycache__` after the revert (`testing`, `references/manual-mutation.md`).
- **No volume.** Each gap-closing case covers what no other case covers, or a boundary the specification names.
- **Remove leftovers** (`.coverage`, `.pytest_cache`, `__pycache__`, scratch copies, new build outputs such as `build/`, `.gradle/`, mutation reports); compare `git status --short --ignored` with the snapshot of step 1. Keep `.supercov/` until merge; the pull request cites its run IDs. Origin: the trial run left `.coverage` in all three modules.

## After the Last Gap: Mutation Gate

Coverage shows what ran, not what was checked. Run the mutation check from `testing` over the covered code and triage every survivor before you report "done". Limit: without a mutation tool for the language, mutate by hand and say so in the report.

## Model Choice for Hard Construction

A gap is **hard** when, after two failed attempts and a fresh classification, it still needs a solver or proof tool. Hand it to a stronger model; the strongest tier only after the user approved that one call. Details: `references/model-choice.md`.

## Routing

| If you need … | Load |
|---|---|
| three worked cases | `references/classify-gaps.md`, code in `references/worked-cases/` |
| to construct an input (path condition, solver, debugger, fuzz seed) | `references/construct-inputs.md` |
| to prove a branch unreachable or defensive, and mark it | `references/prove-unreachable.md` |
| a seam, an injected fault, a forced interleaving | `references/seams-and-faults.md` |
| note templates in eight languages, commit and PR text | `references/contribution-notes.md` |
| the final report | `references/final-report.md` |
| measuring; solvers and proofs; ports and fakes; fuzzing; mutation | skills `coverage`; `formal-verification`; `testable-architecture`; `guided-fuzzing`; `testing` |
| live values at a branch in a JVM | skills `java-debug`, `jvm-remote-debug`, `spring-boot-repl` |
| live values and per-test lines in JS/TS, if licensed | `coverage`, `references/wallaby.md` |
