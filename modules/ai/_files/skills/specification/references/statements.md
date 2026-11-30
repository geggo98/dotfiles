# Statements: which sentence template for which statement

This file gives each kind of statement its sentence template and each behaviour one home;
how the sentence reads belongs to `technical-writing`, `statements.en.md`. Business rules
(BR ids) live only in files of kind `reference`, where the checker reads them
([completeness](completeness.md)); quality scenarios carry Q ids ([quality](quality.md)).
The kinds of the normative reference: [document-set](document-set.md).

## Choose the template

| Statement | Template | Sentence pattern | Where it goes |
|---|---|---|---|
| Why the user comes | Job story | When <situation>, I want to <motivation>, so I can <expected outcome>. | First lines of a manual chapter |
| How a person or an outside party reacts to a domain event | EventStorming policy | Whenever <event>, then <actor> shall <action>. | BR in a file of kind `reference` |
| What the product does at its interface | EARS | below | BR in a file of kind `reference` |
| How binding an obligation is | lower-case "shall" or "may"; RFC 2119 keyword only where declared | below | Inside the BR sentence |
| One concrete case of a rule | Given-When-Then | Given <context>, When <event>, Then <outcome> | File of kind `reference`, next to the rule; the manual chapter tells the run with values and links the BR id ([examples](examples.md), section 4) |
| Many cases of one rule | Example table | one row per case | File of kind `reference`, next to the rule; the manual chapter repeats no table of the same numbers ([examples](examples.md), section 4) |
| A definition | plain sentence | present tense, no keyword | Glossary |
| A fact about the world, an assumption | plain sentence starting with "Assumption:" | present tense, no keyword | File of kind `reference`, block "Assumptions" before the rules; names the first rule that relies on it, for example "(BR-01)" ([stance](stance.md)) |

The actor of a requirement is the user, another role or an outside party whose action the
user can observe, or the product as the user sees it ("the shop"); an internal component is
design text for `high-level-design` ([stance](stance.md)). Choose by the actor. If the
product responds, write EARS; if a person or an outside party responds, such as customer
service, write a policy. A policy becomes an EARS rule once the product performs it.

## Job story

Template, as Intercom prints it: "[ When _____ ] [ I want to _____ ] [So I can _____ ]".
Intercom wrote it first, and "Alan Klement later named it for us"
(<https://www.intercom.com/blog/accidentally-invented-job-stories/>, 2016-06-28).

    When my basket is just under the free-shipping amount, I want to see the gap,
    so I can add an item or pay for shipping.

A job story states a motivation, not an obligation; the rules below it carry the behaviour.

## EventStorming policy

Of the sources checked, only the ddd-crew cheat sheet says it
(<https://github.com/ddd-crew/eventstorming-glossary-cheat-sheet>): "A policy is a reaction
that says "whenever X happens, we do Y"", and "A policy can be an automated process or
manual." It gives no template. The pattern above is adapted from the template in the
research the owner pasted on 2026-11-30 (part before section 1): "Immer wenn [fachliches
Ereignis] eintritt, dann [Aktion auslösen]". That template has no actor and no "shall".
This skill adds the actor, because a policy may name a person or an outside party, and the
lower-case "shall", because a policy BR is a formal requirement. A policy BR:

    Whenever a parcel comes back as undeliverable, then customer service shall contact
    the buyer within two working days.

## EARS in a specification

The six EARS patterns, their keywords and clause order: `technical-writing`,
`statements.en.md`, section 2 (sources: <https://alistairmavin.com/ears/>; Mavin and others,
"Easy Approach to Requirements Syntax (EARS)", <https://doi.org/10.1109/RE.2009.9>). Take
the separate Rationale field of a formal requirement from section 5 of the same file, not
the actor of its example ("the API gateway"), a component. Here <system name> is the product
as the user sees it ("the shop"); a sentence that names a service, a store or a queue is
design ([stance](stance.md)); hand it to `high-level-design`. BR-01 of the [example](example/reference-rules.md):

    While the qualifying value is 50.00 euros or more, the shop shall show standard
    shipping to a German address at 0.00 euros.

## Strength: lower-case shall and may, RFC 2119 and RFC 8174

Request for Comments (RFC) 2119 (<https://www.rfc-editor.org/rfc/rfc2119>) defines MUST,
REQUIRED and SHALL (an absolute requirement), MUST NOT and SHALL NOT, SHOULD and RECOMMENDED, SHOULD NOT and
NOT RECOMMENDED, MAY and OPTIONAL. RFC 8174 (<https://www.rfc-editor.org/rfc/rfc8174>)
clarifies "that only UPPERCASE usage of the key words have the defined special meanings."

- Without a declaration, a BR is mandatory and uses the lower-case "shall", unless its BR
  line says "(optional)" after the rule name; such a BR uses the lower-case "may".
- Capital keywords only in a file of kind `reference` that declares, in one sentence at its
  top, that it uses the conformance language of RFC 2119 and RFC 8174. Such a file writes every
  keyword in capitals, the EARS "shall" too ("the shop SHALL show"), and mixes in no lower-case one.
- German text: no German counterpart of the RFC keywords was verified. Keep the English
  keywords, or define German ones (MUSS, SOLL, KANN) in the glossary before you use them.

## Given-When-Then

The Gherkin reference (<https://cucumber.io/docs/gherkin/reference/>) gives the roles:
- "`Given` steps are used to describe the initial context of the system".
- "`When` steps are used to describe an event, or an _action_".
- "`Then` steps are used to describe an _expected_ outcome, or result."
- "The purpose of the `Rule` keyword is to represent one _business rule_ that should be
  implemented." Name the BR id in the `Rule` line or the scenario name ([examples](examples.md)).

Write declarative steps; imperative ones ("click") fix a screen design. Cucumber's
better-gherkin page: "A declarative style helps you focus on the value that the customer is
getting, rather than the keystrokes they will use."

A Gherkin block is a requirement, not a runnable test; mark it on the line above as
[examples](examples.md#4-tables-that-show-completeness), section 4, says:

Requirement, not a runnable test: no step definitions exist.

```gherkin
# language: de
Funktionalität: Versandkosten
  Regel: BR-01 Standardversand in Deutschland kostenlos ab 50,00 EUR Warenwert nach Rabatt
    Beispiel: Warenwert nach Rabatt genau an der Grenze
      Angenommen der Warenkorb hat nach Rabatt einen Warenwert von 50,00 EUR
      Und eine Lieferadresse in Deutschland
      Wenn die Kundin Standardversand wählt
      Dann betragen die Versandkosten 0,00 EUR
```

German keywords (Cucumber's `gherkin-languages.json`, entry `de`): Funktionalität, Regel,
Szenario or Beispiel, Grundlage, Beispiele, Angenommen or Gegeben sei, Wenn, Dann, Und, Aber.
The line `# language: de` sets the language; without it, Cucumber uses English.

## One behaviour, one home

Write each behaviour once, as a business rule (BR) in a file of kind `reference`, in the
shape of the [template](templates/reference-rules.md). The line `**BR-nn**` gives a name and
the rule in plain words. One labelled bullet below holds the normative sentence:
"- EARS (<pattern>): ...", "- Policy: Whenever <event>, then <actor> shall <action>." or
"- Plain: <one plain sentence>". Rationale, Origin and Limits follow. If the plain words
and the normative sentence differ, that is a defect; the normative sentence counts until
it is fixed. Every example names the id, in a table row or a Gherkin `Rule` line, and does
not restate the rule. Id format and the check for a rule without an example: [completeness](completeness.md).

## When a plain sentence beats a template

- A fact or an assumption is indicative. Zave and Jackson: "Statements in the 'indicative'
  mood describe the environment as it is in the absence of the machine or regardless of the
  actions of the machine; these statements are often called 'assumptions' or 'domain
  knowledge.'" (<http://jacksonworkbench.co.uk/stevefergspages/papers/4_dark_corners.pdf>,
  section 3.2, "Requirements exist only in the environment"). Write it in the present tense
  after "Assumption:"; a "shall" makes it an obligation.
- Too many states or conditions for one EARS sentence (`technical-writing`,
  `statements.en.md`, section 2): use a decision table ([examples](examples.md)).
- A response time or an availability target: use a quality scenario ([quality](quality.md)).
- A template that reads worse than the plain version has failed: write a "- Plain:" bullet
  with the lower-case "shall".

## Origin, rationale, limits

Origin: the templates come from the sources named in each section, checked on 2026-11-30;
the policy template from the research the owner pasted on 2026-11-30. This skill's own
convention: one home per behaviour; the BR shape and its labelled bullets; the choice by
the actor; actor and "shall" in policies; the Assumptions block; "may" for optional rules;
RFC keywords only on declaration.
Rationale: three phrasings of one behaviour drift apart at the first change, and nobody can
tell which counts. An id in every example lets a reader and the checker find the one rule. Capitals mixed with the
lower-case EARS "shall" leave the strength unclear (RFC 8174).
Limits: the templates apply to normative statements and their examples. Explanations,
tutorials and the reasons behind a rule are plain prose under `technical-writing`.
