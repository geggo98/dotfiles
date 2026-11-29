# Tickets, Pull Requests, Review Comments

This section moved from `SKILL.md` on 2026-11-29. New are the `##` headings,
the parts "Rationale" and "Limits", the "Origin:" line (it replaces the sentence on ISO 24495-1),
and the two sentences on short review comments, taken from
[plain language](plain-language.en.md#lead-with-the-most-important-message-iso-522-a).
For German tickets, pull requests and review comments, see also
[Die wichtigste Botschaft zuerst](plain-language.de.md#die-wichtigste-botschaft-zuerst-tldr-iso-522-a)
and the checklists in [Klartext](plain-language.de.md#checkliste).

## The TL;DR rule

Always start tickets, pull request descriptions and review comments with a TL;DR:
one to three sentences,
outcome or request first.
Label it `TL;DR:` where the medium allows;
otherwise the first paragraph is the summary.
A review comment of one to three sentences is its own TL;DR and needs no label;
a severity prefix such as `nit:` still comes first.

## Structure per medium

Ticket:
TL;DR, then context, then steps or acceptance criteria.

Pull request description:
TL;DR (what changed and why), then details, then how to test.

Review comment:
main point first, then reasoning, then a concrete suggestion.
Critique the code, not the author.

Each chapter keeps one kind; a short text without chapters keeps one kind as a whole
([document kinds](document-kinds.en.md), "The rule").
Before posting, answer the checklist for the medium: [plain language, Checklist](plain-language.en.md#checklist).

## Origin, rationale, limits

Origin: the TL;DR rule, ISO 24495-1, main message first.
Structure per medium: taken over from `SKILL.md`, origin unknown; its rationale is unknown too.

Rationale: readers of a ticket, a pull request or a review comment decide from the first lines
whether they must act and what they must do. A summary that comes later is read late or not at all.
This rationale is inference; the section in `SKILL.md` gave only the origin.
[Plain language](plain-language.en.md#lead-with-the-most-important-message-iso-522-a) gives the same rule
with a Bad/Good example of a pull request opening.

Limits: the rule applies to tickets in any tracker (Jira, GitHub issues and others),
pull request descriptions and review comments.
A review comment of one to three sentences needs no label, as above.
For other texts, the general rule "main message first" in
[plain language](plain-language.en.md#lead-with-the-most-important-message-iso-522-a) applies
within the limits of `SKILL.md`, section Scope.
The structure per medium covers the three media above;
other media (a discussion thread, a merge-request comment) follow the closest of them.
