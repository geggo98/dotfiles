# Constructing an Input That Reaches a Branch (Class A)

Read this when a gap is class A and the input that reaches it is not obvious: a checksum, a magic number, a date, a large size, an encoding, a state machine, or a database that must be in a certain state.

**The rule:** the solver, the debugger or the fuzzer gives the *input*. A source on the list in SKILL.md, "Two Notes on Every Test", gives the *expected output*. Origin: SKILL.md, "Two Notes on Every Test" (rule set by the user on 2026-11-27). Rationale: a tool that explores the code can only report what the code does; using that as the expectation turns the test into a snapshot.

## Read the Path Condition

1. Start at the uncovered branch and walk backwards to the function entry.
2. At each decision on the way, write down the outcome you need ("`len(data) >= 9`", "`kind == 2`").
3. Replace each local variable by the expression that computed it, until only parameters, fields and return values of calls remain.
4. Mark every call whose return value enters the condition. A pure call (`crc32`, `parse_date`) can be computed. A call to a database, file or network whose ordinary answer you can arrange (rows inserted, file content written, a local stub server's reply) stays class A; see "Needs the database in state X" below. Only a branch that needs the dependency to fail (timeout, I/O error, lock) is class B (`seams-and-faults.md`).
5. The conjunction of the outcomes is the path condition. If it is short, solve it by hand.

## Ways to Solve It

| Way | When | How |
|---|---|---|
| By hand | a few linear conditions, one checksum | compute it; write the derivation in the test comment |
| Solver | many conditions, arithmetic, bit operations, or you suspect it is unsatisfiable | skill `formal-verification`; it ships `scripts/z3-solve.py`, which takes SMT-LIB and returns JSON with `result` (`sat`, `unsat` or `unknown`), `model` and `unsat_core` |
| Debugger or REPL | the condition depends on runtime values you cannot read from the code (configuration, framework state) | JVM: skills `java-debug` (breakpoint at the decision), `spring-boot-repl` (call the method with candidate values); in a pod: `jvm-remote-debug`. Other languages: read the code and use the solver |
| Fuzzer seed | the input is a structured byte format and a fuzz harness exists | skill `guided-fuzzing`; a solved input becomes a seed |

**JavaScript and TypeScript with Wallaby.** Use it only when a licence is already present and the CLI is already installed for the project; the agent never installs or activates it. The gating rules are in the skill `coverage`, `references/wallaby.md`. Its runtime-values tool answers "what value reaches this branch" without editing code, and its covered lines per test answer "which test reaches this line". Both give the input and the path, never the expected value: the oracle rule still holds. Without Wallaby, use the test runner's coverage or `+supercov runs latest decision <file>:<line>`, then read the code and use the solver, as in the table row "Debugger or REPL".

`unknown` from a solver proves nothing. Simplify the encoding or bound the variables and ask again.

Example for a hypothetical order check whose branch needs a total above 100,000 cents, run on 2026-11-28 through the script of `formal-verification`: `uv run --frozen <formal-verification>/scripts/z3-solve.py reach.smt2`, where `<formal-verification>` is that skill's directory (call, pin and the first run's download: `formal-verification`, `references/tools/z3.md`, section "Install").

```smt2
; path to the branch: qty >= 1, qty * unit_cents > 100000, qty <= 50, unit_cents <= 2500
(declare-const qty Int)
(declare-const unit_cents Int)
(assert (>= qty 1))
(assert (<= qty 50))
(assert (<= unit_cents 2500))
(assert (> (* qty unit_cents) 100000))
(check-sat)
(get-model)
```

Output: `{"model": {"qty": "41", "unit_cents": "2474"}, "result": "sat"}` (exit 0). The script skips `check-sat` and `get-model` in the file and reports the model itself. The test uses these as input. What the code must return for an order of 41 × 2,474 cents comes from the specification.

## Recipes

**Checksums and hashes.** Prefer a published check value, such as CRC-32/ISO-HDLC `0xCBF43926` for `"123456789"` (https://reveng.sourceforge.io/crc-catalogue/17plus.htm, read 2026-11-27). Otherwise compute the checksum with a standard library in the test, and say in the comment that it builds the input only. Turning checksums off is for fuzz builds (`guided-fuzzing`), not for closure tests.

**Magic numbers and constants.** Search the code for the literal and for the constant's name. Take the value from the format specification, not from the code: if both differ, you have found a defect.

**Dates and times.** Inject the clock (`testing`, section Deterministic Tests). Boundaries that reach branches: 29 February, the end of a month, the daylight saving change in the configured time zone, the turn of the year, the epoch, and the largest date the type holds.

**Large sizes.** A branch for "more than N" needs N + 1 elements, not a realistic load. Build the smallest input that crosses N. If N is large, check whether a configuration value or constructor argument sets it; a smaller N in the test is a legal input if the contract allows it.

**Encodings.** Branches for invalid input need bytes the decoder rejects: a lone continuation byte `0x80` for UTF-8, a truncated multi-byte sequence, a byte-order mark, NFC versus NFD for normalisation branches. Write them as escaped bytes, so that an editor cannot repair them.

**State machines.** Write the shortest sequence of public calls that leads from the initial state to the state before the branch. Draw the transition table first; a missing row is often the gap. If no sequence exists, the gap is class C or D.

**"Needs the database in state X."** Insert the rows with plain SQL through the same engine and version as production (`testing`, section Never Bend the Test to the Code). Data the current code would never write, such as NULL from before a constraint existed, is legal test data: it is what migrations and manual edits leave behind (`testing`, section Test Data). If the state needs a failing database, the gap is class B.

## When You Cannot Find an Input

After two failed attempts (one by hand, one with a solver or debugger), classify the gap again first. A solver `unsat` over a correct encoding of the path condition is the start of a class C proof (`prove-unreachable.md`). Only if the reclassified gap still needs a solver or proof tool does it count as hard and may go to a stronger model (SKILL.md, section Model Choice for Hard Construction).
