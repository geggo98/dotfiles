# Document Set: which documents make up a specification

A specification is one modular set of Markdown files. The user manual is its primary document;
the other documents are views of the same set for other readers. What belongs in any of these
documents at all is in [stance](stance.md).

## The manual is the primary document

Write the user manual before the product is built, slice by slice (section Vertical slices), as
the specification of what the user sees. Brooks, *The Mythical Man-Month*, chapter 6: "The manual is the external specification of the
product. It describes and prescribes every detail of what the user sees."

Later practice points the same way:
- McConnell, *Rapid Development*, has the index entry "user manual, as specification, 324".
- Preston-Werner, [Readme Driven Development](https://tom.preston-werner.com/2010/08/23/readme-driven-development.html) (2010-08-23): "Write your Readme first."
- Amazon Web Services (AWS), [DevOps Guidance on Working Backwards](https://docs.aws.amazon.com/wellarchitected/latest/devops-guidance/oa.ti.6-prioritize-customer-needs-to-deliver-optimal-business-outcomes.html):
  "Draft user guides or documentation that can provide clarity on how users will interact with the system and features to expect."
- Vogels, [Working Backwards](https://www.allthingsdistributed.com/2006/11/working_backwards.html) (2006):
  "Write the User Manual", and "The user manual typically has three sections, concepts, how-to, and reference."
- Write the Docs, [documentation principles](https://www.writethedocs.org/guide/writing/docs-principles/): "Begin documenting before you begin developing."

This skill combines four parts: the manual first, a normative reference beside it, the views
below, and vertical slices. The combination is a proposal, not an established method under one name.
Origin: the sources above; the owner asked for the manual as specification on 2026-11-30. The
combination follows the research the owner pasted on 2026-11-30, section 10: "Die Kombination ist
mein vorgeschlagenes Vorgehensmodell, keine etablierte Methode unter einem einheitlichen Namen."
Rationale: a manual uses the user's task and words, so it fixes what is observable and leaves
the machine open. A reader can check each sentence against the product.
Limits: the sources show the practice, not a measured benefit; the manual alone is not the whole specification.

## One set, several views

One spec directory covers exactly one bounded context (Evans: one ubiquitous language per
bounded context); a second context gets its own directory and [glossary](glossary.md). Each reader
gets a view, not a separate book: the files with the same `audience` in the front matter. One fact
lives in one file, and other files link to it.

| Reader | `audience` | Typical `kind` | What the view holds |
|---|---|---|---|
| End user | `user` | `manual`, `flows` | Tasks as walk-throughs with values, the main success scenario, user wording; the flow catalogue |
| Business administrator | `admin` | `manual` | Settings, roles and permissions as the user sees their effect |
| Technical administrator | `admin` | `manual`, `reference` | Installation and configuration as observable steps and limits |
| Operations | `operations` | `manual`, `quality` | Run, monitor, back up, recover: what operators see and must do |
| Integration partner | `integration` | `reference`, `flows` | Which business information another system exchanges, when, and under which `BR-nn` |
| Everyone (normative) | `internal` | `reference`, `glossary` | Business rules `BR-nn`, terms, value ranges |
| Readers of one quality file | `user`, `internal` or `operations` | `quality` | Quality scenarios `Q-nn`, one file per audience; see [quality](quality.md) |

The checker accepts only these five `audience` values and looks for internal terms only in `user` files and mock HTML.
Both administrators share `admin`, in separate chapter files. User-visible qualities go into the quality file with
audience `user`; maintainability and flexibility into the one with audience `internal`. The flow catalogue is a file
of kind `flows`, part of the normative reference, placed as an appendix of the manual or as a separate document:
"appendix" names a position, not a kind. The kinds `appendix` and `other` are for supporting material that carries no
rule and no flow (long tables, background); it has no rank in the authority order.

Architecture is not a view: components, internal interfaces and flows between components belong to the
[high-level-design](../../high-level-design/SKILL.md) skill. A message exchange with another system is an external
interface. The integration view keeps what the user and the partner can observe of it. Technology, change,
versioning and non-functional guarantees form the interface profile, which is high-level-design ([hand-offs](../SKILL.md#demarcation)).

Origin: views of one set: the research the owner pasted on 2026-11-30, section 2 ("unterschiedliche Sichten auf eine
gemeinsame, modular organisierte Dokumentation"). One context per directory: Evans, *Domain-Driven Design*. The reader
list, the values, the kinds and the line at the external interface: this skill's own convention (derived in the
session of 2026-11-30).
Rationale: one fact in one file keeps the views consistent; separate books drift apart, and nobody knows which is right.
Limits: small products need fewer views. Drop a view that has no reader; keep the normative reference.

## Diátaxis mapping

The manual's parts follow [Diátaxis](https://diataxis.fr/). Classify each chapter by
[document kinds](../../technical-writing/references/document-kinds.en.md) of `technical-writing`.
The table says only what each kind does in a specification.

| Diátaxis kind | Job in the specification |
|---|---|
| How-to guide | A manual chapter: one task told as a walk-through, links to the reference |
| Tutorial | Optional: a lesson for a new user; it settles no case |
| Reference | The normative reference: the files of kind `reference`, `flows`, `glossary` and `quality` |
| Explanation | Why a rule exists. It is not normative. |

A walk-through is one task told with concrete values and the visible result; it is part of its manual chapter and has
the chapter's rank. It is no tutorial: a tutorial serves study, a manual chapter serves the reader at work.

Origin: the reference as the normative part: the research the owner pasted on 2026-11-30, section 6 ("Insbesondere die
**Reference** eignet sich als normative fachliche Spezifikation"). The rest of the mapping: this skill's own
convention (derived in the session of 2026-11-30).
Rationale: a how-to guide and a tutorial may leave cases out; only the reference can carry the rule that settles a case.
Limits: the mapping fixes which part is normative, not the file layout.

## Vertical slices

Write one function (one task of the user, one flow id) at a time, seen from every role it touches. A slice holds the
user chapter, the admin setting, the operations duty, the business rules and the flow with its extensions
([flows](flows.md)); a role without a view (section One set, several views, Limits) adds nothing. A slice ends when
the checker without `--strict` exits 0 and the slice's checklist items are closed or open questions with an owner
(`SKILL.md`, Always, steps 3 to 6). Then write the next function. The `--strict` run and the cold review run once, on
the whole set. Do not write all user chapters first and all reference later. The chapter template is
[manual-chapter](templates/manual-chapter.md).

Origin: the research the owner pasted on 2026-11-30, section 3 ("in vertikalen fachlichen Schnitten"). What ends a
slice: this skill's own convention (derived in the session of 2026-11-30).
Rationale: a slice is complete and checkable on its own; its gaps show while the function is fresh.
Limits: the glossary and the quality scenarios grow across slices; keep them as shared files.

## Discovery inputs

Two techniques feed the manual before it is written; they are not parts of the set.
- **Domain Storytelling** ([quick-start guide](https://domainstorytelling.org/quick-start-guide)):
  "Actors create, work with, and exchange work objects such as documents, physical things, and
  digital objects." The actors and work objects become glossary candidates
  ([glossary](glossary.md)); a told story becomes a chapter's walk-through.
- **The Three Cs** of Extreme Programming, from Jeffries,
  [Card, Conversation, Confirmation](https://ronjeffries.com/xprog/articles/expcardconversationconfirmation/) (2001):
  the confirmation "is the acceptance test". Here it is a key example ([examples](examples.md)).

Origin: the two sources above. Domain Storytelling is also in the research the owner pasted on 2026-11-30: before
section 1 (table "Wie die Begriffe zusammenhängen") and in section 10.
Rationale: both start from the user's work and words, which is what the manual needs.
Limits: neither technique checks completeness; use [completeness](completeness.md) for that.

## Limits of the manual

The manual shows the expected path. Its chapter tells the main success scenario once. It names the frequent errors and
the rare ones that risk money, data or a deadline or are hard to undo. The flow catalogue holds all extensions; the
checker joins the two by flow id ([flows](flows.md), section 4). Every business rule goes into a file of kind
`reference`.

A screenshot fixes layout, colours, labels and controls implicitly and says little about the meaning behind them.
Use a low-fidelity mock instead ([mocks](mocks.md)), and state the behaviour in words.

Cross-cutting properties appear in a manual only partly or not at all. The research rates them so:

| Property | In the manual (research) | Where it goes |
|---|---|---|
| Performance, permissions, business rules, security guarantees | Teilweise (partly) | [Quality](quality.md) scenario; permissions in the admin view; rules in `reference` |
| Concurrency, transaction semantics, data consistency, idempotency | Selten (seldom) | The observable effect as a business rule; the mechanism is design; an invariant the examples cannot cover goes to `formal-verification` with its BR ids ([hand-offs](../SKILL.md#demarcation)) |
| Maintainability, internal architecture | Nein (no) | Quality file `internal`; architecture is high-level-design |

Availability, recovery, accessibility and compatibility are not in that table; this skill puts them into quality
scenarios too (own convention). Documentation optimises for understanding, a specification for an unambiguous
reading. Keep the manual readable, not a list of `shall` sentences, and keep a normative reference beside it
([statements](statements.md)).

Origin: the research the owner pasted on 2026-11-30, section 5 (a manual leaves out special cases, a specification
covers the rare relevant ones; screenshots; cross-cutting properties; different goals). The authority order:
section 7. Which errors the chapter names (frequent ones, and rare ones that risk money, data or a deadline or are
hard to undo): this skill's own convention.
Rationale: a reader learns from a readable manual, a tester decides from the reference; one text cannot serve both.
Limits: the manual and the normative reference share rank 2 of the authority order ([stance](stance.md), section 6).
An example table or Gherkin block in a file of kind `reference` is part of that file and has rank 2 too. When two
rank-2 passages disagree, report the conflict with both quotes and places; the user decides.
