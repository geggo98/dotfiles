# Model Choice for Hard Construction

Read this when a gap is hard (SKILL.md, section "Model Choice for Hard Construction") and you are about to hand the construction of an input or a proof to another model.

## When a Gap Is Hard

After two failed attempts at an input (one by hand, one with a solver or debugger), classify the gap again first (`construct-inputs.md`, "When You Cannot Find an Input"). The gap is **hard** only if, reclassified, it still needs a solver or proof tool. Only then escalate.

Origin: two attempts is the escalation threshold of the global rule `model-selection.md` (in the nix-darwin repository at modules/ai/_files/rules/; a step counts as failed when it stays red after two attempts). Rationale: most gaps that resist two attempts are misclassified, and reclassifying costs less than a stronger model.

## Tiers

| Tier | Anthropic | OpenAI | When |
|---|---|---|---|
| Strongest | Fable | Astra | only after the user approved exactly this one call |
| Second | Opus | Sol at `xhigh` reasoning effort | every other hard construction |

Origin: the same global rule `model-selection.md`, which uses the strongest tier for analysis only with approval and the second tier as its stand-in; Sol at `xhigh` ("extra high" in the OpenAI documentation) is the stand-in for analysis, `high` is for planning only. Hard construction is analysis. Rationale: the strongest models cost the most, so each use needs its own approval. Limit: the approval covers one call; ask again for the next.

Ask for the approval with the agent's structured question tool (AskUserQuestion in Claude Code). The strongest tier writes no text for people (skill `technical-writing`, "Which Model Writes").

## How to Delegate

Claude Code: the `Agent` tool with an explicit `model`, `"fable"` after approval, otherwise `"opus"`. A subagent without `model` inherits the session's model, so always set it. Codex and other agents: set the model of the sub-run in the same way.

The brief holds:

- the code of the decision and of its callers
- the path condition so far, and what the two attempts tried
- the question: "an input that reaches the branch, or a proof that none exists (precondition, argument, tool, scope)"
- the answer format: data only (the input, or the proof), no prose for people

Write the test, its two notes and the report yourself.

## Without a Subagent Tool or the Named Models

Do the construction yourself, with the solver from `formal-verification`. State in the final report that no stronger model was used, so that a reader knows how much effort the "unsat" or "no input found" carries.
