---
audience: user
kind: manual
lang: en
---
<!-- Template: one manual chapter = one task of the user, told end to end (a vertical slice). Explanations: references/document-set.md. -->
<!-- Front matter: set audience to the readers of the chapter (user, admin, operations or integration); set lang: de for German. -->
<!-- One file may hold several chapters, one flow id each. A further chapter repeats its own H1 with job story, its flow -->
<!-- heading F-<nn> with steps, its "If something goes wrong" subsection, its rules and its quality list. "Open questions" -->
<!-- stands once per file, at its end after the last chapter, and collects the questions of every chapter. -->
<!-- The file names of these templates are examples; the checker reads the kind from the front matter. Adjust the links. -->
<!-- Fill every <placeholder> and delete these comments. Write for the reader of the audience: no internal glossary terms, -->
<!-- no words about how the product is built. The checker reports internal terms (LEAK) and some implementation words -->
<!-- (IMPL, a warning); check the rest by hand (references/completeness.md, section 2, item 7). -->
<!-- Write the concrete run (the steps with real values) first; then link the rules that it shows. -->

# <The task in the user's words, for example "Pay for your order">

<!-- Required in the first manual chapter of the first manual file only; delete it in every further chapter. -->
<!-- Where the goals stand: references/stance.md, section 6. Their form (verifiable goals; non-goals a reader could -->
<!-- expect, each marked deferred or excluded with a reason): high-level-design SKILL.md, section "Goals and non-goals". -->
## Goals and non-goals

- Goal: <what the product must achieve for the user, for example "a shopper pays an order in under two minutes">.
- Non-goal: <what the product deliberately does not do, for example "no payment by invoice (excluded: the shop takes no credit risk)">.

<!-- Job story: the situation, the motivation and the outcome, as the user would say them. Sentence templates: references/statements.md. -->
When <situation>, I want to <motivation>, so I can <expected outcome>.

<!-- Flow heading: F-<nn> with two digits opens the flow; use the same id in the flow catalogue. Ids never change once used. -->
## F-01 <Flow name, for example "Pay by card">

<!-- The steps of the flow live here and only here; the flow catalogue lists the extensions and links back. -->
<!-- One concrete run: a named, invented user and real values. Reserved or invented data only. Three to nine steps. -->
<!-- Name: a given name from the list of the Google style guide and an initial, as "Dana A." (references/examples.md, section 6). -->
<!-- German heading: "Hauptablauf". Each step names an actor and something the user can observe. The actor is the user, -->
<!-- another role or an outside party whose action the user can observe, or the product as the user sees it (references/flows.md, section 1). -->
### Main success scenario

1. <Named user, for example "Dana A."> <first action, with a concrete value, for example "opens the basket with 3 items for 52.40 EUR">.
2. <The product> <visible reaction, for example "shows the total and the delivery date">.
3. <Named user> <next action, for example "enters the card number 4111 1111 1111 1111">.
4. <The product> <visible reaction, for example "confirms the payment">.
5. <Named user> <sees the outcome of the job story, for example "receives the order confirmation with order number 0001">.

<!-- List an extension here when one criterion of references/flows.md, section 4, holds: many users meet it, -->
<!-- the user can lose money, data or a deadline, or the user cannot undo it alone or easily. -->
<!-- Rare extensions without risk stay in the catalogue only. One line each: what the user sees and does on the spot. -->
<!-- Name the token F-<nn>/<step><letter> in the text; it must exist in the flow catalogue. Link the flow by its heading -->
<!-- anchor (the heading in lower case, words joined by hyphens); the checker checks the file, not the anchor. -->
### If something goes wrong

- <What the user sees, for example "The card is declined">: <what the user does now, for example "choose another card and pay again">. See [F-01/3a](flow-catalogue.md#f-01-flow-name-as-in-the-manual-chapter).
- <What the user sees>: <what the user does now>. See [F-01/4a](flow-catalogue.md#f-01-flow-name-as-in-the-manual-chapter).

<!-- The rule text (a line "**BR-<nn>** ...") and its key example table live once, in a file of kind reference; -->
<!-- form: reference-rules.md beside this file. The run above tells the story with values; do not repeat the table here. -->
### Rules that apply

- [BR-01](reference-rules.md): <rule name>.
- [BR-02](reference-rules.md): <rule name>.

<!-- Quality targets that apply to this task, linked by scenario id; the numbers stay in the quality document. -->
### Quality

- <What the user notices, for example "The confirmation appears quickly">: [Q-01](quality-scenario.md).

<!-- Open questions: once per file, at its end; one line each, with the flow id it concerns and the owner in brackets. -->
<!-- German heading: "Offene Fragen". With --strict the checker reports each item. -->
## Open questions

- F-01: <Question the spec cannot answer yet>? [owner: <role, for example "product">]

<!-- Checker limits: spec-check.py exits 0 on the whole directory references/templates only (manual-chapter, flow-catalogue, -->
<!-- glossary, quality-scenario and reference-rules together), because the templates link each other and the manual -->
<!-- chapter references F-01/3a in the catalogue. A single template alone reports FLOW-REF, LINK and FLOW-NOEXT. -->
<!-- Origin, rationale and limits of these conventions: references/completeness.md, section "Conventions the checker parses". -->
