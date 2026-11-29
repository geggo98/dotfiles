# Consistency: time, logic, dates, sources, and kept qualifiers

## Contents

- [Non-causal conditions](#non-causal-conditions)
- [Risky words](#risky-words)
- [Event, state, interval and order](#event-state-interval-and-order)
- [Reviewer checklist](#reviewer-checklist)
- [Dates, sources, certainty](#dates-sources-certainty)
- [Keep qualifiers when rewriting](#keep-qualifiers-when-rewriting)
- [Sources and limits of this file](#sources-and-limits-of-this-file)

A text can be clear, short and well formed and still describe behaviour that no
system can implement, two rules that contradict each other, or a fact that stopped
being true last month. This file covers those defects. Each section ends with the
origin, the rationale and the limits of its rule. For German, load `consistency.de.md`.

Origin of the whole file: the owner's request of 2026-11-29 to check texts for temporal
and logical consistency, for dated and sourced claims, and for qualifiers lost in a
rewrite. The sources per section are listed in "Sources and limits of this file".

## Non-causal conditions

Check every trigger, guard and decision: can it be decided from what has happened so
far? If it cannot, it is a **non-causal condition: it needs knowledge of the future**.
No implementation can wait for the future, so it either never acts or guesses.

The lead example is the owner's, of 2026-11-29:

    Bad:  The phone dials the complete number as soon as the user has entered the
          last digit.
    Good: When five seconds pass without a new digit, the phone dials.

"Last digit" means "no further digit will come". That is a claim about the whole
future. Each new digit can refute it, and nothing at any moment confirms it, so a phone
that waits for certainty never dials (inference from run-time monitoring, where such a
property has no prefix that confirms it). The corrected sentence names an interval that
lies in the past and can be measured now.

There are three ways out. Pick the one that the actor can actually provide:

1. **Timeout after inactivity:** "when no digit arrives for 5 s".
2. **End marker sent by the actor:** "when the user presses #", "when the line that
   contains only a dot arrives".
3. **Count known beforehand:** a fixed length ("seven digits"), a length field, a
   manifest.

The standard for digit collection in telephone gateways (MGCP, RFC 3435 §2.1.5, with
the timer values of RFC 3660 §2.2) combines all three. HTTP/1.1 does the same for the
end of a message body (RFC 9112 §6.3: Content-Length, chunked coding, connection close).

    Bad:  The importer commits the batch once all files have arrived.
    Good: The importer commits the batch when it holds every file listed in the
          manifest. If a listed file is still missing 10 minutes after the manifest
          arrives, then the importer rejects the batch.

"All files" names no closed set, so "all have arrived" is known only afterwards. The
manifest is the count known beforehand, and the 10 minutes give the error path.

A fix can open the next question. The corrected phone sentence does not say when the
five seconds start or what happens if the user enters no digit at all. Ask both
(checklist questions 2 and 3).

Origin: the owner's request and example of 2026-11-29. The term follows causality in
signal processing and realizability in reactive synthesis (Pnueli and Rosner 1989;
Bansal et al. 2018: an implementation "would have to be clairvoyant").
Rationale: a system decides at run time, and at run time only the past is known.
Limits: two statements about the future are fine. One is an obligation with a deadline
that is checked afterwards ("the export completes within 2 h"). The other is a
statement that looks back ("the last digit entered was 7"). The rule applies when
someone must act on the condition at run time. A statement about the future with no
deadline is `missing-bound` (Risky words, checklist question 2).

## Risky words

These words often hide a non-causal condition or a missing bound. They are not banned.
Each one asks for the check in the "Risk" column.

| English | German | Risk | Safe rewrite |
|---|---|---|---|
| last, final, finally, at last | letzte, endgültig, schließlich | Claims that nothing more will follow | Timeout, end marker, or count known beforehand |
| complete, all | vollständig, alle, "wenn alles" | Needs a closed set; completeness is known only afterwards | Count announced beforehand (manifest, length field) or end marker |
| as soon as, once | sobald, nachdem | Fine for an observable event; a defect when the event is "completion" | Name the observable event: "when the user presses #" |
| immediately, instantaneous | sofort, unmittelbar | No bound | "within 200 ms" |
| eventually | irgendwann, letztlich | Never violated at any moment, so never testable | "within 30 s", plus what happens when the time runs out |
| never, always | nie, immer | "Never answers" cannot be observed | "does not answer within 30 s" |
| after, before | danach, vorher, bevor | In a wait or deadline: no distance; is the boundary included? Plain step order is fine: "after you create the token, paste it" | "at least 5 s after X" |
| until | bis | Must the end event actually occur? | "until R, at most 10 min" |
| when | wenn | Wanted event, unwanted event, state or condition? | "When" for a wanted event; "If … then" for an unwanted event (EARS "unwanted behaviour") or a condition; "While" for a state; German: "wenn" or "sobald" for a wanted event, "falls … dann" for an unwanted event or a condition, "solange" for a state |
| "after the input is complete" (a noun hides the process) | "nach Abschluss der Eingabe" | Hides who ends the input and how | Name the actor and the event: "when the user presses Enter" |

    Bad:  The client retries until the server eventually responds. If the server
          never responds, it shows an error.
    Good: The client sends the request at most 5 times in total, the first send
          included, 2 s apart, and stops when a response arrives. If no response
          arrives within 2 s after the fifth send, then the client shows the message
          "Server not responding".

"Eventually" and "never" have no bound, so no test can fail. The "it" in the bad
version can mean the client or the server. The rewrite gives a period, a limit, the
error path and the actor.

    Bad:  The session ends when the user has left the application for good.
    Good: When the user clicks "Sign out", the server ends the session. When no
          request from the user arrives for 30 minutes, the server ends the session.

"For good" is "last" in disguise. The rewrite uses an end marker (the click) and a
timeout.

Origin: the owner's request of 2026-11-29. INCOSE Guide to Writing Requirements,
version 3.1, rule R35 (vague timing words such as "eventually", "until", "before",
"after", "once", "at last") and R32 ("all" only for a closed set); version 2.1 also
listed "when" and "while". SOPHIST rule set for the German signal words "nie",
"immer", "kein", "jeder", "alle" (unknown: reported by summaries, see the sources).
Rationale: each word stands for a bound or a set that the writer knew and did not
write down.
Limits: the German column is matched to the English one by inference, not taken from
a source. A word from the table is fine when the bound or the closed set stands next
to it ("all files in the manifest").

## Event, state, interval and order

Tell four things apart, because they need different sentence frames:

- **Event:** an instant. "When the user presses #."
- **State:** holds over a period. "While the line is off-hook."
- **Interval in the past:** can be decided now. "When no digit arrives for 5 s."
- **Interval in the future:** non-causal as a trigger, fine as an obligation. "The
  door stays open for at least 5 s."

The keywords follow EARS. A **wanted event** (on the normal path) takes "When". An
**unwanted event** (a fault, a failure, an error or a misuse whose response is an error
path) takes "If … then", and so does a **condition**, a statement that is true or false
when it is checked ("If the disk is full, then"). A state takes "While". A past
interval ends in an event (the timer runs out): when its expiry starts the normal path,
it takes "When" ("When five seconds pass without a new digit, the phone dials"); when
its expiry starts an error path, it takes "If … then" ("If no response arrives within
2 s after the fifth send, then the client shows …").

State or condition: use "While" when the response lasts as long as the state holds;
use "If … then" when the text is checked once and the response follows once
([statements](statements.en.md), section 2).

In a procedure, check the order of the steps:

1. **Every input is produced by an earlier step.** List each step's inputs and find
   the step that produces each one. The producer comes first.
2. **The condition comes before the action.** The reader acts on what they read
   first.
3. **The tense stays the same**, except where the text reports a real past event. A
   change of tense inside one description is a hint that the reference time moved.

```text
Bad:  1. Paste the API token into config.yaml.
      2. Restart the service.
      3. Create the token in the admin console.
Good: 1. Create the API token in the admin console.
      2. Paste the token into config.yaml.
      3. Restart the service.
```

Step 1 of the bad version uses a token that step 3 produces.

    Bad:  Restart the service if you changed the configuration.
    Good: If you changed the configuration, restart the service.

A reader who acts word by word has restarted the service before reading the condition.

Origin: the owner's request of 2026-11-29. EARS (Mavin) separates "When" (event) from
"While" (state). The order check is the data-flow anomaly "undefined, then referenced"
(Fosdick and Osterweil 1976). ASD-STE100 Issue 9, rule 5.4 (condition first) and rule
3.2 (allowed tenses).
Rationale: a reader who follows the steps in order meets an input before it exists,
or acts before reading the condition.
Limits: the tense check is a heuristic of the literature search (inference). A tense change that
reports a real past event ("the job failed at 02:00; restart it") is correct.

## Reviewer checklist

Each question can be answered from the text and the co-located documents. A "no" is a
finding.

1. Can every trigger, guard and decision be decided from what has happened so far?
   Flag "last", "complete", "all", "no more" and "final" when they act as triggers.
2. In a wait, deadline, retry or promise, does each "eventually", "until", "never",
   "immediately", "before" and "after" have a bound and a reference event? A
   prohibition or a plain order of steps needs none. A "no" here is a `missing-bound`
   finding, at least `high` (cold review, section 5). The reference event may be the
   start of the action that the sentence names ("must finish within two hours" counts
   from the export's start).
3. Does each timeout say what happens when it expires? A "no" here is a `low` finding.
4. Does each "when" introduce a wanted event (also the end of a past interval that
   starts the normal path)? A "when" that reads as a state, a condition or an unwanted
   event is a finding: rewrite it with "While" or "If … then". Does each unwanted event,
   including a timer whose expiry starts an error path, take "If … then"?
5. Does a value exactly at a limit belong to exactly one case?
6. Does one term name each concept, with one unit and one number format?
7. Is every term defined before its first use, and is no definition circular?
8. Do announced counts, totals and ranges match the items listed?
9. Does each combination of conditions get exactly one outcome?
10. In procedures: is every input produced by an earlier step, does each condition
    come before its action, and does the tense change only where the text reports a
    real past event?
11. Does each fact that can change carry an absolute date, a source and a certainty
    label?
12. Does any statement contradict a co-located document named in the brief, or give a
    different result than a rule there for the same case?

Categories ([cold review](cold-review.en.md), section 4): question 1
`non-causal-condition`; questions 2 and 3 `missing-bound`; question 11
`unsourced-fact`; question 12 `inconsistency`; question 7 `undefined-term`, except a circular definition, which is
`inconsistency`; a gap (questions 5 and 9) `unanswered-question`; every other "no"
`inconsistency`.

For questions 5 and 9, write each rule as (condition, scope, outcome). Two rules whose
conditions can hold at the same time but give different outcomes conflict. A case that
no rule covers is a gap. A decision table shows both at once.

    Bad:  Customers with sales above EUR 100 get a 5% discount. Regular customers
          get 10% from EUR 100.

A regular customer with EUR 150 meets both rules (conflict). A new customer with
exactly EUR 100 meets neither (gap).

Good, as a decision table:

| Regular customer | Sales | Discount |
|---|---|---|
| yes | EUR 100 or more | 10% |
| no | EUR 100 or more | 5% |
| any | less than EUR 100 | 0% |

The table decides both: a regular customer with EUR 150 gets 10%, not 5% or 15%; a
new customer with exactly EUR 100 gets 5%. The text said neither, so the person
responsible for the discount rule confirms both before the table replaces the text.

Origin: the owner's request of 2026-11-29. ISO/IEC/IEEE 29148:2018 (a consistent set
does not conflict or overlap, uses one unit system and one term per meaning); INCOSE
GtWR version 3.1, characteristic C11 and rule R36; the consistency checks of the SCR
method (Heitmeyer et al. 1996: disjointness, coverage, no circularity); the DMN hit
policy "Unique".
Rationale: a reader who meets two answers to one case, or none, must guess, and
different readers guess differently.
Limits: question 8 (counts) has no source; it follows from "do not conflict"
(inference). The questions find contradictions inside the text, not errors against
the real system; that needs the facts.

## Dates, sources, certainty

A fact that can change carries three things:

1. **An absolute date:** "measured on 2026-11-28", not "currently", "now", "new" or
   "recently". Those words go stale without any sign.
2. **The source:** the file and line, the URL with the section, or the command that
   measured it.
3. **A certainty label:** **measured** (observed, with the method), **inferred**
   (derived from measured facts; name them), or **unknown** (nobody checked).

A fact read from a cited document is **measured**, with the reading as its method:
"read on 2026-11-29 at <URL>, section …". A claim taken from a summary or a secondary
source without reading the original is **unknown**; name where it was reported and
when: "unknown (reported by <source>, read on <date>)".

```text
Bad:  The cache is currently 2 GB and is the main cause of the slow start.
Good: The cache held 2.1 GB on 2026-11-28 (measured with du -sh /var/cache/orbit).
      That it slows the start is inferred: the start time fell from 40 s to 9 s
      after the cache was cleared on the same day. Whether the size or the number
      of files matters is unknown.
```

Origin: the owner's request of 2026-11-29 (adopt dated claims and evidence labels).
Google developer documentation style guide, "Timeless documentation" ("now", "new" and
"currently" make text stale). Sherman Kent's separation of certain knowledge from
reasoned judgment ("words of estimative probability"); the three labels are a reduced
form of it.
Rationale: a later reader cannot tell a stale fact from a current one, or a guess from
a measurement, unless the text says so.
Limits: the labels deliberately have no probability scale. Facts that do not change
(a protocol rule, a mathematical result) need a source but no date; their label follows
how they were read (measured when read in the original, unknown when only reported).
"(inference)" in this skill is the short form of the label inferred. Replies in the
running conversation need neither, because the reader shares the moment.

## Keep qualifiers when rewriting

When you shorten or rephrase a text, these survive or are dropped on purpose:

- numbers and units ("40 minutes", "2.1 GB");
- quotes, word for word;
- qualifiers: "about", "may", "in one run", "measured", "inferred", "not verified";
- dates, sources and the scope of a claim ("on macOS", "in version 3.1").

Before you rewrite, copy the current version to a scratch file (OLD). After the
rewrite, run `uv run --frozen <skill dir>/scripts/prose-precheck.py --compare OLD NEW`
and check its exit code ([cold review](cold-review.en.md), section 6, step 7). It
reports lost numbers, quotes and words of its hedge list; check dates, sources, scope,
the other qualifiers, and every claim that became more certain by hand. Each loss is
`lost-qualifier`, unless you dropped the item on purpose and can say why.

    Old:       One measured run of the import, on 2026-11-20, took about 40 minutes.
    Bad (new): The import takes 40 minutes.
    Good (new): One run of the import, measured on 2026-11-20, took about 40 minutes.

The bad rewrite lost "about", the single run and the date, and changed a past
measurement into a general rule.

Origin: the owner's request of 2026-11-29 (adopt "uncertainty survives rewriting").
Evidence of drift: arXiv 2606.07951 reports that certainty distortion "affects up to
75% of LM outputs", and in one model it rose from 20% after one rewrite to 40% after
five. arXiv 2607.22653 reports that repeated revision moves text toward the model's own
style, with most edits in the first few iterations.
Caveat: both are studies of language models, cited from a literature search of
2026-11-29 (not stored; its sources are listed below). The papers were not re-read for
this file, so these figures are unknown in the sense of "Dates, sources, certainty"
(reported by that search, 2026-11-29); the 20% and 40% come from one model.
Rationale: each rewrite is a chance to lose a qualifier, and losses add up over rounds.
Limits: a qualifier that was wrong may be removed, with the reason. The rule protects
meaning, not wording; a qualifier may move or change form ("about" to "roughly").

## Sources and limits of this file

The sources were collected by a literature search of 2026-11-29 (not stored; its
sources are listed below); rule numbers are from the versions named.

- Causal systems: <https://en.wikipedia.org/wiki/Causal_system>.
- Pnueli and Rosner, ICALP 1989; Bansal et al., CAV 2018,
  <https://www.cs.rice.edu/~sb55/Papers/CAV18a.pdf>.
- RFC 3435 §2.1.5 and RFC 3660 §2.2 (digit maps, timer T); RFC 9112 §6.3.
- INCOSE Guide to Writing Requirements, version 3.1 (R32, R35, R36, C11); version 2.1
  for "when" and "while". Read from copies hosted for university courses.
- ISO/IEC/IEEE 29148:2018, read from a course copy, not from ISO.
- Heitmeyer et al., "Automated Consistency Checking of Requirements Specifications",
  TOSEM 1996.
- EARS: <https://alistairmavin.com/ears/>.
- Fosdick and Osterweil, "Data Flow Analysis in Software Reliability", 1976.
- ASD-STE100 Issue 9, rules 3.2 and 5.4.
- SOPHIST rule set (signal words): unknown (reported by summaries found in the
  literature search of 2026-11-29; the rule set itself was not read).
- Google, "Timeless documentation":
  <https://developers.google.com/style/timeless-documentation>.
- Words of estimative probability:
  <https://en.wikipedia.org/wiki/Words_of_estimative_probability>.
- arXiv 2606.07951 and arXiv 2607.22653: unknown (reported by the literature search
  of 2026-11-29; not re-read).

Not verified: the papers of Alpern and Schneider and of Abadi, Lamport and Wolper are
unknown (reported by summaries found in the literature search of 2026-11-29); the
matching of German to English risky words, the tense
heuristic and the count check are the literature search's own analysis.
