# Strunk Rules and Quantities

## Contents

- [Quantities and Ratios](#quantities-and-ratios)
- [Omit Needless Words](#omit-needless-words)
- [Needless Words](#needless-words)
- [Technical Writing Usage](#technical-writing-usage)

These sections moved from `SKILL.md` unchanged in wording, with two edits: a cross-reference added under "etc." and the link path in "Omit Needless Words" corrected for the new location. The three-line epigraph of `SKILL.md` ("Vigorous writing is concise.") now opens "Omit Needless Words". The heading level changed from `#` to `##`. Origin: the original skill; the owner asked on 2026-11-29 to keep them in a reference file so that `SKILL.md` stays short.

## Quantities and Ratios

For quantity statements such as "x of y" or "x von y",
keep both counts and immediately add their ratio in parentheses.
Calculate x / y before rounding.
Choose a decimal fraction, percentage, per mille, or basis points
according to the domain; default to percentages when no convention applies.
Use two significant figures by default, adjusting precision when needed
to preserve a meaningful distinction.
Percent means x / y × 100, per mille × 1,000, and basis points × 10,000.

Mark approximations explicitly:
"about", "approximately", "just under", "just over", "more than", "less than";
in German, "ca.", "rund", "knapp", "gut", "mehr als", "weniger als".
Directional wording must agree with the unrounded value:
"knapp" / "just under" means below the stated value,
"gut" / "just over" means above it.
Exact ratios may be stated exactly without an approximation marker.

Examples (use the number formatting of the surrounding language):

- Decimal fraction: "34 von 456 (ca. 0,075)".
- Percentage: "34 von 456 (ca. 7,5 %)" or "34 von 456 (mehr als 7 %)".
- Per mille: "3 von 2 000 (ca. 1,5 ‰)".
- Basis points: "3 of 20,000 (about 1.5 basis points)".
- Exact: "1 of 4 (25%)".

Do not invent a ratio when a count is unknown;
for a zero denominator, state that the ratio is undefined.
Do not rewrite verbatim quotations or machine-readable data to add ratios.

## Omit Needless Words

Vigorous writing is concise.
A sentence should contain no unnecessary words,
a paragraph no unnecessary sentences.

Eliminate verbose constructions:

- "the question as to whether" -> "whether"
- "there is no doubt but that" -> "no doubt"
- "used for fuel purposes" -> "used for fuel"
- "he is a man who" -> "he"
- "in a hasty manner" -> "hastily"
- "this is a subject that" -> "this subject"
- "the reason why is that" -> "because"
- "owing to the fact that" -> "since" or "because"
- "in spite of the fact that" -> "though" or "although"
- "call your attention to the fact that" -> "remind you"
- "the fact that" -> (delete or rephrase)
- "as to whether" -> "whether"

Don't bury the main point:
"My arrival caused consternation" not "The fact that I had arrived was enough to cause consternation."

Omit words that do no work.
Keep words that mark structure:
articles, "that" or "dass", and verbs.
Cutting these is the compression pattern that makes machine text hard to read
(see [reader comprehension](reader-comprehension.en.md), section 7).

## Needless Words

**case:**
"In many cases, tests fail" -> "Tests often fail"

**character, nature:**
"Acts of hostile character" -> "hostile acts"
"Technical nature" -> "technical"

**factor:**
"Training was a factor" -> "Training contributed" or "They won through training"

**feature:**
Hackneyed word.
Avoid as verb.

**interesting:**
Don't announce content is interesting.
Make it interesting.

**very:**
Use sparingly.
"Very tired" -> "exhausted"

**respective, respectively:**
Usually omissible.

## Technical Writing Usage

**data:**
Plural.
"These data show" not "This data shows"

**fewer vs less:**
"fewer bugs" (countable),
"less memory" (quantity)

**while:**
Means "during the time that."
Don't substitute for "and," "but," or "although."

**etc.:**
Don't use after "such as" or "for example."
Avoid if reader uncertain what's included.
STE GR-6 is stricter and this skill follows it: drop "etc." or name the rest
([simplified technical english](simplified-technical-english.en.md), section 9).
