# Bounded Model Checking of Code: CBMC, JBMC, Kani, ESBMC

Read this when the question is about the real code, not a model: can this assertion fail, can this branch be reached, within N loop iterations.

A bounded model checker unrolls loops up to a bound and hands every path to a SAT or SMT solver at once. Inside the bound the answer is exact; beyond it the tool says nothing. Always report the bound.

## Tools, Checked 2026-11-27

| Tool | Language | Latest | In nixpkgs | Source |
|---|---|---|---|---|
| CBMC | C, C++ | 6.11.0 (2026-08-21) | yes, `cbmc` 6.11.0 | https://github.com/diffblue/cbmc/releases |
| JBMC | Java bytecode (`.class`, `.jar`) | same repository as CBMC; supported Java versions not stated (unverified) | no (the `cbmc` package has no `jbmc` binary) | https://github.com/diffblue/cbmc/tree/develop/jbmc |
| Kani | Rust | 0.68.0 (2026-09-16) | no | https://github.com/model-checking/kani |
| ESBMC | C, C++, CUDA, CHERI, Kotlin, Python, Rust, Solidity (README) | 8.8 (2026-11-23) | no | https://github.com/esbmc/esbmc |

## CBMC: Is the Defensive Branch Reachable?

```c
#include <assert.h>

int validate_percent(int p) { return p >= 0 && p <= 100; }

int apply(int price, int percent) {
  if (!validate_percent(percent)) return -1;
  if (percent > 100) {           /* defensive: unreachable after validation? */
    __CPROVER_cover(1);
    return -2;
  }
  return price - price * percent / 100;
}

int main(void) {
  int price, percent;              /* uninitialised = any value */
  __CPROVER_assume(price >= 0 && price <= 1000000);
  int r = apply(price, percent);
  assert(r != -2);
  return 0;
}
```

On 2026-11-27 `nixpkgs#cbmc` was not in the binary cache for aarch64-darwin and failed to build (libc++: "The selected platform is no longer supported"). The nixpkgs commit that the skill `nix-shell` lists for CBMC 6.11.0 (`versions cbmc`) was cached and worked:

```zsh
nix shell github:NixOS/nixpkgs/55ba7f49ef2962b42cbd126522b7df5f95037679#cbmc -c cbmc discount.c
```

```text
[apply.overflow.1] line 11 arithmetic overflow on signed * in price * percent: SUCCESS
[main.assertion.1] line 18 assertion r != -2: SUCCESS
** 0 of 4 failed (1 iterations)
VERIFICATION SUCCESSFUL                                             # exit 0
```

With `--cover cover` (one coverage goal per `__CPROVER_cover` call), the cover goal is the direct question "can this line run?":

```text
[apply.coverage.1] file discount.c line 8 function apply condition '1 != 0': FAILED
** 0 of 1 covered (0.0%)
```

`FAILED` for a cover goal means no execution reaches it: the branch is unreachable for every `percent` and every `price` in the assumed range. Drop `&& p <= 100` from the validator and the assertion fails with a trace (`percent=101`), `VERIFICATION FAILED`, exit 10.

Ledger rows from this run: the range `0 <= price <= 1000000` (`__CPROVER_assume`), and that `apply` has no other caller that skips `validate_percent`. CBMC also checked signed overflow in `price * percent` for that range.

## Kani: `kani::cover!` for Rust

```rust
#[kani::proof]
fn percent_branch() {
    let percent: i32 = kani::any();
    kani::assume(percent >= 0 && percent <= 100);
    if percent > 100 {
        kani::cover!(true, "defensive branch");
    }
}
```

`cargo kani` reports each cover as `SATISFIED` (reachable, with a trace), `UNSATISFIABLE` (reachable code, condition never true), `UNREACHABLE` (the statement itself is unreachable, "vacuously unsatisfiable") or `UNDETERMINED` (https://model-checking.github.io/kani/verification-results.html, checked 2026-11-27).

Install: `cargo install --locked kani-verifier && cargo kani setup` (install guide, checked 2026-11-27). That is a permanent install into `~/.cargo` and `~/.kani`: ask the user first.

Not run: Kani is not in nixpkgs, and the install is permanent.

## ESBMC and JBMC

ESBMC reads Java and Kotlin through Soot/Jimple, a Java bytecode analysis framework and its intermediate language (README). JBMC reads class files. Not run: neither is in nixpkgs (checked 2026-11-27). Where neither fits, encode the path condition for Z3 (`z3.md`).

## Limits

- **The bound.** `--unwind N` (CBMC) or `#[kani::unwind(N)]` limits loops. CBMC 6.11 checks unwinding assertions by default: a loop of up to 10 iterations with `--unwind 3` reports `unwinding assertion loop 0: FAILURE`, and `--unwind 11` passes. `--no-unwinding-assertions` turns the check off and the same run reports `VERIFICATION SUCCESSFUL` with a warning (all measured 2026-11-27). Never use it for a proof.
- **The harness is an assumption.** Every `__CPROVER_assume` or `kani::assume` narrows the inputs; each is a ledger row.
- Library calls without a model (I/O, threads, native code) are stubs or nondeterministic values.
- Large programs blow up the formula. Check one function with a harness, not the whole service.
