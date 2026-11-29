# Python

Read this when you measure coverage of Python code.

## Tools

| Tool | Newest release when checked (not a version to install) | Criterion |
|---|---|---|
| coverage.py | 7.17.5 (2026-11-23, PyPI), maintained; <https://coverage.readthedocs.io/en/latest/branch.html> | statement; branch with `--branch` |
| Supercov via `+supercov` | 4.28.0 pinned | line, statement, branch, MC/DC |

Use the coverage.py the project already has. If it has none, install nothing yourself: ask the user, or run a release at least 14 days old in a throwaway environment, for example `uv run --no-project --exclude-newer <date 14 days ago> --with coverage==<that release> python -m coverage …`. Rationale: the 14-day supply-chain cooldown, as in `../wallaby.md`, "No Installs by the Agent"; `uv pip install --help` documents `--exclude-newer`.

## Commands

```zsh
+supercov -- .venv/bin/python -m pytest -q
+supercov -- python3 -m unittest discover -s tests
python -m coverage run --branch -m pytest -q && python -m coverage report -m
```

Measured 2026-11-27, Python 3.12.12, pytest 9.2.0, coverage.py 7.17.3: both worked, Supercov also under `sandbox-exec` with all network denied (`../supercov.md`, section "Measured Run").

Run 2026-11-28, Python 3.13.17, in a monorepo with Python scripts in several directories: Supercov accepted `python3 -m unittest discover -s scripts/elo/test -p test_fit.py` (exit 0, 48 tests). Without `SUPERCOV_SOURCE_ROOTS` it counted 21 files (`Lines 17.94% (1216/6778)`), with `SUPERCOV_SOURCE_ROOTS=scripts/elo` the same run gave `Lines 39.88% (1216/3049)`. It refused a runner script, `python3 runner.py` that calls `unittest` in a subprocess: exit 2, "Supercov could not recognize this project's language or test framework". Wrap `python -m pytest` or `python -m unittest` directly. The vendor lists pytest and unittest (<https://supercov.com/docs/supported-languages>, read 2026-11-28).

To compare coverage.py with Supercov, select files with `--source=<dir>`, not `--include`: "Specifying the source option also enables coverage.py to report on un-executed files" (<https://coverage.readthedocs.io/en/latest/source.html>, read 2026-11-28). With `--include`, a module no test imports is missing from the report, while Supercov lists it.

An `--include` pattern with a slash must match the whole file path, and a relative one is resolved against the current directory, not against the source tree. Run 2026-11-28, coverage.py 7.17.3, from `harness/` measuring `../lib/mod.py`: `--include=lib/mod.py` gave "No data was collected"; `../lib/mod.py`, `*/lib/mod.py`, the absolute path and the bare `mod.py` (no slash: matches that file name anywhere) each reported the module. Source: `prep_patterns` and `globs_to_regex` in coverage.py's `files.py`.

## What Each Sees for `a and b`

coverage.py "collects pairs of line numbers: a source and destination for each transition from one line to another" (branch.html, checked 2026-11-27). The docs do not mention short circuits, but it follows, and the measurement shows it: a short circuit inside one line is invisible. Measured on `if signed_in and not expired:` with the tests `(True, False)` and `(False, False)`:

```text
coverage.py --branch   src/session.py   4 stmts, 2 branches, 0 partial, 100%
Supercov 4.28.0        C1 covered: signed_in
                       C2 MISSING: not expired (never false)
```

The block is condensed from the two tools' output, not pasted. No test ever had `expired` true. With coverage.py only, split the condition over two lines or list the MC/DC cases by hand (`../criteria.md`).

- **Default parameters** are evaluated once, at definition time; no branch.
- **`x or default`** used as a value: Supercov treats a compound left operand as a decision (`supercov docs coverage-model`).
- **Exceptions:** an implicit raise (a `KeyError` from `d[k]`) is no branch for either tool. Test the error path explicitly.
- **Comprehensions and `match`:** Supercov names both as measured (<https://supercov.com/docs/supported-suites>, read 2026-11-27).

## Pitfalls

- coverage.py writes `.coverage` and pytest writes `.pytest_cache` into the project. Use `--data-file` outside the tree or delete them after the run; a trial run on 2026-11-27 left both behind.
- coverage.py's `sysmon` core (sys.monitoring): "In Python 3.12 and 3.13, it does not support branch coverage"; it is the default from Python 3.14 (<https://coverage.readthedocs.io/en/latest/config.html>, `[run] core`, read 2026-11-28).
- Supercov measures Python "in place through probes compiled at import"; source files stay unchanged (measured).
- Supercov ignores `# pragma: no cover` (measured, `../defensive-code.md`).

## Report

`python -m coverage report -m` (text), `coverage xml` (Cobertura, for `diff-cover`), `coverage html`. Supercov: queries in `../supercov.md`.
