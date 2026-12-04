---
name: testing
description: "Rules for what makes an automated code test trustworthy: seen red for the right reason, checked with mutations, fed with realistic, anonymised and corrupt data, extended by property-based and stateful tests, deterministic, and organised into suites by purpose. Use when you write, change or review tests. Triggers: write tests, review tests, mutation testing, manual mutation, mutation score, surviving mutant, boundary value, off-by-one, ON and OFF points, test adequacy, test data, anonymise, corrupt data, property-based testing, stateful testing, model-based testing, test suites, flaky test, find bugs, bug hunt, logic bug, logic bug invariant, code review for bugs, informal proof. Not for measuring or closing coverage: use `coverage` and `coverage-closure`; not for fuzzing: use `guided-fuzzing`; not for proofs: use `formal-verification`; not for abstracting infrastructure: use `testable-architecture`."
allowed-tools: Bash(zsh *)
metadata:
  inspired-by:
    - "https://github.com/obra/superpowers (MIT)"
    - "https://github.com/mattpocock/skills (MIT)"
    - "https://github.com/trailofbits/skills (CC BY-SA 4.0, ideas only, no text copied)"
---

# Testing

A test is worth something only if it fails when the code is wrong. Each section closes one way in which a test passes although the code is wrong. Work cycle (baseline, minimal change, verify): skill `red-green-refactor`. Every line that you report, and its order in the final message: `references/report-lines.md`.

## Gate: Seen Red, for the Right Reason

1. A new test counts only after you saw it fail: against the unchanged code if that code is wrong, otherwise against a mutation of the decision it covers (section "Mutations").
   A regression test that failed against the real bug counts that bug as one of its mutants; the boundary mutants still apply to the decision.
   A test written before its feature exists counts as seen red when it failed on its assertion against a stub of the feature; a failure from a missing symbol does not count (item 2). Once the feature exists, it gets its manual mutation like any new test.
   A test that owns no mutant (section "Mutations") needs no red run of its own; survivors of its decision are handled as in "Mutations", "Which mutants must be killed". If it covers no case that another test does not, it is volume in the sense of `coverage-closure`, "Rules", "No volume": say so to the user instead of keeping it silently.
2. It must fail for the reason it tests: a wrong value or a missing behaviour.
   A failure from a syntax error, a missing import or symbol, or a broken fixture does not count; fix it and watch the test fail again.
3. Check how many tests ran. "0 tests, BUILD SUCCESSFUL" is not green: a filter that matches nothing reports the same as a clean run.
4. Every bug you find becomes a regression test first. See it red, then fix the code, then see it green.
   Exception: a test you derived from the specification that is red against code you were not asked to change is a **red finding**, not a fix to make: leave the test red and report it (`references/report-lines.md`). A pre-existing red test that you can trace to the specification (section "Mutations", "Which Tests and Which Mutants") counts as a red finding too, derived by tracing. `coverage-closure` applies this exception to its gating runs ("The Loop", "A red suite").
   **Code you were not asked to change** is code that the task does not name as the thing to change or fix. A task that asks only for tests changes no application code, so a red test derived from the specification is a finding there.

Origin: item 1, the mutation of a test whose code is correct: the skill owner's request of 2026-12-02; the test before its feature, the test that owns no mutant, the exception in item 4 and its definition: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored; items 2, 3 and the first sentence of 4: origin unknown.
Rationale: a test never seen failing may be unable to fail, and a filter that matches nothing looks like a clean run. A failure on a missing symbol shows only that the symbol is missing, not that the assertion can fail.
Limits: a test seen red shows that it sees one fault, not every fault (`references/adequacy-limits.md`).

## Never Bend the Test to the Code

- Do not weaken an assertion, skip or disable a test, or rewrite an expected value only to make the test pass.
  The one exception: the requirement has changed, you can show where, and you say so in the change.
- Never take an expected value from the output of the code under test. Exceptions, neither closing a gap: a characterisation test, labelled `characterised, not derived` (`testable-architecture`, `references/legacy-seams.md`); a snapshot a person reviewed as the specification (`references/flaky-and-snapshot-tests.md`). Otherwise derive it from a source on the list in `coverage-closure`, "Two Notes on Every Test".
  A value copied from the code's output only confirms the code. Gap tests and regression pins also name it (section "Coverage").
- A snapshot is an expected value too: update it one file at a time with the diff in view, never in bulk (`references/flaky-and-snapshot-tests.md`).
- Test the public contract, not the internals, so the test survives a refactoring.
- Choose test doubles in the order owned by `testable-architecture`, "Which Double: Real, Then Fake, Then Mock": the real dependency first, a mock last and never on a third-party type.
  Reason: an unverified substitute or a mock of a foreign type passes where production fails, for example on another SQL dialect.
- Add no test-only hooks or flags to production code: they make the tested build differ from the shipped one. Five exceptions keep the shipped behaviour (a fuzz-build switch, a simulation build, an approved seam, a defensive marker, a Nullable); conditions and owners: `references/test-only-code.md`.

Origin: the rule against expected values from the code's output: the skill owner's rule of 2026-11-27 (`coverage-closure`, "Two Notes on Every Test"); everything else: origin unknown.
Rationale: a test bent to the code passes whatever the code does, so it no longer checks anything.
Limits: only the exceptions named in the bullets above.

## Mutations

**Check every new or changed test with a manual mutation.** A changed test is one with a changed assertion, input or expected value; a rename, a reformat or a moved fixture is not. Put one fault at a time into the decision the test covers, run the tests of that decision against each mutant, see at least one of them fail for each mutant, and revert. Procedure, script and examples: `references/manual-mutation.md`. The failure message names the input, the expected value and the rule from the specification (for example "50 EUR must ship free"); "expected true but was false" with no context fails that check. In the report lines below, `<d>` is the decision and `<m>` the mutant (`references/report-lines.md`, "Placeholders").

### Which Tests and Which Mutants

**The tests of a decision**, called **the set** below, are the tests whose input reaches the decision and whose expected value derives from the requirement that the decision implements. A test shows that derivation by an `Oracle:` line (`coverage-closure`, "Two Notes on Every Test", item 2), by a failure message that names the rule, or by your own derivation for a test you wrote. You may also **trace** an existing test to the requirement by your own reading: a test is traced when this decision's requirement fixes the value it asserts; a test whose asserted value also depends on a value of another unit that no specification fixes is not traced. Tracing is optional, except for a test that kills a survivor (paragraph "Which mutants must be killed") or that you count at an ON or OFF point (section "Sharp Boundary Conditions"); name every traced test in the report as "in the set by tracing". A test that reaches the decision but that you did not trace is outside the set. A test labelled `characterised, not derived` belongs to the set only when it characterises this decision's boundary for want of a specification (section "Sharp Boundary Conditions"). Find the tests that reach the decision with per-test coverage (`references/manual-mutation.md`, "How to call it") or by searching the tests that call the unit. The test command of the mutation script runs exactly the tests of the set.

**Choose the mutants from the domain cases, above all the boundary cases**, not random operators. A domain case is a case the requirement describes, such as "orders of 50 EUR or more ship free":

- one mutant per domain case without a boundary: remove a call the domain needs, or return early; for a boolean operand that is itself a domain case, its negation; an operand that is an equality takes the equality rule below, not the negation;
- four mutants at an ordered boundary (`<`, `<=`, `>`, `>=`): one smallest step inward and one outward, several smallest steps inward and several outward;
- four mutants at an equality on an ordered type (numbers, dates and times): for `==`, `== limit + step`, `== limit - step` and the swaps to `<=` and `>=`; for `!=`, `!= limit + step`, `!= limit - step` and the swaps to `<` and `>`;
- one mutant at an equality on any other type (an enum, a string, a boolean, an identifier): compare with the legal value that a test of the decision uses as its negative case, else with any other legal value. A number that the specification uses as a code or tag, such as `kind == 2`, counts as any other type: the specification's meaning decides, as for the smallest step (section "Sharp Boundary Conditions").

A decision whose only domain cases are the two sides of one boundary gets the boundary mutants and no more. Examples, the directions and the smallest step: `references/manual-mutation.md`, "Choosing the Mutant".

**Which mutants must be killed.** The set must kill every mutant of its decision, or the mutant is reported as a survivor with its triage (`references/mutation.md`, "Triage of a Surviving Mutant"); an equivalent mutant is one triage outcome. Re-run every mutant that survived the run with the set (exit 1) with the complete coverage suite (section "Coverage", bullet "Suite"). That run deselects the named red findings of other decisions, as a gating run does (skill `coverage`, "Honesty Rules"; forms per runner: `coverage-closure`, `references/evidence.md`). The result decides:

| Result of the run with the complete coverage suite | Outcome |
|---|---|
| killed by a test that you trace to the requirement | the test joins the set ("in the set by tracing"); the mutant counts as killed |
| killed only by tests that you cannot trace | a survivor, triaged as "Weak assertion" (`references/mutation.md`); report `finding: <test> kills <m> but is not traced`; strengthen the set with an ON or OFF test (section "Sharp Boundary Conditions") or a domain-case test, and run again |
| not killed | a survivor; triage it (`references/mutation.md`, "Triage of a Surviving Mutant") |
| no verdict (exit 2, 3, 4, 130 or 143 of the mutation script, whose header lists them in `references/manual-mutation.md`, or a false kill) | the mutant has no verdict and stays out of the count; report only its `no verdict` line (reasons: `references/report-lines.md`); after exit 4, see "How to Run and Report" |

After the set changes, run every mutant of the decision again with the final set; the count covers that last run. A mutant that survived an earlier run and that the final set kills gets its label from `references/report-lines.md`, "The Count per Decision"; a mutant that the final run does not kill is reported with its triage.

A test **owns** a mutant when, for the test's input, the mutant changes what the test asserts: the decision's outcome or a domain effect such as a call. Each new or changed test must kill every mutant it owns, one-step or several-step. Examples and how to check it: `references/manual-mutation.md`, "Which mutant belongs to which test" and "How to call it".

**A red test blocks the mutation of its decision.** If any test of the decision is red against code you were not asked to change (section "Gate", item 4), that test counts as seen red, and the decision gets no manual mutation until the code is fixed. The other tests of the set (green pre-existing or new) stay unverified until then; the report lists them, or `none`, under the line `decision <d>: unmutated: red finding`; the red test itself is not listed there. In code you were asked to change, fix the code first (section "Gate", item 4), then run the manual mutation.

**A boundary without a specification.** If you asked the user which value is intended (section "Sharp Boundary Conditions"), skip its boundary mutants until the answer comes; they are not survivors, and the report line is `decision <d>: boundary unmutated: open question`. If you could not ask (a headless run, a workflow step), mutate the characterised boundary tests around the boundary the code has; the report line is `decision <d>: boundary characterised: <k> of <n> killed, open question`, and each survivor among them gets its triage like any survivor. In both cases the domain-case mutants of the decision still run.

### How to Run and Report

Make every manual mutation in a scratch worktree with the script of `references/manual-mutation.md`, never in the tree that holds the user's changes. The user's tree must show the same `git status` and `git diff` as before; that diff is the user's work, never revert it. Without a git repository, mutate a copy of the project (`references/manual-mutation.md`, "Without a Git Repository").

**Report** each decision with the lines of `references/report-lines.md`, in its order, in your final message or in the result you hand back; inside `coverage-closure`, in its final report (`coverage-closure/references/final-report.md`, item 7 "Mutation gate"). A mutant without a verdict: fix the cause and run it again, or report it with its reason; the test then stays unverified for that mutant.

**After exit 4** of a mutant run, or of the **no-git block** (the block of `references/manual-mutation.md`, "Without a Git Repository"), that mutant has no verdict (reason `revert check failed: <message>` or `user tree changed`), and you make no further mutant of the run; the others get `no verdict: not run after exit 4`. The report names this first (`references/report-lines.md`, "Order of the Final Message"). Every other cause of no verdict lets the run go on.

**Run a mutation tool only when the user explicitly asks for it**, and then on top of the manual mutation, never instead. When one runs, triage each survivor: an equivalent mutant (behaves exactly like the original) is marked with a reason, so 100 % is not a goal; a line that runs unchecked gets a stricter assertion; an unreached line gets a test case (`references/mutation.md`).

Origin: the manual mutation of every new or changed test, the choice by domain case and boundary, and the tool run on request only: the skill owner's request of 2026-12-02. Everything else in this section: decisions of 2026-12-02 and 2026-12-03 after the cold reviews named in section "Gate". The worktree rule: a reproduction of 2026-11-28 (`references/manual-mutation.md`, "Running It Safely"). The triage: origin unknown (`references/mutation.md`).
Rationale: only a test seen failing against a fault in its own decision shows that it can see that fault; a mutant at a boundary checks what branch coverage leaves open. A mutation of a decision whose test is already red proves nothing, because the run is red before the mutation. A boundary mutant around a value nobody has confirmed would test a guess, unless no one can be asked. A failed revert check means that a test wrote where it should not, possibly into the user's tree, so a further mutant could add to the damage. A test outside the set that kills a survivor counts only once its expected value is traced to the requirement; otherwise it may only confirm the code. A tool run is expensive (`references/mutation.md`, "Coverage Is a Meta-Test; Mutation Is the Stronger One").
Limits: a killed mutant shows only that the test sees that one fault; what mutation testing cannot show: `references/adequacy-limits.md`. The red-finding rule applies only to code you were not asked to change.

## Coverage

Measuring: skill `coverage`; closing a gap: `coverage-closure`.
**Measure branch coverage with the complete coverage suite before your first change to the tests (the baseline) and again when you finish** (skill `coverage`, "Honesty Rules", item 5):

- **Tool.** Which tool counts and when a tool may be installed: skill `coverage`, "How to Measure". The preferred tool is Supercov, a coverage CLI for coding agents, through its offline wrapper `+supercov` (skill `coverage`, `references/supercov.md`). Some Supercov commands send source code to Jev, a hosted model; before the session's first `+supercov` call, follow `coverage`, "How to Measure", "The Jev question". Without a tool, report `not measured: <reason>`.
- **Suite.** The complete coverage suite is the one named in `references/test-suites.md`, "Suites by Purpose". Without a separate one, it is the fast suite. If the project configures no fast suite either, it is the default discovery of all tests by the project's runner (for example `pytest`); with no runner configured, by the language's built-in runner (`python3 -m unittest discover`, `node --test`, `go test ./...`, `cargo test`). A language without a built-in runner (Java, Kotlin, Scala, Clojure) gives `baseline not measured: no runner configured`. Fetching a runner needs the user's approval; ask first (skill `coverage`, "How to Measure"). Name the command in the report.
- **No tests.** The criterion is the runner's count of 0 tests (for example `Ran 0 tests`), not its exit code. Before you report `baseline not measured: no tests`, check that no file matches the project's test file pattern (for example `test*.py`, `*_test.go`, `*.test.*`). If one exists, the default discovery missed it: report `baseline not measured: tests not found by <command>: <file>`, and ask the user before you fetch the runner that finds them.
- **Listing.** Before you run any test, record `git status --short --ignored --untracked-files=all` and `git diff`, or, without git, a sorted list of every file (`find . -print | sort`). The bullet "Leftovers" compares against both. A very large ignored directory, such as `node_modules`, makes the listing long; if it does, say so in the report.
- **Where to measure the baseline.** Measure it in the user's tree before your first change to the tests, with or without git; the user's uncommitted edits are then in it, and the report says so. If you changed tests before you measured, measure it on `HEAD` (subsection "Baseline on `HEAD`" below); without git and without an unchanged copy, report `baseline not measured: no git repository`. In both places, bound the run to 60 seconds (`gtimeout 60`); raise the limit only with the user's approval and report the limit used. A run in the user's tree that hits it gives `baseline not measured: run in the user's tree exceeded <limit> s`.
- **A red baseline.** If the only red tests are red findings (section "Gate", item 4), the baseline is a gating run that deselects them, plus one diagnostic run; every other red gives `baseline not measured: suite red in the user's tree: <reason>`. Whether that stops `coverage-closure`: its "The Loop", "Stop".
- **A red final run.** Run the final gating run and the diagnostic run after the mutation gate, that is after your last change to the tests. If only red findings make the final run red, measure as in skill `coverage`, "Honesty Rules", exception to items 4 and 5: a gating run that deselects them, plus one diagnostic run with every red finding included. If the final run is red for another reason, report `final not measured: suite red in the user's tree: <reason>`.
- **Leftovers.** When you finish, compare the tree with the listing and the recorded `git diff`:
  - Remove every file and directory that is new against the listing, ignored ones too (`.coverage`, `__pycache__`), except the files you deliver (new tests, fixtures, source files, seams).
  - A tracked file that your runs changed: restore it only if the recorded `git diff` shows no user change in it; otherwise ask the user. Report `finding: <test> wrote <file>`.
  - Remove every `git worktree` you added (check `git worktree list`) and every file you wrote under `$TMPDIR`, the extracted scripts of `references/manual-mutation.md` and a Gradle init script for deselection (`coverage-closure`, `references/evidence.md`) included.
  - `.supercov/` (Supercov's run store in the repository root): if it is new against the listing, copy the run IDs you report into the report, then remove it, unless the task names a pull request that will cite its run IDs; say in the report which you did. If it was in the listing, leave it, with the runs you added.

Cover the hidden branches: `&&`, `||`, `??` operands, `?:`, `?.`, default parameters, implicit exceptions, loops run 0, 1 and many times, `switch`/`when` without `else`. For `a && b` in a layer whose target is MC/DC (modified condition/decision coverage; skill `coverage`, "Targets by Layer"), three cases: `a` false (`b` never evaluated), `a` true and `b` false, both true (each condition changes the outcome on its own). In a layer whose target is branch coverage, two cases suffice for decision coverage; a tool that counts each operand as a branch (JaCoCo) needs three (skill `coverage`, `references/criteria.md`). The rules of section "Sharp Boundary Conditions" still apply. What each tool sees: skill `coverage`, `references/lang/<language>.md`.
Coverage is necessary, not sufficient: a covered line without an assertion is untested, and a covered decision says nothing about where its boundary lies. Manual mutations and sharp boundary conditions (next section) close part of that gap; what stays open: `references/adequacy-limits.md`.

**Every test written to close a coverage gap, and every regression pin** (it pins a bug or fuzz find on a covered branch), carries a contribution note and names the source of its expected value (rule set by the skill owner on 2026-11-27; full text, and the case without a source: `coverage-closure`, "Two Notes on Every Test").

Origin of the measuring rule: the skill owner's request of 2026-12-02; the baseline, the red runs, the listing, the runners, the empty suite, the leftovers and the place of the line: decisions of 2026-12-02 and 2026-12-03 after the cold reviews named in section "Gate"; one of them measured a test that appended to a tracked log in the user's tree; the rules on hidden branches and on the cases for `a && b`: origin unknown.
Rationale: without a figure, nobody sees which decisions the tests never took; without a baseline, nobody sees whether the change lost or gained coverage. A time limit keeps the baseline from delaying the task. A tool that counts lines or jumps can show a decision as covered while an operand, a default or an implicit exception never ran. A worktree left behind holds a full checkout and appears in `git worktree list`. The recorded `git diff` tells a change made by your runs from the user's own work, which must never be reverted.
Limits: the rule asks for measuring, not for a target; targets per layer: skill `coverage`, "Targets by Layer". The case counts for `a && b` hold for short-circuit operators without coupled conditions (skill `coverage`, `references/criteria.md`). The baseline command was measured with Python and Supercov only (`references/manual-mutation-runs.md`). Without git, a test run can change a user file undetected, because the listing shows new files only: report that you cannot see changed files without git.

### Baseline on `HEAD`

If you changed tests before you measured the baseline, measure it on `HEAD` in a scratch worktree outside the repository:

1. From the repository root, run the checkout and the suite under one `gtimeout 60` (GNU `timeout`, named `timeout` on Linux), with one `ln -s` for each ignored directory the suite needs, such as `.venv` or `node_modules`, as `MUTRUN_LINK` does (`references/manual-mutation.md`): `gtimeout 60 zsh -c 'git worktree add --detach <dir outside the repository> HEAD && ln -s $PWD/.venv <dir>/.venv && cd <dir> && +supercov -- <complete test command>'`. With another tool, wrap the command as that tool requires.
2. Read the figures with `cd <dir> && +supercov runs latest`, or from the tool's report. Do it before step 3; a `diff` against that run is impossible afterwards.
3. Run `git worktree remove --force <dir>`, also after exit 124.
4. Report the figures, or a `baseline not measured` line: exit 124 means the run took longer than the limit and gives `baseline not measured: run on HEAD exceeded <limit> s`; any other failure, a red suite included, gives `baseline not measured: run on HEAD failed: <reason>`, because a red run gives only a diagnostic figure (skill `coverage`, "Honesty Rules", exception to items 4 and 5). The baseline on `HEAD` leaves out the user's uncommitted changes: if they touch tests or source, say so in the report and do not credit the difference to your tests.

## Sharp Boundary Conditions

For every comparison whose boundary the specification names, write a test at the ON point and a test at the OFF point:

- ON point: the boundary itself. OFF point: one smallest step beside it, on the other side of the decision.
- Smallest step: 1 for integers; `Math.nextUp` / `Math.nextDown` (Java) or one ulp (unit in the last place: the distance to the adjacent floating-point value) for floating point; the resolution of the type for dates and times. The type comes from the specification's unit, else from the caller's type; else ask the user. If the run has no user to ask, treat the boundary as one without a specification (paragraph below the list); the label `characterised, not derived` then covers the unknown step, not the boundary value.
- For `==` and `!=` on an ordered type: both neighbours.
- In a compound decision, hold the other operands at values that let this condition decide the outcome.
- An existing test at the ON or OFF point counts only if it is in the set (section "Mutations", "Which Tests and Which Mutants": an `Oracle:` line, a failure message that names the rule, or traced; trace it now). Write only the missing ones.
- Take the boundary from the specification, never from the code.
- Assert on the output, not only that the branch ran.

If no specification names the boundary, report it as undocumented behaviour (`coverage-closure`, "No source for a branch?") and ask the user which value is intended before you write the ON and OFF tests. Leave the boundary open until the user answers. Inside `coverage-closure`, collect the question under "Open questions" (`coverage-closure/references/final-report.md`, item 6); elsewhere, finish the other work and put the question in your final message. Only if the run has no user to ask (a headless run, a workflow step), write the tests for the boundary the code has, labelled `characterised, not derived` (`testable-architecture`, `references/legacy-seams.md`); such a test never counts as a closed gap. How either case is mutated and reported: section "Mutations".

Origin: the skill owner's request of 2026-12-02; ON and OFF points after Cohen and White (1977), sources in `references/adequacy-limits.md`; the case without a specification, waiting for the user's answer, a run without a user to ask as the only case for characterised boundary tests, the type of the smallest step, the compound decision and the existing test at the ON or OFF point: decisions of 2026-12-02 and 2026-12-03 after the cold reviews named in section "Gate".
Rationale: branch coverage and MC/DC need each outcome only once, so `x > 10` rewritten as `x > 11` or `x >= 10` keeps 100 % of both when the tests use values far from 10. A test one smallest step away catches a shift of a linear boundary.
Limits: the guarantee needs linear boundaries and an OFF point within one smallest step, and assumes no coincidental correctness (a wrong path that yields the right output); details: `references/adequacy-limits.md`, section 2.

## Test Data

Detail, origin, rationale and limits for each rule: `references/test-data.md`.

- **Realistic data**: derive it from the requirements or capture it from production; anonymise captures first (pseudonymised data is still personal data).
- Real data from a production system never enters a commit without the user's explicit approval, asked for each time; an earlier approval does not carry over. Origin: the global agent rule `third-party-data.md`; the bullet holds the whole rule.
- **Provenance**: document each capture (`references/test-data-provenance.md`): a newer system version needs a new capture. Examples use placeholders such as `customer-0001`.
- **Corrupt data**: test every interface with data the current system considers illegal: migrations and manual edits create it. Define the behaviour first; the message names the record, and one broken record does not stop the batch.
- **Boundaries and equivalence classes**: 0, 1, maximum, maximum + 1, empty, and the date and text cases in the reference. For the boundary of a comparison: the ON and OFF points of section "Sharp Boundary Conditions".

## Finding Bugs: Review, Then Informal Proof

When the goal is to find bugs, start with an agentic code review and then write an informal correctness proof; fuzzing and property tests come afterwards. The review records the invariants, the assumptions and the suspect places as data, and the proof builds on them. An obvious finding has a confirmed input and a source for the expected behaviour; a suspected bug without such a source is a question for the user. Fix or report the obvious findings first, each as a regression test seen red (section "Gate", item 4), and review again, at most 3 times; start the proof only when the review is clean or has only unconfirmed suspicions. A strong model runs the analysis (review, proof, invariants, inputs), the strongest tier only after the user approved that one run or explicitly asked for that model; the regression tests and fixes are programming (Sonnet or Terra). Procedure, round limit, model choice and the measured numbers: `references/finding-bugs.md`.

Origin: the user's decision of 2026-12-04, after two Anthropic articles (`references/finding-bugs.md`, section "Sources"); the order of the steps and the gate are the user's decision, not findings of the articles; the bound of 3 rounds is the author's choice.
Rationale: the review supplies the invariants that the proof needs, and a proof over code with known bugs fails at those bugs and costs a strong model for nothing. That review output helps the proof is an inference: in the first article, the proof gained most from given invariants (8 to 21 of 21), but there a person gave the violated invariant of each bug; whether review output gives the same gain is untested.
Limits: only when the goal is to find bugs, not when securing accepted code; the informal proof guarantees nothing and never counts as "proved" (skill `formal-verification`); further limits: `references/finding-bugs.md`, section "Origin, Rationale, Limits".

## Property-Based Testing and Fuzzing

These techniques secure the existing code: they raise coverage, check boundaries and drive unusual data and call sequences through it; to find logic bugs, they come after the review and the informal proof (section "Finding Bugs: Review, Then Informal Proof").

Property-based tests check a rule over many generated inputs. Useful kinds of property:

- round trip: `decode(encode(x)) == x`
- idempotence: applying an operation twice gives the same result as once
- invariant: a sorted list stays sorted, a balance never goes negative
- oracle: the result matches a simpler reference implementation
- metamorphic: a known change to the input causes a known change to the output

Stateful code: compare operation sequences against a small model written from the specification (`references/stateful-testing.md`).

Write generators that produce valid inputs directly; filters that discard most inputs slow the search and hide gaps. Fuzzing: skill `guided-fuzzing`. Checksums and magic bytes: fix the harness first; a switch in the target code needs the user's approval as a separate step (`guided-fuzzing`, "Fuzz Blockers"). Seed the fuzzer with a dictionary of constants taken from the code.

**Guidance finds branches, not volume.** A power user with 50,000 records, a very deep structure or a worst-case combination usually takes the same branch as a small case, so coverage guidance does not steer towards it. Give the generators size and depth parameters, and add worst-case and rare high-impact examples as explicit test cases.

Log the seed of every run. Shrink every failure to a minimal example and keep it as a fixed regression test.

Origin: the role of these techniques (securing existing code, after review and informal proof when the goal is to find bugs): the user's decision of 2026-12-04 (`references/finding-bugs.md`); the stateful rules: `references/stateful-testing.md`; the fuzzing rules: skill `guided-fuzzing`; the kinds of property, generators without filters, size and depth parameters, the logged seed and the shrunk regression test: origin unknown.
Rationale: a property checked over many inputs finds cases nobody wrote down, and a failure is worth something only if it can be replayed and stays as a test.
Limits: a property test checks only the inputs its generator produces; it proves nothing about the others (`references/adequacy-limits.md`, section 5).

## Deterministic Tests

A test gives the same result on every run and on every machine (origin, rationale, limits: `references/flaky-and-snapshot-tests.md`):

- Inject the clock and the time zone. Never read the system time in the code under test.
- Set the locale. A German locale writes a decimal comma, and number parsing changes.
- Fix the random seed, and print it when the test fails.
- Make each test independent of execution order and of shared state.
- Wait for a condition with a timeout, never for a fixed `sleep`. Bound a test that loops to a limit or blocks on a computed time (a step counter, JUnit `@Timeout`), so a fault in the stop condition fails it, not hangs it.

A flaky test is a defect, not noise: find the cause, add no retry (how to show and narrow it: `references/flaky-and-snapshot-tests.md`). Where concurrency matters (caches, locks, counters), test parallel access on purpose, with a barrier or a latch that forces the overlap.

## Routing

| If you need … | Load |
|---|---|
| to find bugs: agentic code review, then an informal correctness proof | `references/finding-bugs.md` |
| suites by purpose, modelled on SQLite's test suites | `references/test-suites.md` |
| to choose the mutants of a manual mutation and run it safely in a scratch worktree | `references/manual-mutation.md` |
| mutation testing in detail: triage, markers, tools | `references/mutation.md` |
| the lines of the final message and their order | `references/report-lines.md` |
| what branch coverage, MC/DC and mutation testing cannot show; when a finite suite can be complete | `references/adequacy-limits.md` |
| a mutation or property-based testing tool per language | `references/tools.md` |
| stateful and model-based property tests | `references/stateful-testing.md` |
| to measure coverage; to close a gap | skills `coverage`; `coverage-closure` |
| a fuzz harness; a proof or model checker | skills `guided-fuzzing`; `formal-verification` |
| ports, adapters, fakes, contract tests | skill `testable-architecture` |
