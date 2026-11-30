---
audience: user
kind: quality
lang: en
---
<!-- Template: a document of kind quality; use one per audience. Each quality requirement is one H2 section with a Q-<nn> id. -->
<!-- The qualities the user notices go into a file with audience user; technical qualities go into a file with audience -->
<!-- internal or operations. Maintainability and Flexibility go into the quality file with audience internal, beside -->
<!-- the other internal technical qualities. -->
<!-- This template is the authority for the layout of a scenario. Explanations: references/quality.md. -->
<!-- Fill every <placeholder> and delete these comments. Audience user turns on the leak and implementation checks. -->
<!-- Describe what a user or operator observes and can measure, not how the product achieves it. -->

# Quality: <product or area>

<!-- Checklist: the nine characteristics of ISO/IEC 25010:2023. Only one quality file holds it: the one with audience -->
<!-- user, else the one with audience internal, else the one with audience operations. Each row holds the ids of its -->
<!-- scenarios (linked, also when they sit in another quality file) or one sentence that says why it does not apply. -->
<!-- "Not specified yet" is no reason: write it as an open question with an owner under "Open questions" below. -->
<!-- Functional Suitability usually refers to the manual and its examples. -->
| Characteristic | Scenarios, or why it does not apply |
|---|---|
| Functional Suitability | <the manual chapters and their rule tables, for example "see the manual chapters"> |
| Performance Efficiency | Q-01 |
| Compatibility | <Q-id, or why it does not apply> |
| Interaction Capability | <Q-id, or why it does not apply> |
| Reliability | <Q-id, or why it does not apply> |
| Security | <Q-id, or why it does not apply> |
| Maintainability | <linked Q-id in the quality file with audience internal, or why it does not apply> |
| Flexibility | <linked Q-id in the quality file with audience internal, or why it does not apply> |
| Safety | <Q-id, or why it does not apply> |

<!-- One section per scenario. The id Q-<nn> has two digits, is unique across all quality files and is fixed once used; -->
<!-- manual chapters link the scenario by this id. The checker does not check Q ids or link anchors, only the file of a link (LINK). -->
## Q-01 <short name, for example "Checkout answers fast on a mobile phone">

Characteristic (product quality model `ISO/IEC 25010:2023`): <one of the nine>

<!-- The six parts of a quality attribute scenario. Each value is observable; the measure has a number and a unit. -->
<!-- Name the artifact as the user sees it, not as a component. A flow step may be named by its token, for example F-01/3a; -->
<!-- the checker checks the token like any reference, so it must exist in the flow catalogue. -->
| Part | Value |
|---|---|
| Source of stimulus | <who or what triggers it, for example "a shopper on a mobile phone"> |
| Stimulus | <the event, for example "taps Pay"> |
| Environment | <the conditions, for example "normal load, mobile network"> |
| Artifact | <the part the user sees, for example "the checkout"> |
| Response | <what happens, for example "the confirmation page appears"> |
| Response measure | <number and unit, for example "the confirmation page appears within 2 seconds of the tap in 95 or more of 100 attempts"> |

<!-- Planguage: this template uses the parameters of Gilb's article (references/quality.md, section "Quantify the Measure -->
<!-- with Planguage"). A document that uses Simmons' Must and Plan instead uses them throughout and never mixes them -->
<!-- with Goal and Fail, because how the two sets map is not confirmed. -->
<!-- Past = the level measured today; Goal = the target; Wish = a desired level without commitment. Fail = every result -->
<!-- that misses the Goal, so that each measured result meets exactly one level; this is the skill's own convention and -->
<!-- differs from Planguage, where Fail is a constraint level. -->
<!-- The Scale starts and ends at the same moments as the response measure, so that both count the same seconds. -->
```text
Scale: <unit of measure, for example "seconds from the tap on Pay until the confirmation page appears">
Meter: <how the value is measured, for example "timed test with 100 attempts on a reference phone">
Past:  <level measured today, or "not measured">
Goal:  <target level, for example "2 seconds or less in 95 or more of 100 attempts">
Fail:  <every result that misses the Goal, for example "2 seconds or less in fewer than 95 of 100 attempts">
Wish:  <desired level, if any>
```

<!-- Open questions: one line each, owner in brackets. German heading: "Offene Fragen". With --strict the checker reports each item. -->
## Open questions

- <Question the spec cannot answer yet, for example "Which phone is the reference phone?">? [owner: <role>]

<!-- Checker limits: spec-check.py exits 0 on the whole directory references/templates only (manual-chapter, flow-catalogue, -->
<!-- glossary, quality-scenario and reference-rules together), because the templates link each other and the manual -->
<!-- chapter references F-01/3a in the catalogue. A single template alone reports FLOW-REF, LINK and FLOW-NOEXT. -->
<!-- Origin, rationale and limits of the checklist, the six parts and the parameters: references/quality.md. -->
