# The Final Report

Read this when the loop has stopped (for the reasons in SKILL.md, "The Loop": a suite red for a reason other than a spec-derived test, incomplete evidence, no useful gap left, or budget used) and you write the report for the user. A red spec-derived test is a finding, not a stop.

The report lets a reader decide, gap by gap, whether to accept the work, without rerunning it. Origin: in the trial run (`trial-run.md`) the reports gave only aggregate numbers ("38 % to 100 %"), so nobody could tell which test closed which gap or why a gap stayed open.

## Structure

1. **Findings first**: every test derived from the specification that is red against the code, with the source it cites. A red test that changes no coverage figure still belongs here. These tests were deselected from the gating runs; name them.
2. **TL;DR**: why the loop stopped, how many gaps were closed of how many found, and what the user must decide.
3. **Evidence**: tool and version, criterion (branch or MC/DC), first and last run ID, the gating runs, and the `+supercov diff <first> <last>` summary pasted unchanged; without Supercov (Scala, Clojure, any tool without a diff), the tool and the before and after lines of its report. Add the one complete run with the red tests included, which is a diagnostic run (SKILL.md, "The Loop", "Runs").
4. **Gap table** (below). One row per gap, including the ones left open.
5. **Tests changed**: file and test name, and in one sentence what each checks, in the terms of the specification.
6. **Open questions**: specification gaps and proposals that need approval (seams, markers, deletions, fixes of `src`).
7. **Mutation gate**: tool or manual, mutants killed of total, and every survivor with its triage (`testing`).
8. **Cleanup**: leftovers removed, and what stays on purpose (`.supercov/` until merge).

## Gap Table

| Gap (function, decision, outcome) | Class | Action | Test or marker | Evidence |
|---|---|---|---|---|
| `parse_frame`, `crc32(payload) != crc` false | A | input with published CRC-32 check value | `test_text_frame_with_valid_checksum_is_parsed` | 38 % → 62 %, run IDs |
| `validate_percent`, three-way `or`, each condition alone true | A (MC/DC) | three cases against the all-false case | `test_percent_outside_contract_is_rejected` | independence pairs in the note plus 3 of 3 mutations killed; no `diff`, because coverage.py sees only the line |
| `_apply`, `percent > 100` true | C (proof) | marker proposed | none yet, awaits approval | `prove-unreachable.md`: validator at the single entry point, Z3 `unsat` |
| `reserve`, locked on attempt 1, retry succeeds | B | counting wrapper, real lock | `test_retry_after_lock_released_reserves` | 52 % → 81 % (with the `Busy` test) |
| `reserve`, duplicate id | A | open | none | budget used |

The rows come from the worked cases in `classify-gaps.md`.

Rules for the table:

- **Gap** names the decision in words, as in the contribution note, not as a line number.
- **Class** is one of A to F. A gap left open still gets a class, or "unclassified" with the reason.
- **Evidence** per class, F included, is what `evidence.md` defines: for A, B and E gating runs and `diff`; for F the plateau report of `guided-fuzzing`, and a branch it returned reads "F, then A" (or B, E, C, D) with that class's evidence; for C and D the proof, with the action "marked" or "proposed for deletion", never a coverage gain. "Should be covered now" is not evidence.
- A characterisation test appears under "Tests changed" with the label `characterised, not derived`, never as the action of a closed gap.

## Example of a Findings Section

```markdown
Findings

- Contract violation: `parse_frame` decodes integers little-endian; SPEC.md, "Frame format,
  version 1", says big-endian. `test_int_list_frame_is_decoded_big_endian_and_signed` stays red.
- Specification gap: `discounted_price(1000, True)` returns 990. SPEC.md says "an `int`" and does
  not say whether `True` counts. Should `True` be rejected?
- Needs approval: mark the guard `percent > 100` in `_apply` as defensive (class C, proof above).
```

The example combines findings from the modules in `classify-gaps.md`: the contract violation comes from the little-endian variant of `frames` (`classify-gaps.md`, "Broken Variants"), and `test_int_list_frame_is_decoded_big_endian_and_signed` is the integer test of case 1.
