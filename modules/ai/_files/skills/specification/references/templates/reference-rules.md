---
audience: internal
kind: reference
lang: en
---
<!-- Template: a document of kind reference. Each business rule is written once here, with one id BR-<nn> (two digits), -->
<!-- and its key examples stand next to it. Manual chapters, flows and mocks tell the story with values and link here; -->
<!-- they do not restate the rule or repeat its example table. -->
<!-- The manual and this reference have the same rank: when they disagree, report both quotes and places; the user decides. -->
<!-- Fill every <placeholder> and delete these comments. Explanations: references/statements.md and references/examples.md. -->

# Rules: <product or area>

<!-- One short paragraph: which task the rules serve, where the manual chapter is, where the glossary is. -->
Complete rule reference for <task>. The [manual chapter](manual-chapter.md) tells the same task with concrete
values and links these rules. Terms are defined in the [glossary](glossary.md).
Each rule carries one normative sentence. The product acts: the Easy Approach to Requirements Syntax (EARS).
A person or an outside party acts: a policy. Otherwise: one plain sentence.

<!-- Facts about the world that a rule relies on (references/stance.md, section 2). One line each, before the rules, -->
<!-- in present tense without "shall"; the id in brackets names the first rule that relies on it. -->
## Assumptions

- Assumption: <fact about the world, for example "a carrier collects parcels once per working day"> (BR-01).

## Rules

<!-- One block per rule. The line starts with **BR-<nn>**; the checker reads it as the definition. Ids never change once used. -->
<!-- Write two digits: the checker reads the number, so BR-1 and BR-01 are the same id, and only BR-01 matches its anchors. -->
<!-- First line: a name and the rule in plain words, with glossary terms as links. -->
<!-- Normative sentence: keep exactly one of the three labelled bullets and delete the other two (references/statements.md). -->
<!-- The actor is the user, another role or an outside party whose action the user can observe, or the product as the user -->
<!-- sees it ("the shop"). An internal component is design text: hand it to high-level-design. -->
<!-- EARS: one sentence with lower-case "shall"; the six patterns: technical-writing references/statements.en.md, section 2. -->
<!-- Policy (EventStorming): when a person or an outside party reacts to a domain event, for example "customer service". -->
<!-- Strength: without an RFC 2119/8174 declaration in this file, every BR is mandatory. Optional behaviour uses -->
<!-- lower-case "may" and the BR line says "(optional)" after the name. Capital MUST, SHOULD or MAY only with that declaration. -->
<!-- Rationale: the purpose of the rule, in its own field, not as a "so that" clause in the normative sentence. It must be true. -->
<!-- Origin: who decided it and when, or the source; write "origin unknown" when it is not known. Limits: where the rule stops. -->
**BR-01** <Rule name>: <the rule in plain words, for example "standard shipping costs 0.00 EUR from a goods value of 50.00 EUR">.

- EARS (<pattern, for example "state-driven">): <While <precondition>, the <product> shall <response the user sees>.>
- Policy: <Whenever <event>, then <actor> shall <action>.>
- Plain: <one plain sentence>
- Rationale: <why the rule exists>.
- Origin: <decision, role and date, or source>.
- Limits: <boundary cases and what the rule does not cover, for example "50.00 EUR qualifies">.

<!-- Key examples of the rule, directly below it: each row names the BR id; one row on each side of every boundary. -->
<!-- Each result is something the user sees, not a step that compares values inside the product. -->
<!-- A rule counts as exemplified once its id appears in a table row or a gherkin fence anywhere in the spec directory. -->
<!-- The line above the table says that it is no runnable test (references/examples.md, section 4). -->
Requirement, not a runnable test: no step definitions exist.

| Rule | <Input> | <Condition> | Result the user sees |
|---|---|---|---|
| BR-01 | <value just below the boundary> | <value> | <result> |
| BR-01 | <value at the boundary> | <value> | <result> |

**BR-02** <Rule name>: <the rule in plain words>.

- EARS (<pattern, for example "unwanted behaviour">): <If <unwanted event>, then the <product> shall <response the user sees>.>
- Rationale: <why the rule exists>.
- Origin: <decision, role and date, or source>.
- Limits: <boundary cases and what the rule does not cover>.

<!-- Optional: a scenario for a rule that a table shows badly. The Rule line names the BR id. Gherkin keywords and the -->
<!-- line above the block: references/examples.md, section 4. -->
Requirement, not a runnable test: no step definitions exist.

```gherkin
Feature: <task in the user's words>

  Rule: BR-02 <rule name>

    Example: <short name of the case>
      Given <starting state with a concrete value>
      When <action of the user>
      Then <result the user sees>
```

<!-- Checker limits: spec-check.py exits 0 on the whole directory references/templates only (manual-chapter, flow-catalogue, -->
<!-- glossary, quality-scenario and reference-rules together), because the templates link each other and the manual -->
<!-- chapter references F-01/3a in the catalogue. A single template alone reports FLOW-REF, LINK and FLOW-NOEXT. -->
<!-- Origin, rationale and limits of these conventions: references/completeness.md, section "Conventions the checker parses". -->
