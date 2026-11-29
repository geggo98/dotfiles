# Writing Rules: origin, rationale, limits

The body of section "Writing Rules" moved from `SKILL.md` on 2026-11-29 and was revised in the reviews of the same day:
"origin unknown", "once per section", the split into labelled parts, the definition of a rule and the new example are new,
as are the `##` headings and the last section.
The global rule `technical-writing.md` points to that section of the skill.

## The parts

Every rule in a technical document carries labelled parts, once per section that gives rules.
A rule is a standing instruction that outlives the task, in any document this skill covers:
a README, documentation, an ADR, a runbook, a rule file, a skill, a memory note, `AGENTS.md`.
A procedure or how-to step is not a rule; it gives at most one sentence of reason, where the reader needs it to decide a new case, and none when its heading states the purpose
([statements](statements.en.md), sections 7 and 8).
A numbered procedure inside a rule file or skill is a procedure too: its steps follow the sentence above,
and the rules around it carry the block. A section that holds only a procedure needs no block;
a section that holds both rules and a procedure carries the block for its rules.
A section is a chapter as [document kinds](document-kinds.en.md), "The rule", defines it;
a block of a parent section covers its subsections unless their origin, rationale or limits differ.

1. **Origin:** the incident, the dated measurement, the source, or the user request that produced the rule;
   if none is known, write "origin unknown", never invent one.
2. **Rationale:** the mechanism by which the rule prevents the failure.
3. **Limits:** explicitly when the rule applies and when not.
4. **Expiry:** (optional) what must change for the rule to become unnecessary.

Each part starts with its label. The parts stand at the end of the section,
or once at the end of the file for all its sections; a router such as `SKILL.md` may keep them in a file that it names.
A block at file level names each section whose origin, rationale or limits differ, and gives that section's part.

The reason: rules without reasons only accumulate, and nobody can tell which are obsolete or do not fit a case.
When two rules conflict, the rationales show which one serves its purpose in the case at hand.

## Example

Bad:

> Never use `sed -i`.

Good:

> Do not use `sed -i'' -e` for in-place edits; use the wrapper `+perl-i -pe 's/a/b/' -- FILE` instead.
> Origin: origin unknown.
> Rationale: BSD `sed` reads `-i'' -e` as the backup extension `-e` and silently leaves a stale `file-e` beside the original.
> Limits: GNU `sed` and perl are not affected, so the rule matters wherever a script can meet BSD `sed`, such as macOS.
> Expiry: none; this is platform behaviour.

## Inherited sections

Inherited means taken over from `SKILL.md` as it stood before 2026-11-29.
The origin of these inherited sections is unknown: Core Principles, Readable on the First Pass
and Edit Ruthlessly, steps 1 to 5 (all in `SKILL.md`), and the Strunk references (`strunk-and-quantities.md`).
The other sections of `SKILL.md` take their origin from the files they link:
Which Model Writes from [delegation](delegation.md), "Rules behind the table";
Scope: the file types from the global rule `technical-writing.md` (user request of 2026-11-15),
the limit for durable agent text from the owner's decision of 2026-11-29, the other limits origin unknown;
Always from [ticket-pr-review](ticket-pr-review.md) and [cold review](cold-review.en.md), section 8;
What to Load and steps 6 to 8 of Edit Ruthlessly from the owner's request of 2026-11-29.

## Origin, rationale and limits of this rule

Origin: origin unknown; the global rule `technical-writing.md` points to this rule
and requires it for every rule in a technical document ("Jede Regel in einem solchen Dokument").
The definition of a rule and the exemption of procedure steps: the owner's decision of 2026-11-29.
Rationale: the paragraph "The reason" above. A procedure step is read once while the reader acts,
so one sentence of reason serves it better than a block (inference).
Limits: the parts are required once per section that gives rules, not per sentence;
so a section that only states facts needs none (this follows from the wording above).
In a Diátaxis chapter, the labelled block is not an intrusion of another kind
([document kinds](document-kinds.en.md#exemptions-and-drift)).
