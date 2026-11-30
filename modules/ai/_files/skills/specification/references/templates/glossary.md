---
audience: internal
kind: glossary
lang: en
---
<!-- Template: the glossary of one bounded context, with one row per term. A spec directory covers exactly one bounded -->
<!-- context (one ubiquitous language per bounded context); a second context gets its own spec directory and glossary. -->
<!-- The Context column holds the name of that context in every row. A term imported from another context (a published -->
<!-- language) names its source context there instead. Explanations: references/glossary.md. -->
<!-- The rows show one term per tag combination and one imported term, with invented shop examples. Replace them. -->
<!-- Columns: Term = the word as written; Definition = one or two sentences, synonyms to avoid as "Avoid: ..."; -->
<!-- Origin = general | coined; Visibility = user | internal; Context = see above; User wording = the word users see. -->
<!-- User wording holds a value only for internal terms, and there it is mandatory: the word users see, or "not visible -->
<!-- to users" when users never meet the concept. Leave it empty for user terms; a mock uses a user term as written. -->
<!-- German headers: Begriff | Definition | Herkunft | Sichtbarkeit | Kontext | Anwender-Wortlaut. The tag values stay English. -->
<!-- The glossary is exempt from the leak check. Internal terms must not appear in files of audience user or in mocks. -->
<!-- The checker (LEAK) scans those files and the visible text of a mock; placeholder, aria-label, alt and title texts -->
<!-- are not scanned, so check them by hand. A verb or noun form of a term needs a row of its own or an "Avoid:" entry, -->
<!-- because the check matches the exact term only. -->

# Glossary: <product or area>

<!-- One owner per glossary (references/glossary.md, section 2): the role that decides about new and changed terms. -->
Owner: <role, for example "product owner of the shop">

| Term | Definition | Origin | Visibility | Context | User wording |
|---|---|---|---|---|---|
| Tag | A short label that a shopper attaches to a saved item to find it again. Avoid: label, keyword. | general | user | Sales | |
| SKU | The code that identifies one sellable variant of an article, for example one size and one colour. | general | internal | Sales | item number |
| Quick Basket | A saved basket that a shopper can order again with one action. Avoid: one-click order. | coined | user | Sales | |
| Ghost order | A placed order whose payment the shop has not yet confirmed. | coined | internal | Sales | order on hold |
| Tracking number | The number that a carrier gives a parcel so that the shopper can follow its delivery. | general | user | Fulfilment | |

<!-- Checker limits: spec-check.py exits 0 on the whole directory references/templates only (manual-chapter, flow-catalogue, -->
<!-- glossary, quality-scenario and reference-rules together), because the templates link each other and the manual -->
<!-- chapter references F-01/3a in the catalogue. A single template alone reports FLOW-REF, LINK and FLOW-NOEXT. -->
<!-- Origin, rationale and limits of the two tags: references/glossary.md, section "The two tags". -->
