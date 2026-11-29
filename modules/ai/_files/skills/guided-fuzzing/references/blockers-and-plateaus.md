# Blockers and Plateaus

Read this when the corpus coverage stops growing: to find the blocker, choose its fix, decide whether the plateau is real, and write the report for `coverage-closure`.

## Find the Blocker

A **fuzz blocker** is a condition in front of reachable code that the fuzzer does not satisfy. Fuzz Introspector reports them as branches where dynamic coverage stops although static analysis sees much complex code beyond (openssf.org/blog/2023/07/20/fuzz-introspector-optimizing-fuzzing-workflows, read 2026-11-27). Its repository has frontends for C and C++, Go, JVM and Rust in `src/fuzz_introspector/frontends` and for Python in `frontends/python`, none for JavaScript (github.com/ossf/fuzz-introspector, read 2026-11-28). It runs as part of an OSS-Fuzz build; a local setup outside OSS-Fuzz is unverified.

Without it, read the coverage report of the minimised corpus:

1. List the uncovered branches of the target.
2. For each, go up to the first covered condition that guards it. That condition is the candidate blocker.
3. Write it in words: "CRC-32 of the payload equals the last four bytes", "the length field equals the remaining length".
4. Group branches by blocker. One blocker usually hides many branches; remove the one that hides the most.

## Fixes

| Blocker | Fix | Cost and limit |
|---|---|---|
| Checksum, CRC | Custom mutator that recomputes it after each mutation | No change to the code; repair only some inputs, so the rejection branch stays reachable |
| | Fuzzing-build switch in the target code that skips the check | Application code: ask the user first, separate step, absent from the release build (SKILL.md, section "Fuzz Blockers"). Corpus inputs carry wrong checksums; repair them before they become regression inputs |
| | Harness that builds the frame and computes the checksum | Loses the rejection branches; keep the raw harness too |
| | Harness that overwrites the checksum field before the call (Java: `references/lang/java.md`) | Keep a raw twin target without the repair, so "bad checksum" stays fuzzed |
| Cryptographic hash (SHA-256), MAC | As for checksums; do not wait for comparison feedback | A trial on 2026-11-28 (Jazzer, SHA-256 over the body) added no coverage behind the gate until the harness repaired it |
| Magic, version, keyword | Dictionary, seed inputs from the specification | None |
| Length field | Mutator or harness writes it | As for checksums |
| Stored state required | Fuzz state and input together (`references/harness-design.md`) | Needs a decoder without infrastructure |
| Computed comparison (hash, arithmetic over fields) | Keep comparison feedback on (`-use_cmp=0` switched it off in the worked example; `go test -fuzz` has none, `references/lang/go.md`); add `-use_value_profile=1` (default 0, llvm.org/docs/LibFuzzer.html); else a solved seed input (`references/corpus-and-seeds.md`) | Value profile not measured in the worked example |
| Deep nesting, large size | Explicit worst-case cases and size parameters (`testing`) | Guidance cannot help: the branches are already covered |
| Clock, randomness | Inject them (`testable-architecture`) | Needs a seam |

## Worked Example (2026-11-27)

Target: the frame parser in [`../../coverage-closure/references/worked-cases/frames/`](../../coverage-closure/references/worked-cases/frames/) (`src/frames.py`), 25 statements and 12 branches (coverage.py 7.17.3, `--branch`). Frame: magic `FR`, kind byte (1 text, 2 list of int32), 2-byte length, payload, CRC-32 of the payload. Its `SPEC.md` lists the rejections in order, by error message: `bad header`, `bad length`, `bad checksum`, then `bad text` (kind 1, invalid UTF-8), `bad int list` (kind 2, length not a multiple of 4) and `unknown kind`. The harnesses are not shipped; their names below (`fuzz/fuzz_raw.py`, `fuzz/fuzz_crc_repair.py`) are example paths, and the mutator code is in `lang/python.md`. Tool: Atheris 3.0.0 on macOS arm64, Python 3.13. Every run: `-seed=1 -max_total_time=60 -timeout=5 -rss_limit_mb=2048` inside `gtimeout 120`, empty corpus unless stated.

| Run | Executions | Last new coverage at | Corpus | coverage.py total (statements and branches) |
|---|---|---|---|---|
| 1: raw bytes, defaults | 50,119,709 | 18,906,709 | 8 | 100 % |
| 1, random seed 2 | 50,582,137 | 6,459,599 | 8 | 100 % |
| 1b: raw bytes, `-use_cmp=0` | 53,243,872 | 14,592,187 | 6 | 89 %: `bad text` and `bad int list` missed |
| 2: CRC-repair mutator, `-use_cmp=0`, corpus of 1b | 33,119,234 | 75,471 | 8 | 100 % |
| 2b: as 2, empty corpus | 35,101,624 | 7,984,001 | 8 | 100 % |

Findings:

- With comparison feedback on, the CRC was **no blocker**. libFuzzer copied the computed checksum into the input: the corpus held `FR 01 0002 FFFF FFFF0000`, payload `FFFF` with its CRC `0xFFFF0000`, which reached `bad text`. Empty payloads have CRC 0. Measure before you remove a blocker.
- With comparison feedback off, run 1b found its last new coverage at execution 14,592,187 and missed two branches for the remaining 38,651,685: a plateau caused by the CRC. A real checksum over a longer payload, or a comparison the tool does not trace, behaves like this.
- The repair mutator (code in `references/lang/python.md`) reached 100 % after 75,471 further executions.
- Go 1.27.3, the parser ported to [`go-port/`](go-port/), `-fuzztime=60s -parallel=4`: the CRC fell for payload `FF FF` by luck, because that frame consists only of bytes the mutator writes anyway; Go has no comparison feedback (`references/lang/go.md`). Only the loop that decodes a non-empty integer list stayed uncovered (statements 94.7 %); a harness that writes length and CRC closed it (`references/lang/go.md`).

## Is the Plateau Real?

The four conditions are in SKILL.md, section "The Stopping Rule". Two notes on them:

- **Second random seed:** compare the coverage of each file of the code under test, from the corpus replayed under the tool of `coverage`. The fuzzer's edge counter also counts harness code: in a trial on 2026-11-28 the libFuzzer edge counts of two seeds differed slightly, and nobody could explain it from the counter alone. A difference only in harness edges is not a difference in the target.
- **Normal build:** the Go fuzz-build corpus covered 94.7 % of statements in the fuzz build and 63.2 % in the normal build (`references/lang/go.md`).

Do not read a plateau from a progress line alone. In Go run 3 of the worked example (`references/lang/go.md`), the execution counter stood still at 276,035 from second 3 to second 27, then jumped to 9,040,858: workers report in batches.

## Report and Hand-Over

```
Tool, version:      Atheris 3.0.0, Python 3.13, macOS arm64
Harness:            fuzz/fuzz_crc_repair.py (raw bytes, CRC repaired on half the inputs)
Random seed, budget: -seed=1, 60 s, 2048 MB
Executions:         33,119,234; last new coverage at 75,471
Corpus:             6 files in, 8 out
Coverage:           89 % -> 100 % (coverage.py total, statements and branches, --branch)
Blockers:           CRC-32 gate: custom mutator; no change to the code under test
Branches left:      none
Stopped by:         plateau (or: loop budget used, with the blockers left)
```

Hand every branch left back to `coverage-closure` with its blocker in words and what was tried. There it is classified again as A, B, E, C or D, never F again (class F means "sent to fuzzing").
