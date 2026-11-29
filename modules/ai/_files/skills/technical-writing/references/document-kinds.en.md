# Document kinds: one Diátaxis kind per text or chapter

## Contents

- [The rule](#the-rule)
- [The compass](#the-compass)
- [The four kinds](#the-four-kinds)
- [Exemptions and drift](#exemptions-and-drift)
- [Which kind for which artifact (inference)](#which-kind-for-which-artifact-inference)
- [Questions to classify a chapter](#questions-to-classify-a-chapter)
- [Origin, rationale, limits](#origin-rationale-limits)

This file joins two texts of 2026-11-29: section "One Kind of Text per Text or Chapter", which `SKILL.md` held until then,
and the Diátaxis passage of [plain language](plain-language.en.md#pick-the-document-type-that-fits-iso-515).
Where both said the same, the rule stands here once.
German: [Textarten](document-kinds.de.md).

## The rule

For documentation, choose the kind of text before you write (the Diátaxis framework,
<https://diataxis.fr/>). Choose one kind for the whole text, or one kind per chapter.
A chapter has its own heading. Inside a chapter, do not interleave kinds: no option
table between two tutorial steps, no advice inside a reference entry.

A short text without chapters (a review comment, a short ticket) has one kind.
A short text with chapters, such as a ticket with steps to reproduce or a one-page README,
carries the kinds it needs, one per chapter.

Do not add headings for kinds the text lacks: no empty "Tutorial" or "Explanation"
heading. The site warns against "empty structures for
tutorials/howto guides/reference/explanation with nothing in them"
(<https://diataxis.fr/how-to-use-diataxis/>).

## The compass

The site's compass decides the kind with "just two questions": "action or cognition?
acquisition or application?" (<https://diataxis.fr/compass/>). In plain words: does
the text tell the reader what to do, or what to know? Is the reader studying, or at
work? The same page defines action as "practical steps, doing", cognition as
"theoretical or propositional knowledge, thinking", acquisition as "study" and
application as "work".

| | Acquisition (study) | Application (work) |
|---|---|---|
| Action (doing) | Tutorial | How-to guide |
| Cognition (thinking) | Explanation | Reference |

## The four kinds

- Tutorial: a lesson. The reader follows one concrete path to a meaningful result,
  guided by the author, and sees a result after each step. Show the expected output.
  Leave out explanation, options and alternatives
  (<https://diataxis.fr/tutorials/>).
- How-to guide: actions toward one real goal of a reader who is already competent.
  Name it by the task ("How to rotate the signing key"). Allow forks ("If you use X,
  do Y") and warn about the unexpected. Leave out teaching, explanation and complete
  reference, and link to them. One goal per guide: "how to build a web application"
  is too wide. A task that needs judgement does not always fit a numbered list
  (<https://diataxis.fr/how-to-guides/>).
- Reference: neutral description, consulted while working. Mirror the structure of
  the thing described. State options, limits and errors without hedging; warnings
  such as "You must use a. … Never d." belong here. Leave out instruction,
  explanation and opinion (<https://diataxis.fr/reference/>).
- Explanation: why it is built this way, read away from the work. One bounded topic
  with context, design decisions, history, constraints and alternatives. It is the
  only kind that weighs alternatives and gives an opinion. It "tends to absorb other
  things"; move steps and option tables out (<https://diataxis.fr/explanation/>).

## Exemptions and drift

Four passages are exempt and need no kind: an overview, a TL;DR, metadata (status, owner,
date) and a task list. Keep them short and let them link to the chapters that carry a
kind. This exemption is inference; the site does not cover these passages.

When a chapter needs a piece of another kind, give one sentence of reason and link the
rest. The site's example: "It's quite enough to say something like: We're using HTTPS
because it's more secure." (<https://diataxis.fr/tutorials/>). Where one sentence is
not enough, the material belongs in a chapter or document of its own kind.
A labelled Origin/Rationale/Limits block that [writing rules](writing-rules.md) requires
is no intrusion of another kind.

Before (how-to step with an explanation inside):
> Enable TLS on the broker: set `tls.enabled: true`. We chose TLS in 2025 after the
> audit. Mutual TLS was also considered, but the client libraries did not support it,
> and a VPN would have cost more to run.

After:
> Enable TLS on the broker: set `tls.enabled: true`. Without TLS, any host on the
> network can read the messages. Background:
> [Why the broker uses TLS](<link to the explanation chapter>).

## Which kind for which artifact (inference)

Artifacts and their dominant kind (inference: the site covers none of these):

| Artifact | Dominant kind | Chapters of other kinds |
|---|---|---|
| README | none: it is a landing page | Short overview; install or quick start is a how-to; configuration table is reference; anything long is linked |
| ADR | explanation | Status and metadata are reference; the decision is one reference-style statement |
| Runbook | how-to | Branches per symptom; thresholds and dashboards in a reference appendix |
| Pull request text | reference (describes the change) | "Why" is short explanation; "How to verify" is how-to |
| Ticket | bug: reference; feature: explanation | Steps to reproduce are how-to; acceptance criteria are reference |
| Skill or rule file | skill: how-to; rule file: reference | Origin, rationale and limits of each rule are explanation, in their own labelled part |
| Design document | explanation | Interfaces, contracts and schemas are reference |
| Incident report | explanation (reflection after the event) | Timeline and impact figures are reference; remediation steps go into the runbook and are linked |

## Questions to classify a chapter

1. Does it tell the reader to do something? Yes: tutorial or how-to. No: reference or
   explanation.
2. If yes: does the reader learn in a prepared, safe setting, with the author
   responsible for success? Yes: tutorial. No: how-to.
3. If no: would the reader consult it while working? Yes: reference. No (read away
   from the work): explanation.
4. Does it answer exactly one "Can you teach me…?", "How do I…?", "What is…?" or
   "Why…?" question? No: split it.
5. Does an action chapter give more than one sentence of reason, or a full list of
   options? Yes: it mixes. Cut to one sentence and a link. A labelled
   Origin/Rationale/Limits block that [writing rules](writing-rules.md) requires
   does not count.
6. Does a reference chapter contain advice, opinion, history or steps? Yes: it mixes.
   A warning that states a prohibition is allowed, as the site's reference page
   says (<https://diataxis.fr/reference/>). A labelled Origin/Rationale/Limits block
   that [writing rules](writing-rules.md) requires does not count.
7. Does an explanation chapter contain step sequences or complete option tables?
   Yes: it mixes.
8. Is it an overview, TL;DR, metadata or task list? Yes: exempt it, keep it short,
   and let it link.

## Origin, rationale, limits

Origin: the owner's request of 2026-11-29 (one kind per text or per chapter), and the
pages of <https://diataxis.fr/> cited in this file, read 2026-11-29 (the site has
no version number). The questions follow those pages; their wording is ours.

Rationale: "Crossing or blurring the boundaries described in the map is at the heart
of a vast number of problems in documentation." (<https://diataxis.fr/start-here/>).
Explanation mixed into reference "is bad for the reference, interrupted and obscured
by digressions" (<https://diataxis.fr/reference-explanation/>). The compass works
"close-up, at the level of sentences and words, or from a wider perspective,
considering an entire document" (<https://diataxis.fr/compass/>), so it fits a
chapter as well as a document. The site sets no rule of one kind per page; the choice
"per text or per chapter" is the owner's rule.

Limits: the site's original context "was limited to software product documentation"
(<https://diataxis.fr/colophon/>), so the artifact table above is inference.
"Diátaxis cannot address functional quality in documentation"
(<https://diataxis.fr/quality/>): a chapter of one clean kind can still be wrong.
The site warns: "sometimes intuition provides an immediate answer that is also wrong"
(<https://diataxis.fr/compass/>). Reference and explanation are the pair of kinds
confused most often (<https://diataxis.fr/reference-explanation/>); answer the questions instead of
guessing.
