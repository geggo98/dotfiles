---
name: coverage
description: "Measure code coverage honestly: line, branch, condition and MC/DC, in Java, Scala, Kotlin, Clojure, JavaScript/TypeScript, Python, Rust and Go. Says which tool sees which criterion, how to run Supercov offline through `+supercov`, how to read and compare runs, which target fits which layer, and how to mark defensive code and exclusions with a reason. Use when you measure, report or gate coverage. Triggers: coverage, code coverage, branch coverage, condition coverage, MC/DC, Supercov, +supercov, JaCoCo, Kover, scoverage, cloverage, Istanbul, nyc, c8, coverage.py, cargo-llvm-cov, go test -cover, coverage gate, patch coverage, exclude from coverage, pragma no cover, mark defensive code. Not for closing a gap or deciding whether a branch is defensive or dead: use `coverage-closure`. Not for C or C++. Not for judging whether tests assert anything: use mutation testing in `testing`."
---

# Coverage

Coverage shows which code ran during the tests, not that any test checked the result.
Scope: measuring, reporting and marking code. Closing a gap: skill `coverage-closure`. Whether a test notices a wrong result: mutation testing (skill `testing`, section "Mutations").

## Honesty Rules

1. **Report what ran, not what was checked.** A line can run in a test with no assertion. SQLite calls coverage "a test of the test - a meta-test" (<https://www.sqlite.org/testing.html>, read 2026-11-27).
2. **Name tool and criterion together.** "JaCoCo branch coverage 91 %", never "91 % coverage": tools count the same `if (a && b)` differently.
3. **Count the tests that ran.** Measured with Supercov 4.28.0: after `pytest -k nomatch` (exit 5) no run was published, and `runs latest` still showed the previous run. Check the run id after every run (`+supercov runs`, or `SUPERCOV_RUN_ID_FILE`).
4. **A failed suite gives no coverage figure.** Report the failure, not the number. Measured output: `references/supercov.md`, "Measured Run".
5. **Measure with the complete command of the project's coverage suite** (skill `testing`, `references/test-suites.md`), before and after. A subset hides losses.

Exception to 4 and 5, for code you were not asked to change: a spec-derived test that fails against that code is a finding. The gating run may deselect exactly that test and must name it; one diagnostic run with the test included is recorded too. A **gating run** is a complete-suite run that exited 0 apart from the named, deselected findings. A **diagnostic run** is a run whose wrapped command failed; Supercov labels it so, and with another tool you write "diagnostic, test command exited <n>" beside the figure. Details: skill `coverage-closure`, "The Loop", "A red suite".

## The Criteria Ladder

Branch and condition coverage are independent; condition/decision demands both, and MC/DC adds independence. Definitions: `references/criteria.md`.

| Criterion | Asks | Minimum tests for `a && b`: short circuit (all operands evaluated) |
|---|---|---|
| Line or statement | Did the line run? | 1 (1) |
| Branch (decision) | Did the decision take both outcomes? | 2 (2) |
| Condition | Did each condition take both values? | 3 (2) |
| Condition/decision | Both of the above | 3 (2) |
| MC/DC | Did each condition change the outcome on its own? | 3 (3); n + 1 for n conditions |

Under short circuit, `b` takes both values only when `a` is true twice; hence 3. The tests and independence pairs: `references/criteria.md`, "`a && b`".

## How to Measure

Prefer Supercov through the wrapper `+supercov`: Java, Kotlin, JavaScript/TypeScript, Python, Rust and Go; among the free tools checked, it is the only MC/DC tool for them (`references/lang/<language>.md`, "Tools"); Scala and Clojure have no Supercov. If `command -v +supercov` prints nothing, tell the user, install nothing, use the language's own tool and report MC/DC as checked by hand or not measured.
```zsh
+supercov -- <complete test command>        # e.g. +supercov -- .venv/bin/python -m pytest -q
+supercov runs latest scope                 # whole repository by default: set SUPERCOV_SOURCE_ROOTS, re-run
+supercov runs latest                       # summary, including tests total/passed/failed
+supercov runs latest gaps --limit 5        # files still listing uncovered lines, branches or MC/DC conditions
+supercov runs latest decision src/x.py:2   # missing conditions of one decision
+supercov diff <run-before> latest          # proves a gain; quote it in the commit or PR
```

**Offline by default.** `+supercov` removes provider keys and points the provider URL at a closed port; commands that send source code to Jev (a hosted model) exit 64: `quality` and `security` (except readers of saved assessments such as `security gaps`), `assertions assess`. `--sandbox` denies direct connections to other hosts, not DNS or a proxy or daemon on 127.0.0.1 (`references/supercov-sandbox.md`).

**The Jev question.** Rule set by the user on 2026-11-27. Ask it once per session, the first time Supercov is about to be used, and only when `+supercov online --check` exits 0 (host option `my.ai.supercov.online` on, a key present: sops secret `openrouter_api_key` or `TYPESAFE_API_KEY`). If `--check` exits 77 or 78, or your permissions forbid running it, or you cannot ask the user, the answer is `never`: stay offline, ask nothing. Under `SUPERCOV_JEV=ask`, an `online` call exits 75 after a dry run that finished: show it, ask, repeat with `--approved`. Set `SUPERCOV_APPROVAL_NOTE` on that `online --approved` call: the approval quoted in a few words, no secrets, keys or third-party names (the wrapper cannot check it); afterwards show the user `+supercov usage --last`. Use the agent's structured question tool (AskUserQuestion in Claude Code), in the user's language:

1. never (the default if there is no answer)
2. per request: `SUPERCOV_JEV=ask`; every send first shows a dry run, and the user confirms that send
3. always: every call is sent at once: no dry run, no `--approved`; only for public open-source code; check the repository's visibility, ask if unsure
4. other: free text. If it forbids every send, set `never`; otherwise set `ask` and follow the user's own limits (for example "only quality, not security")

Tell the user which value you chose. On `never`, make no `+supercov online` call; on `ask` or `always`, pass it as `SUPERCOV_JEV=<value>` to `+supercov online …`. Do not repeat the Jev question; under `ask` each send still needs its confirmation. Rationale: source code goes to Jev, a third party, only as the user decided, and no answer carries over (global rule `third-party-data.md`).

**The wrapper's limit.** It cannot see whether the user agreed; an agent can set `SUPERCOV_JEV` itself. It stops accidents, not intent.

## Targets by Layer

100 % MC/DC everywhere is not the goal. SQLite, which holds it, says: "The level of effort needed to maintain full-coverage testing is probably not cost effective for a typical application" (<https://www.sqlite.org/testing.html>, section 7.7, read 2026-11-27). Set the target by what a defect in that layer costs:

| Layer | Example | Target | Plus |
|---|---|---|---|
| Pure core | pricing, permissions, state machines, parsers | MC/DC on every decision | mutation testing |
| Adapter | repository, HTTP client, queue consumer | branch coverage | contract test against the real dependency |
| Glue | wiring, `main`, generated code, configuration | none; exclude with a reason | a start-up or smoke test |

Origin: the design of the skills `coverage` and `coverage-closure`, approved by the user on 2026-11-27, following the SQLite quote. Limit: the boundary is a judgement; code that decides something counts as core.

## Defensive Code and Exclusions

Some branches only keep the code safe when a precondition breaks. Do not delete such a branch to raise a number, and do not write a contrived test for it. SQLite marks such branches with `ALWAYS(X)` and `NEVER(X)`:
the branch stays in the release build, a test build aborts if the belief is wrong, and a coverage build does not count it.
Details, sources and the opposite marker `testcase(X)`: `references/defensive-code.md`.

A defensive marker carries the precondition it relies on, the proof (type, invariant, caller analysis) or, if there is none, the reason, and a body simple enough to verify by reading, such as a `return`. An exclusion carries kind, reason and `covered-by` (`references/exclusions.md`). An exclusion without a reason is a bug. A proof can rot when callers change. Supercov 4.28.0 ignores `# pragma: no cover` (measured 2026-11-27, `references/defensive-code.md`), so a marked branch stays a visible gap there; report it as marked, not as covered.

## Routing

| If you need | Load |
|---|---|
| Definitions, truth tables, unique-cause and masking MC/DC, counting tests | `references/criteria.md` |
| Supercov commands, scope, measured runs, limits per language | `references/supercov.md` |
| Online gate, measured Jev runs, usage record | `references/supercov-online.md`, `references/supercov-jev-runs.md`, `references/supercov-usage.md` |
| Defensive markers per language; exclusions of generated code, test utilities, glue | `references/defensive-code.md`, `references/exclusions.md` |
| A coverage gate in CI: patch coverage, ratchet | `references/ci-gates.md` |
| One language: tool, command, what it sees, pitfalls; Gradle multi-module builds (`java.md`) | `references/lang/<language>.md`, e.g. `rust.md` |
| Wallaby (JS/TS, licence-gated): live per-test coverage, runtime values | `references/wallaby.md`; default stays `+supercov` |
