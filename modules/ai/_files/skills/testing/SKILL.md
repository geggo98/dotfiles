---
name: testing
description: "Rules for what makes an automated code test trustworthy: seen red for the right reason, checked with mutations, fed with realistic, anonymised and corrupt data, extended by property-based and stateful tests, deterministic, and organised into suites by purpose. Use when you write, change or review tests. Triggers: write tests, review tests, mutation testing, surviving mutant, test data, anonymise, corrupt data, property-based testing, stateful testing, model-based testing, test suites, flaky test. Not for measuring or closing coverage: use `coverage` and `coverage-closure`; not for fuzzing: use `guided-fuzzing`; not for proofs: use `formal-verification`; not for abstracting infrastructure: use `testable-architecture`."
allowed-tools: Bash(zsh *)
metadata:
  inspired-by:
    - "https://github.com/obra/superpowers (MIT)"
    - "https://github.com/mattpocock/skills (MIT)"
    - "https://github.com/trailofbits/skills (CC BY-SA 4.0, ideas only, no text copied)"
---

# Testing

A test is worth something only if it fails when the code is wrong. Each section closes one way in which a test passes although the code is wrong. Work cycle (baseline, minimal change, verify): skill `red-green-refactor`.

## Gate: Seen Red, for the Right Reason

1. A new test counts only after it failed against the unchanged code.
   A test of correct code counts after it fails against a mutation of the decision it covers (`references/mutation.md`): only that shows it can see a fault.
2. It must fail for the reason it tests: a wrong value or a missing behaviour.
   A failure from a syntax error, a missing import or a broken fixture does not count; fix it and watch the test fail again.
3. Check how many tests ran. "0 tests, BUILD SUCCESSFUL" is not green: a filter that matches nothing reports the same as a clean run.
4. Every bug you find becomes a regression test first. See it red, then fix the code, then see it green.
   Exception: a red test against code you were not asked to change is a finding, not a fix to make (`coverage-closure`, "The Loop", "A red suite").

## Never Bend the Test to the Code

- Do not weaken an assertion, skip or disable a test, or rewrite an expected value only to make the test pass.
  The one exception: the requirement has changed, you can show where, and you say so in the change.
- Never take an expected value from the output of the code under test. Exceptions, neither closing a gap: a characterisation test, labelled `characterised, not derived` (`testable-architecture`, `references/legacy-seams.md`); a snapshot a person reviewed as the specification (`references/flaky-and-snapshot-tests.md`). Otherwise derive it from a source on the list in `coverage-closure`, "Two Notes on Every Test".
  A value copied from the code's output only confirms the code. Gap tests and regression pins also name it (section "Coverage").
- A snapshot is an expected value too: update it one file at a time with the diff in view, never in bulk (`references/flaky-and-snapshot-tests.md`).
- Test the public contract, not the internals, so the test survives a refactoring.
- Choose test doubles in the order owned by `testable-architecture`, "Which Double: Real, Then Fake, Then Mock": the real dependency first, a mock last and never on a third-party type.
  Reason: an unverified substitute or a mock of a foreign type passes where production fails, for example on another SQL dialect.
- Add no test-only hooks or flags to production code: they make the tested build differ from the shipped one. Five exceptions keep the shipped behaviour: a fuzz-build switch and a simulation build (`--cfg madsim`), both absent from the release build; an approved seam; a defensive marker; a Nullable. Conditions and owners: `references/test-only-code.md`.

## Mutations

Check every test with mutations where you can: put a small fault into the code under test (flip a comparison, change a constant by one, remove a call, return early, swap `&&` and `||`) and run the tests again. They must fail, and the message must point to the faulty place; "expected true but was false" with no context fails that second check.

A tool automates this. Triage each survivor: an equivalent mutant (behaves exactly like the original) is marked with a reason, so 100 % is not a goal; a line that runs unchecked gets a stricter assertion; an unreached line gets a test case (`references/mutation.md`).

Make every manual mutation in a scratch worktree, never in the tree that holds the user's changes, and prove the revert there. The user's tree must show the same `git status` and `git diff` as before; that diff is the user's work, never revert it. Script: `references/manual-mutation.md`.

## Coverage

Measuring: skill `coverage`; closing a gap: `coverage-closure`. Cover the hidden branches: `&&`, `||`, `??` operands, `?:`, `?.`, default parameters, implicit exceptions, loops run 0, 1 and many times, `switch`/`when` without `else`. For `a && b`, at least three cases: `a` false (`b` never evaluated), `a` true and `b` false, both true (MC/DC: each condition changes the outcome on its own).
coverage.py `--branch` misses a short circuit inside one line: split the condition or list the cases (`coverage`, `references/lang/python.md`).
Coverage is necessary, not sufficient: a covered line without an assertion is untested. Mutations close that gap.

**Every test written to close a coverage gap, and every regression pin** (it pins a bug or fuzz find on a covered branch), carries a contribution note and names the source of its expected value (rule set by the user on 2026-11-27; full text, and the case without a source: `coverage-closure`, "Two Notes on Every Test").

## Test Data

Detail, origin, rationale and limits for each rule: `references/test-data.md`.

- **Realistic data**: derive it from the requirements or capture it from production; anonymise captures first (pseudonymised data is still personal data).
- Real data from a production system never enters a commit without the user's explicit approval, asked for each time; an earlier approval does not carry over. Origin: the global agent rule `third-party-data.md`.
- **Provenance**: document each capture (`references/test-data-provenance.md`): a newer system version needs a new capture. Examples use placeholders such as `customer-0001`.
- **Corrupt data**: test every interface with data the current system considers illegal: migrations and manual edits create it. Define the behaviour first; the message names the record, and one broken record does not stop the batch.
- **Boundaries and equivalence classes**: 0, 1, maximum, maximum + 1, empty, and the date and text cases in the reference.

## Property-Based Testing and Fuzzing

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
| suites by purpose, modelled on SQLite's test suites | `references/test-suites.md` |
| mutation testing in detail | `references/mutation.md` |
| a mutation or property-based testing tool per language | `references/tools.md` |
| stateful and model-based property tests | `references/stateful-testing.md` |
| to measure coverage; to close a gap | skills `coverage`; `coverage-closure` |
| a fuzz harness; a proof or model checker | skills `guided-fuzzing`; `formal-verification` |
| ports, adapters, fakes, contract tests | skill `testable-architecture` |
