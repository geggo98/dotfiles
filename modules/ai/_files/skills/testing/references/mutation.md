# Mutation Testing

Read this when you check tests with mutations: by hand or with a tool, triaging survivors, or choosing a tool per language. The rule itself is in the `testing` skill, section "Mutations".

## Coverage Is a Meta-Test; Mutation Is the Stronger One

SQLite calls its coverage run "a test of the test - a meta-test" (<https://www.sqlite.org/testing.html>, section 7.5, read 2026-11-27). Coverage shows that a branch ran. It does not show that any test noticed what the branch did.

SQLite goes further (section 7.6): "even better is showing that every branch instruction makes a difference in the output." A script "one by one, changes each branch instruction into either an unconditional jump or a no-op, compiles the result, and verifies that the test suite catches the mutation". A branch that makes no difference means that its code "can be removed" or that "the test suite is inadequately testing the feature that the branch implements".

Cost (<https://www.sqlite.org/th3.html>, section 5): "two tests for each branch instruction, and over 20,000 branch instructions", up to 5 minutes each, so the script can be limited "to blocks of code that have recently changed". Do the same: mutate changed code on every change, all code periodically.

## Equivalent Mutants

"SQLite contains many branch instructions that help the code run faster without changing the output. Such branches generate false-positives during mutation testing" (testing.html, section 7.6). Its example is a hash function: if the loop branch always exits, every name hashes to 0, lookups get slower, and every answer stays correct. SQLite's answer: "comments of the form "/*OPTIMIZATION-IF-TRUE*/" and "/*OPTIMIZATION-IF-FALSE*/" are inserted into the SQLite source code to tell the mutation testing script to ignore some branch instructions."

Expect the same in caches, fast paths, retries, pool sizes and logging. Either:

1. **Test the effect that does change.** A cache that is never hit gives the same answers but more backend calls: count them through a counting wrapper (skill `testable-architecture`) and assert on the count.
2. **Mark it as equivalent** with the tool's marker and a reason. A marker without a reason is a hole in the suite.

| Tool | Marker for one place |
|---|---|
| PIT | Your own annotation named `DoNotMutate` (retention `CLASS` or `RUNTIME`; PIT matches the simple name, also `Generated` and `CoverageIgnore`) on the method or class, with the reason in a comment beside it. Feature `FANN`, on by default (source `ExcludedAnnotationInterceptorFactory` in <https://github.com/hcoles/pitest>, read 2026-11-28). Not `excludedMethods`: its globs match method names in every class, so it excludes far more than one place (<https://pitest.org/quickstart/maven/>) |
| StrykerJS | `// Stryker disable next-line <mutator>: <reason>` (<https://stryker-mutator.io/docs/stryker-js/disable-mutants/>) |
| mutmut | `# pragma: no mutate`, also `no mutate block` (README, <https://github.com/boxed/mutmut>) |
| cargo-mutants | `#[mutants::skip]` with a comment (<https://mutants.rs/attrs.html>) |

All read 2026-11-27.

## Triage of a Surviving Mutant

| Finding | How to tell | Action |
|---|---|---|
| Equivalent mutant | No input can tell the mutant from the original; reason it out from the code and the specification | Test an effect that does change (above), or mark it with a reason. It cannot be killed, so 100 % is not the goal. |
| Weak assertion | A test reaches the line (coverage shows it), but nothing checks the effect | Make the assertion stricter: the exact value, the state change, the call count |
| Not reached | No test covers the line | Add a test case; for a hard gap, skill `coverage-closure` |
| Killed, poor message | A test fails, but with "expected true but was false" and no context | Improve the message so that it points to the faulty place (`testing`, section "Mutations": the message must point to the faulty place) |
| Survives only the new tests | The run was limited to the new tests (PIT `--targetTests`) | Run the mutant against the whole suite. Killed there: not a defect; record which tests kill it |
| Killed by timeout | The mutant loops forever (PIT `TIMED_OUT`, exit 124 in `manual-mutation.md`) | Counts as killed; keep the timeout short so that the run stays affordable |

## Manual Mutation, Safely

Script, exit codes, git-lfs, `node_modules` and Python's bytecode cache: [manual-mutation.md](manual-mutation.md). In short: mutate only in a new scratch worktree, stop if it cannot be created, and prove the revert there, with the user's `git status` and `git diff` unchanged.

## Tools per Language

Versions, Supercov's status and the measured PIT and StrykerJS recipes: [tools.md](tools.md), section "Mutation Testing". If a tool does not run, use "Manual Mutation, Safely" above and say so in the report; never report the gate as passed.
