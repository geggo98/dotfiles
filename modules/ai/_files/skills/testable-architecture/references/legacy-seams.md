# Seams in Code That Has None

Read this when the code under test creates its own connections, reads the system clock or calls static infrastructure functions, and no parameter, factory or DI binding lets a test change what it sees. Sources read on 2026-11-27.

## Feathers' Seam Model

Michael Feathers, *Working Effectively with Legacy Code*, chapter excerpt on InformIT (https://www.informit.com/articles/article.aspx?p=359417&seqNum=2 and `&seqNum=3`, 2005-01-21):

- "A seam is a place where you can alter behavior in your program without editing in that place."
- "Every seam has an enabling point, a place where you can make the decision to use one behavior or another."

| Seam | Enabling point | Feathers' assessment |
|---|---|---|
| Object seam | the place where the object is created or passed in | "In general, object seams are the best choice in object-oriented languages." |
| Link seam | classpath, module path, build script, linked library | "The enabling point for a link seam is always outside the program text", which makes it "somewhat hard to notice"; "make sure that the difference between test and production environments is obvious." |
| Preprocessing seam | a macro or `#include` in C and C++ | like link seams, "not as explicit as object seams", and "tests that depend upon them can be hard to maintain" |

Feathers keeps link and preprocessing seams for cases where "dependencies are pervasive and there are no better alternatives." Runtime patching (Clojure's `with-redefs`, Python's monkeypatching and freezegun) behaves like a link seam: the enabling point is outside the code under test, and it leaks across threads (`lang/clojure.md`, `lang/python.md`).

## Smallest Change First

Take the first step that works, and stop there for now:

1. **Use a seam that already exists.** Order and example: `coverage-closure`, `references/seams-and-faults.md`, section Find the Smallest Seam.
2. **Parameterise the constructor or the function**, keeping the old behaviour as a default, for example `def reserve(order, clock=SystemClock())` for a function that used to read the system time itself. Callers do not change; the test passes a fake.
3. **Extract the I/O into a method or function, and pass it in.** The decision logic around it stays where it is.
4. **Extract the pure core** (`patterns.md`) once tests protect the behaviour.

Each step changes application code, so it is its own change and needs the user's approval, whichever skill sent you here (`../SKILL.md`, the approval paragraph in Decide First; `coverage-closure` and `guided-fuzzing` name the cases). A step that alters behaviour is a bug, so steps 2 and 3 are mechanical refactorings, done with the IDE's refactoring or by hand in one commit each.

## Characterisation Tests: A Labelled, Temporary Net

Feathers: "The purpose of characterization testing is to document your system's actual behavior" (https://michaelfeathers.silvrback.com/characterization-testing, 2016-08-08). Such a test records what the code does today, right or wrong.

A characterisation test has two uses: it protects a refactoring, or it stands in for an unanswered question about the specification. An example of the second use is a boundary that no specification names, in a run that has no user to ask (a headless run, a workflow step; `testing`, "Sharp Boundary Conditions").

Rules shared by this skill, `testing` and `coverage-closure`:

- **Label it** `characterised, not derived` in the test, and say which refactoring it protects or which question it stands in for. A test that characterises a decision's boundary for want of a specification counts among the tests of that decision for the manual mutation; a characterisation test that protects a refactoring does not (`testing`, "Mutations"). Origin: the label, origin unknown; its place among the tests of a decision, decisions of 2026-12-02 and 2026-12-03 after cold reviews of the skills `testing`, `coverage` and `coverage-closure` (not stored; method as in the bullet "It is temporary").
- **It never counts as a closed coverage gap.** Its expected value comes from the code, so it confirms the code. Origin: rule set by the skill owner on 2026-11-27 (`coverage-closure`, section Two Notes on Every Test). Rationale: coverage rises and no requirement is checked.
- **It is temporary.** After the refactoring, or when the user answers the question, replace each case with a test whose expected value comes from a requirement or the answer, or delete it. Origin of the second use: decision of 2026-12-03 after a cold review (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure` (not stored). Rationale: the label already marks an expected value taken from the code, whatever the reason. Limit: it stands in only while the question is open. Feathers suggests revisiting such tests over time to "tighten up their conditions" once you decide what the behaviour should be.
- **A surprising value is a finding**, not an expected value. Report it: either a bug or an undocumented requirement. Ask the user which.

## Golden-Master Pitfalls

A golden master compares the whole output with a stored file. Its failure modes:

| Pitfall | Mechanism | Counter |
|---|---|---|
| nondeterministic output | timestamps, generated IDs, map order, locale make the file differ on every run | inject clock, seed and locale first (`infra/clock.md`, `infra/randomness.md`); scrub only what cannot be injected. ApprovalTests calls such a function, string in and string out, a scrubber (https://github.com/approvals/ApprovalTests.Java/blob/master/approvaltests/docs/Scrubbers.md) |
| rubber-stamp updates | a failing master is re-approved without reading the diff, so a regression becomes the new truth | review every diff; never approve in bulk |
| one failure for many causes | a single changed byte fails the whole file and names no requirement | split the master by feature once a requirement is known |
| secrets and personal data | captured output holds real values | anonymise, and commit real data only with the user's approval each time (`testing`, Test Data) |
| oracle drift | the master is mistaken for a specification | the label `characterised, not derived`, and replacing each case after the refactoring (section Characterisation Tests) |
