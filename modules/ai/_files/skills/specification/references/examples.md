# Examples: which cases sharpen a rule, and how many are enough

The sentence templates for the rule itself are in [statements](statements.md).
The id format and the check that finds a rule without an example are in [completeness](completeness.md).

## 1. Examples are the specification, not an extra

Specification by Example (Gojko Adzic, *Specification by Example*, Manning 2011) makes concrete examples the main
carrier of the requirements. Chapter 2 names seven process patterns in its section headings ([livebook](https://livebook.manning.com/book/specification-by-example/chapter-2/)).
This skill covers the first four: "Deriving scope from goals", "Specifying collaboratively", "Illustrating using
examples" and "Refining the specification". No skill here covers the last three: "Automating validation without
changing specifications", "Validating frequently" and "Evolving a documentation system" (section 8). InfoQ's review of the book by Shane Hastie (2011-10-24) quotes Adzic: "Living documentation is the end-product of
Specification by Example" ([InfoQ](https://www.infoq.com/articles/specification-by-example-book)).

Write the example before the rule (`SKILL.md`, section Always, step 2). Diátaxis gives the reason for the manual:
"All learning moves in one direction: from the concrete and particular, towards the general and abstract"
([Diátaxis, tutorials](https://diataxis.fr/tutorials/), read 2026-11-30). Take the examples from a real task of the user. Minimalism says so in heuristic 2.1 of van der Meij and Carroll, as listed in a meta-analysis in the Education
Resources Information Center ([PDF](https://files.eric.ed.gov/fulltext/ED491708.pdf)): "Select or design instructional activities that are real tasks."

**Origin:** Adzic and the sources above. Concrete examples in the manual: the owner's request of 2026-11-30.
Writing the example first: this skill's own convention (derived in the session of 2026-11-30).
**Rationale:** a rule in prose hides its open cases. A concrete row with a number in it shows at once whether the
reader and the author mean the same thing.
**Limits:** examples illustrate a rule, they do not replace it. Each rule stays one normative sentence with an id.

## 2. Key examples, not every combination

Adzic recommends a small set of key examples ([gojko.net, 2014-05-05](https://gojko.net/2014/05/05/focus-on-key-examples)).
"It is far better to focus on illustrating user stories with key examples - a small number of relatively simple
scenarios that will be easy to understand, evaluate for completeness and criticise." "Smaller numbers of examples make it easier to evaluate completeness and argue about boundary conditions, so they make it easier to discover and resolve inconsistencies and differences in understanding." He also says to "identify important boundary conditions and focus on them".

A rule has enough examples when it has a row of each kind that applies to it; a kind that does not apply (no threshold, no input that changes the compared value) needs no row:

| Kind of row | What it shows |
|---|---|
| Typical case | the rule applied as most users meet it |
| Boundary pair | one value just below and one at each threshold, so "inclusive" or "exclusive" is decided |
| Basis | each input that changes the value the rule compares, such as a discount |
| Scope | each case where the rule does not apply, and what applies instead |

Too many examples are a warning sign: "Overly complex examples, or too many examples, are often a sign that
some important business concepts are not explicitly described" (same post). Name that concept, add it to the [glossary](glossary.md) and give it its own rule with its own examples.

**Origin:** Adzic, the post cited above. The four kinds of row are this skill's own reading of it (2026-11-30).
**Rationale:** few rows can be read and criticised in one sitting. A boundary pair decides the one question
that prose leaves open most often: does the threshold value itself qualify?
**Limits:** key examples suffice for the manual and the rule reference. When several independent conditions
combine, the key examples cannot show that every combination has an answer; use a decision table (section 4).

## 3. Worked case: free standard shipping

Three business rules (BR) make up the case, all in [reference-rules.md](example/reference-rules.md): `BR-01` sets the
threshold of 50.00 euros. `BR-02` sets what it compares, the qualifying value: the goods value after discount. `BR-03`
limits it to standard shipping within Germany. The rows below show the boundary pair and the basis; the scope rows are in that file:

| Rule | Goods value | Discount | Qualifying value | Free standard shipping |
|---|---|---|---|---|
| BR-01 | 49.99 | 0.00 | 49.99 | no |
| BR-01 | 50.00 | 0.00 | 50.00 | yes |
| BR-02 | 55.00 | 10.00 | 45.00 | no |
| BR-02 | 60.00 | 10.00 | 50.00 | yes |

- The rows 49.99 and 50.00 are the boundary pair. They decide that 50.00 euros qualify, which "from 50 euros" leaves open.
- The rows with a discount are the basis. They decide that the shop compares the value after discount.
  The row 55.00 minus 10.00 surprises a customer, so the [manual chapter](example/manual-shipping.md) tells that story too.
- Each row names its rule id in the first column, so `spec-check.py` finds it; a rule without one is `BR-NOEX`.
- Basis rows raise questions, such as whether a gift voucher counts as a discount. Such a question stays under
  "Open questions" with its owner until the user decides ([grilling](../../grilling/SKILL.md)).

## 4. Tables that show completeness

- **Example table:** one row per key example: the inputs and the observed outcome.
- **Decision table:** n independent yes/no conditions give 2^n combinations.
  The table is complete when its rules cover all of them (counting rule and source: [flows](flows.md), section 3).
- **One home:** example and decision tables stand in the reference file (kind reference), next to the rule, with
  its BR id. The manual tells the concrete story with values and links the BR ids; it repeats no table of the same numbers.
- **Given-When-Then:** one scenario per key example, when the order of events matters more than a value
  ([statements](statements.md)). Put the rule id in the Gherkin `Rule` line or the scenario name.

A Gherkin block or an example table in a specification is a requirement, not a runnable test: no step
definitions or fixtures stand behind it. The technical-writing rule applies: "When an example cannot be run as
written, say so on the line above it, and say what is missing"
([editorial mechanics](../../technical-writing/references/editorial-mechanics.en.md), section 10). So the line above
each example table and each Gherkin block says, for example: "Requirement, not a runnable test: no step definitions exist."

**Origin:** technical-writing, editorial mechanics, section 10; its use for tables and Gherkin, and one home for tables: this skill's convention of 2026-11-30.
**Rationale:** a reader expects Gherkin or a table of inputs to run; the line says it does not. Two tables of one set of numbers drift apart.
**Limits:** only for blocks in the specification. A copy that a test tool runs is outside this skill (section 8).

## 5. Find the examples together: Example Mapping

Example Mapping is a short workshop with four colours of cards ([Cucumber blog](https://cucumber.io/blog/bdd/example-mapping-introduction/)):

| Card | Holds | Quote |
|---|---|---|
| Yellow | the story | "We start by writing the story under discussion on a yellow card" |
| Blue | a rule | "each of the acceptance criteria, or rules that we already know, on a blue card" |
| Green | an example | "We write those on a green card and place them under the relevant rule." |
| Red | a question | "We capture those on a red card and move on with the conversation." |

The time-box, from the same post: "A small group of amigos should be able to map out a well-understood, well-sized story in about 25 minutes."
Example Mapping may start from rules already known on blue cards; write the `BR` sentence into the reference file only after its green examples exist, so `SKILL.md`, Always, step 2 still holds.
A blue card becomes a rule `BR-nn` (two digits, such as `BR-01`), and a green card a table row or scenario that names it. A red card becomes an
item under "Open questions" with an owner. An agent that works alone runs the same steps and puts the red cards to the user with [grilling](../../grilling/SKILL.md); without a reachable user it keeps them open and answers none itself (`SKILL.md`, Always, step 5).

The blog says when to stop: "We keep going until the group is satisfied that the scope of the story is clear, or we run out of time."
It also says what the map shows: "A table covered in red (question) cards tells us that we still have a lot to learn about this story."
And on the time-box: "If you can't, either you're still getting the hang of this (which is fine),
the story is too big (definitely not fine), or it still has too much uncertainty in it."

**Origin:** the Cucumber blog post above; the mapping to ids, the order of blue and green, and the split rule below: this skill's convention of 2026-11-30.
**Rationale:** the colours separate what is decided (blue, green) from what is not (red), so nobody writes a guess as a rule.
**Limits:** the 25 minutes apply to a group; an agent alone has no time-box of its own, and step 6 of `SKILL.md` bounds its rounds.
A story whose open red cards outnumber its green cards is split before it gets more examples; only the user answers a red card.

## 6. Test data in examples

Examples use invented or reserved data, never real people, companies, addresses or accounts. The Google developer
documentation style guide ([examples](https://developers.google.com/style/examples)): "Don't use real domain names, email addresses, or people's names in your examples."
For given names it says "draw from the following list" (Alex, Dana, Quinn, Taylor and others); for surnames, "use an
initial after the given first name—for example, Quinn N. or Dana A." For email addresses: "use one of the domains
listed in Example domain names and one of the names listed in Example person names—for example, dana@example.com.
It's OK to use generic addresses like support@example.net. Don't use person names, product names, or made-up names
in email addresses." The guide also lists reserved phone numbers and IPv4 ranges.

**Rule: a person in an example is a given name from the guide's list plus an initial, such as "Dana A.".** This one
form holds in the templates, the example files, this file and [flows](flows.md); the manual template's placeholder is
`<Named user, for example "Dana A.">`. Use one set of people and values across the specification, so a reader recognises them.

**Origin:** the Google style guide; the global rule `third-party-data.md` of this repository. The single name form:
this skill's own convention of 2026-11-30.
**Rationale:** realistic values let a reader check the arithmetic; invented or reserved ones leak nothing and reach no real inbox or host.
**Limits:** if a real value is part of the rule (a legal threshold, a country), keep it and name its source.

## 7. What a green test does not prove

A passing scenario confirms only the agreed cases; finding a missing one is the job of sections 2 to 5 and of [completeness](completeness.md).
Cucumber's page on the myths of behaviour-driven development (BDD) quotes Liz Keogh ([myths](https://cucumber.io/docs/bdd/myths/)): "having conversations is more important than
capturing conversations is more important than automating conversations." In its own words, the page adds: "Unless you've already done effective discovery work, trying to formulate scenarios is a waste of time." It calls tests
written after the code "a perfectly reasonable way to do test automation, but it's not BDD."

**Origin:** the Cucumber myths page, and Liz Keogh as quoted there (first quote only).
**Rationale:** an example agreed before the code can still change the rule; one written after it describes the code.
**Limits:** this is about the value of examples as a specification. It says nothing against tests after the code.

## 8. Hand-off

No skill here turns Gherkin or example tables into automated tests; hand-offs: `SKILL.md`, section Demarcation.
Keep the rule ids in the examples, so each test can name the rule it checks.
