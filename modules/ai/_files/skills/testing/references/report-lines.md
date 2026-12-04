# Report Lines

Read this when you write the final message, or the result you hand back, after you mutated tests or measured coverage. The rules that produce these lines are in the `testing` skill, sections "Gate", "Mutations" and "Coverage". Inside `coverage-closure`, the lines go into its final report (`coverage-closure/references/final-report.md`), items 1, 3, 7 and 8.

## Placeholders

`<d>` names the whole decision in words, function and condition, as in the contribution note (`coverage-closure`, "Two Notes on Every Test", item 1), for example `parse_frame kind == 2`; it names the whole decision also when the mutants sit in one operand. `<m>` is the mutated expression, for example `total >= limit + 1`; the `<perl-subst>` of the mutation script (`manual-mutation.md`) is its translation into a substitution.

## The Count per Decision

Report `decision <d>: <k> of <n> killed` per decision, counted over the last run with the final set, plus the real bug of a regression test (`testing`, "Mutations", "Which mutants must be killed").

- The count covers the domain-case mutants, the boundary mutants of a boundary that a specification names, and the real bug of a regression test, which counts as one mutant, killed when the test failed against it. Characterised or skipped boundary mutants appear only in their own lines (section "Lines Without a Count"); a boundary whose smallest step is unknown, in a run with no user to ask, is reported as `boundary characterised` (`testing`, "Sharp Boundary Conditions").
- A mutant has a verdict (killed, survived or equivalent) or no verdict. `<n>` counts only the mutants with a verdict. An equivalent mutant counts in `<n>` and is reported as equivalent with its reason, not as killed. A survivor of the set whose re-run with the complete coverage suite has no verdict stays out of `<n>` and is reported only by its `no verdict` line.
- A decision with no counted mutant (all without a verdict, or only characterised or skipped boundary mutants) reports only its own lines, no `0 of 0`.
- Name every existing test that you counted "in the set by tracing".
- If the user asked for a mutation tool, add its run with killed of total.

List every mutant that survived a run: with its triage if the final run did not kill it; otherwise as `killed elsewhere by <test>` when a traced test of the run with the complete coverage suite killed it (row 1 of the table in `testing`, "Which mutants must be killed"), or as `killed by <test> after the set changed` when you strengthened the set (rows 2 and 3).

## Lines Without a Count

- `decision <d>: unmutated: red finding`, followed by the tests of the set that stay unverified, or `none`; the red test itself is not listed there.
- `decision <d>: boundary unmutated: open question`, when you asked the user which boundary is intended.
- `decision <d>: boundary characterised: <k> of <n> killed, open question`, when you could not ask.
- `decision <d>: mutant <m>: no verdict: <reason>`, with a reason from the table below.
- `decision <d>: manual mutation not run: <reason>`, for a whole decision without mutation, for example `no git repository, copy failed: <reason>`.

| Cause of no verdict | `<reason>` |
|---|---|
| exit 2, BROKEN: the run before the mutation was red (a survivor's re-run with the complete coverage suite: last row) | `suite not green before the mutation` |
| exit 2, BROKEN: the mutated run's exit code is no kill | `test exit <n> is no kill`, for example `test exit 7 is no kill` |
| exit 3: setup or substitution failed before the mutated run | `setup failed: <message>` |
| exit 4: the mutant ran, the revert check failed | `revert check failed: <message>`, where `<message>` is the script's text before the first `;`; `user tree changed` when the script's message says so |
| exit 130 or 143: interrupted | `interrupted` |
| a KILLED verdict whose failure does not point at the decision (a **false kill**, `testing`, "Gate", item 2) | `false kill: <failure>` |
| the no-git block found the user's tree changed (`manual-mutation.md`, "Without a Git Repository") | `user tree changed` |
| the mutant, or its re-run with the complete coverage suite, did not run because of an earlier exit 4 | `not run after exit 4`; the mutant stays out of `<n>` |
| exit 2 of the re-run with the complete coverage suite, because that suite was red before the mutation for a cause other than the named red findings | `suite red in the user's tree` |

The exit codes are those of the mutation script, listed in its header (`manual-mutation.md`, "Running It Safely").

## Findings

- A red finding (`testing`, "Gate", item 4): the test, the source it cites or that you traced it to, and that the gating runs deselected it.
- `finding: <test> kills <m> but is not traced`: a test outside the set killed a survivor, and you could not trace its expected value to the requirement.
- `finding: <test> wrote <file>`: a tracked file that your runs changed (`testing`, "Coverage", bullet "Leftovers").

## Coverage Lines

- Tool, criterion and both figures, the complete command of the complete coverage suite and, beside it, the deselecting form of the gating run, if one ran. A diagnostic figure appears only with the label of skill `coverage`, "Honesty Rules", exception to items 4 and 5.
- When the baseline was measured in the user's tree with their uncommitted edits, say so, for example "baseline in the user's tree; their uncommitted edit to src/x.py is included". When it was measured on `HEAD` and the user's uncommitted changes touch tests or source, say so, and do not credit the difference to your tests.
- `not measured: <reason>`, for example `not measured: no tool available`.
- `baseline not measured: no tests`, `baseline not measured: tests not found by <command>: <file>`, `baseline not measured: no runner configured`, `baseline not measured: no git repository`.
- `baseline not measured: suite red in the user's tree: <reason>`.
- `baseline not measured: run in the user's tree exceeded <limit> s`, `baseline not measured: run on HEAD exceeded <limit> s`, `baseline not measured: run on HEAD failed: <reason>`.
- `final not measured: suite red in the user's tree: <reason>`.
- Without git: say that you cannot see files that the test runs changed.
- `.supercov/`: say whether you removed it, after copying the run IDs into the report, or kept it for the pull request that cites its run IDs (`testing`, "Coverage", bullet "Leftovers").

## Order of the Final Message

1. The exit-4 lines: the `no verdict` lines with the reasons `revert check failed`, `user tree changed` and `not run after exit 4` (`testing`, "Mutations", "How to Run and Report").
2. The red findings.
3. The `finding:` lines.
4. The rest: the count per decision, the survivors, the lines without a count, the coverage lines.

This order holds also in a run without a user (a headless run, a workflow step).

Origin: the labels, the reasons, the count and the order: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`, which are not stored; the move of this catalogue out of `testing`, `SKILL.md`: the skill owner's decision of 2026-12-03. Rationale: fixed line forms let a reader find each result without rerunning the work; the exit-4 lines come first because they mean that a test wrote where it should not, possibly into the user's tree. Limits: the lines report what ran; they do not show that the suite is adequate (`adequacy-limits.md`).
