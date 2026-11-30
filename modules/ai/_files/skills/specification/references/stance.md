# Stance: what belongs in a specification and what stays out

A specification says what a named user can observe and achieve, in the user's terms. It says
nothing about the machine beyond its interface, every statement in it can be built, and it leaves
the design open. Origin, rationale and limits of every section are in the last section.

## 1. User focus

Every requirement names who observes the behaviour or reaches the goal:
"The customer sees the delivery date before paying", not "The delivery date is calculated".
The actor of a requirement is the user, another role or an outside party whose action the user
can observe, or the product as the user sees it (for example "the shop"). With the product as
actor, the requirement need not name the observer again; its verb names a result at the
interface ("the shop shall show", "shall send"), never an inside step ("shall calculate").
A policy BR (EventStorming) may name a person or an outside party: "customer service shall contact
the buyer" ([statements](statements.md)). This narrows `technical-writing` (statements.en.md,
section 1: "the component, role or person that acts"): in a specification the actor is never an
internal component; a sentence that names one is design text for [high-level-design](../../high-level-design/SKILL.md).

The manual describes behaviour: what the user does, what the product shows or does in reply, and
what the user can rely on afterwards. It does not describe layout, such as where a button sits,
its colour or which widget holds a list. Cockburn calls the rule "Keep the GUI (graphical user
interface) Out" (*Writing Effective Use Cases*, Addison-Wesley 2001, reminder 7, and section
19.3, "Too Many User Interface Details"). The published book gives the reasons: "In a
requirements document, describing the user's movements in manipulating the interface has three
drawbacks: The document is needlessly longer. The requirements become brittle, ... It steals the
work of the UI designer, whom you should trust to do a good job."
(<https://dokumen.pub/writing-effective-use-cases-18-printnbsped-0201702258-9780201702255.html>)
Layout lives in the mock ([mocks](mocks.md)); the real UI follows the accepted spec (`frontend-design:frontend-design`).

## 2. Implementation-free

Describe the world and the interface, not the machine:
- **Zave and Jackson** ("Four Dark Corners of Requirements Engineering", 1997) report the
  received view: requirements are supposed to "describe what is observable at the interface
  between the environment and the machine, and nothing else about the machine. To say anything
  else about the machine is regarded as implementation bias." This skill adopts that view.
- **Two moods.** The paper defines them in section 3.2, "Requirements exist only in the
  environment": "Statements in the 'indicative' mood describe the environment as it is in the
  absence of the machine or regardless of the actions of the machine; these statements are often
  called 'assumptions' or 'domain knowledge.' Statements in the 'optative' mood describe the
  environment as we would like it to be". Write both and mark each. A business rule (BR) carries
  an id `BR-<nn>` in a file of kind `reference` ([statements](statements.md)). An assumption
  starts with "Assumption:" and stands in the same file, in a block "Assumptions" before the
  rules; it names the first rule that relies on it ([reference template](templates/reference-rules.md)).
  Indicative: "Assumption: a carrier collects parcels once per working day (`BR-12`)." Optative,
  as the Easy Approach to Requirements Syntax (EARS) sentence of `BR-12`: "The shop shall show
  the customer the latest order time for same-day dispatch."
- **Entailment.** The paper writes S, K ⊢ R: the specifications S and the domain knowledge K
  together entail the requirements R. Write each world fact a requirement relies on as an
  assumption; a missing one is a hidden gap.
- **Shared phenomena** (Jackson, "The World and the Machine", 1995): an interface specification
  alone "is satisfactory neither as a requirement nor as a program"; keep goals and assumptions.
- **ISO/IEC/IEEE 29148**, the joint requirements engineering standard. Its 2011 edition lists
  "Implementation Free": "The requirement states what is required, not how the requirement
  should be met." The 2018 edition covers the idea under "Appropriate": "avoiding unnecessary
  constraints on the architecture or design".
- **Four-variable model** (Parnas and Madey), optional, for sensors and actuators. Per a
  summary by Miller and Tribble (primary text not read), specifying its relations "implicitly
  bounds the allowed behavior of the software ... without specifying its design".
- **Negotiable** (Wake, xp123.com, 2003): "A good story is negotiable. It is not an
  explicit contract for features".

Bad: "The order service writes the order to the orders table and publishes an event." Good:
"After confirming, the customer sees an order number and gets a confirmation email."

## 3. Feasible in principle

Each statement and the whole set must be buildable. 29148:2018 calls a requirement "Feasible"
when it "can be realized within system constraints (e.g., cost, schedule, technical) with
acceptable risk"; for the set, "Feasible includes the concept of 'affordable'".

A feasibility doubt is settled outside the spec, never by writing the design into it. The tools
are a **spike** (Extreme Programming: "a very simple program to explore potential solutions")
and a **walking skeleton** (Cockburn, c2 wiki: "a tiny implementation of the system that
performs a small end-to-end function."). An agent that writes or checks the spec does not build
a spike unless the user asks. It records the doubt under "Open questions" with an owner
([completeness](completeness.md)). Whoever runs the spike reports the outcome; the spec records
only that the statement stays, changes or goes, and the lessons about components go to the
design (skill `high-level-design`).

## 4. Frame, not design

The spec sets the frame that every acceptable implementation must fit. Fix a choice only when the
user can observe it or a goal needs it. Mark an open choice that a reader or tester would expect
the spec to decide, right after the BR or flow step it concerns, in that file: "Left to the
implementation: the order of the payment options."

## 5. Questions for every statement

A requirement here is a BR, a quality scenario or a flow step; a manual sentence is checked
through the BR it links. A "no" on 1 to 7 or a "yes" on 8 (requirement), or a "no" on 9 or 10
(assumption), needs action: rewrite the statement, move it to the right document, or open a question.

1. Does the requirement name the user, another role or outside party, or the product as the user sees it?
2. Can that user see or cause it at the interface, without knowledge of the inside of the system?
3. BR and quality scenario only: does it carry a `BR-<nn>` or `Q-<nn>` id ([quality](quality.md))?
4. Could at least two different implementations satisfy it?
5. Is it feasible on its own and together with the other statements?
6. Can a reader or a test decide without doubt whether it holds?
7. BR only: does a concrete example show it ([examples](examples.md))? A quality scenario has its Meter instead.
8. Does it name a technology, component, data store, protocol or screen position that no goal demands and the user does not observe?
9. Does the assumption hold without the product, and does it start with "Assumption:"?
10. Does it name at least one requirement that relies on it?

## 6. Authority order and conflicts

1. Product goals and non-goals, in the section "Goals and non-goals" of the first manual chapter;
   [completeness](completeness.md), section 3, asks the user for them. Their form:
   [high-level-design](../../high-level-design/SKILL.md), section "Goals and non-goals".
2. The manual chapters and the normative reference (kinds `reference`, `flows`, `glossary`,
   `quality`), on one rank. An example table or Gherkin block next to its rule in a file of
   kind `reference` is part of that file and has rank 2.
3. Examples outside the rule files: a separate examples file or acceptance tests ([examples](examples.md)).
4. Architecture and ADRs (skills `high-level-design` and `adr-writing`).
5. The code.

Report every conflict to the user with both quotes and their places, and do not resolve it.
Until the user decides, the higher rank holds. Between two passages on rank 2, such as a BR and
its example in the same file, neither holds: change neither and write no new text that depends
on the disputed case. One exception: when the plain words and the normative sentence of one BR
differ ([statements](statements.md), "One behaviour, one home"), the normative sentence counts.
With no user reachable, list the conflict under "Open questions" with an owner and both quotes.
Never edit a document to match the code; if the code is right and the spec wrong, the user
decides, and the spec changes through that decision. Handoffs: [Demarcation](../SKILL.md#demarcation).

## Origin, rationale and limits

Origin: sections 1 to 4 are the owner's request of 2026-11-30 (user focus, feasible in principle,
no fixed implementation); their sources were verified on 2026-11-30. The authority order with
manuals and normative reference on one rank, and "report the conflict, do not edit", come from
the research the owner pasted on 2026-11-30, section 7. It calls rank 3 "Ausführbare
Spezifikation"; this skill says "Examples outside the rule files", because they do not run. Its
section 10: "Die Kombination ist mein vorgeschlagenes Vorgehensmodell, keine etablierte Methode
unter einem einheitlichen Namen." (its own proposed model, not an established method under one
name). This skill's own convention: the actor rule, the markers and the block "Assumptions", who
settles a feasibility doubt, section 5, the open-choice marker, the place of the goals, the rank
of an example, rank-2 conflicts, the higher rank holding meanwhile and the case with no user.

Rationale: a statement about the machine fixes a design before anyone has weighed it;
29148:2018 warns that other solutions "could be overlooked or eliminated". A statement that
names no user cannot be checked by a user. An unstated assumption makes a requirement look
satisfied when only the world made it true. The authority order turns a conflict into a
finding; editing the spec to match the code would hide the defect.

Limits: the stance applies to the specification documents, not to the design, the ADRs or the
code. A statement may name a technology that the user observes or a goal demands:
"Exports a PDF file" is a requirement, not a bias. The four-variable model is optional and
rests on a secondary summary. The authority order says what holds until the user decides.
