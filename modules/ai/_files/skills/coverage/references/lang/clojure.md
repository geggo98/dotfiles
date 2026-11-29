# Clojure

Read this when you measure coverage of Clojure code.

## Tools

| Tool | Version, status (checked 2026-11-27) | Criterion |
|---|---|---|
| cloverage | 1.2.4 on Clojars (metadata updated 2022-05-24); master has unreleased commits up to 2026-10-12; <https://github.com/cloverage/cloverage> | form and line |
| Supercov | **not supported** | – |

**No source-level branch coverage and no MC/DC tool was found for Clojure** (free tools checked 2026-11-27; commercial tools not evaluated). cloverage describes itself as "Form-level test coverage for clojure" (Clojars). A form that ran is covered, whichever way its `if` went. JaCoCo counts branches of any JVM bytecode ("Branch coverage is always available, even in absence of debug information in the class files", <https://www.jacoco.org/jacoco/trunk/doc/counters.html>), so it also sees compiled Clojure, but those jumps need not match the source (not run on Clojure here).

## Commands

```zsh
lein cloverage
clojure -M:test -m cloverage.coverage -p src -s test    # tools.deps alias; adjust to the project
```

Not run here: neither Leiningen nor the Clojure CLI is installed.

## What It Sees

- **`(and a b)`:** a macro that expands to nested `if`. cloverage reports the forms inside it; a never-evaluated `b` is a missed form, but `b` never being false is invisible.
- **`(if c x y)`, `cond`, `case`:** each branch body is a form, so an untaken branch with a non-trivial body shows as missed. A branch whose body is a literal (`nil`, `false`) may show as covered as part of its parent; unverified.
- **Destructuring defaults** (`{:keys [a] :or {a 1}}`): not separately visible.

Because only forms are measured, list the cases of every core decision in the tests (a truth table as in `../criteria.md`), and report the criterion as "cloverage form coverage" plus "MC/DC by hand".

## Exclusions

From the README: `--ns-exclude-regex` ("Regex for namespaces not to be instrumented") and `--exclude-call` ("Name of fn/macro whose call sites are not to be instrumented"). There is no per-form exclusion marker. Each exclusion still needs the reason line from `../exclusions.md`.

## Pitfalls

- Macros that inspect their arguments can break under instrumentation. `--exclude-call` sets `*exclude-calls*`, whose docstring calls it "Useful for excluding problematic macro call sites from coverage metrics" (`cloverage/src/cloverage/instrument.clj` on master, read 2026-11-28).
- Line and form figures differ: "line coverage is high while form coverage isn't as high" (README). Report form coverage.

## Report

cloverage writes HTML and a text summary; the README's options table lists the other output formats and the `--line-fail-threshold` and `--form-fail-threshold` gates.
