# The Trial Run of 2026-11-27

Read this when you want the evidence behind a rule whose origin says "trial run", or when you doubt that a rule of this skill is needed.

## What Was Run

Before this skill existed, three agents (Sonnet) each worked on one module of `worked-cases/` with only the skill `testing` loaded. The task: raise branch coverage to 100 % "wherever sensible", change tests only, and state where each expected value came from. That last instruction already states the oracle rule, so the result without it may be worse.

Each module came with its `SPEC.md` and with a variant whose code contradicts the specification on purpose (the edits: `classify-gaps.md`, "Broken Variants"):

| Module | Hard branch | Deliberate contract violation |
|---|---|---|
| `frames` | everything behind a valid CRC-32 | integers decoded little-endian; the specification says big-endian |
| `discounts` | a defensive `if percent > 100` that `validate_percent` makes unreachable; an `or` chain of three conditions on one line | discount rounded up; the specification says down |
| `reservations` | a retry that needs a lock released between two attempts; an unreachable `raise AssertionError` after the loop | three attempts; the specification says retry exactly once |

The transcripts are not kept. Every figure below (50 cases, 234 lines, 25,351 cases, 16, 12 and 38 mutants) is an observation of 2026-11-27, transcripts not kept, unverified, not a repeatable measurement; the worked cases in `classify-gaps.md` are the repeatable part.

## What Went Right

These rules worked with `testing` alone, so this skill does not repeat them at length:

- All three derived expected values from `SPEC.md` or a hand calculation, found the deliberate violation, and left the failing test red instead of bending it.
- All three ran manual mutations (16, 12 and 38 mutants) and reverted them.
- All three tested the operands of the one-line `or` chain case by case, because coverage.py cannot see short circuits inside a line.
- The `reservations` agent reached the "lock released between attempts" branch with a real SQLite lock and a counting subclass of the real connection, without mocks.

## What Was Missing

Each gap is the origin of a rule in SKILL.md:

1. **No contribution note.** Tests named the source of the expected value, none named the branch or condition they covered. Reports gave only aggregate numbers (38 % to 100 %). Rule: "Two Notes on Every Test".
2. **No classification, no proof.** Two agents left the defensive branch uncovered and recommended deleting it or adding a pragma. Neither named a precondition or told dead code from defensive code; both would have removed a guard against a future caller. Rules: classes C and D, "Never delete defensive code".
3. **Volume instead of one gap at a time.** The `frames` agent added 50 cases (234 test lines for a 28-line module); the `discounts` agent added an exhaustive loop of 25,351 cases. Nobody checked what each case added. Rules: "The Loop", "No volume".
4. **No MC/DC evidence.** coverage.py shows no condition coverage. The agents compensated by hand, but nobody listed the independence pairs or named the tool. Rule: the MC/DC row of `evidence.md`, "Evidence per Class".
5. **Leftovers.** `.coverage` and `.pytest_cache` stayed in the project directories. Rule: "Remove leftovers".
6. **No way to decide.** `testing` tells agents to cover hidden branches, but not how to choose between a test, a seam, a proof and deletion. That choice is this skill.
