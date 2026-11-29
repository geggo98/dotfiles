# Dafny: Method Contracts and External Calls

Read this when a small, critical piece of logic (quota, deduplication, a price rule) must keep its contract for all inputs, and the database or queue calls around it can be stated as assumed contracts.

## Install

Run it through the skill `nix-shell`, or with plain Nix (nothing is installed permanently):

```zsh
nix shell nixpkgs#dafny -c dafny verify FILE.dfy
```

nixpkgs ships Dafny 4.11.0 (`dafny --version`, checked 2026-11-27), which is also the latest release (v4.11.0, https://github.com/dafny-lang/dafny/releases). Dafny turns code and contract into verification conditions and checks them with Z3.

## Example: a Contract

```dafny
method Book(stock: nat, qty: nat) returns (rest: nat)
    requires 0 < qty <= stock
    ensures rest + qty == stock
{
    rest := stock - qty;
}
```

`requires` is the precondition the caller must meet, `ensures` the postcondition the method promises. `nat` is a non-negative integer, so Dafny also proves that `stock - qty` stays non-negative.

Run on 2026-11-27:

```text
$ dafny verify Tickets.dfy
Dafny program verifier finished with 1 verified, 0 errors           # exit 0
```

Change the body to `rest := stock;`:

```text
Broken.dfy(4,0): Error: a postcondition could not be proved on this return path
Broken.dfy(3,23): Related location: this is the postcondition that could not be proved
Dafny program verifier finished with 0 verified, 1 error            # exit 4
```

"Could not be proved" is not always "false": a true property may need a loop invariant or a lemma.

## External Calls Are Assumptions

The database call is outside Dafny. Declare it without a body; the verifier assumes its `ensures`:

```dafny
// The database call is assumed, not proved: this is a ledger row.
method {:extern} {:axiom} ReserveIfAvailable(capacity: nat, sold: nat) returns (ok: bool, soldAfter: nat)
    ensures ok ==> sold < capacity && soldAfter == sold + 1
    ensures !ok ==> soldAfter == sold

method SellOne(capacity: nat, sold: nat) returns (soldAfter: nat)
    requires sold <= capacity
    ensures soldAfter <= capacity
{
    var ok;
    ok, soldAfter := ReserveIfAvailable(capacity, sold);
}
```

Measured on 2026-11-27:

- With `{:axiom}`: `1 verified, 0 errors`, exit 0.
- Without `{:axiom}`: verification succeeds, but Dafny warns that it "can not guarantee that its implementation satisfies its post-conditions" and exits 2 (`Compilation failed because warnings were found`).
- Delete the first `ensures` of the extern method: `SellOne` fails, exit 4. The proof rests on exactly that line.

List the assumptions with the tool, not by hand:

```text
$ dafny audit Extern.dfy
Extern.dfy(2,26): Warning: ReserveIfAvailable: Declaration has explicit `{:axiom}` attribute. Possible mitigation: Provide a proof or test.
Dafny auditor completed with 1 findings
```

Every finding is a ledger row. The check for this one is a test of `UPDATE stock SET sold = sold + 1 WHERE sold < capacity` against the real database (`../infra/database.md`). Dafny can also insert runtime checks for such assumptions when it compiles: `--test-assumptions` (experimental) for `dafny translate`, and the legacy `/testContracts:Externs` (Dafny reference manual, sections 13.6.1.4 and 13.9.8, https://dafny.org/latest/DafnyRef/DafnyRef, checked 2026-11-27).

## Where Dafny Fits

- A verified core translated to C#, JavaScript, Go, Java, Python or C++ (`dafny translate --help`, 4.11.0), called from a shim that does the I/O.
- Ghost state: a `ghost var` map (exists only for the proof, not in compiled code) that models the database.
- Not for interleavings: a contract is about one call. Concurrency belongs in a design model (`tla-plus.md`).

## The Same Pattern in Rust and Go

Verus (Rust; latest stable `release/0.2026.11.22.1ce6a59`, https://github.com/verus-lang/verus/releases) and Gobra (Go; v26.09 of 2026-10-13, https://github.com/viperproject/gobra/releases) prove annotated code. Every trusted specification of an external call there is a ledger row as well; see each tool's documentation for the syntax. Releases checked 2026-11-27. Not run: neither is in nixpkgs (`nix eval`, 2026-11-27).

## Limits

- The trusted base: the verifier, Z3, the compiler, every `{:extern}` and `{:axiom}`.
- Verification can time out on nonlinear arithmetic or large quantifiers; split the method or add lemmas.
- A shim between the generated code and JDBC is unverified code; keep it thin and test it.

Sources, checked 2026-11-27: https://dafny.org/latest/DafnyRef/DafnyRef (sections `#sec-extern`, `#sec-axiom`, `#sec-dafny-audit`), https://dafny.org/latest/OnlineTutorial/guide.
