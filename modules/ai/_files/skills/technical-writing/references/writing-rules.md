# Writing Rules: origin, rationale, limits

The body of section "Writing Rules" moved from `SKILL.md` on 2026-11-29, unchanged in wording;
the `##` headings and the part "Origin, rationale and limits of this rule" at the end are new.
The global rule `technical-writing.md` points to that section of the skill.

## The three parts

A rule that is written down carries three parts, once per section that gives instructions:

1. **Origin**: the incident, the dated measurement, the source, or the user request that produced the rule;
   if none is known, write "origin unknown", never invent one.
2. **Rationale and limits**: the mechanism by which the rule prevents the failure,
   and explicitly when the rule applies and when not.
3. **Expiry criterion** (optional): what must change for the rule to become unnecessary.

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

The origin of the inherited sections (Core Principles, Readable on the First Pass, the Strunk references) is unknown.

## Origin, rationale and limits of this rule

Origin: origin unknown;
the global rule `technical-writing.md` repeats the requirement for every rule in a technical document.
Rationale: the paragraph "The reason" above.
Limits: the parts are required once per section that gives instructions, not per sentence;
so a section that only states facts needs none (this follows from the wording above).
In a Diátaxis chapter, the labelled block is not an intrusion of another kind
([document kinds](document-kinds.en.md#exemptions-and-drift)).
