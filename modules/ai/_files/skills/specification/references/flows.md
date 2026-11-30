# Flows: steps in the manual, extensions in the catalogue

How do you make every flow complete while the manual stays readable? A flow is one goal of one actor, written
as a main success scenario (MSS) plus its extensions. Format the checker parses: [completeness](completeness.md);
forms: [manual chapter](templates/manual-chapter.md) and [flow catalogue](templates/flow-catalogue.md).

## 1. Write the flow in three passes

1. Write the MSS: the path on which the actor reaches the goal and nothing goes wrong.
   Use 3 to 9 numbered steps. Each names an actor and something that the user can observe. The actor is the
   user, another role or an outside party whose action the user can observe, or the product as the user sees it
   (for example the shop); an internal component is design text (`high-level-design`).
2. For every step, list each condition that can make it fail or branch (checklist below); no handling yet.
3. Write the handling for each condition. End each extension back in the MSS, at a success exit, or in failure.
   Every flow has at least one extension; the minimum candidate is that the user stops or does not respond.
   A flow without one makes the checker warn with `FLOW-NOEXT`, and `--strict` counts the warning.

Source: Cockburn, *Writing Effective Use Cases*, pre-publication draft 3 of 2000-02-21, "The Writing Process"
([PDF](https://courses.cs.duke.edu/spring26/compsci308/readings/cockburn_use_cases.pdf)), typo in the original:

> 8. Write the main success scenario (MSS). Use 3 to 9 steps to meet all interests and guarantees.
> 9. Brainstorm and exhaustively list the extension conditions. Include all that the system can detect and must handle.
> 10. Write the extension-handling steps. Each will ends back in the MSS, at a separate success exit, or in failure.

The failure checklist for pass 2 comes from Cockburn's 1999 draft, chapter 11 "Extension conditions", page 72 ([PDF](https://people.inf.elte.hu/molnarba/Informaciorendszerek_ELTE/Writing_effective_Use_cases_Cockburn.pdf)).
Check each step for six failures: (1) the primary actor sends bad data or a bad request; (2) the primary actor does
nothing (timeout); (3) a validation check fails; (4) a secondary actor does not respond or responds with a failure;
(5) stored data is bad ("Bad data discovered on disk"); (6) a critical performance failure occurs. The same draft,
section "Rationalize and reduce the extensions list", gives the doubt rule, typo in the original: "When it doubt, include
it. The damage from an extra condition is small compared to the damage of a forgotten extension (as in the bad database story, above)."

**Origin:** Cockburn, both drafts above; "at least one extension per flow": this skill's own convention, with the
minimum candidate taken from checklist item (2), inaction by the primary actor. **Rationale:** the MSS stays one linear
story; a pass per step makes the search systematic; an extension without an ending leaves the reader unsure of the
user's state. **Limits:** only conditions the system can detect and must handle (step 9); a fact the system cannot
observe is domain knowledge ([stance](stance.md)). A guarantee that holds at no single step (nobody approves their own
request) is a business rule, not an extension (this skill's own convention). 2001 edition unread.

## 2. Labels, references and endings

A flow carries the id F-nn in its heading (two digits, as F-03). An extension carries the number of the step where it
branches plus a letter, as in Cockburn's "2a. Insufficient funds:" (1999 draft). Other text refers to an extension with
the token F-03/2a. Each extension line ends with an arrow and one ending: rejoin n, success or failure (German: weiter
bei n, Erfolg, Abbruch). Two extensions of one step whose conditions can hold together lead to the same ending, or the
user's state after both is undefined (test: [consistency](../../technical-writing/references/consistency.en.md#reviewer-checklist),
question 9). Steps stand in the chapter, extensions in the catalogue (section 4), which links back in one
sentence under the heading; the checker joins them by flow id. The manual links to the flow's heading in the catalogue
(`flow-catalogue.md#f-03-place-an-order`) and names the token, as F-03/4a, in the text.

```markdown
<!-- manual chapter -->
## F-03 Place an order
### Main success scenario
1. Dana A. opens the cart with two items.
2. Dana A. enters the delivery address 1 Example Street, 12345 Sampletown.
3. The shop shows the shipping fee of 4.90 EUR and the total.
4. Dana A. pays by card.
5. The shop shows the order number and sends a confirmation email.
### If something goes wrong
- The card is declined: choose another payment method and pay again. See [F-03/4a](flow-catalogue.md#f-03-place-an-order).
<!-- flow catalogue -->
## F-03 Place an order
Steps 1 to 5 and the worked example: F-03 in the manual chapter.
### Extensions
- **2a** The postcode does not exist: the shop marks the field and keeps the other entries → rejoin 2
- **4a** The card is declined: the shop says so and offers another payment method → rejoin 4
- **4b** The customer does not finish the payment within 15 minutes: the shop cancels the order → failure
```

**Origin:** the step-letter label: Cockburn, 1999 draft. The id, token, arrow syntax, the same-ending rule and sub
flows: this skill's own convention, made so that `spec-check.py` can parse them. **Rationale:** with a stable label, the
manual can point to an extension. The checker proves that each token resolves (`FLOW-REF`), each extension starts at a
real step (`FLOW-STEP`) and ends exactly once (`FLOW-END`); it does not test the same-ending rule. **Limits:** one level
of extensions; no step ranges ("2-5a") or any-step conditions ("*a"). An extension that needs its own extensions, or an
event that can strike at any step (browser closed, session lost), becomes a sub flow F-nn: the flow catalogue defines
it once, as its own flow heading with its own numbered steps and extensions. Each step that it can hit gets an
extension that references F-nn and carries the ending of the sub flow's MSS ("→ rejoin <step>" or "→ failure"); the
sub flow's own extensions carry their own endings, and a failure there ends the parent flow too. The sub flow starts in
the user's state at that step. `FLOW-REF` checks only the token F-nn/<step><letter>, not a bare F-nn.

## 3. Check completeness with tables

| Situation | Table | Complete when |
|---|---|---|
| An outcome depends on several yes/no conditions | decision table | the rules cover all 2^n combinations of n conditions |
| An object has a lifecycle (order, booking) | state × event table | every cell holds a result state or a hyphen for "not allowed" |
| Users create and change things | create, read, update, delete (CRUD) matrix: functions × things | each thing has all four actions, or a stated reason why not |

- **Decision table:** a rule with k "don't care" entries stands for 2^k simple rules; the table is complete when the
  sum over all rules equals 2^n. The count holds only for rules that do not overlap; the test for overlaps and gaps:
  [consistency](../../technical-writing/references/consistency.en.md#reviewer-checklist), questions 5 and 9. Source: Keller and
  Roesch, DELTRANS thesis, Naval Postgraduate School 1977, section C "Ambiguity and Completeness Checking", citing
  Pollack, Hicks and Harrison ([PDF](https://upload.wikimedia.org/wikipedia/commons/8/85/A_decision_logic_table_preprocessor_%28IA_decisionlogictab00kell%29.pdf)); the primary paper was not read. A row that the
  user confirms (put it to the user with grilling) becomes a business rule (BR) with an example
  ([examples](examples.md)); an unconfirmed row goes under "Open questions".
- **State × event table:** states as rows, events as columns. Section 4.2.4 of the Foundation Level syllabus of the
  International Software Testing Qualifications Board (ISTQB), unofficial copy on GitHub, edition not stated:
  "State transition diagrams normally show only the valid transitions and exclude the invalid transitions" ([source](https://raw.githubusercontent.com/MagdalenaOlak/ISTQB_Foundation_Level_Syllabus/master/4-test-techniques/4.2-black-box-test-techniques/4.2.4-state-transition-testing.md)).
  The table forces an answer for the invalid ones. Each hyphen that a user can reach needs an extension.
- **CRUD matrix:** the test method TMap: "The lack of an action does not necessarily mean that the system is
  wrong. However, the reason for it at least requires investigation" ([TMap wiki](https://www.tmap.net/wiki/crud)).

The tables find gaps inside a known set only; for the rest see [completeness](completeness.md), sections 3 and 4. In the Foundation Level syllabus 3.3.0 of the International Requirements Engineering Board (IREB), a complete set has "no known and relevant requirements missed" ([PDF](https://hub.ireb.org/media/pages/resources/cpre-foundation-level-syllabus/9c084b1cfd-1787039954/cpre_foundationlevel_syllabus_en_v.3.3.0.pdf)).

**Origin:** the sources in each bullet; the rules "a confirmed row becomes a BR" and "each reachable hyphen needs an
extension": this skill's own convention. **Rationale:** a table has a countable number of cells, so an empty cell is
visible. **Limits:** use a table only where the prose cannot show that every case has an answer and the table's
precondition holds (independent conditions, finite states, a lifecycle).

## 4. Split the flow between manual and catalogue

- The manual chapter holds the MSS steps **once**, told as **one concrete example** (invented, realistic values;
  test data: [examples](examples.md)). Its subsection "If something goes wrong", after the steps, tells in user
  wording each extension that meets a criterion of the table below and links to it with the token, as F-03/4a.
- The **flow catalogue**, a file of kind flows, placed as an appendix or as a separate document ([document
  set](document-set.md)), defines **every** extension. An extension that meets no criterion stands only there.

| Criterion | Tell in the manual when |
|---|---|
| Frequency | many users meet it in normal use |
| Risk | the user can lose money, data or a deadline |
| Cost of recovery | the user cannot undo it alone or easily |

This follows the minimalism principle "Support Error Recognition and Recovery" of van der Meij and Carroll: "Heuristic
3.2: Provide error information when actions are error prone or when correction is difficult." (listed in the meta-analysis
by Ginns, Hollender and Reimann, hosted by the Education Resources Information Center, [PDF](https://files.eric.ed.gov/fulltext/ED491708.pdf)).
Adzic backs a few key examples over an exhaustive set; for user stories he asks for "a small number of relatively simple
scenarios that will be easy to understand, evaluate for completeness and criticise" ([gojko.net](https://gojko.net/2014/05/05/focus-on-key-examples)).

**Origin:** concrete examples in the manual, rare error flows and special cases in an appendix or a separate document,
complete flows present: the owner's statement of 2026-11-30. Steps once in the chapter, every extension in the
catalogue, and the criteria table: this skill's own convention. **Rationale:** a reader learns from one concrete story
and needs help on the spot for the errors that are frequent or costly; one place per step and extension leaves no
copies to drift apart. **Limits:** the criteria decide what the manual tells, never whether an extension exists.

## 5. Find the flows first

When nobody knows the flows yet, use Domain Storytelling: domain experts tell a concrete story of their work, drawn as
actors who pass work objects along activity arrows ([Hofer and Schwentner,
InfoQ](https://www.infoq.com/podcasts/domain-storytelling)). Ask the user with [grilling](../../grilling/SKILL.md) for
one concrete story per actor goal. Each story goes into its manual chapter as the candidate MSS and worked example
(section 4); its actors and work objects become glossary candidates ([document set](document-set.md), "Discovery
inputs"). **Origin:** the research the owner pasted on 2026-11-30, the part before section 1 (table "Wie die Begriffe
zusammenhängen") and section 10; the picture language: the InfoQ source. **Rationale:** a told story gives the steps in
the domain's own words, raw material for the [glossary](glossary.md). **Limits:** a discovery aid, no substitute for
the three passes of section 1.

## 6. Hand-offs

Written once in the [skill's main file, section Demarcation](../SKILL.md#demarcation); a user-visible event such as a
closed browser stays here as a sub flow.