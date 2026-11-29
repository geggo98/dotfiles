# Lean 4: Proofs for All Sizes

Read this when a property must hold for every input and every length of an operation sequence, and a model checker's finite scope is not enough.

## Install

Run it through the skill `nix-shell`, or with plain Nix (nothing is installed permanently):

```zsh
nix shell nixpkgs#lean4 -c lean FILE.lean
```

nixpkgs ships Lean 4.35.0 (`lean --version`: `Lean (version 4.35.0, arm64-apple-darwin, Release)`, checked 2026-11-27). A single file with only core tactics runs with `lean`; a project with Mathlib (Lean's mathematics library) needs `lake` (the build tool) and a toolchain from `elan` (the toolchain installer), which is a permanent install and needs the user's consent.

## Example: No Oversell After Any Number of Bookings

```lean
inductive Reachable (capacity : Int) : Int → Prop where
  | start : Reachable capacity 0
  | buy {sold qty : Int} :
      Reachable capacity sold →
      0 < qty →
      qty ≤ capacity - sold →
      Reachable capacity (sold + qty)

theorem noOversell (capacity sold : Int)
    (hCapacity : 0 ≤ capacity)
    (h : Reachable capacity sold) :
    sold ≤ capacity := by
  induction h with
  | start => exact hCapacity
  | buy => omega

#print axioms noOversell
```

`Reachable capacity sold` says this sales count can arise from valid bookings: start at 0, and each booking adds a positive `qty` that fits the remainder. The proof is by induction over that derivation, so it covers every finite booking sequence. `omega` decides the linear integer step.

Run on 2026-11-27:

```text
$ lean Tickets.lean
'noOversell' depends on axioms: [propext, Quot.sound]
```

Exit 0. `propext` and `Quot.sound` are standard axioms of Lean's logic.

## The Trap: `sorry` Also Exits 0

Replace `omega` by `sorry`:

```text
$ lean Sorry.lean
Sorry.lean:9:8: warning: declaration uses `sorry`
'noOversell' depends on axioms: [sorryAx]
```

**The exit code is 0** (measured). A proof with a hole compiles. Always end with `#print axioms <theorem>`. Reject the result if the list contains `sorryAx`. Accept Lean's standard axioms `propext`, `Quot.sound` and `Classical.choice`. An axiom named `<theorem>._native.native_decide.ax_N` comes from the tactic `native_decide` and trusts the whole compiler, not only the kernel (Lean Language Reference, "Axioms", https://lean-lang.org/doc/reference/latest/Axioms, read 2026-11-28): name it in the report or replace the step with `decide`. Every axiom you declared yourself needs a decision: an axiom or `opaque` about the environment (database, queue, clock) is a ledger row with a check against the real system; an axiom that replaces a step of your own proof makes the result incomplete, like `sorry` (SKILL.md, "The Assumption Ledger").

## Modelling Effects

The theorem above is about a model: `buy` checks the remainder and adds in one step. The implementation must keep exactly that promise under concurrent requests, which is a ledger row ("conditional update is atomic") checked by a test against the database. Lean has no ready-made database or queue libraries; you write the state machine and the axioms about the environment yourself.

## Limits

- Highest expressiveness, highest cost. Use it for a small core whose correctness for all sizes matters (quota logic, a deduplication algorithm), not for whole services.
- The theorem says what it says. Read the statement, not only the green check: a wrong definition of `Reachable` proves the wrong thing.
- No code extraction to your service language; the link between the proof and the running code is a test.

Sources, checked 2026-11-27: https://lean-lang.org/doc/reference/latest/Tactic-Proofs/, https://lean-lang.org/getting-started/.
