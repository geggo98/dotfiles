# Flaky Tests and Snapshot Tests

Read this when a test passes and fails without a code change, or when you meet snapshot, golden-file or approval tests (Jest snapshots, Insta, ApprovalTests). The rules themselves are in the `testing` skill, sections "Deterministic Tests" and "Never Bend the Test to the Code".

## Why the Determinism Rules

The rules in `testing`, "Deterministic Tests" (inject clock and time zone, set the locale, fix and print the seed, no order dependence, no fixed `sleep`, bound every loop):

- Origin: part of the `testing` skill since its first version of 2026-11-14; no incident or user request is recorded for them, so the specific origin is unknown. The locale example is measured (2026-11-28, Python 3 on macOS, `locale.setlocale(locale.LC_ALL, "de_DE.UTF-8")`): `locale.format_string("%.2f", 1234.5)` gives `1234,50`, and `float(locale.str(1.5))` raises `ValueError: could not convert string to float: '1,5'`.
- Rationale: clock, time zone, locale, seed, execution order and scheduling are inputs the test does not set. When they differ between runs or machines, the result differs, and a failure cannot be reproduced. A fixed `sleep` is too short on a slow machine and wastes time on a fast one; an unbounded loop turns a wrong stop condition into a hang instead of a failure.
- Limit: a contract test of the adapter that reads the real clock, locale or random source (`testable-architecture`, `references/contract-tests.md`) uses the real one on purpose. A concurrency test forces the overlap with a barrier or latch; it does not rely on chance scheduling.

## Show and Narrow a Flaky Test

1. **Show it.** Run the test 20 times alone, then 20 times inside the full suite in random order, with the order seed logged. Write down how many runs failed in each setting.
2. **Narrow it.** Fails only inside the suite: the cause is shared state or execution order; bisect the tests that run before it. Fails alone too: go through the causes in `testing`, "Deterministic Tests" (clock and time zone, locale, random seed, fixed `sleep`), then hash order and thread scheduling (`testable-architecture`, `references/infra/randomness.md`).
3. **Fix the cause**, then repeat step 1 and expect no failure.
4. **No cause found:** report the failure rate, the seeds and the exact commands, and leave the test as it is. Add no retry and do not disable the test without the user's approval.

- Origin: review of 2026-11-28. The skills declared a flaky test a defect, and `coverage-closure` stops on a flaky suite, but no text said how to show the flakiness. The count of 20 runs is a starting point, not a measured threshold.
- Rationale: a failure seen once cannot be told from noise; a rate in two settings separates order and shared state from hidden entropy.
- Limit: a failure rate below about 1 in 20 needs more runs to show at all.

## Snapshot Tests

A snapshot, golden file or approval file stores an expected output. It is legitimate where a person reviewed the stored output and it is the specification, for example a rendered page, a CLI help text or a serialised format. Otherwise it is a characterisation test: it records what the code does today, and `coverage-closure` never counts it as closing a gap ("Two Notes on Every Test").

- Update a snapshot one file at a time with the diff in view, and name the changed requirement, as for any other expected value (`testing`, "Never Bend the Test to the Code", first bullet).
- Never accept in bulk (`jest -u`, `cargo insta accept`): a regression then becomes the new expected value.
- Pitfalls and their counters (scrubbers, splitting a master, rubber-stamp updates): `testable-architecture`, `references/legacy-seams.md`, "Golden-Master Pitfalls".

Origin: review of 2026-11-28; the skills only forbade snapshots for closing gaps. Rationale: a bulk update rewrites expected values without reading them, which the first bullet of "Never Bend the Test to the Code" forbids. Limit: a snapshot that a tool regenerates from a reviewed source (for example generated API documentation) is reviewed through that source.
