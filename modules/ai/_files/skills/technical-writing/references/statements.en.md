# Statements: actor, trigger, purpose

## Contents

- [1. The template](#1-the-template)
- [2. The EARS variants](#2-the-ears-variants)
- [3. Keep the passive only in these cases](#3-keep-the-passive-only-in-these-cases)
- [4. Facts in reference tables](#4-facts-in-reference-tables)
- [5. Formal shall-requirements](#5-formal-shall-requirements)
- [6. Examples](#6-examples)
- [7. Actor, trigger, purpose check](#7-actor-trigger-purpose-check)
- [8. Text for agents](#8-text-for-agents)
- [Origin, rationale, limits](#origin-rationale-limits)
- [Sources](#sources)

A statement of behaviour tells the reader who acts, what starts the action, and why. A
sentence that leaves one of the three out makes the reader guess whom to ask, when the
behaviour happens, and whether it still matters. For German, load `statements.de.md`.

An imperative step addressed to the reader ("Run `make check`") has the reader as its
actor; check it for trigger and purpose only. In a numbered procedure, the previous step
is the trigger; a step names its own trigger only when it is conditional or waits for an
event.

## 1. The template

    When <trigger>, <actor> <verb> <object>, so that <goal>.

- **Actor:** the component, role or person that acts is the subject of the sentence.
- **Trigger:** the event or state that starts the action comes first; its opening word
  follows section 2 ("When" for a wanted event, "While" for a state, "If … then" for an
  unwanted event or a condition). The skeleton above shows the "When" form.
- **Purpose:** the goal closes the sentence with "so that".

The template is for descriptions of behaviour. A procedure step puts its purpose first
("To start a new document, click …"; [editorial mechanics](editorial-mechanics.en.md),
section 7).

Actor and trigger are separate checks. Microsoft's own example names the trigger and
hides the actor: "When the user clicks OK, the transaction is committed." Which component
commits it? Write "When the user clicks OK, the order service commits the transaction."
This pair isolates the actor and leaves the purpose out on purpose; section 6 shows
statements with all three parts.

## 2. The EARS variants

EARS (Easy Approach to Requirements Syntax, Mavin et al.) gives one opening keyword per
kind of trigger. The "shall" form belongs to formal requirements (section 5); in other
text, use the plain present tense.

| Kind | Opening | Use it for |
|---|---|---|
| Ubiquitous | no keyword | behaviour that always holds |
| Event-driven | "When <trigger>," | a wanted event: a point in time or an event on the normal path |
| State-driven | "While <state>," | behaviour that lasts as long as a state holds |
| Unwanted behaviour | "If <trigger>, then" | an unwanted event, or a condition that is true or false when checked |
| Optional feature | "Where <feature is included>," | behaviour that exists only in some variants |
| Complex | "While <state>, when <trigger>," or "While <state>, if <trigger>, then" | a state and an event together |

One rule for the keywords, as in EARS: "When" for a wanted event; "If … then" for an
unwanted event; "While" for a state. An **unwanted event** is a fault, a failure, an
error or a misuse that the system must handle: its response is an error path, not the
normal path. A timer whose expiry starts an error path is an unwanted event ("If no
response arrives within 2 s, then"); a timer whose expiry starts the normal path is a
wanted event ("When five seconds pass without a new digit"). A condition that is true
or false when checked also takes "If … then". A node that reports a full disk is an
unwanted event ("If a node reports a full disk, then"). A schedule is a point in time
on the normal path; it may open with the time phrase itself ("Every night at 02:00,"),
which stands for "When".

In the complex form the clauses keep this order, because EARS orders them "following
temporal logic": first the state that already holds, then the event, then the response.
A statement has zero or more states, at most one trigger, one actor, and one or more
responses.

    While the cluster is in maintenance mode, if a node reports a full disk, then the
    scheduler moves new jobs to the other nodes, so that no job starts on the full node.

More than three states make the sentence hard to read (a limit cited for EARS). Split
the statement, or use a decision table.

## 3. Keep the passive only in these cases

- **The actor is unknown.** "Between 14:02 and 14:05, the row was deleted. The audit log
  shows no writer." (STE 3.6 allows the passive only in this case.)
- **The actor is irrelevant to the reader**, which includes an actor the reader can
  infer from the sentence. The reader of a user guide does not need to
  know which internal service stores a file. Google's style guide allows the passive "If
  your readers don't need to know who's responsible for the action."
- **An error message would otherwise blame the user.** Microsoft allows the passive for
  "Avoiding condescending text or blaming the customer, especially in errors, warnings, or
  notifications."

In every other case, name the actor. In an incident report or a review the actor is
usually the information the reader came for. In a procedure, the cases "unknown" and
"irrelevant" do not excuse a step whose actor the reader cannot tell from the step
itself (section 7).

## 4. Facts in reference tables

A row in a reference table states a fact, not an event. A row that says what something
does names the actor as subject; its behaviour holds whenever the component runs
(ubiquitous), so it needs no trigger, unless its behaviour starts on an event or a
schedule the reader must know; then the row names it ("Every night at 03:00, the log
rotator compresses …"). A row that only gives a value (a port, a default)
needs no actor. No row needs a purpose: the table heading already says what the row is
about, and the explanation belongs in an explanation section. The one exception is a
row of a command table in agent text whose command needs a purpose and that links to no
section (section 8).

## 5. Formal shall-requirements

A formal requirement (a numbered "shall" statement in a specification) keeps the purpose
out of the sentence. INCOSE rule R20 says "Avoid phrases of purpose or reason" and puts
the reason in attribute A1, "Rationale", a separate field stored with the requirement
(INCOSE Guide to Writing Requirements, version 3.1).

    Requirement: When a session has been idle for 30 minutes, the API gateway shall
                 revoke the session token.
    Rationale:   A stolen laptop must not be able to reuse an open session.

A requirement without a rationale field fails the same check as a sentence without a
purpose.

## 6. Examples

The systems in these examples are invented. Their "after" versions add facts (30
minutes, 02:00, the identity service) that a real text takes from the system: take
actor, trigger and purpose from the code, the author or a source; if none is known, ask
or write that it is unknown, never invent it.

    Before: Expired sessions are cleaned up.
    After:  When a session has been idle for 30 minutes, the API gateway revokes its
            token, so that a stolen laptop cannot reuse the session.

    Before: Backups are verified regularly.
    After:  Every night at 02:00, the backup job restores the newest backup into a
            scratch database and compares the row count of each table with the source,
            so that a corrupt backup shows up before anyone needs it.

    Before: On startup, a validation of the configuration takes place.
    After:  When the service starts, it checks the configuration file for unknown keys
            and wrong value types, so that a typo stops the start and does not fail
            the first request that reads the value.

    Before: The account is locked after 90 days.
    After:  If someone logs in with a password older than 90 days, then the identity
            service locks the account, so that a stolen password does not stay valid
            forever.

Reference table. The "before" row hides the actor; the "after" row names it and needs
no trigger, because the reader of the table sets the age, not the time of the run:

    Before: | `retention_days` | Old snapshots are removed after this many days. |
    After:  | `retention_days` | The pruner deletes snapshots older than this many days. Default: 30. |

Error message. The "before" text blames the user; the passive in the "after" text is
justified, and the message says what to do:

    Before: You entered an invalid date.
    After:  The date could not be read. Enter it as YYYY-MM-DD, for example 2026-03-01.

## 7. Actor, trigger, purpose check

A reviewer asks four questions of each statement of behaviour. Each "no" is a finding.

1. **Who acts?** Is the acting component, role or person the subject, or is the passive
   justified (question 4)?
2. **What starts it?** Does the statement name the event or state, or does the behaviour
   always hold? In a numbered procedure, the previous step is the trigger; a step names
   its own trigger only when it is conditional or waits for an event.
3. **What for?** Does the statement, or the rationale field of a formal requirement, say
   why? A purpose is required when a reader who meets a new case needs it to decide; a
   reference-table fact, and a step whose purpose its procedure heading states, need
   none. A formal requirement always has a rationale field.
4. **Is the passive justified?** Is the actor unknown, irrelevant to this reader (which
   includes an actor the reader can infer from the sentence), or kept out of an error
   message so that it does not blame the user?

In a procedure, every step whose actor the reader cannot tell from the step itself is
a finding of category `passive-no-actor`, severity `high`
([cold review](cold-review.en.md), sections 4 and 5): the reader cannot tell whether to act or to wait for
someone else. The cases "unknown" and "irrelevant" of section 3 do not excuse it,
because in a procedure the reader must know who acts. A
hidden actor stands out most when the other steps name theirs. Invented example (a
ledger service):

    Before: To rotate the signing key:
            1. Switch the ledger to read-only mode: `ledgerctl mode read-only`.
            2. The signing key is replaced, and the old key is archived.
            3. Switch the ledger back: `ledgerctl mode normal`.
    After:  To rotate the signing key:
            1. Switch the ledger to read-only mode: `ledgerctl mode read-only`.
            2. Replace the signing key: `ledgerctl key rotate`. The command archives
               the old key.
            3. Switch the ledger back: `ledgerctl mode normal`.

Steps 1 and 3 address the reader; step 2 of the "before" version leaves open whether
the reader replaces the key or some job does it. Each step's trigger is the step before
it, and the heading states the purpose, so questions 2 and 3 pass. Who acts is a fact:
take it from the author or the system, never guess it. The example shows only the actor
check; a runbook that an agent runs also gives each step a precondition and a checkable
result (section 8).

## 8. Text for agents

Text that an agent executes, such as a rule, a skill, a runbook step or an `AGENTS.md`,
follows the pattern of agents.md, "a README for agents". An instruction that has an
agent run something states four things:

- **The command, path or exit code, exactly, in code format.** Write `make check`, not
  "run the checks". Write `config/app.toml`, not "the config file".
- **The precondition:** the working directory, the environment (a shell, a variable, a
  tool version), and the permission the command needs.
- **The result the agent can check:** an exit code, a file that exists afterwards, a
  line on stdout.
- **The reason**, so that the agent can tell when the instruction does not fit the
  case, as section 7, question 3, requires it; a step whose procedure heading states
  the purpose needs none.

A rule without a command ("Use active voice") states no command, precondition or
result; its rationale stands in the block of origin, rationale and limits that
[writing rules](writing-rules.md) describes.

    Before: Run the tests before you commit. They should pass.
    After:  From the repository root, with `.venv` activated, run `make check`. It needs
            no network. Exit 0 means every test passed; exit 1 means at least one test
            failed, and the names of the failed tests are on stderr. No special
            permission is needed. So that the CI server accepts the commit, run it
            before each commit; the server rejects a commit whose tests fail.

A standing rule is an instruction that outlives the task, in any technical document: a
rule file, a skill, a memory note or an `AGENTS.md`, and also a README, a
documentation page, an ADR or a runbook. Each standing rule carries origin, rationale
and limits once per section that gives instructions, in a labelled part
([writing rules](writing-rules.md)). A procedure or how-to step is not a rule; it gives
at most one sentence of reason, where the reader needs it to decide a new case, and
none when its heading states the purpose. It needs no block (section 7, question 3). A
numbered procedure inside a rule file or skill is a procedure too: its steps follow the
sentence above, and the rules around it carry the block. A section that holds only a
procedure needs no block.

A row of a command table in agent text is a reference fact (section 4): it names the
command exactly and what it does; precondition, result and purpose stand in the
section that the row links to. If the command needs them and no such section exists,
they stand in the row; a row that needs a purpose carries it.

An agent reads the text as written and cannot ask
what a paraphrase meant; a human reader of the same file needs the reason as well.

## Origin, rationale, limits

- **Origin:** the owner's request of 2026-11-29 (name actor, trigger and purpose; add a
  section on text for agents), and the sources below, read for a literature search of
  2026-11-29 (not stored; its sources are listed below). The rule on a hidden actor in
  a procedure step comes from a test of 2026-11-29, in which reviewers missed such a
  step while the other steps named their actors. The scope of the block for standing
  rules (section 8) follows the global rule `technical-writing.md` ("Jede Regel in
  einem solchen Dokument nennt Herkunft, Begründung und Grenzen"), which the owner
  requested on 2026-11-15.
- **Rationale:** a missing actor hides whom to ask and which component to change. A
  missing trigger hides when the behaviour happens, so nobody can test it. A missing
  purpose hides whether the behaviour still matters. The EARS clause order puts the
  condition before the action, so the reader knows the scope before the rule.
- **Limits:** behaviour that always holds needs no trigger (EARS "ubiquitous"). A
  purpose is required when a reader who meets a new case needs it to decide; a
  reference-table fact, and a step whose purpose its procedure heading states, need
  none. A formal requirement always has a rationale field. Mike Cohn says of the "so
  that" clause, "I don't consider it mandatory because sometimes it just doesn't add
  any value." Passive
  voice is not in the requirements-smell catalogue of Femmer et al., and a 2024 Bayesian
  reanalysis found its measured effect "much less significant than previously assumed".
  So the rule rests on the missing information, not on a measured readability effect
  (inference). The rationale for agent text (an agent reads literally) is inference.

## Sources

- EARS templates and clause order, Alistair Mavin: <https://alistairmavin.com/ears/>.
  Limit "more than three preconditions": vendor blog cited in
  <https://en.wikipedia.org/wiki/Easy_Approach_to_Requirements_Syntax>.
- INCOSE Guide to Writing Requirements, version 3.1, rules R2, R3, R20, R27, R28 and
  attribute A1, as listed in an INCOSE working-group deck of 2022:
  <https://www.incose-cc.org/s/2022-06-15-Requirements-Working-Group-RWG-Status-Update-Wheatcraft.pdf>.
  The rule numbers of version 4 may differ; its text was not readable.
- NASA Systems Engineering Handbook, appendix C:
  <https://www.nasa.gov/seh/appendix-c-how-to-write-a-good-requirement>.
- Google developer style guide, voice: <https://developers.google.com/style/voice>.
- Microsoft Writing Style Guide, verbs:
  <https://learn.microsoft.com/en-us/style-guide/grammar/verbs>.
- ASD-STE100 rule 3.6, third-party reproduction:
  <https://simplified-english.co.uk/rules-ste9.html>.
- Femmer et al., Rapid quality assurance with Requirements Smells, 2016:
  <https://arxiv.org/abs/1611.08847>; reanalysis: <https://arxiv.org/abs/2402.10800v1>.
- Mike Cohn on the "so that" clause:
  <https://www.mountaingoatsoftware.com/blog/advantages-of-the-as-a-user-i-want-user-story-template>.
- agents.md: <https://agents.md/>.
