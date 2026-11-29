# Kotlin

Read this when you measure coverage of Kotlin code. JaCoCo facts from `java.md` apply.

## Tools

| Tool | Version, status (checked 2026-11-27) | Criterion |
|---|---|---|
| Kover | 0.9.11 (2026-09-29), <https://github.com/Kotlin/kotlinx-kover/releases> | line, instruction, branch on bytecode (IntelliJ agent or JaCoCo) |
| JaCoCo | 0.8.16 (2026-10-24) | as in `java.md`, with Kotlin filters |
| Supercov via `+supercov` | 4.28.0 pinned, JDK 17+ | line, statement, branch, MC/DC on source |

Among the free tools checked, MC/DC comes only from Supercov, without a recorded Kotlin example from the vendor.

## Commands

```zsh
./gradlew --no-build-cache koverXmlReport koverHtmlReport
+supercov -- ./gradlew --no-build-cache test
```

Not run here: no Gradle project or JDK build tool was available.

## What Each Sees

The compiler adds bytecode branches that are not in the source. JaCoCo filters them, release by release (<https://www.jacoco.org/jacoco/trunk/doc/changes.html>):

- 0.8.3: "Instructions inlined by Kotlin compiler are filtered out".
- 0.8.5, 0.8.7, 0.8.12, 0.8.14: branches the compiler adds for functions with default arguments are filtered.
- 0.8.13: "Calculation of line coverage for Kotlin inline functions".

Kover 0.7.4: "Optional function parameters should not be considered a "branch"" (<https://github.com/Kotlin/kotlinx-kover/blob/main/CHANGELOG.md>). Use a current tool version before excluding anything.

- **`?.` and `?:`:** compile to null checks, so bytecode tools count them as branches.
- **`a && b`:** operands are jumps, as in Java.
- **Smart casts:** Supercov gives conditions that smart-cast the rest of the expression (`x is String`, `x != null`) no MC/DC obligation; "the expression keeps its branch outcomes and is not a decision" (`supercov docs coverage-model`). Supercov writes its function-entry probe after a Kotlin `contract {}`, which has to stay the first statement of its function (`supercov docs supported-suites`, v4.28.0).
- **`when` without `else`** over a sealed type: whether the tools count a hidden branch is unverified.

## Pitfalls

- Kover filters by annotation only for annotations with retention `BINARY` or `RUNTIME`, and "Additional filters do not work for JaCoCo coverage library" (<https://kotlin.github.io/kotlinx-kover/gradle-plugin/>).
- Concurrent tests and jar-resolved modules: as in `java.md`.

## Report

`koverXmlReport` (for `diff-cover`), `koverHtmlReport`. Supercov: `../supercov.md`.
