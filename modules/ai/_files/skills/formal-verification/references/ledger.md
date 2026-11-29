# The Assumption Ledger: Examples, Location, Library Guarantees

Read this when you write or update the assumption ledger of a formal result. The rules themselves are in SKILL.md, section "The Assumption Ledger"; this file shows them applied.

## Example Rows

The Dafny row matches `tools/dafny.md`:

| Assumption | Stated in | Believed because | Check against the real system |
|---|---|---|---|
| `ReserveIfAvailable` increments only below capacity | Dafny `{:extern} {:axiom}` method | conditional SQL `UPDATE` | stateful property test against the real engine |
| DB runs Read Committed | model constant | PostgreSQL default | read the deployed setting; one Hermitage test case (Hermitage: a suite of isolation-anomaly test cases for databases, `infra/conformance.md`) |
| 2 buyers | config of TLC, the TLA+ model checker | model size | none: small scope only |

## Where the Ledger Lives

When the model or proof is committed, commit its ledger beside it, for example `LEDGER.md` next to the spec. Write one row per assumption with the path of the test that checks it, or "unchecked" and the reason.
A change to a file or a caller named in a row re-opens that row: whoever makes the change re-runs the check or marks the row unchecked, in the same change.

For an unreachable-branch proof, the `DEFENSIVE(pre: …; proof: …)` marker next to the branch carries the ledger instead (skill `coverage-closure`, `references/prove-unreachable.md`, section "How a Proof Rots").

Rationale: a ledger kept only in a report is lost after the session, and nothing then re-opens an assumption that a later change breaks.
Limit: who works on unchecked rows is the user's decision. Report them; do not assign them.

## A Library's Documented Guarantee

A fair `Semaphore`, an atomic `ConcurrentHashMap.compute` or a FIFO lock is a ledger row, not a result. Once you model the primitive with its guarantee, the model already contains the property you wanted to check: fairness is no-starvation.
Check the use instead, with tests (skill `testing`): the permit is released on every path, the fairness flag is set, a bounded wait ends in a defined refusal. Use a design model (rung 5) only when your code coordinates several such primitives.
The same holds one layer up: `infra/queue.md` treats a broker's fairness as a row checked by monitoring consumer lag.

## Incomplete Is Not Conditional

A row describes what the environment must do, and it has a check against that environment. A `sorry`, an `admit`, or an `assume` or `axiom` that stands in for a step of your own logic has nothing outside to check. Report such a result as "not proved", with the open step, never as "holds under N assumptions".
How each tool shows the hole: Lean lists `sorryAx` in `#print axioms` (`tools/lean.md`); `dafny audit` lists every `assume` statement, with or without `{:axiom}` (measured on 2026-11-28 with `nix shell nixpkgs#dafny -c dafny audit A.dfy`: ``Definition has `assume` statement in body``, 2 findings for two methods, exit 0; `tools/dafny.md`).
