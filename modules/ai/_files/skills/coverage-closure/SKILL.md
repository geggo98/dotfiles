---
name: coverage-closure
description: "Close the remaining branch and MC/DC gaps in code you were not asked to change, one gap at a time, and say for each gap how it was closed: (A) construct an input and a test, (B) create a seam and inject a fault, (E) force an interleaving, (F) hand a fuzzer plateau to guided fuzzing, or, if no caller can reach it, (C) prove it defensive and mark it or (D) prove it dead and propose deleting it. Use when measured coverage still has uncovered decisions. Triggers: close coverage gaps, uncovered branch, unreachable branch, coverage stuck below target, defensive or dead code (keep, mark or delete), 100 % branch coverage, full MC/DC, reach this branch, construct test input, coverage plateau. Not for measuring coverage: use `coverage`. Not for fuzzing itself: use `guided-fuzzing`."
---

# Coverage Closure

Coverage shows which decisions ran; this skill decides why the others did not and what to do. "Trial run" in an origin: three agents with only `testing`, 2026-11-27 (`references/trial-run.md`).

## The Loop

1. **Measure** the complete coverage suite, which receives the gap tests (`testing`, "Coverage", bullet "Suite"). First record the listing (`testing`, "Coverage", bullet "Listing"). Then run the suite under `+supercov -- <test command>` (`coverage`, `references/supercov.md`) and note the run ID, or under the language's own tool (`coverage`, "How to Measure"); without a run ID, keep its report. This run is the baseline of `testing`, "Coverage", unless you changed tests before it; then measure the baseline on `HEAD` as that section says. A run marked `STALE` (older than your latest test edit; its figures stay valid) and the warning "no source-coverage evidence" are expected: `coverage`, `references/supercov-messages.md`. Before the session's first Supercov call, follow `coverage`, "How to Measure", "The Jev question"; on `never`, make no `+supercov online` call.
2. **Pick one useful gap**: a requirement describes its behaviour, or it guards error handling, a boundary or a state change. Prefer one that unlocks others. Skip excluded code and measurement limits (`coverage`, `references/supercov.md`).
3. **Classify** it (next section).
4. **Act**: one test, one proof, one proposal, or, for class F, one hand-over to `guided-fuzzing`.
5. **Re-run the complete coverage suite** and prove the gain with `+supercov diff <before> <after>`, or the tool's report lines before and after. `<after>` is the gating run of this step's re-run; name its run ID, because after a diagnostic run, `latest` (the newest run) is that run. Repeat.

**Runs.** **Gating run** and **diagnostic run**, and what a diagnostic figure may be used for: skill `coverage`, "Honesty Rules", exception to items 4 and 5.

**Evidence** per class (classes: section "Classify the Gap"; C and D: a proof, never a gain): `references/evidence.md`. Evidence is **incomplete** when the gating run or the comparison is missing, or the run is diagnostic only. A gap test that is itself red (paragraph "A red suite" below) and every decision, boundary or mutant that the report lists as unmutated or without a verdict (`testing`, `references/report-lines.md`) are neither incomplete evidence nor a stop.

**A red suite.** A test you derived from the specification, or traced to it (`testing`, "Gate", item 4), that fails against the code is a **finding**, not a stop: leave it red, never weaken an assertion (`testing`), report it in item 1 of the final report (`references/final-report.md`), and do not fix the application code while closing coverage on code you were not asked to change (a fix is a separate step the user approves; this is the exception in `testing`, "Gate", item 4). Gating runs then deselect exactly those red tests and name them (per runner: `references/evidence.md`). The run with every red finding included is the diagnostic run of `testing`, "Coverage", bullet "A red final run", which also says when to record it; the final report lists it (`references/final-report.md`, item 3). If the red test is the test that closes a gap, that diagnostic run is its evidence that the branch was reached, and the gap table lists the gap with the action `finding, open`. What a red test means for the mutation of its decision: `testing`, "Mutations".

**Stop** when the suite is red in the user's tree or in a run meant as a gating run, for a reason other than a red finding, derived or traced (broken environment, flaky test, a test that was green before; a red run on `HEAD` is no stop, because `HEAD` is not the user's tree), the evidence for a step is incomplete, no useful gap is left, or the budget is used. A mutant run that ends with exit 2 (`testing`, `references/report-lines.md`) is no such stop: it is a mutant without a verdict. Agree on a budget (gaps or time) with the user before step 1: ask with the structured question tool (AskUserQuestion in Claude Code); if the run cannot ask or no answer comes back, use the task's budget, else three gaps. List the rest as open. A class F hand-off counts against it (`guided-fuzzing`, "The Stopping Rule"). A path unreachable through public behaviour is not a stop: classify it C or D.

Origin: trial-run agents added cases in bulk with no evidence of what each added; the loop follows `coverage`, `references/supercov.md`, "The Vendor's Agent Loop"; the three-gap default: review of 2026-11-28 (not stored; reviewer unknown); the red-finding rules, the single diagnostic run, the red gap test, the language's own tool in step 1, the gating run in step 5, the budget without an answer and the exit-2 mutant run that is no stop: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored. Rationale: one gap per step makes each test attributable; a small default keeps an unattended run reviewable. Limit: parallel gaps need separate worktrees, because Supercov's run store `.supercov/` would mix the runs.
The loop holds for every tool; do not adopt a tool's own loop, such as `wallaby improve` (`coverage`, `references/wallaby.md`).

## Classify the Gap

The letters are names, not the order. Ask in this order, cheapest evidence first; stop at the first "yes":

| Ask | Question | Class and action |
|---|---|---|
| 1 | Can you construct, by hand or with a solver, a legal input the tests do not supply that reaches it? | **A**: construct the input, write the test |
| 2 | Is it reached only when a dependency fails (timeout, I/O error, lock)? Data a test can set up itself (database rows, file content, a stubbed reply) stays A | **B**: smallest seam, inject the fault |
| 3 | Does it need a particular order of concurrent steps? | **E**: deterministic scheduler |
| 4 | Did hand and solver fail on structured bytes (checksum, length field, nested format), and does a fuzz harness exist or can one be written? | **F**: send it to fuzzing (`guided-fuzzing`) |
| 5 | Is it unreachable from every caller? Then: does it protect something (a future caller, corrupt data, a changed dependency)? | yes: **C**, mark it, keep it; no: **D**, propose deletion as its own change. In doubt, C |

A branch `guided-fuzzing` returns after a plateau is classified again from A, B, E, C or D, never F again.

**Proof or belief.** Class C takes a proof where one can be made, otherwise a stated reason that the report labels "belief". Class D needs a proof at levels 1 to 3 (type, validator at the single entry point, invariant); a solver result or a bounded model check supports only C (`references/prove-unreachable.md`).

Origin unknown. Rationale: asking for the cheapest evidence first keeps a gap from getting a seam or a proof it does not need, and "in doubt, C" keeps code that may protect something. Limits: the class says how a gap is closed, not how much it matters (step 2 of "The Loop" decides that).

## Two Notes on Every Test

Rule set by the skill owner on 2026-11-27. Both notes apply to every test that closes a gap and to every **regression pin**: a test of an already covered branch that pins a behaviour or defect found by a fuzz find or a bug report; its `Criterion:`: `references/contribution-notes.md`.

1. **Contribution note.** A comment states what the test contributes: the code unit (class and method, or module and function; not the gap class A to F), the condition in words, the outcome (for example "`a && b`: `b` false, `a` true"), and the criterion (line, branch, MC/DC independence). No line numbers in the test; they rot. Run IDs and the `diff` go into the commit or pull request text. Rationale: trial-run tests named no branch, so nobody could tell which test to keep.
2. **Oracle source.** The expected value comes only from a source on this list: a requirement, a design document or an API contract (OpenAPI, interface documentation, type contract, domain text); a published standard or test vector (an RFC, a check value); a hand calculation or logical derivation that quotes its definitions, shows each step and names its rule; a reference implementation independent of the code under test. The test names the source so that a reader can open it: a path in the repository or a URL, plus the section. The output of the code under test is never a source. If the source requires a rejection but names no type, assert only that the call fails, write `type not specified` in the Oracle line, and never copy the type the code throws. A solver, debugger or fuzzer supplies the *input* that reaches a branch, never the *expected output*.
   Rationale: an expected value copied from the code confirms the code; coverage rises and nothing is checked.

Limits: both notes apply only to gap tests and regression pins, not to every test.

```python
# Coverage: <module>.<function>, decision `<condition>`: <outcome>. Criterion: <branch | MC/DC>.
# Oracle: <path or URL>, section "<section>".
```

**No snapshots.** A snapshot or golden file closes no gap, because it records the code's output (the oracle rule above); a characterisation test is labelled `characterised, not derived` and never counts as closed. Origin: decisions of 2026-12-02 and 2026-12-03 after the cold reviews named in "The Loop".

**No source for a branch?** That is a finding: undocumented behaviour, dead code (D) or defensive code (C). Do not invent the expected value. Collect them under "Open questions" (`references/final-report.md`) and ask them together; if step 2 of "The Loop" (pick a gap) finds few sources, ask before you classify further gaps. A boundary without a specification: `testing`, "Sharp Boundary Conditions".

## Rules

- **Change tests only.** Application code changes only for a seam (class B or E), a marker (C), a deletion (D, with its proof) or a fuzzing-build switch absent from the release build (F, `guided-fuzzing`, "Fuzz Blockers"), each as a separate step the user approved, so that no change both raises coverage and alters behaviour.
- **Never delete defensive code to raise a number** (`coverage`, "Defensive Code and Exclusions").
- **No volume.** Each gap-closing case covers what no other case covers, or a boundary the specification names.
- **Remove leftovers** as in `testing`, "Coverage", bullet "Leftovers".

Origin: two trial-run agents proposed deleting an unproven guard; an agent without this skill wrote 25,351 cases for one decision (`references/classify-gaps.md`, case 2); the trial run left `.coverage` in all three modules; "Change tests only": origin unknown. Rationale: a change that both raises coverage and alters behaviour cannot be reviewed as either, and a case that covers nothing new costs run time and review. Limits: the approved changes of classes B to F are the only changes to application code.

## After the Last Gap: Mutation Gate

Before you report "done", run section "Mutations" of `testing` for every gap test. Report the result in the final report, item 7 (`references/final-report.md`); the work is not done until every survivor is triaged. Run a mutation tool only when the user explicitly asks for it (`testing`, "Mutations").
Origin: the skill owner's request of 2026-12-02; the pointer instead of a copy of the rules: decision of 2026-12-03 after the cold reviews named in "The Loop". Rationale: coverage shows what ran, not what was checked; the manual mutation shows for each gap test that it can fail. Limits: neither shows that the suite catches every fault (`testing`, `references/adequacy-limits.md`).

## Model Choice for Hard Construction

A gap is **hard** when, after two failed attempts and a fresh classification, it still needs a solver or proof tool. Hand it to a stronger model; the strongest tier (`references/model-choice.md`, "Tiers") only after the user approved that one call. Details, origin, rationale and limits: `references/model-choice.md`.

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
