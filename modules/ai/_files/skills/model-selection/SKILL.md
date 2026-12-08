---
name: model-selection
description: "Which model a workflow step or subagent gets, by the role of the step: Fable or Astra for analysis only with approval, Opus or Sol for planning, Sonnet or Terra for programming, Haiku or Luna for mechanical steps, escalation after two failed attempts, and `model` set explicitly on every `Agent` call and `agent()`. Also the full procedure for design work: 2D design (layout, UI, components, icons, diagrams for web or UI, the skills isometric-explainer, frontend-design and dataviz) by Fable, 3D design, images and GIFs by Astra or Sol, the format of Fable's draft, Modern Web Guidance, the implementation step, UI texts and the design exception. Load it before you hand out, draft or implement a design, image or GIF task (including turning a design draft into code), before you change the global rule model-selection.md, and when you need example model IDs or the sources, origin, rationale or limits of the model choice. Triggers: which model, model choice, subagent model, workflow model, model ID, Fable approval, Astra, escalation, 2D design, mock-up design, image, GIF, design draft, implement a design draft, Baseline Widely available, UI text."
---

# Model Selection

This skill holds the full model choice for workflows and subagents.
The global rule `model-selection.md` (in the nix-darwin repository at `modules/ai/_files/rules/`) is its short form, loaded in every session.
This file and the rule state the same role table and the same core rules; change both together.

# What to Load

| If you ... | read |
|---|---|
| choose a model for a workflow step or subagent | this file |
| hand out, draft or implement a 2D design, a 3D design, an image or a GIF, or decide who writes its texts | [design.md](references/design.md) |
| need the sources, dates, rationale or limits of a rule here or in `design.md`, or change the global rule | [origin.md](references/origin.md) |

# Precedence

Whoever starts a workflow or a subagent chooses its model by the role of the step.
This choice is the fallback: it applies only when neither the user nor a skill nor another rule names a model.
Their choice comes first.
In particular, the section "Which Model Writes" in the skill `technical-writing` stays in force:
Fable and Astra never write text that people read, except replies in the running conversation,
commit messages, code comments and docstrings (the session model or the programming step writes those),
and the UI texts in Fable's 2D draft (design exception, [design.md](references/design.md));
they write skills, rules and memory notes only with approval.

# Roles and Model Classes

| Role | Anthropic | OpenAI |
|---|---|---|
| Analysis and hypotheses, only after approval or on request | Fable | Astra |
| Planning; also the stand-in for Fable without approval | Opus | Sol: effort `xhigh` as the stand-in for analysis, `high` for planning |
| Programming and implementation that needs judgement, also inside an analysis | Sonnet | Terra |
| Mechanical steps with a clear specification: search, rename, format, extract data | Haiku | Luna |
| Escalation when Sonnet or Terra demonstrably fails; this step only | Opus | Sol, effort `high` |

Effort is the level of reasoning effort of OpenAI models; the OpenAI documentation calls `xhigh` "extra high",
one level above `high`.

**Fable and Astra only after approval or on explicit request.**
A model is explicitly requested when the user names it beyond reasonable doubt, best spelled out without errors;
"the best available model" also counts.
An approval covers exactly one workflow or one use of a subagent.
Ask again the next time; an approval once given does not carry over, as with the rule `third-party-data.md`.
Without approval, Opus or Sol with effort `xhigh` does the analysis.

**Haiku and Luna only for mechanical steps.** Real programming goes to Sonnet or Terra.

**Escalation:** a step has demonstrably failed when tests or the build stay red after two attempts,
or when the subagent itself reports that the task is too big.
Only this step switches to Opus or Sol; the rest of the workflow stays on the model it had.

Design, images and GIFs follow their own assignment instead of this table: [design.md](references/design.md).

# Setting the Model

In Claude Code, set `model` explicitly in every call of the `Agent` tool and in every `agent()` in a workflow script.
A workflow script is a script for the Workflow tool of Claude Code; `agent()` starts a subagent in it
(skill `workflow-authoring`).
A subagent without `model` inherits the model of the session, according to the Claude Code documentation.
In Codex and opencode, set the model for every sub-run as well.

Example IDs, as of 2026-11-19; they go out of date, the classes decide:

- Anthropic, aliases: `fable`, `opus`, `sonnet`, `haiku`
- OpenAI: `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna`

Origin, rationale and limits of every section of this file: [origin.md](references/origin.md).
