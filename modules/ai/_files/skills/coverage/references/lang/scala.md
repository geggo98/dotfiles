# Scala

Read this when you measure coverage of Scala code.

## Tools

| Tool | Version, status (checked 2026-11-27) | Criterion |
|---|---|---|
| scoverage (scalac plugin, Scala 2) | 2.5.2 (2025-12-16), <https://github.com/scoverage/scalac-scoverage-plugin> | statement, branch |
| sbt-scoverage | 2.4.4 (2026-01-13), <https://github.com/scoverage/sbt-scoverage> | runs either |
| Scala 3 compiler | `-coverage-out:DIR`, <https://nightly.scala-lang.org/docs/internals/coverage.html> | scoverage-format statement data |
| Supercov | **not supported** | – |

**No MC/DC tool exists for Scala.** For a core decision, keep the independence pairs as a hand-written list in the test (`../criteria.md`) and say in the report that MC/DC was checked by hand, not measured.

## Commands

```zsh
sbt clean coverage test coverageReport
```

Not run here: sbt is not installed.

## What It Sees

scoverage "offers statement and branch coverage" and "in scoverage we focus on statement coverage, and don't even include line coverage as a metric" (<https://github.com/scoverage/scalac-scoverage-plugin> README). Branches are only: "If / else statements; Match statements; Partial function cases; Try / catch / finally clauses".

- **`a && b`:** not a branch. The right operand appears only as a statement, so a test set where `b` never ran shows a missed statement, and one where `b` was never false shows nothing.
- **Default parameters:** compile to synthetic methods; whether scoverage counts them is unverified.
- **`Option` combinators** (`map`, `getOrElse`): a lambda that never ran is a missed statement, not a missed branch.

## Pitfalls

- JaCoCo also runs on Scala bytecode, but the compiler generates many methods and jumps that do not match the source. Prefer scoverage.
- Macro expansions can add statements; exclude them by file with `coverageExcludedFiles` and a reason (`../exclusions.md`).
- `coverageExcludedPackages` and `coverageExcludedFiles` "only work for Scala2, Scala 3.3.4+ and Scala 3.4.2+" (sbt-scoverage README).

## Report

`coverageReport` writes an XML and an HTML report into the build's target directory; `coverageAggregate` combines subprojects (sbt-scoverage README).
