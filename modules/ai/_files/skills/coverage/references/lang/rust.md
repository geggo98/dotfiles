# Rust

Read this when you measure coverage of Rust code.

## Tools

| Tool | Version, status | Criterion |
|---|---|---|
| `-C instrument-coverage` via cargo-llvm-cov | cargo-llvm-cov 0.9.2 (2026-11-20), <https://github.com/taiki-e/cargo-llvm-cov> | line, region on stable; branch and condition only on nightly |
| nightly `-Zcoverage-options=branch` or `condition` | unstable | `condition` also instruments boolean operands |
| Supercov via `+supercov` | 4.28.0 pinned, Rust toolchain 1.95 | line, statement, branch, MC/DC on stable (vendor claim) |

## MC/DC: Removed from rustc

**rustc has no MC/DC today, not even on nightly.** It was removed from rustc by rust-lang/rust#144999, "coverage: Remove all unstable support for MC/DC instrumentation", merged 2025-08-08 (<https://github.com/rust-lang/rust/pull/144999>). The nightly unstable book lists only `block`, `branch` and `condition` for `-Zcoverage-options` (<https://doc.rust-lang.org/nightly/unstable-book/compiler-flags/coverage-options.html>, checked 2026-11-27). The 2026 project goal "Implement and Maintain MC/DC Coverage Support" (<https://goals.rust-lang.org/2026/mcdc-coverage-support.html>) aims at unstable `-Zcoverage-options=mcdc` again; it has not landed. cargo-llvm-cov's README still lists `--mcdc` "(unstable)", with no rustc backend behind it (not run). Today, MC/DC for Rust comes only from Supercov, which shows a recorded Rust example.

## Commands

```zsh
cargo llvm-cov                                # stable: lines and regions, text summary
cargo +nightly llvm-cov --branch              # nightly: branches
+supercov -- cargo test
```

Not run here: the local toolchain is rustc 1.83.0, below Supercov's 1.95 requirement, and cargo-llvm-cov is not installed. `--summary-only` "can only be used together with --json, --lcov, or --cobertura" (cargo-llvm-cov README, read 2026-11-28).

## What Each Sees

- **`a && b`:** stable instrumentation counts regions, not operands. Nightly `branch` counts the branches of `if`, `while` and `match` guards; `condition` adds each boolean operand. Supercov treats `ok = a && b` as a decision too.
- **`?` operator:** an early return on `Err`; Supercov measures "error propagation" (`supercov docs supported-suites`).
- **Macros and const contexts:** Supercov reports them as measurement limits, not as gaps.
- **`#[cfg]` code** that no build compiled is outside Supercov's denominator, and the run says so.

## Pitfalls

- Test code is excluded by Supercov: `tests/`, `examples/`, `benches/`, `#[cfg(test)]` modules.
- Debug and release builds differ in integer overflow checks. Also run the tests in the release profile (SQLite: "Test what you fly and fly what you test", <https://www.sqlite.org/th3.html>).
- `#[coverage(off)]` needs `#![feature(coverage_attribute)]` (tracking issue <https://github.com/rust-lang/rust/issues/84605>, open). cargo-llvm-cov recommends combining it with `cfg(coverage)` or `cfg(coverage_nightly)`.

## Report

`cargo llvm-cov --lcov --output-path lcov.info` (for `diff-cover`), `--html`. Supercov: `../supercov.md`.
