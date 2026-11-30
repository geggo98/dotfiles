# Quality Requirements

This reference answers one question: how do you state a quality requirement without prescribing how the machine meets it?
Examples of quality requirements are response time, availability and accessibility.
Sentence templates for single statements are in [statements.md](statements.md);
the file template is [templates/quality-scenario.md](templates/quality-scenario.md).

## Where Quality Requirements Live

Put the quality requirements in documents of kind `quality`, next to the manual; use one per audience.
The qualities the user notices (response time, accessibility) go into a file with `audience: user`, in the user's words;
technical qualities go into a file with `audience: internal` or `audience: operations` ([document-set](document-set.md)).
Each file holds one section per scenario, headed `## Q-<nn> <short name>` with two digits (`Q-01`);
the ids are unique across the whole set.

Each manual chapter links the scenarios that apply to its task, as a Markdown link to the section:
[Q-01](example/quality.md#q-01-the-basket-shows-new-shipping-costs-quickly) is the worked case; in a real spec the link points to your own `quality.md`.
The manual itself states only what the user notices, in the user's words: "The delivery date appears while you type the postcode."
The number behind "while you type" sits in the scenario.
The checker reports a wrong flow reference `F-<nn>/<step>` in every file, quality files included;
it does not check Q-ids or the links to them. Check those by hand.
A quality scenario always lives in a file of kind `quality`, never in a file of kind `appendix` or `other`.

## Which Areas to Consider: ISO/IEC 25010:2023

ISO/IEC 25010:2023, from the International Organization for Standardization (ISO) and the International Electrotechnical Commission (IEC), is edition 2, published 2023-11; it replaces the 2011 edition.
Its abstract says: "The product quality model is composed of nine characteristics
(which are further subdivided into subcharacteristics)" (<https://www.iso.org/standard/78176.html>).
The ISO page does not list the names. The names below come from a secondary source,
<https://iso25000.com/index.php/en/iso-25000-standards/iso-25010> (pages 1 and 2):

1. Functional Suitability, 2. Performance Efficiency, 3. Compatibility, 4. Interaction Capability, 5. Reliability,
6. Security, 7. Maintainability, 8. Flexibility, 9. Safety.

Use the nine names as a checklist. Exactly one quality file holds it:
the file with audience `user`; if the spec has none, the file with audience `internal`;
if it has neither, the file with audience `operations`.
Each row of the checklist names a characteristic and holds the ids of its scenarios
(linked, also when they sit in another quality file) or one sentence that says why the characteristic does not apply.
"Not specified yet" is no reason; it is an open question with an owner in the file's open questions.
Functional Suitability is mostly covered by the manual and its examples; the checklist refers to them.
Maintainability and Flexibility concern the people who change the product, so their scenarios go into
the quality file with audience `internal` (the same file as the other internal technical qualities).
State them as observable outcomes ("a new delivery region goes live within one working day"), never as a structure of the code.
How the code achieves such a target is high-level-design territory (section "What a Manual Cannot Specify").

## Write Each Requirement as a Quality Attribute Scenario

A quality attribute scenario has six parts. The definitions are quoted from a copy of the chapter by Bass, Clements and Kazman
(*Software Architecture in Practice*) at <https://people.ece.ubc.ca/matei/EECE417/BASS/ch04lev1sec3.html>:

| Part | Definition in the source |
|---|---|
| Source of stimulus | "some entity (a human, a computer system, or any other actuator) that generated the stimulus" |
| Stimulus | "a condition that needs to be considered when it arrives at a system" |
| Environment | "The stimulus occurs within certain conditions." |
| Artifact | "Some artifact is stimulated." |
| Response | "the activity undertaken after the arrival of the stimulus" |
| Response measure | "it should be measurable in some fashion so that the requirement can be tested" |

For a specification, name the artifact as the user sees it (the checkout, the order history),
not as a component. Example with invented data:

| Part | Q-02 Delivery date while typing |
|---|---|
| Source of stimulus | a shopper |
| Stimulus | types the fifth digit of a postcode |
| Environment | normal operation, at the busiest hour of a sale day |
| Artifact | the checkout page |
| Response | the page shows the delivery date for that postcode |
| Response measure | 95 of 100 shoppers see the date within 1 second; none waits longer than 3 seconds |

## Quantify the Measure with Planguage

Tom Gilb's Planguage gives the response measure a scale and target levels.
Source: Gilb, "How to Quantify Quality: Finding Scales of Measure", <https://www.methodsandtools.com/archive/archive.php?id=91>.
These parameters are confirmed in that article:

| Parameter | Evidence in the article | Use in a scenario |
|---|---|---|
| Scale | "'Scales of measure' are fundamental to a specification method we have developed called Planguage." | the unit and what is counted: "seconds from the fifth digit to the visible date" |
| Meter | "Meters support scales of measure by providing practical methods for actually measuring the numeric Scale values." | how a tester measures it: "timed in a recorded session on the reference phone" |
| Past | "reference points from the past (Benchmarks)" | today's value, if a product exists |
| Goal, Fail, Wish | shown as levels with qualifiers, for example `Goal [Time = After Five Years, Place = <our local community>, Thing = Water]: <5%` | the target, the failure level (see below), and a desirable level beyond the target |

The reading of Goal and Wish in the last column is this skill's interpretation of the article's examples.
In the article, Fail is a constraint level of its own below the Goal ("Fail [European Union, Assumption A]: 40%" next to "Goal [...]: 50%"); a result between them meets neither.
This skill's own convention differs: Fail is every result that misses the Goal ("at most 1 s" and "more than 1 s"), so each result meets exactly one level.
Let the Scale start and end at the same moments as the response measure, so that both count the same seconds.
Erik Simmons' paper "Quantifying Quality Requirements Using Planguage" (Intel, 2001) uses other keywords.
Its Table 1 lists Must ("The minimum level required to avoid failure") and Plan ("The level at which good success can be claimed").
Gilb's article uses Goal and Fail instead.
How the two sets map was not confirmed, so use one set per document and do not mix Must and Plan with Goal and Fail.

## Check Each Requirement

ISO/IEC/IEEE 29148:2018 (third publisher: Institute of Electrical and Electronics Engineers, IEEE), clause 5.2.5,
lists characteristics of an individual requirement. Three of them matter most for quality requirements
(copy of the standard: <https://byui-cse.github.io/cse372-course/Reading/CSE372Week10-IEEE.pdf>):

- **Appropriate:** "This includes avoiding unnecessary constraints on the architecture or design
  while allowing implementation independence to the extent possible."
  A response measure passes; "the dates come from a cache" fails, because it chooses a design.
- **Feasible:** "The requirement can be realized within system constraints (e.g., cost, schedule, technical) with acceptable risk."
  Clause 5.2.6 asks the same of the whole set:
  "The complete set of requirements can be realized within entity constraints (e.g., cost, schedule, technical) with acceptable risk."
  So also read the scenarios together.
  For example, 1 second at the busiest hour and the lowest running cost may each be feasible and fail together.
  If two scenarios cannot be met together, or if you cannot judge cost or schedule, do not lower a target yourself:
  record an open question with an owner and put it to the user with `grilling` ([the skill file](../SKILL.md), section Always, step 5).
- **Verifiable:** "The requirement is structured and worded such that its realization can be proven (verified)
  to the customer's satisfaction at the level the requirements exists.
  Verifiability is enhanced when the requirement is measurable."
  In a scenario this means: the Meter names a measurement that a tester can repeat.

## What a Manual Cannot Specify

Concurrency, transactions, consistency and idempotency do not fit a manual.
A manual shows the expected path of one user; these properties concern many users, retries and failures at once,
and a story with examples cannot cover every interleaving.

The specification still states what the user observes, as a rule with examples or as a flow extension, for example:

- "Two shoppers order the last parcel slot at the same time. Exactly one order succeeds.
  The other shopper sees 'This slot is no longer available'."
- "Pressing Pay twice charges the card once."

It never states the mechanism (a lock, a queue, a retry policy).

Hand-offs: a target that drives a component choice stays here as a `Q-<nn>` scenario and goes to `high-level-design` as a requirement with its Q id;
an invariant about concurrency or consistency that the examples cannot cover goes to `formal-verification` with the ids of its business rules (`BR-<nn>`) (both: [the skill file](../SKILL.md), section Demarcation).

## Origin, Rationale and Limits

Origin: the checklist, the scenario parts, the Planguage parameters and the 29148 checks come from the sources named in each section, verified on 2026-11-30.
That a manual leaves out special cases and that cross-cutting properties need their own statement:
the research the owner pasted on 2026-11-30, section 5 ("Ein gutes Handbuch überfordert seine Leser nicht
mit sämtlichen Sonderfällen", and its table "Systemübergreifende Eigenschaften", which rates performance
as partly and concurrency, transaction semantics, consistency and idempotency as rarely covered by a manual).
Quality requirements as a document of their own: the same research, section 2.
One quality file per audience, the `Q-<nn>` ids and links, the checklist file, Fail as the complement of Goal (unlike Planguage's Fail, a constraint level of its own),
the handling of a set that is not feasible together and the hand-off points: this skill's own convention.

Rationale: a quality requirement without a measure cannot be tested, and one with a mechanism closes designs that nobody compared.
The six parts force the writer to name the conditions and the measure, and the Meter makes two testers reach the same verdict.
Keeping numbers out of the manual lets the manual read as a task story while the targets stay complete in one place.

Limits: the nine names depend on a secondary source; check them against the standard when a copy is available.
Planguage is used here only for the parameters listed; this reference does not teach the full language.
The checker does not check Q-ids, so a broken scenario link stays unnoticed until a reader follows it.
