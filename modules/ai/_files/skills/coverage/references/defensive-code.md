# Defensive Code

Read this when a branch exists only to stay safe if a precondition breaks, and you need to mark it instead of testing or deleting it.

## The SQLite Model

SQLite keeps defensive branches and marks them (<https://www.sqlite.org/assert.html> and <https://www.sqlite.org/testing.html>, section 7.2, both read 2026-11-27; testing.html last updated 2026-04-21):

```c
#define ALWAYS(X)  (X)                    /* release */
#define NEVER(X)   (X)
#define ALWAYS(X)  ((X)?1:assert(0),0)    /* testing */
#define NEVER(X)   ((X)?assert(0),1:0)
#define ALWAYS(X)  (1)                    /* coverage */
#define NEVER(X)   (0)
```

- "Does one remove defensive code in order to obtain 100% branch coverage? … In SQLite, the answer to the previous question is "no"." "These macros serve as comments to indicate that the conditions are defensive code." (testing.html, section 7.2)
- "The test suite is designed to be run three times, once for each of the ALWAYS() and NEVER() definitions shown above." "All tests must give the same answer in all three builds."
- "for delivery, ALWAYS(X) and NEVER(X) are simple pass-through macros, which provide defense-in-depth."
- "if, for some reason, the pre-conditions are not satisfied in a release build, the program will still behave sanely and will not do an undefined memory access."
- "Since the code that follows ALWAYS(X) or NEVER(X) is untested, it should be something very simple, like a "return" statement, that is easily verified by inspection."
- Two levels of certainty: "the presence of assert(X) means that the developers have a proof that X is always true." ALWAYS and NEVER mean "the developers believe X is always or never true, but there is no proof, or the proof is complex and error-prone, or the proof depends on other aspects of the system that seem likely to change."
- `testcase(X)` is the opposite tool: in a coverage build it "generates code that evaluates the conditional expression in its argument", and the analysis checks "that tests exist that evaluate the conditional to both true and false". Use it for boundaries (`testcase( a==b ); testcase( a==b+1 );`) and bit masks.

## Three Parts of a Marker

Origin: the design of this skill set, approved by the user on 2026-11-27, after a trial on three small Python projects the same day in which two of three agents left a defensive branch unproven and recommended deleting it (skill `coverage-closure`, `references/trial-run.md`).

1. **Precondition** in words: what must hold so that the branch never runs.
2. **Proof or reason.** A proof names its kind: type, invariant, caller analysis, solver result. Only a type, a validator at the single entry point, or an invariant (levels 1 to 3 in `coverage-closure`, `references/prove-unreachable.md`) can justify deleting code; a solver result or a bounded model check supports a marker, never a deletion. Without a proof, write the reason the check stays ("belief: …"). This is SQLite's split between `assert` (proved) and `ALWAYS`/`NEVER` (believed).
3. **Trivial body:** `return`, `raise`, `throw`, `panic`. Anything longer needs a test.

Never delete a defensive branch to raise coverage. Deleting dead code is a separate decision with the user (skill `coverage-closure`).

## Grep-able Format

One comment line, directly above or on the branch, in every language:

```text
DEFENSIVE(pre: 0 <= percent <= 100; proof: caller-analysis: only caller passes validate_percent(percent))
DEFENSIVE(pre: lock held; reason: belief, callers outside this module may change)
```

`pre:` is required. Exactly one of `proof:` or `reason:` follows. Use `proof:` where a proof can be made. A marker with `reason:` is reported as a belief, not a proof, and a belief never justifies deleting the code: deletion always needs a proof (skill `coverage-closure`, section "Classify the Gap"). The coverage tool's own exclusion pragma, if used, goes on the same line or the next, so that one search finds both.

## Per Language

A test-mode check plus, where the tool allows, an exclusion. Condition for the check: in the release build the marker returns or falls back exactly as the original code did, so tested and shipped behaviour differ only in the test build's assertion. A marker that changes release behaviour is a test-only hook, which the `testing` skill forbids.

| Language | Test-mode check (fails in tests, passes through in release) | Exclusion the coverage tool honours |
|---|---|---|
| Java | `assert !cond : "…";` before the fallback (tests run with `-ea`; a release JVM runs without it, so the fallback runs) | JaCoCo: none per line; only classes or methods annotated with a `*Generated*` annotation |
| Kotlin | `assert(!cond) { "…" }` before the fallback (as Java: only active with `-ea`) | Kover: declarations `annotatedBy` an annotation with retention BINARY or RUNTIME |
| Scala | `assert` stays active in release unless the release build elides it (Scala 2 `-Xelide-below`; Scala 3 unverified); otherwise use a helper that throws only under the test runner and returns `cond` | scoverage: `// $COVERAGE-OFF$` … `// $COVERAGE-ON$` |
| Clojure | `assert` is active unless the release compiles with `*assert*` false; otherwise use a helper that throws only under the test runner and returns `cond` | cloverage: none per form; `--exclude-call` for a whole function or macro |
| JavaScript/TypeScript | none built in; a `never(cond, reason)` helper that throws only when the test runner's signal is set (for example `process.env.VITEST`; unverified per runner) and returns `cond` otherwise | Istanbul: `/* istanbul ignore if */`; V8 and c8: `/* v8 ignore next */`, `/* c8 ignore next */` |
| Python | the `never()` helper below; a bare `assert` is valid only where the release runs with `python -O` | coverage.py: `# pragma: no cover` |
| Rust | `debug_assert!(!cond, "…")` (off in release) | `#[coverage(off)]` on a function; needs `feature(coverage_attribute)` |
| Go | none built in; a `never(cond bool, reason string) bool` that panics only in a build with a test-only build tag and returns `cond` in every other build | none: `go test -cover` has no exclusion comment |

Supercov 4.28.0 has no in-source exclusion in its bundled guides and ignores `# pragma: no cover` (measured below). With Supercov a marked branch stays visible; list it as "marked defensive", never as covered.

Measured helper (Python 3.12.12, pytest 9.2.0, 2026-11-27). It raises only while pytest runs a test (pytest sets `PYTEST_CURRENT_TEST` then) and otherwise returns the condition, so the original fallback runs in release:

```python
import os


def never(condition, reason):
    """SQLite-style NEVER(): fails while pytest runs a test, returns the condition otherwise."""
    if condition and "PYTEST_CURRENT_TEST" in os.environ:
        raise AssertionError(f"defensive precondition broken: {reason}")
    return condition


def apply_discount(price_cents, percent):
    # DEFENSIVE(pre: 0 <= percent <= 100; proof: caller-analysis: only caller passes validate_percent(percent))
    if never(percent > 100, "percent was validated by validate_percent"):  # pragma: no cover
        return 0
    return price_cents - price_cents * percent // 100
```

Output: two pytest tests passed (`2 passed`): one calls `apply_discount(1000, 101)` inside `pytest.raises(AssertionError)`, one asserts `apply_discount(1000, 10) == 900`. Outside pytest, `print(apply_discount(1000, 101), apply_discount(1000, 10))` printed `0 900`, the original fallback. With both tests, coverage.py 7.17.3 `--branch` reported the file at 100 %; the first alone gave 67 %, its normal-path `return` lines missing (run 2026-11-28). Supercov 4.28.0 still listed `13 PARTIAL never(percent > 100, …)`, `14 NOT COVERED return 0`, and the helper's own `condition and "PYTEST_CURRENT_TEST" in os.environ` as partial. With another test runner, use that runner's signal instead of `PYTEST_CURRENT_TEST`.

## Check That Every Marker Is Justified

A CI step or a review step (no script ships with this skill):

1. Find every exclusion pragma of the project's tools (table above) and every `DEFENSIVE(`.
2. Count the lines the search saw before trusting "none found": a filter that structurally cannot match reports the same as a clean result (origin: global rule `filter-validation.md` in the nix-darwin repository at modules/ai/_files/rules/).
3. Fail if an exclusion pragma has no `DEFENSIVE(` or `EXCLUDED(` line next to it (`exclusions.md`).
4. Fail if a `DEFENSIVE(` lacks `pre:` or has neither `proof:` nor `reason:`.
5. Print the list with file and the precondition, for the pull request text.

A Python outline: walk the tracked files (`git ls-files`), match one regex per pragma, look one line up and down for the marker, collect findings, exit 1 on any finding and print the count of pragmas seen.

## Why a Proof Rots

A caller-analysis proof is true for today's callers. A new caller, a public API, a reflection or serialisation path, or a changed validator can break the precondition without touching the marked line. Rules that follow:

- Prefer a proof the compiler re-checks: a type that cannot hold the bad value (a `Percent` type with a checked constructor), or a sealed set of cases.
- Keep the test-mode check, so a broken precondition fails a test instead of passing silently.
- When a change touches a caller or validator named in a `proof:`, re-check the proof in that change.
- A `reason:` marker is a debt. Review it when the module changes.
