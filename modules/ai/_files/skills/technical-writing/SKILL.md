---
name: technical-writing
description: "Use when creating or changing technical documents, in particular every Markdown and AsciiDoc file unless the user explicitly says otherwise, and when writing commit messages, error text, explanations, reports, or summaries. Applies especially to Jira tickets, pull request descriptions, and review comments: always start these with a TL;DR summary. Combines Strunk, ASD-STE100 (Simplified Technical English), and ISO 24495-1 (plain language), for English and German text. Decides which model may write a text (section Which Model Writes); fresh agents review text that leaves the session (reference cold-review). References cover one Diátaxis kind per text or chapter (document-kinds), actor, trigger and purpose (statements), time, logic, dates and sources (consistency), delegation, and rules with origin and rationale (writing-rules). Triggers: README, docs, rules, skills, unclear text, AI-sounding text, unslop, consistency, Diátaxis, how-to, cold review."
allowed-tools: Read(references/*) Bash(zsh *) Bash(uv run --frozen *) Read
---

# Writing Clearly and Concisely

This skill makes technical text clear, correct and complete for a reader who was not in the session.
Load only the rows of "What to Load" that your task needs.

# What to Load

| If you ... | read |
|---|---|
| write or change any text in scope | this file |
| write a ticket, pull request description or review comment | [ticket-pr-review.md](references/ticket-pr-review.md) |
| write a README, ADR, runbook, design document or any text with chapters | [document-kinds.en.md](references/document-kinds.en.md) |
| describe behaviour, write a numbered procedure or runbook, or write an instruction for an agent | [statements.en.md](references/statements.en.md) |
| write waits, deadlines, retries, numbers, dates or sources, or shorten or rewrite a text | [consistency.en.md](references/consistency.en.md) |
| delegate a text, write strings in code, or have no allowed writer | [delegation.md](references/delegation.md) |
| finish a text that leaves the session | [cold-review.en.md](references/cold-review.en.md), the master of the Cold Review |
| write a rule in any document, a skill or a memory note | [writing-rules.md](references/writing-rules.md) |
| choose wording and sentence length | [Simplified Technical English (STE)](references/simplified-technical-english.en.md); the wording of procedure steps: section 5 |
| set structure and audience | [plain language](references/plain-language.en.md) |
| set punctuation and lists, or write examples | [editorial mechanics](references/editorial-mechanics.en.md) |
| fix a text that is hard to follow | [reader comprehension](references/reader-comprehension.en.md) |
| cut needless words, check ratios | [Strunk rules and quantities](references/strunk-and-quantities.md) |
| fix machine-sounding prose | [anti-tropes](references/anti-tropes-instruction.md), [signs of AI writing](references/signs_of_AI_writing.md) |
| run the mechanical check | `scripts/prose-precheck.py` (call below, contract in its docstring) |

German text: load the file with the same name and `.de.md` instead of `.en.md`, where one exists.
Each reference carries the origin, rationale and limits of its rules;
those of this file's sections are in [writing rules](references/writing-rules.md), "Inherited sections".

Precheck call: `uv run --frozen <skill dir>/scripts/prose-precheck.py --lang auto --root <repo> FILE...`

# Scope

This skill applies, unless the user explicitly says otherwise, when you create or change a technical document,
in particular every Markdown (`.md`) and AsciiDoc file (`.adoc`, `.asciidoc`),
because people and agents read these files later, without the session.

Limits:

- Files that a tool generates, such as a changelog or a lock file, are out of scope.
- Replies in the running conversation: only Core Principles and Readable on the First Pass apply.
- Code comments, docstrings, and log and exception messages for maintainers: only Core Principles and the rules on examples
  ([editorial mechanics](references/editorial-mechanics.en.md), section 10, in German section 11) apply.
- Durable text for agents (skills, rules, memory notes): Core Principles, Readable on the First Pass,
  and the STE, plain-language, reader-comprehension and Strunk references are advisory
  (apply them where they help; a reviewer reports a style breach that leaves the reader able to act at most as `low`,
  and the author may keep it without a reason; the categories and severities of the cold review still apply);
  all other rules, document-kinds included, stay mandatory (owner's decision of 2026-11-29).

# Which Model Writes

The reader of a text decides which model writes it, not the file type or its location.
Model classes: global rule `model-selection.md`.

| Text | Who writes |
|---|---|
| For people, published or read directly: tickets, pull request texts, review comments, Slack messages, ADRs, READMEs, docs, reports, UI texts | Opus or Sol class; never Fable or Astra (except the design exception below) |
| Durable for agents: skills, rules, memory notes | Opus or Sol class; Fable or Astra only with approval (`model-selection.md`) |
| Transient for agents: briefs, intermediate results, finding lists, JSON | any model |
| Code comments, docstrings, log and exception messages for maintainers | the session model or the coding step; no Cold Review |
| Commit messages | any model |
| Replies in the running conversation | the session model |
| Fits no row | as "For people" |

Design exception: Fable writes the UI texts inside its own 2D design draft.
The user then decides whether these texts stay or Opus or a Sol-class model writes new ones
(`model-selection.md`, section "Design, Bilder und GIFs").
The draft and its UI texts get no Cold Review.
A Cold Review happens on the finished product; how depends on how it is built and who reads it.

**Before you write, check your model class against this table;** if it may not write the text,
delegate with a brief or return facts, also when the task says "write", in a workflow step, a test, or a file.
No allowed writer reachable: post nothing and ask the user;
if the run cannot ask, return only facts, marked as input for a writer.

[Delegation](references/delegation.md), "Rules behind the table", holds the rest:
two audiences, transient versus durable, report versus reply, origin, rationale, limits.

# Always

For every text in scope:

1. Start tickets, pull request descriptions and review comments with a TL;DR
   ([ticket-pr-review.md](references/ticket-pr-review.md)).
2. Run the precheck (call above) and check its exit code; text that is no file goes through a scratch file.
3. A text of the rows "For people" and "Durable for agents" passes the Cold Review before it leaves the session
   ([cold-review.en.md](references/cold-review.en.md)). The author runs it; the user is asked after every third round;
   without a user, up to six rounds.

# Writing Rules

Every rule in a technical document (a standing instruction that outlives the task) carries origin, rationale and limits,
once per section that gives rules.
A procedure or how-to step is not a rule; it gives at most one sentence of reason, where the reader needs it to decide a new case, and none when its heading states the purpose.
If the origin is unknown, write "origin unknown"; never invent one.
Details and example: [writing rules](references/writing-rules.md).

# Core Principles

Make the paragraph the unit of composition: one topic per paragraph.

Use active voice:
"The database stores the record" not "The record is stored."
Keep the passive only when the actor is unknown or irrelevant to the reader,
or when naming the actor would blame the user in an error message
([statements](references/statements.en.md), section 3).

Put statements in positive form:
Say what is,
not what isn't.
"He thought Latin useless" not "He did not think Latin was useful."

Use definite, specific, concrete language:
"It rained every day for a week" not "A period of unfavorable weather."

Keep related words together:
Don't separate subject from verb or verb from object unnecessarily.
"In 1865 he published his work" not "He published, in 1865, his work."

Place emphatic words at sentence end:
"Although improvements occurred, crime increased" not "Crime increased, although improvements occurred."

If a rule makes a sentence worse, rebuild the sentence or leave it alone.
A sentence that obeys every rule and still sounds mechanical has failed.

# Readable on the First Pass

Concise is not the same as compressed.
A reader follows a text on the first read when each sentence names its subject,
each conclusion shows its reason,
and no function word has been cut to save a token.
Lead with the claim, not with a denial of something nobody said.
Give code a real verb: "returns False", not "swallows the error".

Patterns and the reread checklist: [reader comprehension](references/reader-comprehension.en.md), section 9.

# Edit Ruthlessly

1. Draft without constraint
2. Replace vague with specific
3. Eliminate needless words ([Strunk rules and quantities](references/strunk-and-quantities.md))
4. Apply the Core Principles
5. Reread once as the reader, using the checklist in [reader comprehension](references/reader-comprehension.en.md#9-reread-once-as-the-reader)
6. Check that each section that gives rules has origin, rationale and limits (section Writing Rules)
7. Run the precheck script (section Always) and check its exit code
8. For text in the scope of the Cold Review, run it ([cold review](references/cold-review.en.md))

For durable agent text, steps 2 to 5 are advisory (Scope); steps 6 to 8 stay mandatory.
