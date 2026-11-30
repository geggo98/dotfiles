# Glossary: one language per bounded context, two tags per term

How a specification defines its domain terms, and which terms users may see. Fill-in table:
[templates/glossary.md](templates/glossary.md); checker codes `GLO-TAG`, `GLO-DUP`, `LEAK`: [completeness.md](completeness.md).

## 1. Ubiquitous language and bounded context

The Domain-Driven Design (DDD) Reference (Evans, 2015) defines both terms:

> ubiquitous language A language structured around the domain model and used by all team members
> within a bounded context to connect all the activities of the team with the software.

> bounded context A description of a boundary (typically a subsystem, or the work of a particular
> team) within which a particular model is defined and applicable.

Its pattern "Ubiquitous Language" says:

> Within a bounded context, use the same language in diagrams, writing, and especially speech.
> Recognize that a change in the language is a change to the model.

Fowler ([UbiquitousLanguage](https://martinfowler.com/bliki/UbiquitousLanguage.html)) calls it
"the practice of building up a common, rigorous language between developers and users". Rules:

- One spec directory covers exactly one bounded context and has one glossary; each word in it has
  one meaning. The manual, examples, flows and mocks use exactly these terms.
- The Context column holds the name of that context in every row. A term imported from another
  context (a published language, section 4) names its source context there instead.
- A second context gets its own spec directory and glossary. A word can mean something else there:
  "order" is a purchase in sales and a list of items to pick in a warehouse. Do not merge the
  meanings; if this spec must mention the other meaning, use a distinct term ("pick list").
- Renaming a term changes the model: put the rename to the user, change the word in every file of
  the directory, and keep the old word as "Avoid: …" in the new row. Before acceptance, the user
  reads the terms with a domain expert, or with you in [grilling](../../grilling/SKILL.md). List
  each term they stumble over under `Open questions` in the glossary file with `[owner: <role>]`, the role on the `Owner:` line.

Origin: DDD Reference 2015 ([PDF](https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf)),
section "Definitions" and pattern "Ubiquitous Language"; Fowler, bliki "UbiquitousLanguage". The
"order" example is invented. One context and one glossary per directory, the Context column and
the rename and review steps are this skill's own convention; `GLO-DUP` checks one meaning per word.
Rationale: a word with two meanings in one document makes two readers agree on a sentence and
disagree on the behaviour. A fixed context boundary makes each meaning checkable.
Limits: the Reference asks for the language in "all communication within the team and in the code";
section 3 covers the wording users see. Who owns a context is no specification question (section 6).

## 2. What goes into the glossary

The IREB (International Requirements Engineering Board) handbook for its CPRE (Certified Professional
for Requirements Engineering) Foundation Level, v1.3.2, section 3.5, gives these rules:

- Define context-specific terms, everyday terms with a special meaning here, and abbreviations.
- Mark synonyms: "If there are synonyms (that is, different terms denoting the same thing), they
  should be marked as such. Homonyms (that is, identical terms that denote different things) should
  be avoided or at least marked as such in the glossary."
- One owner: "it is vital that the glossary is managed and maintained centrally over the entire
  course of a project, with one person or a small group being responsible for the glossary."
- Stakeholders agree on the terms; use is mandatory; work products should be checked for it.

One term per concept is a general rule of technical-writing
([plain language](../../technical-writing/references/plain-language.en.md);
[editorial mechanics](../../technical-writing/references/editorial-mechanics.en.md), section 11). Here:

- Name the owner in a line `Owner: <role>` directly above the table.
- Pick the everyday word first and coin a word last.
- Record each synonym that people must not use in the Definition cell as "Avoid: …". This does not
  conflict with editorial mechanics, section 11: the text may still name a common alternative once,
  at first use, and then uses the glossary term only.
- Homonyms: a word has one entry per spec directory (`GLO-DUP`); a second meaning belongs to
  another context (section 1). If readers may bring an everyday meaning, write "Not: …" in the
  Definition cell, for example "Not: the shopper's wish list".

Origin: IREB Handbook v1.3.2, as quoted. The everyday-word rule follows the Microsoft Writing Style
Guide ([Use technical terms carefully](https://learn.microsoft.com/en-us/style-guide/word-choice/use-technical-terms-carefully)).
The `Owner:` line, "Avoid: …" and "Not: …" are this skill's own convention, because the column set
has no synonym or homonym column.
Rationale: a central owner stops two people from defining the same term twice. An everyday word in
its everyday meaning needs no definition for the user; a coined `user` term always does.
Limits: IREB says "should" for the check of work products. The checker tests only duplicates, tags
and leaks, not that every domain word is defined.

## 3. The two tags

| Tag | Value | Meaning |
|---|---|---|
| Origin | `general` | An industry or everyday term that exists outside this product |
| Origin | `coined` | Invented for this product or this company |
| Visibility | `user` | End users see it: in the UI, the user manual or support texts |
| Visibility | `internal` | Every other term, including those only administrators, operators or integration partners see |

Both tags are mandatory. The four combinations, with invented examples from an online shop:

| Term | Origin | Visibility | User wording | Why |
|---|---|---|---|---|
| Tag | general | user | | Users know tagging from other software; the shop uses the word unchanged |
| SKU | general | internal | item number | A trade term the team uses; users read "item number" |
| Quick Basket | coined | user | | A product feature name printed on a button; it needs a definition in the manual |
| Ghost order | coined | internal | order on hold | Team slang for a paid order without confirmed stock |

Every internal term names its user wording, the word users see for the same concept, or "not
visible to users"; a `user` term has none and is used as written. The user wording must not contain
the internal term: the checker skips the glossary, but each `user` file or mock using that wording
gives `LEAK`. Internal terms must not appear in `user` files or mocks ([mocks](mocks.md)); other
audiences may use them ([document set](document-set.md)). The leak check scans `user` files and the
visible text of a mock; check placeholder, aria-label, alt and title by hand.

The check ignores case and matches the whole term as a word or phrase only: "bookable balance"
does not flag "balance" alone, "approver" does not flag "approves", and "Ghost order" does not flag
"ghost orders". A plural, verb or noun form that users must not see needs its own row or an
"Avoid: …" entry; check "Avoid: …" words by hand.

Origin: the owner's decision of 2026-11-30; the audience scope and the rule for word forms are this
skill's own convention. No source among those read for this skill (DDD Reference, Fowler, IREB,
Microsoft and Google style guides) prescribes such tags; the nearest are IREB's split above and
[Content Lexicon](https://contentlexicon.com/ubiquitous-language): "a word shouldn't mean one
thing to staff and another to the people using the service."
Rationale: origin tells the writer which `user` terms need a definition for users (`coined` ones
always); an `internal` term reaches users only as its user wording. Visibility tells the checker
which words must not reach a user file or a mock; administrators and operators work with the
team's terms. The user wording keeps one concept behind both words.
Limits: the tags describe the term, not the reader; a `user` term may appear in files of any
audience. The tags do not replace the synonym and homonym marks of section 2.

## 4. Published Language is a different thing

Do not call the user-visible terms "published language". In the DDD Reference, Published Language
is "a well-documented shared language" for the exchange of domain information between bounded
contexts, not the split between user and internal terms. A term this spec imports from such a
language names its source context in the Context column (section 1).

Origin: DDD Reference 2015, pattern "Published Language"; the source-context rule is this skill's
own convention. Rationale: an established DDD term with a new meaning confuses readers who know
DDD. Limits: an integration spec can still name a real published language, such as a data format.

## 5. Entry fields

| Column | German header | Content |
|---|---|---|
| Term | Begriff | The word as written in the spec |
| Definition | Definition | One or two sentences; "Avoid: …" and "Not: …" as in section 2 |
| Origin | Herkunft | `general` or `coined` |
| Visibility | Sichtbarkeit | `user` or `internal` |
| Context | Kontext | The bounded context of this spec directory, for example "Sales"; for an imported term its source context |
| User wording | Anwender-Wortlaut | Optional column; a value only for internal terms, and there it is mandatory |

Tag values stay English in German files. The glossary (`kind: glossary`) is exempt from the leak
check: it must name the internal terms.

## 6. Handoffs

Which context owns what, data between contexts: [high-level-design](../../high-level-design/SKILL.md);
definition wording: [statements](statements.md), row "A definition"; an unsettled term: section 1.
