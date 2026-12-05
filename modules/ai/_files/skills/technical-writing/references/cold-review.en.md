# Cold review: fresh readers check a draft before it leaves the session

## Contents

- [1. Scope and size](#1-scope-and-size)
- [2. Precheck without a model](#2-precheck-without-a-model)
- [3. Roles and briefs](#3-roles-and-briefs)
- [4. Categories](#4-categories)
- [5. Severity](#5-severity)
- [6. The loop](#6-the-loop)
- [7. Stop rules and the question to the user](#7-stop-rules-and-the-question-to-the-user)
- [8. Origin, rationale, limits](#8-origin-rationale-limits)
- [Sources](#sources)

A text that leaves the session must make sense without it. The writer cannot judge
that: the writer knows what the text leaves out. So agents that never saw the session
read the whole draft and only report findings, and the author repairs what they report.
This file is the master of the cold review: it holds every rule of the procedure.
`SKILL.md` only says when the review applies. For German, load `cold-review.de.md`.

Five names in this file:

- **Writer:** the model that drafted the text.
- **Author:** the agent that owns the draft, holds the facts, runs the review and
  decides on each finding. Often the author is also the writer.
- **Reviewer:** a fresh agent that reads the draft and reports findings. It does not
  rewrite the text.
- **Caller:** the agent or user that started the author's run. It starts the reviewers
  when the author cannot (section 3).
- **Result:** the author's report or hand-over message to the caller, never the
  published text. Open findings and the `unreviewed` marker go here.

## 1. Scope and size

The review applies to the rows "For people" and "Durable for agents" of the table in
`SKILL.md`, section "Which Model Writes": tickets, pull request descriptions, ADRs,
design documents, READMEs, runbooks, reports, skills, rules, memory notes. A text that
fits no row of that table counts as "For people" and is reviewed.

Not reviewed:

- replies in the running conversation, because the reader holds the context;
- transient agent text (briefs, intermediate results, JSON) and commit messages,
  because nobody relies on them unchecked (inference);
- code comments, docstrings, and log and exception messages for maintainers, because
  the code next to them carries the context (`SKILL.md`, section "Which Model Writes").

**Number of reviewers:** three agents, one per role, for an ADR, README, runbook, skill
or rule, and for any text longer than about a page; any other text gets one agent with
all three checklists.

The boundary of about a page is the owner's decision of 2026-11-29; no measurement
sets it. That one page is what one agent can still hold with all checklists is an
inference.

For a set of files, such as a skill with references, the text is each changed file as
a whole; the other files of the set are co-located documents for the brief.

## 2. Precheck without a model

The author does these steps; reviewers only report.

Run the mechanical precheck before the first round. It costs no model and removes the
findings that a reviewer would otherwise spend its attention on.

    uv run --frozen <skill dir>/scripts/prose-precheck.py --lang auto --root <repo> FILE...

`<skill dir>`: the directory of `SKILL.md`. `<repo>`: the root of the repository whose
paths the text names; for a text that names no repository paths, any directory, and
`missing-path` findings then do not apply.

The script reads files only. Text that is not a file yet, such as a ticket body or a
review comment typed into a tool, goes into a scratch file first, and the precheck runs
on that file.

- Output: one JSON object per line on standard output, with `file`, `line`, `rule`,
  `severity` (`high` or `low`), `message`, `quote`.
- Rules: `relative-time`, `back-reference`, `unexpanded-abbreviation`, `missing-path`,
  `unlinked-ticket`, `long-sentence`. `--root` names the directory against which
  `missing-path` resolves paths.
- Exit code 0: no findings. 1: findings. 2: wrong call or unreadable file; standard
  output is then empty and the reason is on standard error.

Check the exit code, not only the output. Exit 2 also prints nothing, and an empty
output then means "nothing was checked", not "clean" (global rule `filter-validation.md`).
Exit 2 from a wrong call or an unreadable file: correct the call and run the precheck
again. If the precheck cannot run at all (no `uv`), run the rounds anyway and write
`precheck not run: <reason>` at the top of the result.

Fix each `high` finding or write down why it does not apply. Judge each `low` finding.
If your model may not write the text, send the findings to the writer as in section 6,
step 4. Write each reason why a finding does not apply into the result.
Precheck findings do not count as a review round.

The script is mechanical. It finds no meaning, no missing steps, and not whether the
reader knows a term. German passive voice is left to LanguageTool, which is optional:

    languagetool-commandline -l de-DE -e PASSIVE_SENTENCE_DE,FILLER_WORDS_DE FILE

Get it through the skill `nix-shell`. Measured offline on 2026-11-29: LanguageTool 6.6
found 4 of 9 passive sentences (about 44%); a naive regular expression found 2 of 9
(about 22%) and flagged every future-tense sentence as passive.

## 3. Roles and briefs

Each role is a fresh agent without access to the session: in Claude Code the `Agent`
tool with a general-purpose type, never a fork; in a Workflow script a plain `agent()`
call.

| Role | Task | Checklist |
|---|---|---|
| Closure | Every term is common knowledge for the reader or defined in the text; nothing points at the session | the categories in section 4, group A |
| Reader test | (a) Paraphrase: for each section, say in your own words what it claims and what it requires, list your open questions and every place where you had to guess. (b) Procedure test: walk through each instruction with only the document and report every step where you had to assume something. (c) Kind of text: each chapter, or a short text as a whole, keeps one Diátaxis kind (`mixed-diataxis`) | document-kinds.en.md, "Questions to classify a chapter" |
| Consistency | Time, logic, actors, triggers, purposes | consistency.en.md, "## Reviewer checklist"; statements.en.md, "Actor, trigger, purpose check" |

A skill may add a fourth role with its own checklist and category; the author starts it as a fresh agent with the same brief as the other roles, and its findings follow section 4 and the stop rules of section 7 (owner approval of 2026-11-30).

The procedure test runs steps only where that is safe: in a scratch directory or a
sandbox, never against shared systems. Otherwise it reads the steps and reports what it
would have to assume (inference).

No role plays a novice. Persona prompts make models perform almost perfectly instead of
like a beginner, so a "beginner" persona does not simulate the missing knowledge.

Reviewers run on Opus; without an Anthropic model (Codex, opencode), on a Sol-class
model (global rule `model-selection.md`). Set `model` explicitly in every call, because
an agent without it inherits the session model. In Codex, start each reviewer as a
fresh sub-run, as in [delegation](delegation.md), section 7:

    codex exec -m <Sol-class model> -o REPORT - < BRIEF

If you cannot start a fresh agent with a reviewer model, hand the draft to the caller
(the agent or user that started your run), with `unreviewed` as the first line of your
result (your report or hand-over message, never the text itself), and publish nothing.
A caller that runs the rounds removes the marker; a user as caller may also choose a
headless run ([delegation](delegation.md), section 4).

**The reviewer brief holds:** the path of the current draft; the intended reader, which is the
least-informed reader who must act on the text; where the co-located documents live
(repository path, wiki space, ticket project), or "none", in which case every term must
be defined in the text; the role and its checklist; the output format (quote, category,
severity, fix, and for the reader test the paraphrase).

**The reviewer brief must not hold:** a summary of the session; hints about weak spots; a list
of terms the author considers known; earlier findings; the diff or the list of changes;
the author's facts. Anything in the brief is context that the real reader will not have.

A reference to a glossary or another document counts as a definition only when that
document is stored together with this one (same repository, same ticket system, same
wiki) and the text says where to find it.

## 4. Categories

Each finding carries exactly one category. The identifiers are fixed, because the
workflow script ([delegation](delegation.md), section 8) counts them.

**A. Closure** (reviewer: closure)

- `undefined-term`: a term, abbreviation, option or component name from outside the
  team that is neither common knowledge for the reader nor defined in the text.
- `internal-jargon`: a name that exists in the repository or the team (module, host
  nickname, team abbreviation) and is used without a definition or a co-located link.
- `session-coinage`: a name coined during the session and stored nowhere: a nickname
  for an approach, a variable, a branch, a "plan B", "the first option".
- `dangling-reference`: a back-reference with no target in the document: "as
  discussed", "the above", "the earlier finding", "this change" when the text never
  says which change.
- `locator-missing`: an identifier with no locator: a ticket key, a PR number, or a
  file path that the reader cannot open from the text alone.

**B. Reader** (reviewer: reader test, except where noted)

- `unanswered-question`: a question that the reader must ask to understand or act and
  that the text does not answer.
- `writer-only-knowledge`: assigned by the author, not by a reviewer. The paraphrase
  differs from the author's facts, so the text relies on knowledge only the writer had.
- `mixed-diataxis`: a chapter mixes kinds of text beyond what
  [document kinds](document-kinds.en.md), Questions 5 to 7, allow (for example a how-to
  step inside a reference table, Question 6).

**C. Statements and consistency** (reviewer: consistency)

- `non-causal-condition`: a condition that can only be decided with knowledge of the
  future ("when the user has entered the last digit").
- `passive-no-actor`: a passive sentence whose actor the reader needs and cannot infer.
  In a procedure, every step whose actor the reader cannot tell from the step itself is
  `passive-no-actor`, `high` (statements.en.md, "Actor, trigger, purpose check").
- `missing-trigger`: an action without the event or state that starts it.
- `missing-purpose`: a rule or step without the reason the reader needs to apply it to
  a new case.
- `missing-bound`: a wait, retry or promise with no limit ("eventually", "until it
  works", "never"), or a timeout that does not say what happens when it expires (the
  bounded case of section 5, `low`).
- `unsourced-fact`: a fact that can change, with no absolute date, source or certainty
  label (consistency.en.md, "Dates, sources, certainty").
- `inconsistency`: one concept under two terms, two units, numbers or counts that do not
  agree, steps that use a result before it exists, two rules with overlapping scope
  and different results, or a statement that contradicts the facts or a co-located
  document.
- `lost-qualifier`: assigned by the author, not by a reviewer, because reviewers never
  see the old version. A number, a quote or a hedge ("about", "can", "measured on")
  that an edit dropped or made more certain. Sources: `prose-precheck.py --compare` and
  the author's own check (section 6).

## 5. Severity

Severity follows the effect on the reader, not the category. A severity named for a
case in this skill is the minimum; the definitions below raise it to `blocking` when the
reader would act wrongly.

- **blocking:** the reader acts wrongly or cannot act; a fact is wrong; two rules give
  different results for the same case. Example: a runbook step uses a token that a
  later step creates.
- **high:** the reader has to guess or ask, and a later reader will likely misread the
  passage. Example: "restart the worker" in a system with three kinds of worker.
- **low:** the reading slows down, but the reader recovers from the text alone.
  Example: an abbreviation spelled out only in its second use.

Two cases of waiting and retrying look alike and get different severities:

- **Bounded, last failure not described:** a retry or timeout with a limit, whose
  final failure the text does not describe. Example: "The client retries once after
  5 s." This is a missing detail: `low`, unless the missing failure path makes the
  reader act wrongly; then `blocking`.
- **Unbounded:** a wait or promise with no limit at all ("eventually", "until it
  works", "never"). Example: "The client retries until the server responds." Nothing
  can be decided or tested without a bound, so this is `missing-bound`, `high`;
  `blocking` when the reader would act wrongly.

The `severity` values of the workflow script's schema ([delegation](delegation.md),
section 8) are `blocking`, `high`, `low`.

**Not a defect.** These patterns look like findings and are not. A reviewer who still
flags one reports it with severity `low` at most. The examples are invented.

- A trigger that is a state holding now and decidable now: "While the import queue is
  empty, the scheduler pauses the importer." It is neither a missing trigger nor a
  non-causal condition.
- An obligation with a deadline that is checked afterwards: "The nightly export must
  finish within two hours."
- A passive whose actor is irrelevant to the reader or obvious: "The lock file is
  created in `/tmp`." This does not hold in a procedure, where the reader must know who
  acts: in a procedure, every step whose actor the reader cannot tell from the step
  itself is `passive-no-actor`, `high`.
- A statement that looks back: "The display shows the last digit entered."
- A count that matches its list, and a defined term used the same way throughout: "The
  check has three steps:" followed by three steps.

## 6. The loop

A **round** means: every reviewer reads the **whole** current version, freshly
started, without hints. A round never checks only the changed lines, because a fix can
break text that it did not touch.

The author does these steps; reviewers only report.

1. Collect the findings of all reviewers. Compare each reader-test paraphrase with your
   facts. Each difference is a `writer-only-knowledge` finding: fix it in step 4, or
   decide that the reader does not need it and say so in the result.
2. Decide each finding: fix it, or reject it with a reason. A reviewer can be wrong, and
   assistants tend to agree with objections that are false. Reject on evidence, not to
   save work.
3. Before fixing, copy the reviewed version to a scratch file (OLD); step 7 compares
   the fixed version (NEW) with it.
4. Apply the fixes. The author applies fixes to text that the author may write (section
   "Which Model Writes" in `SKILL.md`). For text that the author's model may not write,
   send the findings and the facts back to the writer in a new brief, without the
   session history.
5. Every fix replaces text or names the case it decides. A fix that adds a missing
   definition, path or reason is fine; a note appended while the sentence it corrects
   stays is no fix, because it leaves the old sentence standing next to the new one.

       Before (appended): The job retries three times. Note: after a timeout it
                          retries five times.
       After:             The job retries five times after a timeout and three times
                          after any other error.

   The before version still says "three times" without a limit, which is false for
   timeouts. The after version decides both cases in one sentence.
6. Check the change as new text before the next round. If the author applied the fix,
   the author rereads each changed passage against the checklists, as if someone else
   had written it; if the writer applied it, the author checks facts only and sends
   checklist doubts back to the writer in the next brief.
7. In both cases the author runs the comparison:

       uv run --frozen <skill dir>/scripts/prose-precheck.py --compare OLD NEW

   Each output line has `kind` (`number`, `hedge`, `quote`), `status` `missing`,
   `item`, `old_count`, `new_count`. Exit code 0: nothing lost. 1: items lost. 2: wrong
   call or unreadable file; standard output is then empty and the reason is on standard
   error. If the author applied the fix, the author restores each missing item or
   records why it was dropped on purpose; if the writer applied it, the author sends
   the missing items back to the writer in the next brief. Then check by hand what
   `--compare` does not see: dates, sources, the scope of a claim, other qualifiers,
   and every claim that became more certain ([consistency](consistency.en.md), "Keep
   qualifiers when rewriting").
8. Apply the stop rules of section 7; if none applies, start the next round with new
   reviewers.

A paraphrase difference, as an example. The draft says: "Run `sync-cache` before the
deploy." The paraphrase says: "Run `sync-cache` at some point before deploying; the
host is not stated." The author's facts: on the build host; the cache expires 10
minutes after `sync-cache` ends. Fix: "On the build host, run `sync-cache`, then start
the deploy within 10 minutes. If the deploy has not started after 10 minutes, run
`sync-cache` again, because the cache expires 10 minutes after `sync-cache` ends." The
fix ties the window to `sync-cache`, which has already happened, and not to the deploy,
which has not (a non-causal condition otherwise).

## 7. Stop rules and the question to the user

- **Done:** a round has no `blocking` or `high` finding apart from failed fixes (next
  item). Low findings alone start no new round. The author may fix them only while a
  round remains in the current block (rounds 3, 6, … with a user; round 6 without a
  user); the fix then starts one more round. After the last round of the block, list
  them in the result. While a failed fix is open, publish nothing: show the open
  items to the user and publish after the user agrees; without a user, put them at the
  top of the result.
- **Failed fix:** a `blocking` or `high` finding that the author tried to fix and that
  a later round reports again (same category, same passage) means that the fix failed.
  Stop work on that item and ask the user; without a user, list the item as open at the
  top of the result. Keep working on the other findings. A finding that the author
  rejected with a reason and that comes back is neither open nor a failed fix; list it
  with the reason in the result.
- **Every third round:** after rounds 3, 6, 9 and so on that still had `blocking` or
  `high` findings other than failed fixes, show the counts per round and ask the user which
  block to run next. Always offer these options: another block of three rounds as before; a
  closing block (next item); stop. There is no fixed last round; the user decides. Example
  with invented counts:

      | Round | blocking | high | low | new | repeated |
      |---|---|---|---|---|---|
      | 1 | 2 | 5 | 4 | 11 | 0 |
      | 2 | 0 | 3 | 2 | 4 | 1 |
      | 3 | 0 | 1 | 2 | 2 | 1 |

  A finding is `repeated` when an earlier round already reported it (same category, same
  passage).
- **Closing block:** a block of at most three rounds in which the author fixes only
  `blocking` findings. The author fixes no `high` or `low` finding and lists them in the
  result. The block is done after the first round without a `blocking` finding, apart from
  failed fixes. If its third round still has one, ask the user again with the same options.
  Inside a closing block, only `blocking` findings count for "Done" and for "Every third
  round". When the block is done and `high` findings remain, show the result and publish
  only after the user agrees; without a user, put them at the top of the result.
- **No user reachable** (a Workflow step, a headless run): run up to six rounds, then
  stop. Put the open findings at the top of the result. Publish, commit or hand over
  nothing silently: the caller or the user decides.
- When the user declines another block, stop the same way.

Repetition is judged by the author. A script that compares quotes exactly misses a
finding whose passage the fix has reworded; treat its count as a lower bound
(inference).

## 8. Origin, rationale, limits

**Origin:** the owner's request of 2026-11-29 (rounds on request instead of a stop after
three; six rounds without a user; a review from the later reader's view), and a
literature search of the same day (not stored; its sources are listed below, as cited
there; not reread for this file). Four of the five closure categories (all but
`internal-jargon`, which is new on 2026-11-29) and the brief rules come from the former
fresh-eyes review that `SKILL.md` held before 2026-11-29, which this file replaces;
their origin is unknown.
The exception for a hidden actor in a procedure step (section 5, "Not a
defect") comes from a test of 2026-11-29, in which reviewers missed such a step.
The closing block (section 7) comes from the owner's decision of 2026-12-05. A run on the
same day showed why: six rounds with fresh reviewers found 4 to 8 new `high` findings
per round, and the files grew by about a quarter, so no round was ever clean.

**Rationale:**

- Writers predict reader problems poorly, and warnings do not remove the bias. So the
  check needs a reader who lacks the writer's knowledge.
- A model cannot pretend to lack knowledge. It can restate what a text says and follow
  steps with only the text. The paraphrase and the procedure test use those abilities.
- Fixes add defects, and rewriting makes claims more certain. Hence the whole-text
  rounds, the check of the change as new text, and `--compare`.
- Self-correction without an outside signal can make text worse, and assistants agree
  with false objections. Hence the decision with evidence in step 2 of the loop.
- Rules that only grow are followed less. Hence "replace or name the case".
- Fresh reviewers keep finding new `high` findings, and each fix adds text that invites
  more. Fixing only `blocking` findings gives the loop an exit that does not depend on the
  reviewers running out of findings. Hence the closing block.

**Limits:**

- The review shows that a text is closed and consistent for a model reader. It does
  not prove that a human reader understands it; only real readers show that.
- Fresh reviewers share the writer's model family, and models favour their own text.
  Some defects survive every round.
- The block size of three and the ceiling of six are the owner's choice, not a measured
  optimum. Small rounds follow Nielsen's advice for user tests, which were not run on
  prose.
- The precheck covers only the six mechanical rules in section 2.
- The closing block leaves `high` findings in the text; the user sees them in the result
  and decides. It is an option, not a default, and whether it terminates is unmeasured.
- Expiry: when a measured reader test (people or a calibrated tool) replaces the
  model reviewers, revisit this file.

## Sources

Cited after a literature search of 2026-11-29 (not stored; its sources are listed
below). Certainty of all figures below: unknown (reported by the literature search of
2026-11-29; the originals were not reread for this file).

- de Jong, M. and Lentz, L. (1996): 15 technical writers "only predicted a small
  proportion of the reader feedback".
  <https://research.utwente.nl/en/publications/expert-judgements-versus-reader-feedback-a-comparison-of-text-eva/>
- Tullis and Feder (2022): "eliminating or reducing the expertise bias is difficult".
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC9794110/>
- Persona prompts: "Standard persona prompting yields near-perfect, deterministic
  performance". arXiv 2608.30033. <https://arxiv.org/abs/2608.30033>; also arXiv
  2512.18880. <https://arxiv.org/abs/2512.18880>
- Self-preference of LLM evaluators: Panickssery et al. (2024).
  <https://arxiv.org/abs/2404.13076>
- Certainty drift: from 20% after one rewrite to 40% after five, in one model. arXiv
  2606.07951. <https://arxiv.org/abs/2606.07951>
- Self-correction without feedback: Huang et al. <https://arxiv.org/abs/2310.01798>
- Sycophancy: Sharma et al. <https://arxiv.org/abs/2310.13548>
- Instruction count: about 68% followed at 500 instructions (IFScale).
  <https://arxiv.org/abs/2507.11538>
- Small rounds: Nielsen. <https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/>
- Fixes that add bugs (about 7% in software): Capers Jones, through a secondary source;
  no figure for prose exists.
  <https://www.cioreview.com/leadership-perspectives/software-quality-in-2016-the-state-of-the-art-nid-15138-cid-112.html>
