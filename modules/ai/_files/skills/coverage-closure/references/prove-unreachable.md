# Proving a Branch Unreachable or Defensive (Classes C and D)

Read this when a branch looks impossible to reach and you are about to mark it (class C) or propose deleting it (class D).

"Cannot happen" in a comment is a belief, not a proof. Origin: in the trial run (`trial-run.md`), two agents recommended deleting or excluding a guard that carried exactly that comment. Neither named a precondition, and both would have removed protection against a future caller.

## What a Proof Contains

| Part | Content | Example (`discounts._apply`, guard `percent > 100`) |
|---|---|---|
| Precondition | what must hold at the branch for every caller | `percent` is the return value of `validate_percent` |
| Argument | why the condition is then false | `validate_percent` returns only when `0 <= percent <= 100` |
| Tool | what checked the argument | inspection plus a Z3 query (below) |
| Scope | which callers the proof covers | the one call site in `discounted_price`; not direct calls of `_apply` |

A proof without a scope is incomplete. The scope is what makes it rot (below).

## Levels, Weakest Evidence Last

1. **Type system.** The compiler rejects the input: a sealed type with no such case, a non-null type, an enum without the value. Strongest, because a new caller cannot bypass it.
2. **Validator at the single entry point.** Every route goes through one function that rejects the input. Name the function and show that it is the only route (search for every call site, including reflection, dependency injection and serialisation).
3. **Invariant.** A property of the data structure or the loop that the code maintains, such as "the loop runs over the fixed tuple `(1, 2)` and every path of the body returns or raises on attempt 2".
4. **Solver `unsat`.** Encode the precondition and the branch condition; `unsat` with an unsat core naming both. The proof is only as good as the encoding: write down what you abstracted.
5. **Bounded model check.** A tool such as Kani (`kani::cover!` reports `UNSATISFIABLE` or `UNREACHABLE`) checks the real code, but only within its loop bounds. State the bound. Tools per language: skill `formal-verification`.

Exhaustive enumeration of a finite domain (`formal-verification`, rung 2b) runs the real code over every input and asserts that the visited count equals the domain size. Rate it with level 5: it supports class C for that domain only, so state the domain and the count; it never justifies deletion.

Example, run on 2026-11-28 through the script of `formal-verification`: `uv run --frozen <formal-verification>/scripts/z3-solve.py unreach.smt2`, where `<formal-verification>` is that skill's directory (call and pin: `formal-verification`, `references/tools/z3.md`, section "Install"):

```smt2
(set-option :produce-unsat-cores true)
; discounts._apply: is `percent > 100` reachable from discounted_price?
(declare-const percent Int)
(assert (! (not (or (< percent 0) (> percent 100))) :named validate_percent_passed))
(assert (! (> percent 100) :named guard_taken))
(check-sat)
(get-unsat-core)
```

Output: `{"result": "unsat", "unsat_core": ["guard_taken", "validate_percent_passed"]}` (exit 0). Abstraction to record: `percent` is modelled as `Int`, so the `isinstance` check is assumed to have passed.

## How a Proof Rots

A proof holds under its precondition. It breaks without a failing test when a new caller skips the validator, when the validator changes, when a dependency returns a value it did not return before, or when stored data predates a constraint. So:

- Write the precondition and the scope next to the marker, so that a reviewer of a new caller sees them.
- Where the language allows it, check the precondition in test builds (an assertion that is active in tests). Then a test that breaks the precondition fails loudly.
- Re-check the proof when a caller in its scope changes. A search for the function's call sites in the review is enough for levels 2 and 3.

## Marking a Class C Branch

Keep the branch, keep its body trivial, and mark it in the `DEFENSIVE(pre: …; proof: …)` or `DEFENSIVE(pre: …; reason: …)` format. A `reason:` marker is a belief, and the report labels it "belief", not "proof"; this agrees with `coverage`, `references/defensive-code.md`. Class D never rests on a reason. The marker syntax per tool and the CI check that every marker carries a reason are in the skill `coverage`, `references/defensive-code.md`. A marker changes application code, so it is a separate step that the user approves.

Python example from `worked-cases/reservations` (on a scratch copy, coverage.py went from 81 % to 88 %, because it drops lines marked `# pragma: no cover`; Supercov keeps them as gaps, so report the branch as "marked", not as covered):

```python
# DEFENSIVE(pre: the loop runs over the literal tuple (1, 2); proof: invariant: every iteration returns or raises on attempt 2)
raise AssertionError("unreachable")  # pragma: no cover
```

The SQLite model behind this marker: `coverage`, `references/defensive-code.md`.

**An outcome with no code of its own** (the zero-iteration exit of a loop, an implicit `else`) has no body to mark. If a statement follows on that edge, as the `raise` above does, mark that statement; in coverage.py the marker then also removes the edge (`classify-gaps.md`, case 3). Otherwise report the outcome as class C with its invariant and the guard that makes it impossible, put no marker, and keep it as a listed gap in the report.

## When to Propose Deletion (Class D)

Propose deletion only when the proof is at level 1, 2 or 3 (type, validator at the single entry point, invariant). A solver `unsat` (level 4) or a bounded model check (level 5) supports class C but does not justify deletion, because it rests on an encoding or a bound. Its scope must also cover every caller, and the branch must protect nothing: no future caller can reach it (private and final, or a closed type), and no stored data or dependency can produce the condition. Deletion is its own change, after the user agrees, with the proof in the change text. If any doubt is left, it is class C.

## Public API Reachability Is Not Private Reachability

A proof "unreachable through the public function" does not cover a direct call of the private helper. Python has no access control: `_apply(1000, 150)` returns `0` from anywhere. Java reflection, Kotlin `internal` across modules in tests, and Go code in the same package reach private code too. So:

- State the scope as "through `<public entry point>`", not "unreachable".
- A branch that only a direct call of the helper reaches is defensive (class C) for the helper's own contract. It is not dead.
- Do not write a test that calls the private helper only to cover the branch. It covers the line and checks a contract that no requirement states. If the helper's contract matters, it needs a requirement first.
