# Alloy: Data Rules, Schemas and Relations

Read this when the question is about data rules: can these constraints allow two reservations for one seat, does a migration break an invariant, does a foreign-key structure permit an orphan.

## Install

Run it through the skill `nix-shell`, or with plain Nix (nothing is installed permanently):

```zsh
nix shell nixpkgs#alloy6 -c alloy6 exec -f -t text -c '*' FILE.als
```

nixpkgs ships Alloy 6.2.0 (`alloy6 version`, checked 2026-11-27). `alloy6 exec` runs without the GUI (`-f` replaces an old output directory, `-t text` picks text output, `-c '*'` runs every command; see `alloy6 exec --help`) and writes one directory per source file with `receipt.json` and the solutions; `-o -` prints the solutions to the console instead.

## Example: a Double Reservation

```alloy
sig Seat {}

sig Reservation {
    seat: one Seat
}

assert UniqueSeat {
    all disj a, b: Reservation | a.seat != b.seat
}

check UniqueSeat for exactly 1 Seat, exactly 2 Reservation
```

`sig` declares a type; `seat: one Seat` gives each reservation exactly one seat. `check` searches for a counterexample to the assertion within the scope.

Run on 2026-11-27:

```text
$ alloy6 exec -f -t text seats.als
00. check UniqueSeat               0    1/1     SAT
$ alloy6 exec -f -o - -t text seats.als
this/Reservation<:seat={Reservation$0->Seat$0, Reservation$1->Seat$0}
```

For a `check`, **SAT means a counterexample exists**: both reservations point at `Seat$0`. Add the rule as a fact and check again:

```alloy
fact OneReservationPerSeat { all s: Seat | lone s.~seat }
check UniqueSeat for 3
run {} for exactly 1 Seat, exactly 2 Reservation
```

```text
00. check UniqueSeat               0       UNSAT
01. run   run$2                    0       UNSAT
```

`check … UNSAT`: no counterexample with up to 3 atoms (individual objects) per signature. `run … UNSAT`: one seat and two reservations cannot coexist under the fact. The exit code is 0 in all four cases (measured with Alloy 6.2.0: `alloy6 exec -f -t text seats.als; echo $?` prints the `SAT` line for the counterexample, then `0`). Read the `SAT`/`UNSAT` column or `receipt.json`.

`~seat` is the inverse relation (seat to reservations); `lone` means at most one. The fact corresponds to a `UNIQUE (seat_id)` constraint. Once the schema has that constraint, the Alloy model only documents it: rung 1 of the ladder wins.

## When Alloy Fits

- Integrity rules over several tables, where a single `UNIQUE` or `CHECK` cannot express the rule.
- Migrations: model the old and the new schema, assert that every valid old state maps to a valid new one.
- Access-control rules and role hierarchies.
- Alloy 6 "adds mutable state, a temporal logic and accompanying solvers" (https://alloytools.org/, checked 2026-11-27), so small state machines fit too.

## Limits

- **Small scope.** The analyzer is exhaustive only within the stated scope (`for 3`). UNSAT is a statement about that scope; record the scope in the ledger.
- Integers are bounded by the bit width (default 4 bits: -8 to 7). `-n` drops solutions with arithmetic overflow.
- Not for isolation anomalies under concurrent load or for message interleavings: use TLA+ (`tla-plus.md`).
- An Alloy schema is a model of the schema. Whether the DDL matches it is a ledger row; check it by generating the constraints from one source or by a test that reads the catalog.

Sources, checked 2026-11-27: https://alloytools.org/download.html, https://alloytools.org/spec.html, `alloy6 exec --help` (6.2.0).
