# Rust

Read this when you fuzz Rust code; it holds only what differs from the general rules.

## Tools (checked 2026-11-27)

| Tool | Status | Note |
|---|---|---|
| cargo-fuzz | 0.13.2 (2026-06-09, crates.io) | libFuzzer; needs a **nightly** compiler for the `-Z` sanitizer flags (rust-fuzz book, "Setup") |
| afl.rs (crate `afl`) | 0.19.0 published 2026-11-27 | AFL++; released on the day this was checked: inside any supply-chain cooldown (a minimum age before a new release may be used); pin an older one |
| LibAFL | 0.16.1 (2026-08-11) | a library to build fuzzers; for custom setups |
| `arbitrary` | 1.5.0 (2026-10-06) | derives structured input from bytes |

Fuzz Introspector has a Rust frontend. Get a nightly toolchain without installing it permanently, for example `nix-shell -p rustup` and a scratch `RUSTUP_HOME`.

## Minimal Harness

Not run: no Rust toolchain was set up while this skill was written (2026-11-27). `cargo fuzz init` creates `fuzz/fuzz_targets/<target>.rs`:

```rust
#![no_main]
use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    let _ = frames::parse_frame(data); // Err is a documented rejection; a panic is a finding
});
```

Structured input: `fuzz_target!(|input: Frame| { … })` with `#[derive(arbitrary::Arbitrary)]` on `Frame`. A CRC can be repaired in a custom mutator with `fuzz_mutator!` (rust-fuzz book, "Structure-Aware Fuzzing").

```zsh
gtimeout 120 cargo +nightly fuzz run frames -- -seed=1 -max_total_time=60 -timeout=5 -rss_limit_mb=2048
```

## Corpus Coverage and Corpus Care

- `cargo fuzz coverage <target> [corpus dirs]`, then `llvm-cov show` or `llvm-cov report` on the profile it writes (rust-fuzz book, "Coverage").
- `cargo fuzz cmin <target>` minimises the corpus; `cargo fuzz tmin <target> <input>` shrinks one input (cargo-fuzz README).
- Branch coverage needs nightly `-Zcoverage-options=branch`; MC/DC is not available in rustc (`coverage`, `references/lang/rust.md`).

## Pitfalls

- Integer overflow panics in debug builds only. cargo-fuzz turns on debug assertions and overflow checks unless you pass `-O` (`--release`): "default if not -O" (github.com/rust-fuzz/cargo-fuzz, `src/options.rs`, read 2026-11-27). Run the corpus once with `-O` too, because production builds usually wrap on overflow.
- `unsafe` code: keep the address sanitizer on (`--sanitizer` defaults to `address`, same file); a memory-safety finding needs no property.
