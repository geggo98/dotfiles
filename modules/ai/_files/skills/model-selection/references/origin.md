# Origin, Rationale and Limits

This file holds the former sections „Herkunft", „Begründung" and „Grenzen" of the global rule `model-selection.md`,
moved into this skill on 2026-12-07, translated into English. Quotes from sources stay as they were.
It covers the rule, [SKILL.md](../SKILL.md) and [design.md](design.md).

## Origin

The user's request of 2026-11-17. Checked the same day against the vendors' recommendations:

- <https://www.anthropic.com/claude-haiku-5-5>: "A more intelligent model like Fable or Opus can
  plan the work and hand off subtasks to Haiku". The same page calls Opus 5.5 "the daily
  driver" for complex programming and Sonnet 5.5 suited to "well-scoped tasks". Hence
  the escalation step.
- <https://code.claude.com/docs/en/sub-agents>: subagents inherit the model of the session when
  `model` is missing.
- <https://developers.openai.com/api/docs/models>: GPT-6 Astra is the top model above Sol.
  Hence Astra takes the role of Fable.
- <https://developers.openai.com/api/docs/guides/model-selection>: Luna with low effort
  for well-scoped changes and extraction; Sol with effort "extra high" for decisions
  from conflicting evidence.

The section „Design, Bilder und GIFs" (now [design.md](design.md)) was added on 2026-11-17 at the user's request.
It was not checked against vendor statements.

Added on 2026-12-02 at the user's request:

- the meaning of "explicit request",
- the definition of 2D design including the skills `isometric-explainer`, `frontend-design` and
  `dataviz`,
- drafting directly in a session on Fable,
- the format of Fable's draft with JavaScript, and the skill `modern-web-guidance`,
- doing without fallbacks, and the comments,
- the implementation step with Sonnet or Terra,
- the split of layout changes,
- the design exception for UI texts and doing without a Cold Review of the draft.

This, too, is not checked against vendor statements. Checked, however, is what the rule says about the
skill `modern-web-guidance`: the section "Interpreting Browser Support & Fallbacks" and
the commands `search` and `retrieve`. Read in the npm package modern-web-guidance 1.0.1 on
2026-12-02.

The move of the details from the rule into this skill (progressive disclosure, so that the rule loaded
in every session stays short): the user's request of 2026-12-07. The details moved into this
skill with their meaning unchanged, only translated: the design procedure (format of Fable's draft,
Modern Web Guidance, the implementation step, UI texts and the design exception), the example
model IDs, the sources, origin, rationale and limits. The rule itself was shortened: it keeps the
role table and the core rules in condensed wording, a short design paragraph, and a one-paragraph
origin, rationale and limits that point here.

## Rationale

1. **Strengths.** Fable, Opus, Astra and Sol are strongest at open analysis and planning.
   For well-scoped implementation, Sonnet, Haiku, Terra and Luna deliver comparable results.
2. **Cost and quota.** Fable and Astra cost the most. That is why they need an approval.
3. **Speed.** Smaller models work through parallel implementation steps faster.
4. **Design, images and GIFs.** The user set the assignment, without a rationale. It is
   therefore the first thing to review when new model classes appear.
5. **2D design in two steps.** The compatibility work after the draft is well scoped
   and suits Sonnet or Terra. The implementation step can process HTML, CSS and SVG
   directly; a screenshot or a description in prose it would first have to
   interpret. The comments show it where fallbacks might be missing. Small layout
   adjustments are implementation; a new layout is drafting again.
6. **Modern Web Guidance.** A model's knowledge ends with its training data, while the web
   platform keeps developing. The guides describe current platform features
   and give their Baseline status.
7. **Design exception.** With real UI texts the user sees a complete page at once
   and can judge the design more easily. Fable can fit layout and design to these
   texts right away. Placeholder text such as Lorem ipsum would hide both. The Cold Review
   depends on how the product is built and who reads it. Both are settled only on the finished
   product.

## Limits

- None of the vendors prescribes a fixed split into planners and executors. Both
  recommend taking the smallest model that reaches the quality threshold in the evaluation.
  This rule is a default, not a law.
- The rule does not apply to the model of the running session. It governs only what a
  started workflow or subagent gets. Single exception: a session on Fable
  drafts a 2D design itself ([design.md](design.md), "Assignment").
- The design exception covers only UI texts in Fable's 2D draft. It does not govern the approval
  for Fable; for that, the paragraph "Fable and Astra only after approval" in [SKILL.md](../SKILL.md) still applies.

## Review

The rule and this skill are to be reviewed as soon as new model classes appear or the
vendors change their recommendations.
When the pin of `modern-web-guidance` moves, check [design.md](design.md) against the new skill
and update the version and date in "Origin" (`docs/ai-tooling.md`, section "Modern Web Guidance", step 6).
