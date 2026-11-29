# TLA+ With TLC and Apalache

TLA+ is a specification language; TLC enumerates the states of a finite TLA+ model; Apalache checks TLA+ symbolically with an SMT solver.
Read this when a design over several steps, processes, crashes or redeliveries must never reach a bad state, or must eventually reach a good one.

## Install

Run it through the skill `nix-shell`, or with plain Nix (nothing is installed permanently):

```zsh
nix shell nixpkgs#tlaplus18 -c tlc -workers 1 Spec.tla
```

nixpkgs ships `tlaplus` (1.7.4) and `tlaplus18`. `tlaplus18` is labelled 1.8.0, but its `tla2tools.jar` is TLC 2.18 at git revision 5b3286b, built 2023-06-22 and pinned by hash (its `META-INF/MANIFEST.MF`, read 2026-11-28). The latest stable release is 1.7.4 of 2024-08-05. GitHub's v1.8.0 is a pre-release that is re-created from `master` (created again on 2026-11-28), so its jar is not the one in nixpkgs (https://github.com/tlaplus/tlaplus/releases, checked 2026-11-28). The examples below ran with `tlaplus18`.

Run TLC in a scratch directory. Measured on 2026-11-28 with the violating `Tickets` example below: TLC wrote a `states/` directory and a trace spec `Tickets_TTrace_<number>.tla` with a `.bin` file next to the spec. With `-metadir <scratch dir> -noGenerateSpecTE` it wrote neither next to the spec. TLC reads `Spec.cfg` next to `Spec.tla`, where `Spec` is the module name; the file name must match it.

**Exit codes** (from `tlc2/output/EC.java`, checked 2026-11-27, and measured): 0 no error, 11 deadlock, 12 safety (invariant) violation, 13 liveness violation, 150 parse or semantic error. Read the code, not only the text.

## Example: Two Buyers, One Ticket

```tla
---- MODULE Tickets ----
EXTENDS Naturals, FiniteSets

CONSTANT Buyers
VARIABLES phase, sold

Init ==
    /\ phase = [p \in Buyers |-> "new"]
    /\ sold = {}

Read(p) ==
    /\ phase[p] = "new"
    /\ sold = {}
    /\ phase' = [phase EXCEPT ![p] = "seen"]
    /\ UNCHANGED sold

Confirm(p) ==
    /\ phase[p] = "seen"
    /\ phase' = [phase EXCEPT ![p] = "confirmed"]
    /\ sold' = sold \cup {p}

Next == \E p \in Buyers : Read(p) \/ Confirm(p)

NoOversell == Cardinality(sold) <= 1
====
```

Save it as `Tickets.tla`, and the config as `Tickets.cfg`:

```text
CONSTANT Buyers = {a, b}
INIT Init
NEXT Next
INVARIANT NoOversell
CHECK_DEADLOCK FALSE
```

`Read` sees the ticket as free; `Confirm` adds the buyer to `sold`. A primed variable (`sold'`) is the value in the next state. `CHECK_DEADLOCK FALSE` lets the model stop when both buyers are done. Without `Naturals`, `<=` is undefined and TLC exits 150 (measured).

Run on 2026-11-27, exit 12:

```text
Error: Invariant NoOversell is violated.
State 2: <Read ...>    phase = (a :> "seen" @@ b :> "new")
State 3: <Read ...>    phase = (a :> "seen" @@ b :> "seen")
State 4: <Confirm ...> sold = {a}
State 5: <Confirm ...> sold = {a, b}
```

Add `/\ sold = {}` to `Confirm`, so that the step checks and writes in one action (the model of a conditional `UPDATE`): `Model checking completed. No error has been found.`, 8 distinct states, exit 0. That result holds for two buyers. Record `Buyers = {a, b}` in the ledger.

## Liveness and Fairness

A liveness property needs a temporal formula and fairness. `WF_vars(A)` is weak fairness: if action `A` stays enabled, it eventually happens. A counterexample that ends in `Stuttering` means the system can do nothing forever. In `../infra/queue.md` the property `AllAcked == <>(inflight = {})` fails with exit 13 (`Temporal properties were violated`, a trace ending in `Stuttering`) until the spec says `WF_vars(Process(m)) /\ WF_vars(Ack(m))`. Fairness is an assumption about the environment ("a consumer that can run eventually runs"). Write it into the ledger.

Use `SPECIFICATION Spec` and `PROPERTY AllAcked` in the config instead of `INIT`/`NEXT`.

## Small Scope and Unbounded Claims

TLC enumerates states of one finite model. A clean run for `Buyers = {a, b}` says nothing for three buyers. Report the constants, the number of distinct states and the depth with the result.

For a claim over behaviours of any length, **Apalache** (symbolic; translates TLA+ to SMT for Z3 or CVC5) checks an inductive invariant in two runs (docs `running.md`, section 1.5, https://github.com/apalache-mc/apalache, checked 2026-11-27). Apalache is not in nixpkgs; download the release archive (v0.63.0 of 2026-11-10, https://github.com/apalache-mc/apalache/releases/tag/v0.63.0, check it against `sha256sum.txt` there) into a scratch directory, unpack it, and run `nix shell nixpkgs#jdk21 -c <unpacked>/bin/apalache-mc …`. Downloading a release binary needs the user's consent.

Apalache needs type annotations. Save the fixed `Tickets` spec as `T.tla` (module name `T`), replace its `CONSTANT` and `VARIABLES` lines by the annotated ones below, and append `IndInv` (with `/\ sold = {}` in `Confirm`):

```tla
CONSTANT
    \* @type: Set(Str);
    Buyers
VARIABLES
    \* @type: Str -> Str;
    phase,
    \* @type: Set(Str);
    sold

IndInv ==
    /\ phase \in [Buyers -> {"new", "seen", "confirmed"}]
    /\ sold = {p \in Buyers : phase[p] = "confirmed"}
    /\ NoOversell
```

The config `T.cfg` needs `INIT Init` and `NEXT Next` besides the constant (`Buyers = {"a", "b", "c", "d"}`); without them Apalache exits 255. Run on 2026-11-27:

```text
$ apalache-mc check --config=T.cfg --init=Init   --inv=IndInv --length=0 T.tla
Checker reports no error up to computation length 0        # Init implies IndInv
$ apalache-mc check --config=T.cfg --init=IndInv --inv=IndInv --length=1 T.tla
Checker reports no error up to computation length 1        # one Next step preserves IndInv
```

Both runs exit 0, so `NoOversell` holds after any number of steps. On the buggy spec (no `sold = {}` in `Confirm`) the second run reports `State 1: state invariant 2 violated.` and exits 12. The constants stay fixed: this is "any length for 4 buyers", not "any number of buyers". TLAPS, the TLA+ proof system, is the deductive route to a claim for all constants.

## Reusable Pieces and Trace Validation

Reference specs for databases (`ClientCentric.tla`, `KVsnap.tla`) are listed in `../infra/database.md`; copy them with the modules they extend, as described there, and check that they parse with your TLC. TLC can also check logs of the real system against the spec (trace validation, https://github.com/etcd-io/raft keeps a setup in `tla/`); see `../infra/conformance.md`.

## Limits

- TLC checks the model, not the code. Model and code drift; couple them through tests or trace validation.
- A state constraint (`CONSTRAINT Bound`) keeps an unbounded model finite and also hides every behaviour beyond the bound: a ledger row.
- Watch for `IF … THEN … ELSE x /\ y`: the `ELSE` swallows the conjunction. Parenthesise the `IF` (a TLC run of the model in `../infra/cache.md` failed this way on 2026-11-27).

Sources, checked 2026-11-27: https://lamport.azurewebsites.net/tla/high-level-view.html, https://github.com/tlaplus/tlaplus/blob/master/tlatools/org.lamport.tlatools/src/tlc2/output/EC.java.
