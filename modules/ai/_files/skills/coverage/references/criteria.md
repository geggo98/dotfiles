# Coverage Criteria

Read this when you need the exact meaning of a coverage criterion, the truth table of a decision, or the minimum number of tests for MC/DC.

Source of the definitions: Hayhurst, Veerhusen, Chilenski, Rierson, *A Practical Tutorial on Modified Condition/Decision Coverage*, NASA/TM-2001-210876, May 2001, <https://shemesh.larc.nasa.gov/fm/papers/Hayhurst-2001-tm210876-MCDC.pdf> (opened 2026-11-27). Quotes below are from that tutorial unless marked otherwise.

## Terms

- **Condition:** "A Boolean expression containing no Boolean operators." In `a && b`, `a` and `b` are conditions.
- **Decision:** "A Boolean expression composed of conditions and zero or more Boolean operators. … If a condition appears more than once in a decision, each occurrence is a distinct condition."
- **Independence pair:** "Two test cases that show the independent effect of a condition within a decision."

A decision is not only the condition of an `if`. Supercov also treats `ok = a && b` as a decision in Java, Kotlin, Go and Rust (Supercov 4.28.0, `+supercov docs coverage-model`).

## The Criteria

| Criterion | Requires | Minimum tests per decision |
|---|---|---|
| Statement | every statement ran at least once | 1 |
| Line | every executable line ran; a tool's line is not always a statement | 1 |
| Decision (branch) | "one for a true outcome and another for a false outcome" | 2 |
| Condition | "each condition in a decision take on all possible outcomes at least once", but not the decision | 2 (3 for `a && b` under short circuit) |
| Condition/decision | decision coverage and condition coverage together | 2 (3 for `a && b` under short circuit) |
| MC/DC | condition/decision coverage, and "each condition be shown to independently affect the outcome of the decision" | n + 1 for n conditions, "in general" |
| Multiple condition | every combination of condition values | 2ⁿ |

Why each step matters, with the tutorial's example `a || b`:

- Decision coverage with `(T,F)` and `(F,F)` "cannot distinguish between the decision (A or B) and the decision A".
- Condition/decision coverage with `(T,T)` and `(F,F)` does "not distinguish the correct expression (A or B) from the expression A or from the expression B or from the expression (A and B)".
- MC/DC with `(T,F)`, `(F,T)` and `(F,F)` distinguishes all of them.

Branch coverage as a tool reports it is not always decision coverage. JaCoCo counts each compiled conditional jump, so the operands of `&&` show up as separate branches. coverage.py counts jumps between lines, so it misses a short circuit inside one line. See `lang/<language>.md`.

## Unique-Cause and Masking MC/DC

The tutorial's appendix defines two ways to show independence:

- **Unique-cause:** "only the values of the condition of interest and the decision's outcome can change between the two test cases in an independence pair–everything else must remain the same."
- **Masking:** "applying principles of Boolean logic to assure that no other condition influences the outcome (even though more than one condition in the decision may change value)."

"Unique-Cause MC/DC and Masking MC/DC are identical for decisions with a common logical operator", such as `a && b && c`. They differ for mixed operators and for coupled conditions (the same variable twice). Masking allows a pair where a masked condition also changes.

With short-circuit operators, a condition that was not evaluated (`–` below) is treated as matching anything. This is how Supercov read a pair in the measurement below.

## `a && b`

| Test | `a` | `b` | Outcome |
|---|---|---|---|
| 1 | F | – | F |
| 2 | T | F | F |
| 3 | T | T | T |

Pairs: `a` by tests 1 and 3, `b` by tests 2 and 3. Three tests, n + 1 = 3.

## `a || b`

| Test | `a` | `b` | Outcome |
|---|---|---|---|
| 1 | T | – | T |
| 2 | F | T | T |
| 3 | F | F | F |

Pairs: `a` by tests 1 and 3, `b` by tests 2 and 3.

## A Three-Condition Decision: `(a || b) && c`

| Test | `a` | `b` | `c` | Outcome |
|---|---|---|---|---|
| 1 | T | – | T | T |
| 2 | F | F | – | F |
| 3 | F | T | T | T |
| 4 | F | T | F | F |

Pairs: `a` by 1 and 2, `b` by 3 and 2, `c` by 3 and 4. Four tests, n + 1 = 4.

Measured with Supercov 4.28.0 on Python 3.12.12, 2026-11-27: the four tests above as `gate(a, b, c)` with `if (a or b) and c:`. In the output, a vector is one observed combination of condition values and its outcome, and `confidence=executed` means that it was observed at run time. `+supercov runs latest decision src/probe.py:2` printed:

```text
(a or b) and c
C1 covered: a
C2 covered: b
C3 covered: c
vectors:
  FF- -> F  tests=1 confidence=executed
  T-T -> T  tests=1 confidence=executed
  FTF -> F  tests=1 confidence=executed
  FTT -> T  tests=1 confidence=executed
```

## How to Count the Minimum

1. Write the decision and number its conditions in source order.
2. For each condition, find two rows that differ in that condition, agree on every other condition that both rows evaluated, and have different outcomes.
3. Reuse rows: a decision with n conditions and no coupled conditions needs at least n + 1 rows.
4. Coupled conditions (`x && y || x && z`) have no unique-cause pair for `x`. Then masking is the only way, or rewrite the decision.

## What Supercov Calls "Independence Witnesses"

Supercov reports an "MC/DC witness": "Was each condition shown to affect the decision independently?" (`+supercov docs coverage-model`, v4.28.0). Its message for a missing pair is "no witness pair shows `!expired` independently changing the decision result" (`+supercov docs agent-loop`). Its documentation does not say whether this is unique-cause or masking MC/DC.

Measured 2026-11-27, Supercov 4.28.0, Python, decision `(a or b) and c`, two tests `(T,–,T) → T` and `(F,T,F) → F`. Under masking these are a valid pair for `c`: `a || b` is true in both, so the change of `a` is masked. Supercov answered:

```text
C3 MISSING: c (seen both ways, never deciding alone)
```

After adding `(F,T,T) → T`, it reported `C3 covered: c`. So in this one case Supercov behaved like unique-cause MC/DC with short-circuit don't-cares, and it did not accept a masking pair.

**Unverified:** that this holds for every language and construct, and that Supercov's MC/DC equals MC/DC as DO-178C (the avionics software standard) defines it. Supercov's release checks compare MC/DC "with an independent LLVM implementation" (`+supercov docs verification`). That is a consistency check, not a certification. For any MC/DC claim outside JavaScript/TypeScript, Python and Rust, where the vendor shows no recorded MC/DC example, check one decision by hand with a truth table as above.

## What a Covered Decision Does Not Show

Every criterion above asks which outcomes a decision took, not where its boundary lies. `x > 10` rewritten as `x > 11` or `x >= 10` keeps 100 % branch coverage and 100 % MC/DC when the tests use values far from 10. MC/DC also depends on the structure of the code, and a covered fault shows only if it reaches a checked output.
Tests at the ON and OFF points of each boundary close the first gap (skill `testing`, section "Sharp Boundary Conditions"); the evidence and the other limits: skill `testing`, `references/adequacy-limits.md`, section 2.

## C and C++

Out of scope for this skill; no recipe has been written or measured. Candidates: GCC `-fcondition-coverage` (read with `gcov --conditions`), Clang `-fcoverage-mcdc`, Testwell CTC++.
