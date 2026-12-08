# Design, Images and GIFs

This file holds the former section „Design, Bilder und GIFs" of the global rule `model-selection.md`,
moved into this skill on 2026-12-07. The rule keeps a short form of the assignment.

## Assignment

For the design work in these tasks, only this assignment applies instead of the role table in [SKILL.md](../SKILL.md),
with no further models:

| Task | Model |
|---|---|
| 2D design: layout, visual design, components, icons and diagrams for web or UI | Fable only, no Astra; only after approval or on explicit request |
| 3D design, images, GIFs | Astra after approval or on explicit request, otherwise Sol |

2D design also covers the tasks of the skills `isometric-explainer`, `frontend-design` and `dataviz`.

Approval and explicit request work as in the paragraph "Fable and Astra only after approval" in [SKILL.md](../SKILL.md):
for exactly one workflow or one use of a subagent.
If the session itself runs on Fable, it drafts a 2D design directly, without approval and without a subagent.

If the intended model is not available, ask the user.
This covers 2D design without approval, 2D design in an agent without Anthropic models,
and 3D design, images and GIFs in an agent without OpenAI models.
There is no stand-in model here.

Like the role table, this assignment is a fallback: if the user, a skill or another rule names a model, that choice applies.

Procedure: Fable drafts, the user checks the draft and decides on the UI texts.
If the user chooses new texts, Opus or a Sol model writes them.
In both cases Sonnet or Terra then implements the draft.

## What Fable Delivers in 2D Design

- **Format:** clean, idiomatic, semantic HTML with CSS and, where needed, JavaScript, all without a framework;
  SVG (Scalable Vector Graphics) for graphics, icons and diagrams.
  Other models process the draft directly. A raster image such as a screenshot is no hand-over.
- **Modern Web Guidance:** before drafting, Fable loads the skill `modern-web-guidance` and uses modern features of the web platform.
  The CLI delivers the guides with `modern-web-guidance search` and `modern-web-guidance retrieve`.
  Skill and CLI are installed from the pinned npm package (`docs/ai-tooling.md`, section "Modern Web Guidance"), never through `npx`.
  Source: <https://github.com/GoogleChrome/modern-web-guidance>, guides:
  <https://developer.chrome.com/docs/modern-web-guidance/guides>.
- **No fallbacks and polyfills in the draft.** This is a deliberate "custom browser support policy"
  in the sense of the section "Interpreting Browser Support & Fallbacks" in the skill `modern-web-guidance`.
  "Baseline Widely available" is a status of the Baseline project of web.dev (<https://web.dev/baseline>);
  the guides give it per feature.
  Fable marks every feature that is not "Baseline Widely available" at its place with a comment:
  in HTML and SVG `<!-- … -->`, in CSS `/* … */` (CSS has no HTML comments), in JavaScript `// …`.

## After the Draft

Sonnet or Terra implements the draft in the target code base or framework.
For every marked feature, this step checks the browser support with `+devdocs`
(skill `devdocs`, documentation `browser_support_tables`, "Can I use")
and with the Baseline data of the guides (skill `modern-web-guidance`).
It adds fallbacks according to the project's browser support policy
(in the skill `modern-web-guidance` "custom browser support policy";
the skill suggests recording it in `AGENTS.md` or `CLAUDE.md`).
If the project has none, "Baseline Widely available" applies.

This step makes small layout adjustments itself. Fable drafts large changes that change the whole layout.

## Texts That People Read

For all design tasks: Opus or a Sol model writes texts that people read, never Fable or Astra.
Exceptions are the UI texts in Fable's draft (design exception, next section), replies in the running conversation,
commit messages, code comments and docstrings.
Fable and Astra may write skills, rules and memory notes only with approval
(skill `technical-writing`, section "Which Model Writes").

## Design Exception for UI Texts

Fable writes the UI texts inside its 2D draft itself, in about their final length and split,
no placeholder text such as Lorem ipsum.
After checking the draft, the user decides whether these texts stay or Opus or a Sol model writes new ones.
The draft and its UI texts get no Cold Review.
A Cold Review happens only on the finished product; how depends on how it is built and who reads it.
The exception covers only UI texts in the draft, not skills, rules, memory notes, READMEs, docs or other texts.

Origin, rationale and limits of every section of this file: [origin.md](origin.md),
items 4 to 7 of "Rationale" and the paragraphs on 2026-11-17 and 2026-12-02 in "Origin".
