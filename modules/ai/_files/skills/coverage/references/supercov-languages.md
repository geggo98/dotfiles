# Supercov: Limits per Language

Read this before you quote a Supercov figure for one language, or when Supercov reports a measurement limit. Commands and measured runs: `supercov.md`. Tools per language: `lang/<language>.md`.

A **measurement limit** is code Supercov could not measure safely (ambiguous source scope, generated or self-inspecting code, a runner it cannot see into); it counts in no percentage and is reported apart from gaps. A **recorded MC/DC example** is an example project with stored MC/DC output in the vendor's download (<https://supercov.com/docs/mcdc>, read 2026-11-28: "The download includes JavaScript, TypeScript, Python, Ruby and Rust examples"). Ruby is not covered by this skill.

From <https://supercov.com/docs/supported-languages> and <https://supercov.com/docs/supported-suites>, read 2026-11-27:

- **Java, Kotlin (JDK 17+, Maven, Gradle):** type-narrowing conditions (`instanceof String s`, Kotlin `x is String`, `x != null` with a smart cast) carry no MC/DC obligation. Condition coverage is dropped when tests run concurrently. Modules resolved as jars are not instrumented. No recorded MC/DC example.
- **Go (1.22+):** instruments an isolated copy. No recorded MC/DC example.
- **Rust (toolchain 1.95):** const contexts and macro expansions are reported as measurement limits. A recorded MC/DC example exists.
- **Python (CPython 3.9+, pytest or unittest), JavaScript/TypeScript (Node 22+):** recorded MC/DC examples exist.
- **Scala, Clojure:** not supported. Use scoverage or cloverage (`lang/scala.md`, `lang/clojure.md`).

Mutation testing is not in the pinned v4.28.0 (`supercov mutants` arrives in v4.29.0): skill `testing`, `references/tools.md`, section "Mutation Testing".

A measurement limit is not a gap. Do not write a test for it; read its reason, fix `SUPERCOV_SOURCE_ROOTS` if the scope is wrong (`supercov.md`, "Environment Variables"), or report it.
