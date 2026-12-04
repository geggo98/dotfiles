# Mutation Testing

Read this when you check tests with mutations: by hand or with a tool, triaging survivors, or choosing a tool per language. The rule itself is in the `testing` skill, section "Mutations": a manual mutation for every new or changed test, and a tool run only when the user explicitly asks for it, on top of the manual mutation, never instead. What a mutation score does not show: [adequacy-limits.md](adequacy-limits.md).

## Coverage Is a Meta-Test; Mutation Is the Stronger One

SQLite calls its coverage run "a test of the test - a meta-test" (<https://www.sqlite.org/testing.html>, section 7.5, read 2026-11-27). Coverage shows that a branch ran. It does not show that any test noticed what the branch did.

SQLite goes further (section 7.6): "even better is showing that every branch instruction makes a difference in the output." A script "one by one, changes each branch instruction into either an unconditional jump or a no-op, compiles the result, and verifies that the test suite catches the mutation". A branch that makes no difference means that its code "can be removed" or that "the test suite is inadequately testing the feature that the branch implements".

Cost (<https://www.sqlite.org/th3.html>, section 5, read 2026-12-02): "each test can take up to 5 minutes on a fast workstation, and there are two tests for each branch instruction, and over 20,000 branch instructions". So SQLite reports up to 5 minutes per test run, two runs (one per mutant) for each of over 20,000 branch instructions, and the script can be limited to "blocks of code that have recently changed". That cost is why a tool runs only on the user's explicit request; how to run it then: section "Running a Tool".

## Running a Tool

Run a mutation tool only on the user's explicit request (the skill owner's request of 2026-12-02), on top of the manual mutation of each new or changed test ([manual-mutation.md](manual-mutation.md)), which does not wait for such a request. Limit the tool to the code that the new or changed tests cover, unless the user asks for more, and run all tests of each decision against it, not only the new ones: the option `--targetTests` of PIT, the Java mutation tool in [tools.md](tools.md), or a similar option alone is too narrow ("the tests of a decision": `testing`, section "Mutations"). Triage every survivor (section "Triage of a Surviving Mutant").

Rationale: the cost that SQLite reports (section above). Limit: the limit to the covered code is a default; the user may ask for a wider run.

## Equivalent Mutants

"SQLite contains many branch instructions that help the code run faster without changing the output. Such branches generate false-positives during mutation testing" (testing.html, section 7.6). Its example is a hash function: if the loop branch always exits, every name hashes to 0, lookups get slower, and every answer stays correct. SQLite's answer: "comments of the form "/*OPTIMIZATION-IF-TRUE*/" and "/*OPTIMIZATION-IF-FALSE*/" are inserted into the SQLite source code to tell the mutation testing script to ignore some branch instructions."

Expect the same in caches, fast paths, retries, pool sizes and logging. Either:

1. **Test the effect that does change.** A cache that is never hit gives the same answers but more backend calls: count them through a counting wrapper (skill `testable-architecture`) and assert on the count.
2. **Mark it as equivalent** with the tool's marker and a reason. A marker without a reason is a hole in the suite.

| Tool | Marker for one place |
|---|---|
| PIT | Your own annotation named `DoNotMutate` (retention `CLASS` or `RUNTIME`; PIT matches the simple name, also `Generated` and `CoverageIgnore`) on the method or class, with the reason in a comment beside it. PIT's feature `FANN`, which skips mutants in code that carries such an annotation, is on by default (source `ExcludedAnnotationInterceptorFactory` in <https://github.com/hcoles/pitest>, read 2026-11-28). Not `excludedMethods`: its globs match method names in every class, so it excludes far more than one place (<https://pitest.org/quickstart/maven/>) |
| StrykerJS (JavaScript and TypeScript) | `// Stryker disable next-line <mutator>: <reason>` (<https://stryker-mutator.io/docs/stryker-js/disable-mutants/>) |
| mutmut (Python) | `# pragma: no mutate`, also `no mutate block` (README, <https://github.com/boxed/mutmut>) |
| cargo-mutants (Rust) | `#[mutants::skip]` with a comment (<https://mutants.rs/attrs.html>) |

All read 2026-11-27.

Origin: the example and the markers: SQLite and the tool documentation quoted above; the two options and the reason beside every marker: origin unknown. Rationale: an equivalent mutant cannot be killed, so a test of the changed effect is worth more than a marker, and a marker without a reason hides a real gap among the equivalent ones. Limit: whether a mutant is equivalent is undecidable in general ([adequacy-limits.md](adequacy-limits.md), section 3), so the reason is an argument, not a proof.

## Triage of a Surviving Mutant

| Finding | How to tell | Action |
|---|---|---|
| Equivalent mutant | No input can tell the mutant from the original; reason it out from the code and the specification | Test an effect that does change (above), or mark it with a reason. It cannot be killed, so 100 % is not the goal. |
| Weak assertion | A test reaches the line (coverage shows it), but nothing checks the effect | Make the assertion stricter: the exact value, the state change, the call count |
| Not reached | No test covers the line | Add a test case; for a hard gap, skill `coverage-closure` |
| Killed elsewhere or after the set changed | The tests of its decision (the set: `testing`, section "Mutations", "Which Tests and Which Mutants") let it survive, and a later run killed it (same section, "Which mutants must be killed") | Report no triage outcome if the final run killed it; report its label instead ([report-lines.md](report-lines.md), "The Count per Decision"). Otherwise triage it by the other rows |
| Killed, poor message | A test fails, but with "expected true but was false" and no context | Improve the message so that it names the input, the expected value and the rule from the specification, for example "50 EUR must ship free"; change a pre-existing test only if the task allows changing that test; otherwise report the message |
| Recovery: a tool run that broke "Running a Tool" | The run was limited to the new tests (PIT `--targetTests` or a similar option), so a survivor may be killed by other tests of its decision | Re-run per section "Running a Tool", with all tests of each decision. A survivor of that run: the table in `testing`, section "Mutations", "Which mutants must be killed" |
| Killed by timeout | The mutant loops forever (PIT `TIMED_OUT`, exit 124 in `manual-mutation.md`) | Counts as killed; keep the timeout short so that the run stays affordable |
| Survives a boundary shift | A boundary mutant (`<` to `<=`, a literal plus 1) survives, although the decision is covered | Add tests at the ON and OFF points with an assertion on the output (`testing`, "Sharp Boundary Conditions") |

Origin unknown; the recovery row repairs a run that broke the tool-run rule of 2026-12-02 (section "Running a Tool"); the row "Killed elsewhere or after the set changed": decisions of 2026-12-03 after a cold review (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, not stored. Rationale: each kind of survivor needs a different repair, and a survivor reported without triage leaves the reader to guess which. Limit: the table covers survivors of one decision; whether the suite as a whole is adequate: [adequacy-limits.md](adequacy-limits.md).

## Boundary Mutators per Tool

| Tool | Boundary mutation | Source |
|---|---|---|
| PIT | `CONDITIONALS_BOUNDARY`, on by default: "replaces the relational operators <, <=, >, >= with their boundary counterpart" (`<` to `<=`, `<=` to `<`, `>` to `>=`, `>=` to `>`) | <https://pitest.org/quickstart/mutators/> |
| StrykerJS | `EqualityOperator`: `LessThanBoundary` turns `a < b` into `a <= b`, the other boundary variants likewise; `LessThanNegation` turns `a < b` into `a >= b` | <https://stryker-mutator.io/docs/mutation-testing-elements/supported-mutators/> |
| mutmut | "< is changed to <=" and "Integer literals are changed by adding 1", so `x > 10` becomes `x > 11` | <https://mutmut.readthedocs.io> |
| cargo-mutants | **no `<` to `<=` mutation**: `<` becomes `==` or `>`, `<=` becomes `>`; `==` is not turned into an ordering comparison because of "false positives, for example when unsigned integers are compared to 0" | <https://mutants.rs/mutants.html> |

All read 2026-12-02. Each boundary variant of these tools moves a boundary by at most one step; cargo-mutants has no `<` to `<=` variant at all. In Rust, and for every shift larger than one step, add the boundary mutants by hand ([manual-mutation.md](manual-mutation.md), "Choosing the Mutant"). Why a killed one-step mutant is not proof for larger shifts: [adequacy-limits.md](adequacy-limits.md), section 3.

Origin: the mutators, the tool documentation in the table; the rule to add the boundary mutants by hand, the skill owner's request of 2026-12-02 (`testing`, section "Mutations").

## Manual Mutation, Safely

Script, exit codes, git-lfs, `node_modules` and Python's bytecode cache: [manual-mutation.md](manual-mutation.md). In short: mutate only in a new scratch worktree outside the repository, stop if it cannot be created, bring uncommitted files in with `MUTRUN_COPY`, and prove the revert there, with the user's `git status` and `git diff` unchanged.

## Tools per Language

Versions, Supercov's status and the measured PIT and StrykerJS recipes: [tools.md](tools.md), section "Mutation Testing". The manual mutations run in every case ("Manual Mutation, Safely" above); a tool the user asked for runs on top of them. If that tool does not run, report that the tool run failed and why, and do not report it as done.

Origin unknown; the tool on top of the manual mutations: the skill owner's request of 2026-12-02.
