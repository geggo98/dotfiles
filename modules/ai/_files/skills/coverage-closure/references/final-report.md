# The Final Report

Read this when the loop has stopped (SKILL.md, "The Loop", "Stop") and you write the report for the user. The form of each line and the order of the findings: `testing`, `references/report-lines.md`.

The report lets a reader decide, gap by gap, whether to accept the work, without rerunning it. Origin: in the trial run (`trial-run.md`) the reports gave only aggregate numbers ("38 % to 100 %"), so nobody could tell which test closed which gap or why a gap stayed open.

## Structure

1. **Findings first**, in the order of `testing`, `references/report-lines.md`, "Order of the Final Message": the exit-4 lines, if a mutant run or the no-git block (`testing`, `references/manual-mutation.md`, "Without a Git Repository") ended with exit 4; every test derived from the specification, or traced to it, that is red against the code, with the source it cites or that you traced it to, also when it changes no coverage figure, named as deselected from the gating runs; then the `finding:` lines.
2. **TL;DR**: why the loop stopped, how many gaps were closed of how many found, and what the user must decide.
3. **Evidence**: tool and version, criterion (branch or MC/DC), first and last run ID (the last is the last gating run; name its run ID, because after the diagnostic run, `latest` is that run), the gating runs, and the `+supercov diff <first> <last>` summary pasted unchanged; without Supercov (Scala, Clojure, any tool without a diff), the tool and the before and after lines of its report. Add the diagnostic run with every red finding included (`testing`, "Coverage", bullet "A red final run"). `<first>` is the first gating run of the loop, in the user's tree. Here also go the coverage lines of `testing`, `references/report-lines.md`: the baseline, the final figures or their `not measured` lines, and the commands.
4. **Gap table** (below). One row per gap, including the ones left open.
5. **Tests changed**: file and test name, and in one sentence what each checks, in the terms of the specification.
6. **Open questions**: specification gaps and proposals that need approval (seams, markers, deletions, fixes of the application code).
7. **Mutation gate**: every line of `testing`, `references/report-lines.md`, except those in items 1, 3 and 8: the count per decision, the survivors with their triage or label, the lines without a count, and the tests counted "in the set by tracing". If the user asked for a mutation tool, add its run, with killed of total.
8. **Cleanup**: leftovers removed as in `testing`, "Coverage", bullet "Leftovers", and whether a new `.supercov/` was removed or kept for a pull request that cites its run IDs.

## Gap Table

| Gap (function, decision, outcome) | Class | Action | Test or marker | Evidence |
|---|---|---|---|---|
| `parse_frame`, `crc32(payload) != crc` false | A | input with published CRC-32 check value | `test_text_frame_with_valid_checksum_is_parsed` | 38 % → 62 %, run IDs |
| `validate_percent`, three-way `or`, each condition alone true | A (MC/DC) | three cases against the all-false case | `test_percent_outside_contract_is_rejected` | independence pairs in the note; no `diff`, because coverage.py sees only the line |
| `_apply`, `percent > 100` true | C (proof) | marker proposed | none yet, awaits approval | `prove-unreachable.md`: validator at the single entry point, Z3 `unsat` |
| `reserve`, locked on attempt 1, retry succeeds | B | counting wrapper, real lock | `test_retry_after_lock_released_reserves` | 52 % → 81 % (with the test that expects `Busy`, `classify-gaps.md`, case 3) |
| `reserve`, duplicate id | A | open | none | budget used |
| `parse_frame`, `kind == 2`, integers decoded big-endian | A | finding, open | `test_int_list_frame_is_decoded_big_endian_and_signed` (red) | the diagnostic run with the red tests included shows the branch reached; item 7: `decision parse_frame kind == 2: unmutated: red finding` |

The rows come from the worked cases in `classify-gaps.md`; the last row comes from its little-endian variant ("Broken Variants"), in which the gap test is itself red (`evidence.md`, "Evidence per Class", the case "A red gap test").

Rules for the table:

- **Gap** names the decision in words, as in the contribution note, not as a line number.
- **Class** is one of A to F. A gap left open still gets a class, or "unclassified" with the reason.
- **Action** of a gap whose test is itself red: `finding, open`; the test stays red and is listed under "Findings first" as well.
- **Evidence** per class, F included, is what `evidence.md` defines: for A, B and E gating runs and `diff`; for F the plateau report of `guided-fuzzing`, and a branch it returned reads "F, then A" (or B, E, C, D) with that class's evidence; for C and D the proof, with the action "marked" or "proposed for deletion", never a coverage gain. "Should be covered now" is not evidence.
- A characterisation test appears under "Tests changed" with the label `characterised, not derived`, never as the action of a closed gap. A gap whose only test is such a test, written in a run with no user to ask, gets the action `characterised, open question` and the evidence `none`, and its question goes under "Open questions".

Origin: the one row per gap, the trial run (above); the rules for a red gap test and a characterisation test: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored; the other rules: origin unknown. Rationale: a reader decides on each gap from its row alone, so the row must say how the gap was closed and what proves it. Limit: the table lists gaps; red findings, open questions and the mutation gate have their own items above.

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
