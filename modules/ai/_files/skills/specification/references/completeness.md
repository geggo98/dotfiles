# Completeness: how to check that a specification is complete

A spec is complete when "no known and relevant requirements" are missed: the criterion of the
International Requirements Engineering Board (IREB), Foundation Level syllabus 3.3.0. No single
check proves it, so the author agent runs four: checker, checklist, grilling, cold review (section 4).

## 1. Run the checker

Call: `uv run --frozen <skill dir>/scripts/spec-check.py [--strict] DIR`. `<skill dir>` holds
this skill's `SKILL.md`. `DIR` holds only this specification: the checker reads every Markdown and HTML file below it. `--strict` counts warnings and open questions as
findings; only the last run of the loop uses it (section 4). Output: `path:line: CODE message`
per finding, then `scan: ...` and `result: ...`. Read the exit code, not only the output:

| Exit | Meaning | What you do |
|---|---|---|
| 0 | No findings; warnings may remain (not with `--strict`) | Read the warnings, then go on to section 2 |
| 1 | Findings | Fix each one (table below) and run again; under `--strict`, fix `FLOW-NOEXT` and `IMPL` first; what is left goes on the hand-over list (section 4) |
| 2 | The scan was blind, or the call was wrong (causes: convention 12) | Read the `spec-check: <reason>` lines on standard error, fix the call or the files; never report "clean" |

| Code | Meaning | Fix |
|---|---|---|
| `BR-NOEX` | A rule `BR-<n>` has no example | Add a table row or a Gherkin scenario that names the id ([examples](examples.md)) |
| `FLOW-REF` | A reference `F-<n>/<step><letter>` names no existing extension | Write the extension, or correct the reference |
| `FLOW-END` | An extension has no ending, or more than one | End it with exactly one `→ rejoin <n>`, `→ success` or `→ failure` ([flows](flows.md)) |
| `FLOW-STEP` | An extension branches at a step that its flow does not have | Correct the step number, or add the step to the main success scenario |
| `FLOW-NOEXT` | Warning, counted under `--strict`: a flow has steps but no extension | Add at least one extension; the minimum is that the user stops or does not respond (section 2, item 2) |
| `GLO-TAG` | A glossary entry lacks a valid origin or visibility value | Origin `general` or `coined`, visibility `user` or `internal` ([glossary](glossary.md)) |
| `GLO-DUP` | A term is defined twice (case-insensitive) | Keep one entry; list the other spelling as a synonym to avoid |
| `LEAK` | An `internal` term appears in a user file or in a mock's visible text | Use the entry's user wording, or change its visibility if users really see the term |
| `LINK` | A relative Markdown link names a file that does not exist | Correct the path; the checker does not check anchors, so check them by hand |
| `MOCK-NET` | A mock loads something over the network, by `@import` or by `script src` | Inline the resource ([mocks](mocks.md)) |
| `MOCK-DRAFT` | A mock has no DRAFT or ENTWURF in its title or visible text | Add the marker; the mock template carries it |
| `IMPL` | Warning: an implementation word in a user file, outside code fences | Describe what the user observes ([stance](stance.md)); for a false positive, put the word in inline code (the checker strips code spans) or reword |
| `OPEN` | Only with `--strict`: an item under "Open questions" | Settle it with its owner, or keep it open on the hand-over list |

## 2. Check by hand what no script sees

The checker reads ids, labels and tags, not content. Check by hand:

1. Every actor and each goal of an actor has a flow. List the actors and goals first.
2. Every flow has at least one extension; no confirmation replaces it. The minimum is that the user
   stops or does not respond ([flows](flows.md): failure checklist, state × event table).
3. Every business rule has a key example, and its boundaries too ([examples](examples.md)).
4. Every term that a reader could misread is in the glossary, with both tags.
5. The non-goals stand in "Goals and non-goals" of the first manual chapter.
6. Each quality characteristic lists its scenario ids or why it does not apply ([quality](quality.md)).
7. No statement fixes an implementation, also where `IMPL` did not fire ([stance](stance.md)).
8. Every open question names its owner as `[owner: <role>]` (German: `[verantwortlich: <role>]`).

Origin: the owner's request of 2026-11-30 for a completeness check; item 1 follows Cockburn's
actor-goal list (writing steps 2 and 3), item 2 his step 9 ("exhaustively list the extension
conditions") and his failure checklist (chapter 11), which includes "Inaction by the primary
actor (timeouts)", item 7 Zave and Jackson's implementation bias. Rationale: a well-formed spec
can still miss a flow. Limits: the list finds gaps against what the team knows, not a goal
nobody named (section 3).

## 3. Put the open decisions to the user

For open decisions, load the skill `grilling`. It asks each decision whose prerequisites are
settled, with a recommended answer, and waits. The branches, in order: goals and non-goals;
actors (who uses the product, who else takes part); flows (one per actor goal, which extensions
the product handles); rules and boundary values; terms (meaning, whether users see them);
qualities (which matters to whom, its threshold); rare flows for the flow catalogue.

Put only decisions to the user, for example "Does a gift voucher count as a discount?"; look up
facts yourself (what a screen shows, what a standard or the spec says). An owner such as
`[owner: product]` is a role, not a person: put its decision to the user with `grilling` too;
the open item reads `- Does a gift voucher count as a discount? [owner: product]`. Write each
answer into the spec and remove its question.

Origin: the owner's request of 2026-11-30 (refer to `grilling` for the decisions); the split
between facts and decisions follows the `grilling` skill; the branches: this skill's own
convention. Rationale: a question the agent could answer itself costs the user time. Limits:
with no user reachable, skip this section and keep each decision open with an owner.

## 4. Loop, then cold review

Repeat sections 1 to 3 (checker without `--strict`, checklist, question round), at most three
rounds, until the checker exits 0 and no checklist item that an agent can close is open. After
the third round, ask the user whether to go on; without a reachable user, stop and put the open
items with their owners at the top of your result. Then run the checker once with `--strict`:
fix its `FLOW-NOEXT` and `IMPL` findings first; the findings left are the hand-over list. Only
`OPEN` findings left: report "ready for review", never "signed off" (sign-off is the user
accepting the spec). Other findings or closable checklist items left (the loop stopped after
round 3): list them on top and report "not ready: <n> open items".

Then fresh agents review the spec as
[cold-review.en.md](../../technical-writing/references/cold-review.en.md) prescribes. Add a
fourth fresh agent, Coverage: the reviewer brief of its section 3, the checklist of section 2
above, the question "Which actor, goal, case or term does this spec not cover?". It reuses the
fixed category `unanswered-question` (its section 4, group B): `high` for a missing actor, goal
or flow, else `low`. After each fix, run the checker once without `--strict`; rerun the
checklist and the question round only if the fix changed a rule, a flow or a term. The cold
review keeps its own round count and stop rules (cold-review.en.md section 7). A checker run
after a cold-review fix is not a round of step 6; the step-6 count applies to the author loop of
steps 3 to 5 only ([main file](../SKILL.md); sections 1 to 3 here). Without fresh agents, hand
the draft to the caller with `unreviewed` as the first line of your result
([delegation.md](../../technical-writing/references/delegation.md), section 7).

Origin: the owner's request of 2026-11-30; cold review: skill `technical-writing`; Coverage role,
loop bounds, status "not ready": this skill's own convention. Rationale: each check sees another
kind of gap; an unbounded loop never ends while questions wait. Limits: passing all checks proves no completeness.

## Conventions the checker parses

[spec-check.py](../scripts/spec-check.py) parses exactly these; templates and example follow them.

1. A spec directory holds Markdown files and optional mock HTML files (`*.html`).
2. Front matter at the top of each `.md` file: `---`, then audience
   (`user|admin|operations|integration|internal`), kind
   (`manual|reference|flows|glossary|quality|appendix|other`), lang (`en|de`), then `---`.
   Without it: audience internal, kind other.
3. Business rule definition: a line that starts with `**BR-<n>**` (optionally after `- ` or `* `)
   in a file of kind reference. A rule counts as exemplified when its id `BR-<n>` appears
   in any file, its own too, inside a table row (a line starting with `|`) or a gherkin fence.
4. Flow: a heading that contains `F-<n>` opens flow `F-<n>` (for example `## F-03 Place an
   order`). Under it, a subsection whose heading contains `Main success scenario` or
   `Hauptablauf` holds the steps as a numbered list (`1. ...`). A subsection whose heading
   contains `Extensions` or `Erweiterungen` holds extension lines of the form
   `- **<step><letter>** <condition and handling> → <ending>` (for example
   `- **4a** Payment declined: ... → rejoin 3`). The checker joins a flow id across files (steps
   in the manual chapter, extensions in the flow catalogue: [flows](flows.md), section 4).
5. Ending, exactly one per extension, after an arrow `→`: `rejoin <n>` or `weiter bei <n>` (back
   into the main scenario at step n), `success` or `Erfolg` (a separate success exit), `failure`
   or `Abbruch` (the flow fails).
6. References: the token `F-<n>/<step><letter>` (for example F-03/4a) anywhere in the directory
   refers to an extension and must exist. An extension whose step number is not a step of its
   flow is an error. A flow with steps but without any extension is a warning.
7. Glossary: a file of kind glossary holds a table with the columns
   `Term | Definition | Origin | Visibility | Context` and the optional column `User wording`
   (German headers: `Begriff | Definition | Herkunft | Sichtbarkeit | Kontext | Anwender-Wortlaut`).
   Origin is `general` or `coined`; Visibility is `user` or `internal` (English values in both
   languages). A term defined twice (case-insensitive) is an error.
8. A term with visibility internal must not appear (case-insensitive, whole word) in files with
   audience user or in the visible text of mock HTML files; the glossary file itself is exempt.
9. Open questions: a heading `Open questions` or `Offene Fragen`, then a list; each item names its
   owner as `[owner: ...]`, `[verantwortlich: ...]` or `[eigentümer: ...]`; `--strict` reports each.
10. Mock HTML: self-contained (no `http://`, `https://` or `//` in `src`, `href` or `url()`; no
    `@import`; no `script src`) and its title or visible text contains `DRAFT` or `ENTWURF`.
11. Finding codes: the table in section 1. `IMPL` words: for example database, `REST`, SQL.
12. Exit codes: 0 clean (warnings allowed unless `--strict`); 1 findings; 2 a blind scan (no
    `.md` files, or a file of kind reference, flows or glossary with zero rules, flows or
    entries), invalid front matter, an unreadable file or a wrong call; reasons on standard error.

Ids have two digits (`BR-01`, `Q-01`, `F-01`, F-01/4a); the checker reads the number, so `BR-1`
and `BR-01` are one id. Origin: the checker; exit 2 follows the global rule
`filter-validation.md`. Rationale: a rule that no script can read cannot be checked. Limits: they
cover form, not content (section 2); change this list and the checker together.
