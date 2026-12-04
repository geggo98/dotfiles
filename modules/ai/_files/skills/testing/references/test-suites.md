# Test Suites by Purpose

Read this when you set up or review the test suites of a project: which suites exist, how often each runs, and what each one gates.

The model is SQLite, which describes its testing in <https://www.sqlite.org/testing.html> and <https://www.sqlite.org/th3.html> (both read 2026-11-27; the TH3 page was last updated 2026-10-01). Quotes below come from those pages.

## Independent Suites

SQLite runs "four independent test harnesses", and "Each test harness is designed, maintained, and managed separately from the others" (testing.html, section 2). The four are the TCL tests (the original suite, written in the Tcl scripting language), TH3 (Test Harness #3, SQLite's proprietary C test harness), SQL Logic Test (compares query results with other database engines) and dbsqlfuzz (SQLite's proprietary fuzzer, which mutates the SQL and the database file at the same time; section 4.1.3, read 2026-11-28).

Only one subset is the coverage gate: "Using one particular subset of the available TH3 test modules (the "cov1" tests) SQLite obtained 100% branch test coverage and 100% MC/DC as measured by gcov" (th3.html, section 4; gcov is the coverage tool of GCC). The other suites have other jobs: finding wrong answers, crashes and regressions.

Rule: keep suites with different purposes separate, and give each its own gate.

- Origin: SQLite's design, quoted above.
- Rationale: a suite written to reach every branch tends to check what its author expected. A second suite with another author or another oracle finds what the first one misses. SQLite says the same of its fuzzers: "Having multiple independently-developed fuzzers for SQLite is good, as it means that obscure issues are more likely to be uncovered" (testing.html, section 4.1.3).
- Limit: a small project has one author. Then the independence comes from the oracle (a reference implementation, a model, a contract), not from the person.

## Fast, Full and Release

| Suite | SQLite | Runs | Holds |
|---|---|---|---|
| fast | the "veryquick" subset of the TCL tests | before every commit, in minutes | unit and regression tests, fuzz-corpus replay |
| full | all harnesses | before a merge or nightly | every suite in section "Suites by Purpose" except the release-only ones and the mutation tool run |
| release | soak tests, the release checklist | before a release | long runs, platforms, configurations, a human check |

SQLite: the veryquick tests "are sufficient to catch most errors, but also run in only a few minutes instead of a few hours", and "All of the tests above must run successfully, on multiple platforms and under multiple compile-time configurations, before each release" (testing.html, section 2).

## Suites by Purpose

Adapted for application code from the SQLite harnesses. The counterparts are SQLite's own suite and file names, described on testing.html (dbsqlfuzz in section 4.1.3, `mutation-test.tcl` on th3.html, section 5). A dash means SQLite has no direct counterpart.

| Suite (purpose) | SQLite counterpart | Cadence | Gate |
|---|---|---|---|
| Fast: unit and regression | TCL "veryquick" | every commit | green, except named red findings (a test derived from the specification, or traced to it, that fails against code you were not asked to change; `testing`, "Gate", item 4), which a run of the fast suite deselects and names, as a gating run of the coverage suite does (skill `coverage`, "Honesty Rules"); the number of tests run is above 0 |
| Coverage suite, independent of the others | TH3 "cov1" | merge | the branch or MC/DC target per layer (skill `coverage`) |
| Contract: fake against the real adapter | – | adapter change, nightly | the same tests green on both (skill `testable-architecture`) |
| Integration with real infrastructure (containers) | TH3, "Test what you fly" | merge | green on the production version of each dependency |
| Differential or oracle | SQL Logic Test | release | the same answers as the reference or the model |
| Property and model (stateful) | – | merge | seed logged, failures shrunk to a minimal case (`stateful-testing.md`) |
| Fuzzing; corpus replay in the fast suite | dbsqlfuzz, OSS-Fuzz (Google's continuous fuzzing service for open-source projects); fuzzcheck (SQLite's program that replays past fuzz cases on `make test`) | continuous | coverage plateau, no open crash (skill `guided-fuzzing`) |
| Fault injection: the N-th call fails, a crash in the middle | out-of-memory, I/O error and crash tests | merge | invariants hold after every failure point |
| Mutation (a meta-test) | `mutation-test.tcl` in TH3 | a tool run only on the user's explicit request (since 2026-12-02); the manual mutation of each new or changed test comes with the test (`manual-mutation.md`) | every mutant that survives the final run triaged (`mutation.md`) |
| Soak and concurrency | soak tests, `threadtest3.c` | release | no invariant violation, no crash, no leak |
| Load and performance | – | release | within a limit stated in advance against a reviewed baseline from the same machine; one run is no measurement, so compare the median of several runs |
| Release checklist (a person) | about 200 items | release | every item checked |

Origin: the design of the skills `testing`, `coverage`, `coverage-closure`, `guided-fuzzing`, `formal-verification` and `testable-architecture`, approved by the skill owner on 2026-11-27; the exception for named red findings in the fast row: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored. Rationale of that exception: a red test against code you were not asked to change is a finding to report, and deselecting it by name keeps the rest of the suite a working gate. Limit: the cadences are a starting point; move a suite to the fast tier when it is cheap enough. The load row was split from "soak, concurrency, load" on 2026-11-28, because timings vary between runs and "no deviation" could never pass.

Rule: the gated coverage figure comes from the complete command of the coverage suite alone, as cov1 alone supplies SQLite's figure (skill `coverage`, "Honesty Rules", item 5: "Measure with the complete command of the project's coverage suite", before and after; a subset of that suite hides losses). Which suite counts as the coverage suite when a project has no separate one: `testing`, "Coverage", bullet "Suite". Tests written to close coverage gaps (skill `coverage-closure`) go into the coverage suite, in their own directory or under their own tag; if the project has neither, propose `closure/` beside `tests/`, the layout of the worked cases in `coverage-closure`, `references/classify-gaps.md`.

- Origin: review of 2026-11-28 (not stored; reviewer unknown); the skills named no suite for the gate figure and no place for gap tests.
- Rationale: one named command makes the before and after runs comparable, and a separate place keeps the gap tests apart from the tests whose independence the gate relies on.
- Limit: when the coverage suite is the fast suite, the gap tests run on every commit as well.

## Fuzz-Corpus Replay in the Fast Suite

SQLite's historical fuzz cases are "rerun by the "fuzzcheck" utility program whenever one runs "make test"" (testing.html, section 4.1.5).

Rule: commit the shrunk findings of the fuzzer, never the generated corpus, and replay them in the fast suite (skill `guided-fuzzing`, section "Findings Become Tests"). Rationale: the fuzzer runs elsewhere and later; the replay turns every past finding into a regression test that runs on every commit, and a shrunk input stays stable while the corpus changes on every run. Limit: the replay checks past findings only; finding new ones stays the fuzzer's job. Seed inputs: small ones written by hand from the specification may sit beside the harness; no generated corpus; binary findings stay binary files.

## Test What You Fly

TH3 "tests the compiled object code, not the source code, thus verifying that no problems were introduced by compiler bugs. "Test what you fly and fly what you test."" (th3.html, section 1). The coverage build is not the shipped build: "The gcov run is a test of the test - a meta-test." Afterwards "the test program is recompiled using delivery compiler options … and the test program is rerun. This second run is the actual test of SQLite" (testing.html, section 7.5).

Rule: run the tests again against the artefact you deliver (the release build, the container image, the minified bundle), not only against the instrumented build.

- Rationale: instrumentation, debug profiles and test configuration change the code that runs. Rust integer overflow, for example, panics in a debug build and wraps in a release build by default, because Cargo turns `overflow-checks` off in the release profile (<https://doc.rust-lang.org/cargo/reference/profiles.html>, read 2026-11-27).
- Limit: a test that needs internal hooks cannot run against the delivered build; that is one more reason to test the public contract.

## Full Coverage Did Not Mean No Defects

SQLite has tested every release to 100 % branch coverage and MC/DC since version 3.6.17 (2009-08-10) (th3.html, section 4). Fuzzing changed the picture later: "Resistance to fuzzing attacks only became a concern with the introduction of AFL in 2014. For a while there, fuzzers were finding many problems in SQLite" (testing.html, section 4.1.6). AFL found mostly assert faults, "But AFL has also found a fair number of crash bugs in SQLite, and even a few cases where SQLite computed incorrect results" (section 4.1.1).

So a coverage gate is necessary and not sufficient. SQLite still names its benefit: "when fuzzers do find problems, those problems can be fixed quickly and with little risk of introducing new errors" (section 4.1.6).
