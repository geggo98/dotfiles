---
audience: user
kind: flows
lang: en
---
<!-- Template: the flow catalogue, a file of kind flows (part of the normative reference), placed as an appendix of the -->
<!-- manual or as a separate document. It holds every extension of every flow, with its ending. -->
<!-- Fill every <placeholder> and delete these comments. Set audience to the readers; user means no internal glossary terms. -->
<!-- Explanations (labels, endings, completeness techniques, split from the manual): references/flows.md. -->
<!-- The steps of each flow live once, in the manual chapter; only a sub flow (below) has its steps here. -->
<!-- The checker joins the chapter and this file by the flow id, so an extension may name any step of the chapter. -->

# Flow catalogue: <product or area>

<!-- One heading per flow, id F-<nn> with two digits. A flow told in a manual chapter takes the id of that chapter; a sub -->
<!-- flow takes an id that no manual chapter uses, because the checker joins steps and extensions of one id across files -->
<!-- and a reused id merges the steps of two flows without a warning. Copy this block for each further flow. -->
<!-- No "Main success scenario" here: a second copy of the steps drifts from the chapter at the first change. -->
## F-01 <Flow name, as in the manual chapter>

<!-- Rewrite the anchor below from the chapter's final heading (lower case, words joined by hyphens); the checker checks -->
<!-- the file of a link, not the anchor. -->
Steps 1 to 5 and the worked example: [F-01 in the manual chapter](manual-chapter.md#f-01-flow-name-for-example-pay-by-card).

<!-- German heading: "Erweiterungen". One line per extension: **<step><letter>** <condition>: <handling> → <ending>. -->
<!-- The step number must be a step of the flow in the chapter. Letters count per step: 3a, 3b, 3c. -->
<!-- Endings, exactly one per line: rejoin <n> | success | failure (German: weiter bei <n> | Erfolg | Abbruch). -->
<!-- Find conditions per step with the six failures of references/flows.md, section 1: the user sends bad data or does -->
<!-- nothing (timeout); a check fails; a partner does not answer; a partner answers with a failure; stored data is wrong; -->
<!-- a critical performance failure occurs that the product must detect. When in doubt, include the condition. -->
<!-- Two extensions of one step whose conditions can hold together must lead to the same ending; otherwise the user's -->
<!-- state after both conditions is undefined. Origin: this skill's convention, stated only in this template. -->
<!-- Every flow has at least one extension; the minimum candidate is that the user stops or does not respond. -->
<!-- Until it has one, the checker warns (FLOW-NOEXT); fix the warning before the final --strict run, which counts it. -->
### Extensions

- **2a** <Condition the product detects at step 2>: <what the product shows and what the user does> → rejoin 2
- **2b** <Event that can strike at any step, for example "The browser closes">: sub flow [F-02](#f-02-event-name) → rejoin 2
- **3a** <Frequent or risky error, also told in the manual chapter>: <handling> → rejoin 3
- **3b** <Condition without recovery>: <what the product shows, what stays unchanged for the user> → failure
- **4a** <Alternative way to reach the goal>: <handling> → success

<!-- Sub flow: an event that can strike at any time (browser closed, session lost) is written once, here, with its own id, -->
<!-- its own numbered steps and its own extensions. Every step it can hit has an extension that references it and ends -->
<!-- "rejoin <step>" or "failure", as 2b above. It starts at the state of the step that referenced it. -->
## F-02 <Event name>

### Main success scenario

1. <The product> <what it keeps, for example "keeps the basket for 24 hours">.
2. <Named user> <action, for example "opens the shop again">.
3. <The product> <visible reaction, for example "shows the basket as it was">. The referencing extension rejoins its step.

### Extensions

- **2a** <The user does not come back in time, for example "within 24 hours">: <what the product does, for example "deletes the basket"> → failure

<!-- Checker limits: spec-check.py exits 0 on the whole directory references/templates only (manual-chapter, flow-catalogue, -->
<!-- glossary, quality-scenario and reference-rules together), because the templates link each other and the manual -->
<!-- chapter references F-01/3a in the catalogue. A single template alone reports FLOW-REF, LINK and FLOW-NOEXT. -->
<!-- Origin, rationale and limits of these conventions: references/completeness.md, section "Conventions the checker parses". -->
