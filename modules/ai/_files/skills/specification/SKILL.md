---
name: specification
description: "Write and check a specification that describes what the user sees and does, not how the machine works. Parts: the user manual as the specification, worked examples, business rules, use-case flows (main success scenario and extensions), a tagged glossary, quality scenarios, low-fidelity click mocks and a completeness checker. Use when you write, extend or review a specification or its parts. Triggers: specification, Spezifikation, Fachkonzept, user manual as spec, EARS (Easy Approach to Requirements Syntax), Gherkin, Given-When-Then, Specification by Example, Example Mapping, business rules, use case, glossary, ubiquitous language, click mock, wireframe, completeness of a spec. Not for component design, interfaces or flows between components: use `high-level-design`; not for proofs and models of an invariant: use `formal-verification`; not for prose quality alone: use `technical-writing`; not for the visual design of a real UI: use `frontend-design`."
allowed-tools: Read(references/*) Bash(uv run --frozen *) Bash(zsh *) Skill(technical-writing) Skill(grilling) Skill(formal-verification) Skill(high-level-design) Skill(frontend-design:frontend-design) Skill(diagram-renderer) Skill(adr-writing) Skill(testing)
---

# Specification

A specification describes the world of the user and the interface between that world and the machine,
never the machine itself.
Every statement is about something the user can observe, and every statement is feasible in principle.
The specification frames the possible implementations; it does not design one.
The primary artefact is the user manual, written before the product, with concrete examples.
Load only the rows of "What to Load" that your task needs.

Origin: Brooks, *The Mythical Man-Month*, chapter 6: "The manual is the external specification of the product."
Zave and Jackson (Transactions on Software Engineering and Methodology, 1997):
the environment, the machine and implementation bias.
Quotes and limits: [stance](references/stance.md).
Rationale: a statement about the machine fixes one design before anybody has compared designs,
and a reader cannot check it at the interface.
Limits: the stance covers what the specification says; how a component meets it belongs to the design.

# What to Load

| If you ... | read |
|---|---|
| decide whether a statement belongs in the specification, or resolve a conflict between sources | [stance.md](references/stance.md) |
| choose the documents, their audiences and their order, or cut the work into vertical slices | [document-set.md](references/document-set.md) |
| write a single requirement, rule or acceptance criterion and need a sentence template | [statements.md](references/statements.md) |
| write worked examples, example tables or test data, or hand examples to automated tests | [examples.md](references/examples.md) |
| write a flow with its extensions and endings, or move rare cases to a flow catalogue | [flows.md](references/flows.md) |
| define a term, or decide whether a term may appear in user documents | [glossary.md](references/glossary.md) |
| state a quality requirement such as response time or availability | [quality.md](references/quality.md) |
| need a screen sketch or a click mock | [mocks.md](references/mocks.md) |
| check whether the specification is complete, or need the machine-readable conventions | [completeness.md](references/completeness.md) |
| start a new chapter, flow catalogue, rule reference, glossary or quality scenario | [templates/](references/templates/manual-chapter.md): `manual-chapter.md`, `flow-catalogue.md`, `reference-rules.md`, `glossary.md`, `quality-scenario.md`; one manual file may hold several chapters, one per flow id |
| want to see a finished small specification | [example/manual-shipping.md](references/example/manual-shipping.md), the other files of `references/example/` sit beside it |
| build a click mock from the template | `assets/mock-template.html`, rules in [mocks.md](references/mocks.md) |
| run the checker | `scripts/spec-check.py`, call in section Always, exit codes and conventions in [completeness.md](references/completeness.md) |

# Demarcation

This skill owns what the user can observe and which terms apply.
When a question in the last column comes up, load the named skill and stop writing it here.

| Skill | Owns | Hand off when, and what goes over |
|---|---|---|
| `specification` (this one) | observable behaviour, business rules, use-case flows (main success scenario and extensions) at the interface, terms, user-level quality targets, low-fidelity mocks | (owner) |
| `high-level-design` | which component does what, technical interfaces, data and activity flows between components | a sentence names a component, a protocol, a store or a message between parts of the machine; a response-time or availability number that drives a component choice stays here as a quality scenario with a Meter (how the value is measured) and goes over as a requirement with its Q id (`Q-nn`, [quality.md](references/quality.md)); the design goals (its chapter 0) trace to the goals of the specification, so the two goal lists do not drift |
| `formal-verification` | a proof or a model of an invariant | concurrency, crashes or a "for all" claim make examples insufficient; hand over the invariant as a prose rule with its BR ids (`BR-nn`, the id of a business rule, [completeness.md](references/completeness.md)), the examples that cannot cover it and the `Assumption:` lines it relies on ([statements.md](references/statements.md), [stance.md](references/stance.md)); back comes the result with its assumption ledger (`formal-verification`, section The Assumption Ledger); an `Assumption:` line links the ledger row that checks it, an unchecked row becomes an open question with an owner |
| `technical-writing` | how the prose reads, for every file | always; load it first (section Always) |
| `frontend-design` (Claude Code plugin `frontend-design:frontend-design`) | the visual design of a real UI | the specification is accepted and the real UI needs a look; hand over the accepted flows, the glossary terms with visibility `user` as written and the user wording of each `internal` term; if the `frontend-design` step does not run on an Opus or Sol class model, its UI copy is a placeholder that an Opus or Sol class writer replaces (`technical-writing`, section "Which Model Writes"); never for the look of the low-fidelity mock |
| `testing` | whether a test made from the examples is trustworthy: seen red, checked with mutations, fed with realistic data | the examples are agreed and somebody automates them; no skill here covers the tooling for Gherkin or example tables |
| `grilling` | interviewing the user about open decisions | a decision or a gap only the user can close (section Always, step 5) |
| `adr-writing` | architecture decision records | a decision with lasting consequences is made; it becomes an ADR, and the specification links to it |
| `diagram-renderer` | rendering Mermaid and PlantUML | a specification contains a Mermaid diagram that needs a preview |

Origin: the owner's statement of 2026-11-30 that the referenced skills overlap with this one little or not at all.
Rationale: one owner per question means one place to change and no two answers that drift apart.
Limits: the table assigns questions, not documents; one document may need several skills in turn.

# Always

If you only check an existing specification, run steps 3, 4 and 6 (the final `--strict` run), report the findings and edit no file; skip steps 2 and 5 unless asked.
For every specification text that you write or change:

1. Load `technical-writing` before you write any file.
   This order stands even when a task brief limits the sources you may use; then say in your result that `technical-writing` was loaded although the brief limited the sources.
2. Write the concrete worked example first, then the rules and the flow that it illustrates ([examples.md](references/examples.md)).
3. Run the checker and read its exit code:
   `uv run --frozen <skill dir>/scripts/spec-check.py [--strict] DIR`,
   where `<skill dir>` is the directory of this file and `DIR` holds only this specification: the checker reads every Markdown and HTML file below it, so put the specification in a fresh directory if other files lie there.
   0 has no findings, 1 has findings, 2 means a wrong call, or the scan saw nothing it expected; it proves nothing ([completeness.md](references/completeness.md), section 1).
4. Work through the manual checklist ([completeness.md](references/completeness.md), section 2) and note each open item.
5. Put open decisions to the user with the skill `grilling`.
   Do the same for each gap from steps 3 and 4 that only the user can close.
   If no user is reachable, keep each decision as an open question with an owner; do not decide it.
6. Repeat steps 3 to 5 (checker without `--strict`) until the checker exits 0
   and no checklist item is open that an agent can close; at most three rounds.
   After the third round, ask the user; without a reachable user, stop and put the open items with their owners at the top of your result.
   Then run the checker once with `--strict`. First fix every warning that it turns into a finding
   (`FLOW-NOEXT`, `IMPL`); silence a false `IMPL` by putting the word in inline code or by rewording.
   Only the `OPEN` findings remain; they are the hand-over list.
   Report the result as "ready for review", never as "signed off": sign-off is the user accepting the specification.
7. Have text that leaves the session read by fresh agents in a cold review
   (`technical-writing`, reference `cold-review.en.md`). Add a fourth fresh agent, Coverage, with the reviewer brief of `cold-review.en.md` section 3,
   the checklist of [completeness.md](references/completeness.md) section 2 and the existing category `unanswered-question`
   (`cold-review.en.md`, section 4, group B), because the categories are fixed; severity `high` for a missing actor, goal or flow, `low` otherwise.
   After each cold-review fix, run the checker once (without `--strict`), and steps 4 and 5 only if the fix changed a rule, a flow or a term.
   The cold review keeps its own round count and stop rules (`cold-review.en.md`, section 7). A checker run after a cold-review fix is not a round of step 6; the step-6 count applies to the author loop of steps 3 to 5 only.
   If you cannot start fresh agents, hand the draft to the caller, with `unreviewed` as the first line of your result (`technical-writing`, `delegation.md`, section 7).

Origin: the owner's statements of 2026-11-30 (a completeness check that refers to `grilling`, concrete examples).
Steps 1 and 7 come from `technical-writing`.
The checklist as its own step, the stop condition and the round limit of step 6, the open question for a missing user
the Coverage reviewer and the review-only path are this skill's own convention (derived in the session of 2026-11-30).
Rationale: an example exposes a vague rule before the rule is written.
An exit code of 2 looks like 0 if nobody reads it (global rule `filter-validation.md`).
An agent that guesses an open decision writes its own design into the specification.
Limits: a one-sentence answer in the running conversation needs no checker run and no cold review.

# Which Model Writes

Who writes each text of a specification: `technical-writing`, section "Which Model Writes".
Who does each step of a design task: global rule `model-selection.md`, section "Design, Bilder und GIFs".
Specific to click mocks:

- Copying the [mock template](assets/mock-template.html) and changing only screens, texts and links is not a new design and needs no design step.
- Changing the look of the template (CSS, the sketch filter, the set of components, the spacing) is a 2D design step;
  who may do it and on which approval: `model-selection.md`, section "Design, Bilder und GIFs".
- The mock HTML from the template is code, and its visible texts are UI text; who writes each: the same section of `model-selection.md`
  and `technical-writing`, section "Which Model Writes".
- `frontend-design` is for the real UI after acceptance (section Demarcation), never for the mock.

Origin: global rule `model-selection.md` (user request of 2026-11-17);
the line between a copy and a new design is this skill's own convention (derived in the session of 2026-11-30).
Rationale: the template fixes the sketch look once, so ordinary mock work needs no expensive design step.
Limits: these lines cover click mocks only; every other text of a specification follows the table in `technical-writing`.
