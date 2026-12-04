---
name: formal-verification
description: "Choose the cheapest method that answers a question about code or a design, and report what stays assumed. A ladder from a DB constraint or type, through stateful property tests with a model, an SMT query (Z3), bounded model checking (CBMC, JBMC, Kani, ESBMC) and design models (TLA+ with TLC or Apalache, P, Quint, FizzBee, Alloy, Spin) to deductive proofs (Dafny, Stainless, Lean 4, Verus, Gobra). Every result carries an assumption ledger, each row checked against the real system. Owns honest environment models of a database, queue and cache (seam or fake in code: `testable-architecture`). To find bugs (no guarantee), start with review and informal proof (`testing`). Use to prove a branch unreachable, solve a path condition for a test input, or check a distributed flow. Triggers: formal verification, prove, path condition, SMT, Z3, model checking, invariant, liveness, isolation level, at-least-once, stale cache. Not for closing a coverage gap step by step: start with `coverage-closure`."
allowed-tools: Bash(uv run *) Bash(nix shell *) Bash(zsh *) Read
---

# Formal Verification

A formal result is conditional: *if* the environment behaves as modelled, *then* the property holds.
Pick the cheapest method that answers the question, and say what the "if" contains.
Run the tools through skill `nix-shell` in a scratch directory; TLC, Spin and Hypothesis write files.

## Finding Bugs Versus Guaranteeing a Property

If the goal is to find bugs, start with skill `testing`, `references/finding-bugs.md`: an agentic code review, then an informal correctness proof. The ladder below is for a guarantee or for one specific question, such as an input that reaches a branch. An informal proof is no rung of the ladder and gives no result for the assumption ledger.
Origin: the user's decision of 2026-12-04, after the two Anthropic articles listed in `testing`, `references/finding-bugs.md`, section "Sources".
Rationale: in the first article, review and informal proof found 20 and 21 of 21 logic bugs when told the invariant each bug violates, and 11 and 8 without it. Symbolic execution driven by a large language model (LLM) reported 13 with that help, all from the model's own reading of the source; symbolic execution itself confirmed 2. A guarantee, in contrast, needs a formal method and its ledger.
Limits: the routing applies only when no guarantee is asked for; a formal proof attempt finds bugs too (section "What a Result Means").

## The Ladder

Start at the top. Go down only when the rung above cannot express the property, see the failure, or give the evidence the caller needs (unreachability: rung 2b for a finite domain, else 3 or below).
Origin unknown. Rationale: higher rungs mostly cost less and run more often. Limit: a rough order (rung 2 can cost more than rung 3), not by strength.

| Rung | Question it answers | Cost |
|---|---|---|
| 1. DB constraint or type | Can this state be stored or constructed at all? (`UNIQUE`, `CHECK`, `EXCLUDE`, foreign key, enum, non-empty type) | minutes; enforced for every writer |
| 2. Stateful property test with a model | Does the code behave like a simple executable model over random operation sequences? | hours; finds bugs, proves nothing |
| 2b. Exhaustive enumeration | Does the code meet the property for every input of a small finite domain? | minutes to hours; proof for that domain only; assert visited count = domain size |
| 3. SMT query (Z3) | Is this path condition satisfiable? Which input reaches the branch? Does a claim hold for all inputs (assert its negation, expect `unsat`)? | minutes; only as good as the encoding |
| 4. Bounded model checking (CBMC, JBMC, Kani, ESBMC) | Can the real code violate an assertion within N loop iterations? | hours; exact up to the bound |
| 5. Design model (TLA+, Apalache, P, Quint, FizzBee, Alloy, Spin) | Can any interleaving, crash or redelivery break the design? | days; checks the model, not the code |
| 6. Deductive proof (Dafny, Stainless, Lean 4, Verus, Gobra) | Does it hold for all inputs and all sizes? | days to weeks; every callee needs a contract |

**When not to use formal methods.** If the database or the type system can enforce the invariant, enforce it there and stop.
Origin: rule set by the user on 2026-11-27, in the user's words (translated from German): "The best verification of this kind is often trivial: put the invariant into the DB as a `UNIQUE`/`CHECK`/`EXCLUDE` constraint. Then the DB guarantees it independently of the isolation level."
Rationale: a constraint holds for every writer, every isolation level and every future code path; a proof holds only for the code you proved.
Limit: a constraint covers one row or table. A rule across services, messages or time needs rung 2 or 5.
A design change can also remove the question: one writer per key, idempotency keys, fencing tokens (a number that lets a resource reject a stale lock holder), a cache that decides nothing.

## The Assumption Ledger

Every `extern`, `assume` on an input or the environment, `axiom` or `opaque` about the environment, environment model, fairness condition, loop bound, model scope and model constant is a row with its source, reason and check against the real system (examples: `references/ledger.md`).

1. **No result without its ledger.** Report "holds under these N assumptions", list them, name the check for each.
   Origin: rule set by the user on 2026-11-27, in the user's words (translated from German): "A proof in Dafny or Lean is therefore always a conditional theorem: if the components behave like this, then the invariant holds. This condition must be tested; it cannot be proved."
   Rationale: the trust gap sits in the assumptions about PostgreSQL, Kafka or Redis, not in the proof checker.
   Limit: a row that cannot be checked stays in the report, marked "unchecked", with the reason.
2. **Let the tool list the assumptions:** `dafny audit`, Lean `#print axioms`, a search for `assume`, `@extern`, `__CPROVER_assume`. Rationale: a list written by hand misses one.
3. **A row without a check is open work,** reported as a finding.
4. **Incomplete is not conditional.** A `sorry`, `admit`, or an `assume` or `axiom` replacing a step of your own logic is no row: report "not proved". Rationale: a row has a check against the environment; a hole in your logic has none.
5. **Commit the ledger beside the model**, one row per assumption with the path of its check. A change to a file or caller named in a row re-opens that row, in the same change.
   Origin of 4 and 5: review of 2026-11-28 (`sorry` listed as a row; ledgers only in reports). Limit: the user decides who works on unchecked rows.

## What a Result Means

- **Safety and liveness.** A system that drops every message satisfies every safety property. For flows with retries, queues or locks, check one liveness property too, and record the fairness you assumed.
- **A library's documented guarantee is a row, not a result.** A model of a fair `Semaphore` already contains no-starvation; test the use (`references/ledger.md`).
- **Small scope is not a proof for N.** TLC with 2 clients says nothing about 3. Report constants, distinct states and depth. Unbounded claims need an inductive invariant (Apalache, `references/tools/tla-plus.md`) or a deductive proof.
- **Bounded model checking** is exact up to the stated unwinding bound, and silent beyond it.
- **`unknown` and timeouts prove nothing.** Simplify or bound the encoding and ask again.
- **Exit codes lie.** Spin exits 0 on a violation, Lean exits 0 on `sorry`, Alloy exits 0 on a counterexample. Read the result line.
- **See it fail once.** Break the model or the code on purpose and watch the tool report it. A vacuous property passes silently.
- **The oracle rule.** A solver or model checker supplies the *input* that reaches a branch; the *expected output* comes from a source listed in skill `coverage-closure`, section "Two Notes on Every Test", never from the code under test or the solver's model.
  Origin: rule set by the user on 2026-11-27. Rationale: a tool that explores the code reports what the code does; as an expectation that is a snapshot.
- **An existing test suite can be the specification.** The claim "this suite always passes" turns a test or fuzz harness into a property to prove. The second article (`testing`, `references/finding-bugs.md`, section "Sources") built its specification this way from the entry points of OSS-Fuzz (Google's continuous fuzzing service for open-source projects). After patching the bugs it found, it proved the specification in Rocq (a proof assistant, formerly Coq) for 239 entry points in 123 libraries, for inputs below 64 MB.
- **A proof attempt finds bugs even when it fails.** The same proof attempts found "hundreds of bugs", among them some that a fuzzer would be unlikely to find: inputs of about 20 MB and of 64 MB, call sequences across two handles, deep nesting. They also found logic bugs that never crash.
- **A proof is only as good as its specification and its machine model.** The article says: "'Formally verified' does not mean 'bug-free.'" Its machine model is a single-threaded static RISC-V binary with musl, a fixed memory budget and a model of the Linux operating system, and the proofs can take "hundreds of millions of tokens" to produce. Record both the specification and the machine model in the ledger.
  Origin of the first two bullets and the facts of the third: the second article, read in full on 2026-12-04, included on the user's request of the same day. The instruction to record specification and machine model in the ledger is not from the article; it follows from rule 1 of section "The Assumption Ledger". Rationale: a suite that already exists saves writing a specification, and a failed proof step points at a concrete input. Limits: the scale holds for the article's 123 libraries and its machine model. Cost depends on model and setup: on 36 small tasks, Opus 5.5 proved half of them with about 40 % fewer tokens than Opus 5, and a shared workspace saved 17 % of the tokens.

## How Other Skills Call This One

| Caller | Asks for | Answer |
|---|---|---|
| `coverage-closure` | evidence that a branch is unreachable | Z3 `unsat` with core; a CBMC or Kani cover goal (an assertion that a state is reachable) reported unreachable; or, for a finite domain, rung 2b with visited count = domain size. Plus precondition and ledger. Supports class C (defensive), never alone class D (delete): `coverage-closure`, `references/prove-unreachable.md` |
| `coverage-closure` | an input that reaches a branch | Z3 model as test input; expectation per the oracle rule above |
| `testable-architecture` | the contract behind a port | an environment model with its weak guarantees (`references/infra/`) |
| `guided-fuzzing` | a seed past a checksum or magic bytes | a Z3 bit-vector model as seed bytes |
| `specification` | a check of an invariant that the specification states as a rule (BR id) and that examples cannot cover (concurrency, crashes, "for all" claims) | the proof or counterexample with the assumption ledger; the specification keeps the claim as a rule or an open question, and the ledger row stays beside the model with its check (owner approval of 2026-11-30) |

Call Z3 as `uv run --frozen <this skill's directory>/scripts/z3-solve.py FILE.smt2` by absolute path, the query outside the read-only skill directory. It prints one JSON object; lock, first-run download, contract, exit codes: `references/tools/z3.md`, section "Install".

## Model Choice for Hard Construction

Follow skill `coverage-closure`, section "Model Choice for Hard Construction". For a proof, hand over property, ledger and tool; take back the tool's output (proof or counterexample), never prose for people.

## Routing

| If you need | Load |
|---|---|
| SMT-LIB, unsat cores, bit-vectors, strings, bindings | `references/tools/z3.md` |
| TLA+ with TLC or Apalache, liveness, trace validation | `references/tools/tla-plus.md` |
| data rules and schema constraints | `references/tools/alloy.md` |
| process interleavings in Promela | `references/tools/spin.md` |
| method contracts, `{:extern}`, `dafny audit`; Verus (Rust), Gobra (Go) | `references/tools/dafny.md` |
| a proof for all sizes, `#print axioms` | `references/tools/lean.md` |
| CBMC, JBMC, Kani, ESBMC on real code | `references/tools/bounded-model-checking.md` |
| Scala 3, `@extern` | `references/tools/scala-stainless.md` |
| P, Quint, FizzBee and their maturity | `references/tools/design-languages.md` |
| a database: isolation, constraints, SQL equivalence | `references/infra/database.md` |
| a queue: at-least-once, outbox, idempotent consumer | `references/infra/queue.md` |
| a cache: stale set, leases, eviction | `references/infra/cache.md` |
| checking a model against the real system | `references/infra/conformance.md` |
| a model as an executable oracle in property tests | `references/lightweight.md` |
| ledger examples and location, library guarantees | `references/ledger.md` |
