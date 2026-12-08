# Delegation: how a text reaches an allowed writer

## Contents

- [Rules behind the table](#rules-behind-the-table)
- [1. Delegate instead of switching models](#1-delegate-instead-of-switching-models)
- [2. The brief](#2-the-brief)
- [3. Check and post the draft](#3-check-and-post-the-draft)
- [4. No allowed writer reachable, a user can be asked](#4-no-allowed-writer-reachable-a-user-can-be-asked)
- [5. Runs that can neither delegate nor ask](#5-runs-that-can-neither-delegate-nor-ask)
- [6. Strings in code](#6-strings-in-code)
- [7. Reviewer model and a review without subagents](#7-reviewer-model-and-a-review-without-subagents)
- [8. Workflow script for the cold review](#8-workflow-script-for-the-cold-review)
- [9. Origin, rationale, limits](#9-origin-rationale-limits)

`SKILL.md`, section "Which Model Writes", decides which model may write a text.
This file holds the mechanics of delegation for the case where the session model may not write it,
and the reviewer model and workflow script for every cold review (sections 7, 8).
Model classes (Fable, Opus, Sonnet, Haiku; Astra, Sol, Terra, Luna)
are the ones in the table of the global rule `model-selection.md`
(source: `modules/ai/_files/rules/model-selection.md` in the nix-darwin repository).
That rule dates its example IDs; the classes decide, not the IDs.

## Rules behind the table

The table in `SKILL.md`, section "Which Model Writes", maps each kind of text to the models
that may write it. These rules decide the cases that the table rows do not show:

- **Two audiences:** a file that people read directly and agents also load, such as a
  README, `AGENTS.md` or `CLAUDE.md`, follows the row "For people".
- **Transient or durable:** a file that an agent reads once for a task, such as a finding
  list or a draft for the next step, is transient agent text. Text that agents reload in
  later sessions, such as a skill, a rule or a memory note, is durable agent text.
- **Summaries and reports:** a summary or report for a person is a reply while it stands
  inside the chat reply. When it is saved, posted or sent, it is text "For people".
- **Transient text that reaches a person:** before an agent saves, posts or sends transient
  text to a person, an allowed writer rewrites it as text "For people"; quoted or summarised
  inside the chat reply, it is a reply.
- **Strings in code:** section 6.
- **Design exception:** Fable writes the UI texts inside its own 2D design draft, in about
  their final length, never placeholder text. After seeing the draft, the user decides: the
  texts stay, or Opus or a Sol-class model writes new ones. The draft and its UI texts get no
  Cold Review. A Cold Review happens on the finished product; how depends on how that product
  is built and who reads it. The exception covers only UI texts in the draft, not skills,
  rules, memory notes, READMEs or docs (skill `model-selection`,
  `references/design.md`).
- **Fits no row:** the text follows the row "For people".
- **No allowed writer reachable:** post nothing and ask the user (section 4); if the run
  cannot ask, return only facts, marked as input for a writer (section 5).

**Origin:** the owner's decisions of 2026-11-29 (agent text, commit messages, replies,
reports). The row for code comments: the owner's decision of 2026-11-29 (session model or
coding step). The ban on Fable
and Astra for text for people: origin unknown; for design tasks, the owner's request of
2026-11-17 (skill `model-selection`, `references/origin.md`). The design exception: the owner's request of
2026-12-02, including that the draft gets no Cold Review. The self-check before writing (`SKILL.md`,
section "Which Model Writes") comes from a test of 2026-11-29.

**Rationale:** the reader sets what an error costs. A person cannot repair a defect in a
text that reaches them, and agents reread durable text in every later session. Transient
text is checked by the next step before anyone uses it. The design exception lets the user
judge a design with real texts, because placeholder text hides length and layout problems.

**Limits:** the table and these rules choose only the writer. Every other rule of the skill,
such as the cold review, keeps its own scope.

## 1. Delegate instead of switching models

Do not switch models in the running session,
because a switch discards the prompt cache and is expensive.
Start a separate run with a brief instead.

- **Claude Code:** the `Agent` tool with `subagent_type: "general-purpose"` and `model: "opus"`,
  never a fork (a fork inherits the session).
  The brief of section 2; the writer writes the draft to a file and returns the path.
- **Codex:** the default model is the one that its configuration sets.
  If that model is not of the Sol class, start a sub-run with a Sol-class model:
  `codex exec -m <Sol-class model> -o DRAFT - < BRIEF`,
  with the brief of section 2 and its output rule for a headless run.
- **opencode:** not covered here; follow section 4.

Set `model` explicitly in every `Agent` and `agent()` call,
because a subagent without `model` inherits the session model
(global rule `model-selection.md`; skill `model-selection`, section "Setting the Model").

## 2. The brief

The writer does not see the session, so the brief holds everything it needs:

- the instruction to load the skill technical-writing (in Codex: the path of its `SKILL.md`)
- purpose and medium (Jira wiki markup, Bitbucket Markdown, Slack)
- the reader
- the language: the language of the existing discussion;
  for a new document, the language of the surrounding documents; if there are none, the user's language
- the facts, as bullet points
- the required parts
- a length limit and the output: the output file;
  for a headless run, the draft as the only output (no path, no status line),
  which the command writes to `DRAFT`

A required part is, for example, the attribution footer:
the footer line that the posting skill requires, such as `bitbucket-pr`.
Another one is a prompt that the text must quote.

The brief holds no session history.
Anything else in it reaches the writer as context that the reader will not have.

## 3. Check and post the draft

The delegating agent checks the draft for facts and required parts only, not for style,
and never edits it.
The delegating agent is the author
([cold review](cold-review.en.md), introduction, "Five names in this file"):
it starts the reviewers and sends the findings, with the facts and the path of the current draft,
to a new writer run.
It also runs the precheck on the draft (cold review, section 2)
and sends `high` findings to the new writer run, like review findings.

- Wrong facts go back to the writer as a corrected brief.
- Cold-review findings go back the same way ([cold review](cold-review.en.md), section 6).
- When the loop ends with no blocking or high finding,
  the delegating agent posts the final draft unchanged,
  through the posting route of the skill that asked for the text:
  for example `--file` in `jira`, stdin in `bitbucket-pr`.
- Otherwise, also when only failed fixes are open, it posts nothing,
  shows the open findings to the user, and posts only after the user agrees;
  without a user it hands back the findings (cold review, section 7).

Re-briefs follow the stop rules of cold review, section 7:
a wrong fact that a later draft repeats is a failed fix;
ask the user, or without a user list it as open at the top of the result.

## 4. No allowed writer reachable, a user can be asked

This covers a run without subagents, a run whose agent tool reaches no allowed model,
and a delegation that failed.
It does not cover the sub-runs of section 1 (an `Agent` call in Claude Code,
a `codex exec` sub-run in Codex), which need no consent.

1. Post nothing.
2. Ask the user how the text gets written: by the user, or by a headless run (step 3) if a CLI exists.
3. If a CLI of another agent with an allowed model exists on this machine, offer a headless run
   with the brief of section 2 in a file (`BRIEF`) and the draft written to `DRAFT`:
   `claude -p --model opus < BRIEF > DRAFT`
   or `codex exec -m <Sol-class model> -o DRAFT - < BRIEF`.
   After the user's consent, the agent runs it. Otherwise skip this step.

If no CLI exists, or the user declines and writes nothing, return only facts as in section 5 and stop.
Continue with section 3 only when a draft exists.
Start the reviewers with the same CLI (`claude -p --model opus < BRIEF > REPORT`,
or the Codex command of section 7), also only after the user's consent.
A sub-run that the session's own tool starts (an `Agent` call in Claude Code, `codex exec` from Codex)
needs no consent; a CLI of another agent always needs it.

## 5. Runs that can neither delegate nor ask

An example is a step of a workflow (a script for the Workflow tool of Claude Code)
that forbids subagents and runs on a model that may not write the text.

- Write none of the text that your model may not write (`SKILL.md`, table): no prose for people,
  and no durable agent text without the approval that the table names.
- Return the facts as bullet points or data, with this exact first line:
  `FACTS FOR A WRITER, NOT FINAL TEXT`.
- A step that must produce a file writes only the facts into it, with the same first line.
- The caller (the agent or user that started the run), or a later step with an allowed model, writes the text.
- If no later step writes it, the caller tells the user that only facts exist.

## 6. Strings in code

- A message that any end user can see, also through an exception or an API
  (UI texts, user-facing error messages), is text for people.
  So is a CLI message that a user of the tool reads.
  skill `model-selection` (`references/design.md`) also gives UI texts to Opus or a Sol-class model,
  except the UI texts inside Fable's 2D design draft (design exception, "Rules behind the table").
  The coding step takes over the draft's UI texts unchanged.
  These are the texts that the user kept, or the new texts that Opus or a Sol-class model wrote.
  Their Cold Review happens on the finished product.
  The coding step delegates all other such strings as in sections 1 to 3, the Cold Review included,
  and pastes the final draft unchanged.
  If it cannot delegate, it follows section 4, or section 5 when it cannot ask the user.
- Log and exception messages written for the maintainers are part of the code,
  and the coding step writes them;
  if such a message also reaches an end user (through an API or an exception), the first bullet wins.

The split resolves a conflict between two rules:
the skill makes UI and error text human-facing,
and `model-selection.md` gives programming to Sonnet or Terra.
Status: the owner confirmed this split on 2026-11-29; the design exception for UI texts in
Fable's 2D draft (Rules behind the table) was added by the owner's request of 2026-12-02.

## 7. Reviewer model and a review without subagents

Reviewers report and do not edit;
the procedure test may run steps in a scratch directory (cold review, section 3).
Reviewers run on Opus; without an Anthropic model (Codex, opencode), on a Sol-class model
(`model-selection.md`).
Set `model` explicitly in every call (section 1).
In Codex, a fresh reviewer is a sub-run as in section 1:
`codex exec -m <Sol-class model> -o REPORT - < BRIEF`, with the reviewer brief of cold review, section 3.

If you cannot start a fresh agent with a reviewer model,
hand the draft to the caller (the agent or user that started your run),
with `unreviewed` as the first line of your result
(your report or hand-over message, never the text itself), and publish nothing.
A caller that runs the rounds removes the marker;
a user as caller may also choose a headless run (section 4).

## 8. Workflow script for the cold review

The script below drives the loop of [cold review](cold-review.en.md), sections 6 and 7,
in a script for the Workflow tool of Claude Code
(skill `workflow-authoring` explains `agent()` and `parallel()`).
For an ADR, README, runbook, skill, rule or a text longer than about a page,
it starts the three roles as three agents.
It was drafted on 2026-11-29 and has not been run as written.
Before you rely on it, run it on a short file with one planted defect,
such as an abbreviation that is never spelled out
([plain language](plain-language.en.md#choose-familiar-words-expand-unfamiliar-acronyms-iso-532)).
The test passes when round 1 reports that passage as `undefined-term`,
the fixed file defines the abbreviation, and the result has an empty `open`.
If it fails, do not use the script; run the loop of cold review, section 6, by hand.

Inputs:

- `args.path`: the draft file.
- `args.reader`: the least-informed reader who must act on the text.
- `args.where`: the location of co-located documents, or "none".
- `args.facts`: the author's facts, for the fix agent only, never for reviewers.
- `args.short`: `true` for a text that gets one agent (cold review, section 1);
  then `ROLES` is one role named `all`, whose prompt names all three checklists.
- `args.maxRounds`: 3 when the caller can ask the user, 6 when it cannot.
- `args.onlyBlocking`: `true` for the closing block ([cold review](cold-review.en.md), section 7):
  the fix step fixes only `blocking` findings, and the script stops after the first round without one.
  The `high` findings stay in `open`; the caller lists them in the result.
- `args.lang` (required): `de` or `en`, the language of the draft; it selects `cold-review.de.md`
  or `cold-review.en.md`. The script stops with an error at the start if it is not `en` or `de`.
- `args.state`: the `state` of the previous result when the caller starts the next block, else omitted.

Precondition: before the script, the caller runs the precheck on `args.path`
(cold review, section 2).
Exit 1: fix each `high` finding or record why it does not apply;
if your model may not write the text, send the findings to a writer run as in section 3.
Exit 2: correct the call and run it again;
without `uv`, start the script and write `precheck not run` at the top of the result.

A script cannot ask the user, so it stops after `args.maxRounds` rounds
and returns the open findings for the caller to show first.
`rounds` holds one row per round (blocking, high, low, new, repeated).
A caller with a user shows the table `rounds` (cold review, section 7) after the script returns,
asks before starting it again, and passes `state` and `maxRounds: 3` (the block size) when it starts the next block.
`open` refers to the version that the last reviewers read;
the script never fixes after the last review, so a result without `unreviewed` is always reviewed.
A finding that a later round reports again (same category, same passage) is a failed fix:
the script stops work on that item,
keeps it in `repeated` for the caller, and goes on with the other findings.
It compares quotes exactly, so its count of repeated findings is a lower bound.
`low` holds the low findings of the last round. The caller lists them in the result.
It may fix them in two cases only, and then starts the script again with `state` (cold review, section 7):

- The script stopped clean before round `args.maxRounds`: `maxRounds` is the number of rounds
  left in the current block, so the next round reviews the low fixes, and new findings are fixed
  within the block.
- The user approves another block: `maxRounds: 3`, the block size.

The caller treats the new result like the first one: it shows `open`, `repeated`, `rejected` and the table `rounds`,
and posts only as section 3 allows.
The fix step may reject a finding with a reason;
a rejected finding counts neither as open nor as a failed fix, and the caller shows `rejected` with the result.
`dropped` lists what the fix step removed on purpose after `--compare`.
A reviewer that returns nothing makes the round unfinished, not clean:
the script then returns `unreviewed: true`,
and the caller reports the result as `unreviewed` (section 7).
With `unreviewed`, `open` and `low` belong to the version before the last fix.
A fix step that returns nothing stops the script with `fixFailed` and `unreviewed`:
the file may hold edits that no reviewer read; `open` belongs to the version that the last reviewers read.
The reader test (roles `reader-test` and `all`) must return a paraphrase.

```js
if (args.lang !== "en" && args.lang !== "de")  // never fall back to the English checklists silently
  throw new Error(`args.lang must be "en" or "de", got ${JSON.stringify(args.lang)}`)
const CATS = ["undefined-term", "internal-jargon", "session-coinage", "dangling-reference",
  "locator-missing", "unanswered-question", "mixed-diataxis", "non-causal-condition", "passive-no-actor",
  "missing-trigger", "missing-purpose", "missing-bound", "unsourced-fact", "inconsistency", "lost-qualifier"]
const REPORT = { type: "object", required: ["findings"], properties: { paraphrase: { type: "string" },
  findings: { type: "array", items: { type: "object", required: ["quote", "category", "severity", "fix"],
    properties: { quote: { type: "string" }, category: { enum: CATS },
      severity: { enum: ["blocking", "high", "low"] }, fix: { type: "string" } } } } } }
const READER = { ...REPORT, required: ["findings", "paraphrase"] }  // the reader test must paraphrase
const FIX = { type: "object", required: ["rejected", "dropped"], properties: {
  rejected: { type: "array", items: { type: "object", required: ["key", "reason"],
    properties: { key: { type: "string" }, reason: { type: "string" } } } },
  dropped: { type: "array", items: { type: "string" } } } }
const ROLES = args.short ? ["all"] : ["closure", "reader-test", "consistency"]
const how = role => role === "all" ? "with the checklists of all three roles" : `as role "${role}"`
const key = f => `${f.category}|${f.quote}`  // exact quote: a lower bound for repeats
const MAX = args.maxRounds  // 3 with a user to ask after the run, 6 without
const FILE = `references/cold-review.${args.lang}.md`  // German text gets the German checklists
const st = args.state ?? { seen: [], rejected: [], repeated: [] }  // carried over from the previous block
const seen = new Set(st.seen), rejected = [...st.rejected], repeated = [...st.repeated], rounds = []
let open = [], low = [], dropped = []
const result = extra => ({ ...extra, open, repeated, low, rejected, dropped, rounds,
  state: { seen: [...seen], rejected, repeated } })
for (let round = 1; round <= MAX; round++) {
  const reports = (await parallel(ROLES.map(role => () => agent(  // whole text, no hints
    `Load Skill(technical-writing), follow ${FILE} ${how(role)}. ` +
    `Review ${args.path}. Intended reader: ${args.reader}. Co-located documents: ${args.where}.`,
    { label: `${role}-${round}`, model: "opus",
      schema: role === "reader-test" || role === "all" ? READER : REPORT })))).filter(Boolean)
  if (reports.length < ROLES.length)  // a reviewer returned nothing: unfinished, not clean
    return result({ unreviewed: true, missing: ROLES.length - reports.length, round })
  const all = reports.flatMap(r => r.findings)
  const no = new Set(rejected.map(r => r.key))  // rejected with a reason: neither open nor a failed fix
  low = all.filter(f => f.severity === "low")
  const found = all.filter(f => f.severity !== "low" && !no.has(key(f)))
  const failed = new Set(repeated.map(key))
  const fresh = found.filter(f => !seen.has(key(f))).length
  for (const f of found)  // reported again after a fix: the fix failed, stop work on this item only
    if (seen.has(key(f)) && !failed.has(key(f))) { repeated.push(f); failed.add(key(f)) }
  rounds.push({ round, blocking: found.filter(f => f.severity === "blocking").length,
    high: found.filter(f => f.severity === "high").length, low: low.length, new: fresh,
    repeated: found.length - fresh })
  open = found.filter(f => !failed.has(key(f)))
  const fixable = args.onlyBlocking ? open.filter(f => f.severity === "blocking") : open  // closing block
  if (!fixable.length || round === MAX) break  // clean, or the last review: never fix unreviewed
  fixable.forEach(f => seen.add(key(f)))
  const fix = await agent(`Load Skill(technical-writing), follow ${FILE}, section 6. Facts: ${args.facts}. ` +
    `Copy ${args.path} to a scratch file first, then fix ${args.path} and check the change as new text. ` +
    `Compare each paraphrase in the reports with the facts; each difference is writer-only-knowledge. ` +
    `Fix or reject each finding; give a reason for each rejection, with the finding's key. ` +
    `Run uv run --frozen <skill dir>/scripts/prose-precheck.py --compare <copy> ${args.path} ` +
    `(<skill dir>: the directory of the skill's SKILL.md). On exit 1, restore each missing item ` +
    `or list it in dropped with the reason; on exit 2, put the error into dropped. ` +
    `Fix these findings: ${JSON.stringify(fixable.map(f => ({ key: key(f), ...f })))}. ` +
    `Leave these failed items alone: ${JSON.stringify(repeated)}. Reports: ${JSON.stringify(reports)}`,
    { label: `fix-${round}`, model: "opus", schema: FIX })
  if (!fix) return result({ fixFailed: true, unreviewed: true, round })  // the file may hold unread edits
  rejected.push(...fix.rejected); dropped.push(...fix.dropped)
}
return result({})  // open and repeated go to the top of the result
```

The script lets an Opus agent fix the draft, which the table in `SKILL.md`, section "Which Model Writes",
allows for every row.

## 9. Origin, rationale, limits

**Origin:** the section "Which Model Writes" of this skill before 2026-11-29
(delegation, brief, headless run, facts-only fallback; origin of those rules unknown),
and the owner's decisions of 2026-11-29 on durable agent text, commit messages and replies.
Sections 3 and 7 decide two conflicts:
review fixes against "never edit the draft", and the missing reviewer model.
Section 6 decides a third, strings in code; the owner confirmed that decision on 2026-11-29
and added the design exception on 2026-12-02.

**Rationale:**

- A writer that does not see the session can use only what the brief says,
  so the brief carries the facts and nothing that the reader lacks.
- A delegating agent that edits the draft undoes the choice of writer;
  hence corrections go back as a brief.
- A run that may not write prose can still deliver facts,
  and an allowed writer turns them into text later.

**Limits:**

- The Codex default depends on the local configuration;
  this file does not state it, because it changes.
- Section 6 is the owner's confirmed decision of 2026-11-29, no longer open;
  change it only with a new decision of the owner.
- The script in section 8 is untested.
- Expiry: revisit this file when `model-selection.md` changes its classes,
  or when the session can switch models without losing the prompt cache.
