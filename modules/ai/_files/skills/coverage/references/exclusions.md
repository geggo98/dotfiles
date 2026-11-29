# Exclusions

Read this when code should not count towards coverage at all (generated code, test utilities, glue), or when you review an existing exclusion.

## The Rule

**An exclusion without a reason is a bug.** Origin: the design of this skill set, approved by the user on 2026-11-27. Rationale: an exclusion shrinks the denominator, and every percentage rises with it. A reasonless exclusion cannot be told apart from one added to pass a gate. Limit: exclusions the tool applies by itself (for example JaCoCo's filters for compiler-generated code) need no comment, but name them in the report.

Every exclusion carries one line in this format, next to the pragma or the configuration entry:

```text
EXCLUDED(kind: generated|test-utility|glue|vendored; reason: …; covered-by: <smoke test or "nothing">)
```

`covered-by` says what still checks the excluded code. Glue usually has a start-up test; generated code is covered by the generator's own tests.

## What to Exclude, and What Not

| Kind | Exclude? | Why |
|---|---|---|
| Generated code: Lombok, protobuf or OpenAPI stubs, Scala and Rust macro output, Kotlin compiler-generated methods | yes, by the tool's generated-code filter or by path | you do not write it, and tests for it test the generator |
| Test utilities, fixtures, fakes in `src/test` or `tests/` | yes, usually by default | they are not the product |
| Glue: `main`, dependency wiring, configuration classes | yes, with a smoke test as `covered-by` | branches there are rare, and a start-up test shows the wiring |
| Vendored third-party code | yes, by path | not yours to test |
| Defensive branches | no: mark them (`defensive-code.md`) | they are your code and keep a test-mode check |
| Hard-to-test business code | **never** | this is the gap the skill `coverage-closure` exists for |

Kotlin `inline` functions and default parameters are a special case: the compiler copies or synthesises code, so a tool working on bytecode can show branches that are not in the source. Prefer a tool version with Kotlin filters (`lang/kotlin.md`) over excluding the function.

## How Each Tool Excludes

| Tool | By path or package | By annotation or comment |
|---|---|---|
| JaCoCo | `excludes` in the Maven plugin or Gradle task | classes and methods annotated with an annotation whose simple name contains `Generated` (retention CLASS or RUNTIME); Lombok writes `@lombok.Generated` by default since 1.18.34 |
| Kover | class and package filters in `kover { reports { filters { … } } }` | `annotatedBy`, for annotations with retention BINARY or RUNTIME |
| scoverage | `coverageExcludedPackages`, `coverageExcludedFiles` | `// $COVERAGE-OFF$` … `// $COVERAGE-ON$` |
| cloverage | `--ns-exclude-regex` | `--exclude-call <fn or macro>`; no per-form marker |
| Istanbul / nyc | `exclude` in the configuration | `/* istanbul ignore next */`, `ignore if`, `ignore else` |
| Vitest (V8) | `coverage.exclude` | `/* v8 ignore next */`; in TypeScript add `-- @preserve` |
| coverage.py | `omit` | `# pragma: no cover`; `exclude_also` for patterns |
| cargo-llvm-cov | `--ignore-filename-regex` | `#[coverage(off)]`, needs `feature(coverage_attribute)` |
| `go test -cover` | `-coverpkg` selects packages | none |
| Supercov | `SUPERCOV_SOURCE_ROOTS`; directories named `generated`, hidden root directories and nested checkouts are never source | none found; `# pragma: no cover` is ignored (measured, `defensive-code.md`) |

Check that an exclusion took effect: the excluded file or line must disappear from the report, and the denominator must shrink by the expected amount. Supercov: `+supercov runs latest scope` lists what counts as source and why.

## Reviewing Existing Exclusions

1. List all exclusions: configuration entries plus a search for each pragma in the table. Count the hits.
2. For each one without an `EXCLUDED(` or `DEFENSIVE(` line, find the reason or ask. Do not add a reason you cannot support.
3. Business code behind an exclusion goes back into the measurement, and the resulting gap goes to `coverage-closure`.
4. Report the denominator before and after, with tool and criterion.
