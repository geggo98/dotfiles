# Finding Bugs: Review, Then Informal Proof

Read this when the task is to find bugs in code, not to secure code that is already accepted. The method has two steps: an agentic code review, then an informal correctness proof that builds on what the review found. Fuzzing, property tests and a large language model (LLM) as oracle come afterwards and secure the code (section "Afterwards: Securing the Code").

Origin, rationale and limits of every section: section "Origin, Rationale, Limits" at the end.

## When This Applies

The method applies when the goal is to find bugs: a bug hunt, an audit, the question "is this correct?", or a review of code for logic bugs. A logic bug breaks an invariant of the program without the crash or memory error that a sanitizer would report.

It does not apply when the goal is to secure code that is already accepted: coverage (skills `coverage` and `coverage-closure`), mutations (`SKILL.md`, section "Mutations") and fuzzing (skill `guided-fuzzing`) do that. If a task has both goals, find the bugs first.

## Step 1: Agentic Code Review

The reviewing agent reads the source and runs inputs against the built code.

1. Read the code of the unit and of its callers. For each function, form a hypothesis about what must always hold: an invariant, a precondition, a relation between input and output.
2. Look for places where the code can break the hypothesis: a boundary, an overflow, a skipped case, a state that a second call leaves behind.
3. For each suspected bug, derive a concrete input, a proof of concept, and run it against the built code. A suspicion without an input stays a suspicion.

## What the Review Hands to the Proof

The output of step 1 is the input of step 2. Record it as data, not as prose:

- **Invariants:** each one with its source (a requirement, a specification, a documented API contract) or marked `hypothesis`.
- **Assumptions:** what the code expects of its callers and of its environment (input sizes, call order, threads, the behaviour of a library).
- **Suspect places:** locations where the review suspects a bug but has no input that confirms it yet.

## The Gate Between the Steps

An **obvious finding** has a confirmed input and a source for the expected behaviour (section "Invariants and the Oracle Rule"). A suspected bug without such a source is a question for the user; it does not start a fix.

If the review has obvious findings, handle them before step 2:

- In code you were asked to change, write a regression test, see it red, then fix the code (`SKILL.md`, section "Gate: Seen Red, for the Right Reason", item 4).
- In code you were not asked to change, the test stays red and you report it as a red finding (same item).

Then review again, at most 3 times. Start step 2 when the review is clean or has only unconfirmed suspicions. If obvious findings remain after the third repeated review, ask the user how to go on. If the run has no user to ask (a headless run, a workflow step), start step 2 and list the open findings as assumptions of the proof.

## Step 2: Informal Correctness Proof

Build the proof on the invariants and assumptions of step 1.

1. Write a document with definitions, the assumptions, lemmas and theorems for the central invariants.
2. Try to discharge each claim from the code. Each claim that the code cannot discharge becomes a concrete input that should break it.
3. Run each such input against the built code. A failing input is a bug; it goes through the same gate as a review finding.

The document is a tool to surface bugs, not evidence that the code is correct. It is no rung of the ladder in skill `formal-verification`, it gets no row in that skill's assumption ledger, and it never counts as "proved".

## Which Model Runs the Steps

The analysis (the review, the proof, the invariants and the inputs) is analysis in the sense of the global rule `model-selection.md`. Choose its model by the tiers of skill `coverage-closure`, `references/model-choice.md`, section "Tiers":

- the strongest tier (Fable or Astra) only after the user approved this one run or explicitly asked for that model; ask with the agent's structured question tool (AskUserQuestion in Claude Code);
- otherwise Opus, or Sol at `xhigh` reasoning effort;
- set `model` explicitly on every subagent; a subagent without it inherits the session's model.

The regression tests and fixes from the gate are programming: Sonnet or Terra (`model-selection.md`).

The brief for the analysis holds:

- the code of the unit and of its callers;
- the known sources of the specification (requirements, documented API contracts, invariants the user gave);
- the question: "which invariants does this code break, and with which input?";
- the answer format, data only: the invariants, assumptions and suspect places of section "What the Review Hands to the Proof", plus each confirmed input with the observed behaviour.

The strongest tier returns data only. An Opus- or Sol-class model writes the report and every text for people (skill `technical-writing`, section "Which Model Writes").

## Invariants and the Oracle Rule

An invariant that the model reads from the code is a hypothesis. A finding counts as a bug only if the expected behaviour comes from a source on the list in skill `coverage-closure`, section "Two Notes on Every Test". Without such a source, the finding is undocumented behaviour: report it and ask the user which behaviour is intended.

The user can supply invariants. Ask for them when the code has no specification. In the first article (section "Sources"), review and proof found 20 and 21 of 21 bugs when told the invariant that each bug violates, and 11 and 8 without it. Invariants that a user supplies in general, without knowing the bug, will help less.

## Confirmed Bugs Become Regression Tests

Every confirmed bug becomes a regression test, seen red (`SKILL.md`, section "Gate: Seen Red, for the Right Reason", item 4). In code you were not asked to change, it is a red finding. A test that pins a bug on a branch that is already covered is a regression pin (defined in skill `coverage-closure`, section "Two Notes on Every Test") and carries the two notes of that section.

## Afterwards: Securing the Code

After the two steps, these techniques secure the existing code:

- property-based and stateful tests (`SKILL.md`, section "Property-Based Testing and Fuzzing");
- guided fuzzing (skill `guided-fuzzing`);
- asserts that an LLM writes into a harness as oracle;
- boundary values and unusual test data (`SKILL.md`, sections "Sharp Boundary Conditions" and "Test Data").

They raise coverage, check boundaries and drive unusual data and call sequences through the code. They do not replace steps 1 and 2: in the first article, an LLM oracle for fuzzing found 1 of 21 logic bugs informed and 0 blind.

## Origin, Rationale, Limits

**Origin.** The user's decision of 2026-12-04, after reading the two articles in section "Sources". When the goal is to find bugs, a strong model first runs an agentic code review, then an informal correctness proof. Fuzzing, an LLM as oracle and similar techniques secure the existing code. The order of the two steps, the gate between them and the role of fuzzing are the user's decision, not findings of the articles. The bound of 3 repeated reviews is the author's choice, after the cadence of the Cold Review in skill `technical-writing`. Section "Which Model Runs the Steps": the global rule `model-selection.md`, not the articles. Section "Invariants and the Oracle Rule": the oracle rule set by the user on 2026-11-27 (skill `coverage-closure`, section "Two Notes on Every Test").

**What the first article measured.** A benchmark of 21 historical logic bugs (SQLite 9, zstd 3, brotli 1, image-png 8). Each technique ran 3 times, with at most 1,000 inputs per run and no feedback during the run. In the informed setting, a person gave the agent the invariant that each bug violates; in the blind setting, nobody did. Bugs found with Claude Mythos 5, as the total over the three runs:

| Technique | Informed | Blind |
|---|---|---|
| LLM oracle for fuzzing | 1 | 0 |
| LLM-driven symbolic execution | 13 | 0 |
| Agentic code review | 20 | 11 |
| Informal correctness proof | 21 | 8 |

The 13 bugs of the symbolic-execution runs came from the model's own reading of the source; symbolic execution itself confirmed only 2. A fuzzing variant with control over seeds and harnesses found 15 informed, all 15 because the model spotted the bug in the source. Outside the benchmark, informed / blind: fuzzing 0 / 0, symbolic execution 1 / 3, review 15 / 54, informal proof 9 / 33. Agentic code review, blind, by model: Opus 5.5 found 13 of 21, among them 4 of the 9 bugs that no model remembers; Mythos 5.2 found 15, among them 5 of the 9. The article recommends: "Before looking for specialized tooling, we therefore recommend that defenders first apply agentic code review and informal correctness proofs to their own codebases." Of the informal proof it says: "It is merely a tool for the agent to surface bugs."

**Rationale.** The review supplies the proof's data: the invariants, the assumptions and the suspect places. That this helps the proof is an inference, not a measurement: the proof gained most from given invariants (8 to 21), but there a person gave the violated invariant of each bug; whether review output gives the same gain is untested. Obvious findings come first, because a proof over code with known bugs fails at those bugs and spends a strong model for nothing. The bound on repeated reviews keeps the gate from looping when each fix exposes a new finding. An invariant read from the code only describes the code, so a finding needs a source outside it. The strongest models cost the most, so each use needs its own approval.

**Limits.**

- The first article recommends review and informal proof side by side, not in this order. Blind, the review was ahead (11 against 8); informed, the proof was ahead (21 against 20).
- The first article did not test Fable. That Fable or Astra is the strong model comes from the rule `model-selection.md`. The article supports only "a strong model": older and smaller models stayed far behind.
- Neither article measured how much fuzzing and LLM oracles add to coverage, boundaries and unusual data. The first article shows only that these techniques find almost no logic bugs on their own.
- The benchmark has 21 bugs in C and Rust code, and a model may remember a historical bug.
- The models "are still limited by their ability to generate useful invariants and can benefit from human assistance" (first article).
- The method finds bugs; it guarantees nothing. For a guarantee: skill `formal-verification`.

## Sources

1. "Finding logic bugs without general-purpose bug oracles", Anthropic, 2026-12-02: <https://www.anthropic.com/research/finding-logic-bugs>. Read in full on 2026-12-04.
2. "LLMs are making formal software verification feasible at a much larger scale", Anthropic, date not stated on the page: <https://www.anthropic.com/research/formal-verification>. Read in full on 2026-12-04; cited in skill `formal-verification`.
