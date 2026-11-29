# Supercov

Read this before you run `+supercov`, when a Supercov command fails, or when you need to know what Supercov measures in one language. Online gate, exits 64, 75, 77, 78: `supercov-online.md`; `--sandbox`: `supercov-sandbox.md`; limits per language: `supercov-languages.md`.

Supercov (<https://github.com/supercorp-ai/supercov>, MIT, vendor Supercorp) is one native binary that measures lines, statements, functions, branches and MC/DC. The repository was created 2026-08-23. MC/DC is in the changelog for Python in v0.0.31 (released 2026-09-02) and for Go, Java and Kotlin in v0.0.49 (2026-09-14); it does not say when JavaScript got it (<https://github.com/supercorp-ai/supercov/blob/main/CHANGELOG.md>, release dates from <https://github.com/supercorp-ai/supercov/releases>, both read 2026-11-28). It often ships several releases a day: 20 between 2026-11-23 and 2026-11-27 (releases page above, read 2026-11-28). This file describes the pinned v4.28.0. Guides: `+supercov docs <topic>`, offline.

## Install State

- Only `+supercov` is on PATH. The raw binary lives in the package's `libexec/`, so no agent reaches it through PATH by accident. It is still reachable by its store path; never call it directly. Do not call `npx supercov`: it fetches the newest release and skips the 14-day supply-chain cooldown.
- Defined in the nix-darwin repository at `modules/supercov.nix` and `modules/_files/supercov/supercov.py`. `my.ai.supercov.enable` installs it; `my.ai.supercov.online` allows Jev.
- If `command -v +supercov` prints nothing, the configuration is not applied. Tell the user; do not install Supercov another way.

## Offline Commands

All of these run without a key and without network.

| Command | Purpose |
|---|---|
| `+supercov -- <cmd>` | Measure the coverage suite (SKILL.md rule 5) |
| `+supercov --exact-attribution -- <cmd>` | Credit each covered line to every test that reached it, running your tests one after another (`--help`: "credit every test, running yours in order") |
| `+supercov --sandbox -- <cmd>` | Same, with direct network connections denied (`supercov-sandbox.md`) |
| `+supercov runs` | List runs with status (`FAILED`, `STALE`) |
| `+supercov runs latest` | Summary: lines, branches, MC/DC, tests total/passed/failed |
| `+supercov runs latest gaps --limit N` | Files with open obligations (an obligation is one thing the criterion demands: a line to run, a branch outcome, a condition to show independent) |
| `+supercov runs <id> files --limit 50 --offset N --json` | Per file `covered` and `totals`; follow `pagination.hasMore` and `nextOffset` |
| `+supercov runs latest files --group dir --depth 1` | Coverage per top-level directory, for example per module |
| `+supercov runs latest file <path>` | Gap lines of one file, with what each needs |
| `+supercov runs latest decision <file>:<line>` | Vectors and missing conditions of one decision |
| `+supercov runs latest line <file>:<line>` | Which tests reach a line |
| `+supercov runs latest scope` | What counts as source; fix this before chasing gaps |
| `+supercov runs check --min-branches 80 --min-mcdc 80` | Floors; exit 1 below, exit 2 if the run cannot answer |
| `+supercov runs patch --base origin/main --min-lines 100` | Coverage of changed lines (see `ci-gates.md`) |
| `+supercov diff <older> <newer>` | Gained and lost lines, branches, MC/DC conditions |
| `+supercov report --no-open` | One self-contained HTML file in `.supercov/reports/` |
| `+supercov runs report --format lcov --output <path>` | Export the latest run as `lcov`, `cobertura`, `istanbul`, `istanbul-summary`, `clover`, `jacoco`, `sonar` or `html` (`runs report --help`) |
| `+supercov quality gaps`, `security file <path>` | Saved Jev assessments (`supercov-online.md`) |
| `merge`, `import`, `runs clean --keep N`, `docs` | Combine runs, add line evidence, prune, read guides |

Without `--no-open`, `report` opens the default browser (measured: "opened the report in your browser"). Evidence lives in `.supercov/`, which ignores itself in git. The wrapper allows a fixed list of `runs` queries, covering all above, all read-only except `runs clean`, which prunes runs; an unknown query or option exits 64 (fail closed). Words after a known query pass unchecked (`runs check <word>`), except after `tests`, which takes only `affected` and `without-evidence`; `assess` (it calls Jev) is refused anywhere. The lists are re-checked on every version bump.

A short page, a `STALE` run, or a "no source-coverage evidence" warning: `supercov-messages.md`.

## Measured Run, 2026-11-27

Binary: the official v4.28.0 `darwin-arm64` release. Fixture: a copy of a small Python project, not in this repository, with pytest 9.2.0 in a virtual environment built beforehand (`uv venv`, `uv pip install pytest`). No `TYPESAFE_*` or `OPENROUTER_*` variable set (section "Environment Variables"). Command, with the raw release binary before the wrapper existed; today use `+supercov --sandbox -- …`:

```zsh
sandbox-exec -p '(version 1)(allow default)(deny network*)' supercov -- .venv/bin/python -m pytest -q
```

Result: exit 0, summary `Lines 83.33% (10/12)`, `Branches 58.33% (7/12)`, `MC/DC 16.67% (1/6)`, `Tests Total 2, Passed 2`. Two more fixtures, also not in this repository, ran to the end with exit 0, one of them with SQLite database files. So a full Python coverage run works with all network denied. All queries (`runs`, `gaps`, `file`, `decision`, `diff`, `check`, `report`, `docs`) worked under the same profile. The profile also ran Go (`supercov -- go test ./...`, go1.27.3, exit 0) and JavaScript (`supercov -- node --test`, Node 24.22.1, exit 0); output in `lang/go.md` and `lang/javascript-typescript.md`. Run 2026-11-28 with the offline wrapper, no `--sandbox`: Gradle 9.8.2 on JDK 25.0.3 (`lang/java.md`) and Vitest 5.0.5 (`+supercov -- node_modules/.bin/vitest run`, 3401 tests, exit 0 after 21.7 s). Gradle fails under `--sandbox` (`supercov-sandbox.md`). Not measured: Kotlin and Rust suites, Jest, and suites that need a server on localhost.

What else the measurement showed:

- A run whose test command failed (one of four tests red) exited 1. `runs latest` printed, with the interpreter path shortened to `<venv>`:

```text
command: <venv>/bin/python -m pytest -q
status: wrapped command exited 1 — coverage below is diagnostic and cannot gate

Coverage (diagnostic — the wrapped command did not pass)
  Lines      100.00% (4/4)
  Branches   83.33% (5/6)
  MC/DC      33.33% (1/3)
```

  `+supercov runs` lists such a run as `FAILED (exit 1)`; `runs check` and `runs patch` exit 2 on it.
- `pytest -k nomatch` gave exit 5 and "no run was published"; `runs latest` still showed the previous run. Check the run id, or set `SUPERCOV_RUN_ID_FILE`.

## Environment Variables

From `+supercov docs cli`, v4.28.0: `SUPERCOV_SOURCE_ROOTS` (comma-separated paths of your own code), `SUPERCOV_TEST_ROOTS` (test directories of an Ant build), `SUPERCOV_TEST_KIND` (`unit`, `integration`, `e2e`), `SUPERCOV_RUN_ID_FILE` (write the run id there; query that id instead of `latest`), `SUPERCOV_KEEP_WORKSPACE=1` (keep the instrumented copy in `.supercov/workspaces/`), `SUPERCOV_COMMAND_TIMEOUT_MS` (stop the test command; exit 124).

**Scope.** Without `SUPERCOV_SOURCE_ROOTS`, Supercov counts the source of every module in the repository, not only the code the command tested. Run 2026-11-28 on a Gradle build with 10 modules, not in this repository: `+supercov -- ./gradlew --offline --no-build-cache :engine:test` gave `Lines 4.12% (617/14992)`, and `runs latest scope` showed `roots .; included 186`. With `SUPERCOV_SOURCE_ROOTS=engine/src/main/java` the same command gave `Lines 96.86% (617/637)`. Check `runs latest scope` after the first run, and quote a figure only with its roots. A Python monorepo showed the same effect (`lang/python.md`).

`TYPESAFE_*` are the binary's variables for Jev, named after Jev's maker TypeSafe AI. Offline handling: `supercov-sandbox.md`; online: `supercov-online.md`. Never pass a key as an argument.

## Limits per Language

What Supercov cannot measure in each language (measurement limits), which languages have recorded MC/DC examples, Scala and Clojure, and mutation testing: `supercov-languages.md`.

## The Vendor's Agent Loop

From `+supercov docs agent-loop`, v4.28.0: complete suite, `gaps --limit 5`, one useful behaviour, inspect it, one focused test, the same complete suite, `diff`. "Only edit tests. Never weaken assertions, delete tests, or change application code to make coverage easier." Stop when no useful gap remains, a path is unreachable through public behaviour, a measurement limit appears, or the budget is spent. The skill `coverage-closure` builds on this loop with one deviation: it does not stop at a path that is unreachable through public behaviour, but classifies it as defensive (class C, marked with a proof) or dead (class D, deleted after asking).
