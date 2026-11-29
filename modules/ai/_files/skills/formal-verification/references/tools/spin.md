# Spin: Process Interleavings in Promela

Spin is a model checker; Promela is its input language.
Read this when the question is whether some order of steps between concurrent processes breaks an assertion, and the data involved is small.

## Install

Run it through the skill `nix-shell`, or with plain Nix (nothing is installed permanently):

```zsh
nix shell nixpkgs#spin -c spin -run FILE.pml
```

nixpkgs ships Spin 6.5.2 (`spin -V`: `Spin Version 6.5.2 -- 6 December 2019`, checked 2026-11-27). `spin -run` generates a C verifier (`pan.c`) and compiles it, so a C compiler must be on `PATH`. The compiler prints many `-Wformat-overflow` warnings; they are harmless. Pipe stderr away or filter for the result lines.

## Example: Two Buyers, One Ticket

```promela
byte stock = 1;
byte confirmed = 0;

active [2] proctype Buyer() {
    byte seen;
    seen = stock;
    if
    :: seen > 0 ->
        stock = seen - 1;
        confirmed++;
        assert(confirmed <= 1)
    :: else -> skip
    fi
}
```

`active [2]` starts two buyer processes. Each reads `stock` into its own `seen`, and if it saw a ticket, writes back and confirms.

Run on 2026-11-27:

```text
$ spin -run tickets.pml 2>/dev/null | grep -E 'assertion|errors'
pan:1: assertion violated (confirmed<=1) (at depth 10)
State-vector 20 byte, depth reached 10, errors: 1
$ spin -t -p tickets.pml
  1:  proc  1 (Buyer:1) tickets.pml:6 (state 1)  [seen = stock]
  3:  proc  0 (Buyer:1) tickets.pml:6 (state 1)  [seen = stock]
  ...
spin: tickets.pml:11, Error: assertion violated
        stock = 0
        confirmed = 2
```

Both buyers read 1 before either writes. The final `stock` is 0, not negative, so an assertion on `stock >= 0` alone would miss the double sale.

**The exit code of `spin -run` is 0 even when it finds a violation** (measured: `exit=0` with `errors: 1`). Read `errors: N` from the output. `spin -t -p` replays the trail file `tickets.pml.trail`. Run Spin in a scratch directory: on 2026-11-28 the violating run left the compiled verifier `pan` and `tickets.pml.trail` in the working directory.

The fix makes read and write one step, the model of a conditional `UPDATE … WHERE stock > 0`:

```promela
    atomic {
    seen = stock;
    if
    :: seen > 0 -> stock = seen - 1; confirmed++; assert(confirmed <= 1)
    :: else -> skip
    fi
    }
```

Output: `errors: 0`, 8 states stored. That is a complete search of this model: two buyers, one ticket. The `atomic` block is a ledger row: the real system must make that step atomic, which a test against the database checks.

## When Spin Fits

- Protocols and locks between a few processes; channels (`chan`) as bounded queues, with loss or duplication modelled as explicit nondeterministic choices.
- Liveness with an LTL (linear temporal logic) formula; `-a` searches for acceptance cycles, the infinite runs that violate it. Add a counter `finished++` after the `atomic` block and `ltl allDone { <> (finished == 2) }`; `spin -run -a` reports `errors: 0`. With `finished == 3`, which can never hold, it reports `acceptance cycle` and `errors: 1` (both measured 2026-11-27).

## Limits

- Weak at data and relations; not suited for database semantics. Use TLA+ or Alloy there.
- The state vector grows fast with process count and variable ranges; `byte` keeps it small.
- A clean run covers only the modelled processes and channel sizes; record them in the ledger.

Sources: the commands and outputs above come from running Spin 6.5.2 on 2026-11-27. The manual is at https://spinroot.com/spin/Man/Manual.html; spinroot.com returned HTTP 403 to automated fetches on 2026-11-27.
