# Corpus and Seed Inputs

Read this when you prepare the seed inputs (files in the starting corpus) and dictionary for a fuzz run, need an input the fuzzer cannot find (a solved seed input), minimise or merge a corpus, or need the coverage of a corpus. "Worked example" means the runs in `blockers-and-plateaus.md`, section "Worked Example (2026-11-27)"; file names such as `frames.dict` and `fuzz/fuzz_raw_x.py` are example paths.

## Seed Inputs from the Specification

Start with the examples in the specification or the API contract: every documented valid input and every documented rejection. They pass the magic bytes, the version field and usually the checksum on the first execution. Name the source next to each seed (a comment, or a file name such as `spec-example-1`).

Run every seed once and print whether the code accepted or rejected it. A specification example that the code rejects is a seed bug or a finding. Origin: in a trial on 2026-11-28 a seed with an arithmetic error was rejected as a documented rejection without notice, and the branch it was written for stayed uncovered.

## Dictionary from the Code

Collect the constants the code compares with: magic bytes, keywords, field names, delimiters, version numbers. libFuzzer-based tools (Atheris, Jazzer, Jazzer.js, cargo-fuzz) take a dictionary file with `-dict=FILE`, one quoted entry per line:

```
magic="FR"
kind_text="\x01"
kind_ints="\x02"
```

Comparison feedback finds many of these alone, but not always. Worked example, Atheris, random seed 1, empty corpus: with comparison feedback on, an input starting with `"FR"` was kept after 1,623 executions; with it off (`-use_cmp=0`) and with the CRC repaired by a mutator (run 2b), after 7.8 million (exec 7,799,890); with it off and the three-entry dictionary above (`-dict=frames.dict`), after 845. A dictionary costs nothing and removes that wait. `go test -fuzz` has no dictionary option; put the constants into `f.Add` seeds.

## Solved Seed Inputs

When a branch needs a value that neither mutation nor comparison feedback finds (a CRC over a long payload, a value that satisfies arithmetic on several fields), solve for it:

1. Write the path condition of the branch as constraints over the input fields.
2. Solve them with `scripts/z3-solve.py` from the skill `formal-verification`. It reads SMT-LIB 2 and prints one JSON object: `{"result": "sat", "model": {...}}`, `unsat` with a core, or `unknown`.
3. Encode the model as bytes and add the file to the starting corpus as a seed input.

A checksum can be computed rather than solved; solve only what is not a straight computation. `coverage-closure`, `references/construct-inputs.md`, describes the method for a single test. The solver gives the input, never the expected output.

## Minimise and Merge

A corpus collects redundant inputs. Minimise it before you compare runs and before you declare a plateau:

```zsh
mkdir corpus_min
gtimeout 120 ./fuzz/fuzz_raw_x.py -merge=1 -seed=1 corpus_min corpus_a corpus_b corpus_c
```

Worked example: 22 files from three runs merged into 8, and branch coverage of the 8 stayed at 100 %. libFuzzer's `-merge=1` and `-minimize_crash=1` start the harness again as a subprocess from `argv[0]`; an Atheris script must therefore be executable and carry a shebang (`references/lang/python.md`). Otherwise the merge prints `Permission denied`, writes nothing and still exits 0.

Go: `go test -fuzz` minimises interesting inputs itself (`-fuzzminimizetime`); there is no merge command. Rust: `cargo fuzz cmin <target>`.

## Corpus Coverage

The fuzzer's own counter (`cov:` in libFuzzer, `new interesting` in Go) counts edges or corpus entries, not the lines and branches of the code under test. For the report, replay the corpus under the coverage tool that the skill `coverage` describes for the language, and read its report. Wrap each replay in `gtimeout`, as every run.

| Language | Replay the corpus under coverage |
|---|---|
| Python | `python -m coverage run --branch fuzzer.py -atheris_runs=$((N+1)) corpus_dir`: N is the number of files in all corpus directories passed; Atheris exits after N + 1 runs, so coverage.py can write its data (`references/lang/python.md`) |
| Java, Kotlin | JUnit regression mode with `JAZZER_COVERAGE=1` under the build's JaCoCo; Jazzer's own `--coverage_report=<file>` counts differently (`references/lang/java.md`) |
| JavaScript, TypeScript | Jazzer.js `--coverage` with `--mode=regression` or `-runs=1` |
| Rust | `cargo fuzz coverage <target>`, then `llvm-cov` |
| Go | copy the corpus from `$GOCACHE/fuzz` into `testdata/fuzz/<FuzzName>`, then `go test -run=<FuzzName> -coverprofile` |

Measure the corpus in the **normal build**, not only in the fuzz build. Worked example: the Go corpus found with the CRC check switched off reached 94.7 % of statements in the fuzz build but only 63.2 % in the normal build, because its inputs carry wrong checksums. Repair the checksums before such inputs become regression inputs.
