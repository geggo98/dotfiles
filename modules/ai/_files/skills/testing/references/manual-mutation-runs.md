# Manual Mutation: Measured Runs

Read this when you want the evidence behind a fact in [manual-mutation.md](manual-mutation.md): the script's exit codes, the ownership of mutants, the steps without git, or the baseline on `HEAD`. The rules are in the `testing` skill, section "Mutations". Each run has a fixed label, its date and a letter in the order of the runs of that day, and describes the script it used by what that version did. This file does not store older versions of the script; the committed ones are in the git history of `modules/ai/_files/skills/testing/references/manual-mutation.md`, in the repository this skill is built from (the path above). The runs 2026-11-28 A to 2026-12-03 D used versions in which a failed revert check also ended with exit 3. Runs before 2026-12-04 quote the exit-4 messages of an earlier wording that mentioned a question to the user.

## Run 2026-12-04 A: the Exit-4 Messages Without a Question

Versions: zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest`, GNU `timeout` 9.11 as `gtimeout`, openrsync protocol version 29. The script and the block of "Without a Git Repository" differed from those of run H only in three texts about exit 4: the header comment, the `withheld` message of the script and the block's message after exit 4. Neither text mentions a question to the user any more. Extracted with the one-liners of "How to call it" and "Without a Git Repository": each exit 0, 67 and 24 lines, each byte-identical to its fenced block, `zsh -n` passed for both. Every directory lay in a scratch directory outside any real project, and `TMPDIR` pointed to a scratch directory as well.

The git repository held the committed `src/pricing.py` with `return 0 if total >= limit else 5`, an uncommitted edit to `README`, and the untracked `tests/test_ship.py` with `test_on_50_ships_free` and `test_off_49_pays`, passed with `MUTRUN_COPY=tests/test_ship.py`:

| Case | Result |
|---|---|
| `s/>= limit/>= limit + 1/`, both tests | `FAIL: test_on_50_ships_free`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED (check that the failure points at the mutated decision); revert proven: scratch diff empty, suite green, user tree unchanged`, exit 0 |
| `s/>= limit/>= limit - 1/`, only `test_on_50_ships_free` | `Ran 1 test`, `OK`, `SURVIVED; revert proven: scratch diff empty, suite green, user tree unchanged`, exit 1 |
| `s/>= limit/>= limit + 1/`, test command `zsh -c 'echo pass >> tests/__init__.py; …'`, which writes into a tracked file of the worktree | `FAIL: test_on_50_ships_free`, then `revert failed: scratch diff not empty; the mutant ran; no verdict, make no further mutant of this run and report this first`, exit 4 |

A comparison of `git status`, `git diff`, `HEAD` and the worktree list was the same before and after the three cases, and no worktree was left.

The block, with only its test command changed to `zsh -c "echo pass >> tests/__init__.py; python3 -m unittest tests.test_ship"`, run from the root of a project without git (`return 5 if total < limit else 0`, the same two tests): `FAIL: test_off_49_pays`, `revert failed: scratch diff not empty; the mutant ran; no verdict, make no further mutant of this run and report this first`, `mutant s/< limit/< limit - 1/: exit 4`, `exit 4: no further mutant; the rest get no verdict: not run after exit 4`; the second mutant did not start; `user tree unchanged`, block exit 4. The file list of the project was the same before and after.

## Run 2026-12-03 H: the Header Wording of Exit 3

Versions: those of run G. The script differed from that of run G only in its header, which now describes exit 3 as "setup or substitution failed before the mutated run". Extracted with the one-liner of "How to call it": exit 0, 67 lines, `zsh -n` passed. In a scratch repository with the committed `src/pricing.py` (`return 0 if total >= limit else 5`) and the untracked ON and OFF tests passed with `MUTRUN_COPY`: `s/>= limit/>= limit + 1/` gave `KILLED …; revert proven …`, exit 0; `s/limit/LIMIT/` gave `mutation must change exactly one line, got +2 -2 in src/pricing.py; …`, exit 3. No worktree was left, and `git status` showed only the untracked test.

## Run 2026-12-03 G: the Block's Exit Codes, the Empty Selection, a Mutant Killed Elsewhere

Versions: zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest`, Node 24.22.1 with `node --test`, GNU `timeout` 9.11 as `gtimeout`, openrsync (the `rsync` that macOS ships) protocol version 29. The script was the version whose header describes exit 2 as "the run before the mutation was red, or the mutated run's exit code is no kill"; extracted with the one-liner of "How to call it": exit 0, 67 lines, byte-identical to the fenced block, `zsh -n` passed. The block of "Without a Git Repository" was the version that ends with exit 4 after an exit 4 of a mutant or a changed checksum; extracted with its own one-liner: exit 0, 24 lines, byte-identical to the fenced block, `zsh -n` passed. Every directory lay in a scratch directory outside any real project, and `TMPDIR` pointed to a scratch directory as well. Before each case of the block, the script was extracted again.

The project without git held `src/pricing.py` with `return 5 if total < limit else 0`, `tests/test_ship.py` with `test_on_50_ships_free` and `test_off_49_pays`, and one file each in the six excluded directories:

| Case | Result |
|---|---|
| the block unchanged | `FAIL: test_off_49_pays`, `KILLED …`, `mutant s/< limit/< limit - 1/: exit 0`; `FAIL: test_on_50_ships_free`, `KILLED …`, `mutant s/< limit/< limit + 1/: exit 0`; `user tree unchanged`, block exit 0; `$TMPDIR` held only `mutcopy.zsh` afterwards |
| test command `zsh -c "echo pass >> tests/__init__.py; …"`, which writes into a tracked file of the worktree | `FAIL: test_off_49_pays`, then `revert failed: scratch diff not empty; the mutant ran; no verdict, run no further mutant until the user answers`, `mutant s/< limit/< limit - 1/: exit 4`, `exit 4: no further mutant until the user answers`; the second mutant did not start; `user tree unchanged`, block exit 4 |
| test command `zsh -c "touch $src/stray; …"`, which writes into the user's tree | both mutants `KILLED …`, exit 0; then `user tree changed: no verdict for any mutant of this block`, block exit 4; the file `stray` was in the project until it was removed by hand |
| a file without read permission in the project | `rsync` reported `Permission denied`, then `manual mutation not run: no git repository, copy failed: rsync exit 23`, block exit 1; `$TMPDIR` held `mutcopy.zsh` and `mutrun.zsh`, because the block does not remove the script after a failed copy |
| no `$TMPDIR/mutrun.zsh` | `extract the script first (How to call it)`, block exit 1 |

After every case, the file list of the project was the same as before (once `stray` was removed).

**Empty selection.** A git repository held the committed `src/ship.mjs` with `return total >= limit ? 0 : 5` and the committed ON test `tests/ship.test.mjs` (`shipping(50)` is 0):

| Case | Result |
|---|---|
| `node --test 'test/**/*.test.mjs'`, a wrong directory, run on its own | `ℹ tests 0`, `ℹ pass 0`, exit 0 |
| the same command as the test command of `s/>= limit/>= limit + 1/` | `SURVIVED; revert proven …`, exit 1: a false survivor |
| `node --test 'tests/**/*.test.mjs'`, run on its own | `ℹ tests 1`, `ℹ pass 1`, exit 0 |
| the same mutant with that command | `KILLED …`, exit 0 |

For comparison, `python3 -m unittest -k nomatch tests.test_ship` and `python3 -m unittest discover -s <empty directory>` each printed `Ran 0 tests`, `NO TESTS RAN` and exited 5, which the script reports as BROKEN, not as SURVIVED.

**A mutant killed elsewhere, traced, and all mutants run again.** A git repository held the committed `src/pricing.py` with `shipping` (`return 0 if total >= limit else 5`) and `invoice(total)`, which returns `total + shipping(total)`, the committed `tests/test_invoice.py` with `test_invoice_49` (`invoice(49)` is 54), an uncommitted edit to `README`, and the untracked `tests/test_ship.py` with `test_on_50_ships_free` as the only test of the set, passed with `MUTRUN_COPY=tests/test_ship.py`. For this run, the specification was taken to fix `invoice` as total plus shipping, so the value of `test_invoice_49` is fixed by the shipping rule and `test_invoice_49` counts as traced. Each new test command ran once on its own before its mutants:

| Step | Result |
|---|---|
| the set (`Ran 1 test`), all four mutants of `>=` | `>= limit + 1` and `>= limit + 10`: `FAIL: test_on_50_ships_free`, `KILLED …`, exit 0; `>= limit - 1` and `>= limit - 10`: `SURVIVED; revert proven …`, exit 1 |
| the complete coverage suite `python3 -m unittest discover -s tests -t .` (`Ran 2 tests`), both survivors | each `FAIL: test_invoice_49`, `AssertionError: 49 != 54`, `KILLED …`, exit 0: killed elsewhere |
| the final set, `tests.test_ship` and `tests.test_invoice` (`Ran 2 tests`), all four mutants again | `+ 1` and `+ 10`: `FAIL: test_on_50_ships_free`; `- 1` and `- 10`: `FAIL: test_invoice_49`; all four `KILLED …`, exit 0 |

The report for this decision: 4 of 4 killed; `test_invoice_49` in the set by tracing; the two outward mutants listed as `killed elsewhere by test_invoice_49`. A checksum over `git status`, `git diff`, `HEAD` and the worktree list was the same before and after, and no worktree was left.

## Run 2026-12-03 F: the Block Without Git per Mutant, the Baseline Template

Versions: zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest`, GNU `timeout` 9.11 as `gtimeout`, openrsync protocol version 29, Supercov through `+supercov`. The script was the version that printed `no verdict` after a failed revert check and described exit 2 as a "BROKEN run (before or after the mutation)"; extracted with the one-liner of "How to call it": exit 0, 67 lines, `zsh -n` passed. The block of "Without a Git Repository" was the version that ended with exit 1 on a changed checksum; extracted with its own one-liner to `$TMPDIR/mutcopy.zsh`: exit 0, 22 lines, byte-identical to the fenced block, `zsh -n` passed. `TMPDIR` pointed to a scratch directory. The project without git held `src/pricing.py` with `return 5 if total < limit else 0`, `tests/test_ship.py` with `test_on_50_ships_free` and `test_off_49_pays`, and one file each in the six excluded directories. Before each case after the first, the script was extracted again, because the block removes it.

| Case | Result |
|---|---|
| the block unchanged | `FAIL: test_off_49_pays`, `KILLED …`, `mutant s/< limit/< limit - 1/: exit 0`; `FAIL: test_on_50_ships_free`, `KILLED …`, `mutant s/< limit/< limit + 1/: exit 0`; `user tree unchanged`, exit 0; `$TMPDIR` held only `mutcopy.zsh` afterwards |
| test command `zsh -c "echo x >> tests/__init__.py; …"`, which breaks the import | `BROKEN: suite not green before the mutation`, `mutant s/< limit/< limit - 1/: exit 2`; the second mutant ran as well and gave the same, exit 2; `user tree unchanged`, exit 0 |
| test command `zsh -c "echo pass >> tests/__init__.py; …"`, which writes into a tracked file of the worktree | `FAIL: test_off_49_pays`, then `revert failed: scratch diff not empty; the mutant ran; no verdict, run no further mutant until the user answers`, `mutant s/< limit/< limit - 1/: exit 4`, `exit 4: no further mutant until the user answers`; the second mutant did not start; `user tree unchanged`, exit 0 |
| test command `zsh -c "touch $src/stray; …"`, which writes into the user's tree | both mutants `KILLED …`, exit 0; then `user tree CHANGED`, exit 1; the file `stray` was in the project until it was removed by hand |

After every case, the file list of the project was the same as before (once `stray` was removed), and `$TMPDIR` held only `mutcopy.zsh`.

The baseline command of `testing`, "Coverage", "Baseline on `HEAD`", step 1, in a repository whose committed test file held `test_on` and whose uncommitted change added `test_off`, with an ignored `.venv`: `gtimeout 60 zsh -c 'git worktree add --detach <dir> HEAD && ln -s $PWD/.venv <dir>/.venv && cd <dir> && +supercov -- .venv/bin/python -m unittest -q tests.test_ship'` gave `Ran 1 test`, `OK`, exit 0 after 0.44 s. `cd <dir> && +supercov runs latest` showed lines 100.00% (2/2), branches 50.00% (1/2), MC/DC 0.00% (0/1), tests total 1. `git worktree remove --force <dir>` gave exit 0; the worktree was gone, `.venv` intact and the user's `git status` unchanged (` M tests/test_ship.py`).

## Run 2026-12-03 E: Exit Codes 3 and 4, the Steps Without Git, the Baseline on `HEAD`

Versions: zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest`, GNU `timeout` 9.11 as `gtimeout`, Supercov through `+supercov`. The script was the version that printed `verdict withheld` after a failed revert check, extracted with the one-liner of "How to call it" (exit 0, 66 lines, `zsh -n` passed). Every directory lay in a scratch directory outside any real project, and `TMPDIR` pointed to a scratch directory as well.

The git repository held the committed `src/pricing.py` with `return 0 if total >= limit else 5`, an uncommitted edit to `README`, and the untracked test `tests/test_ship.py` with `test_on` (`shipping(50)` is 0) and `test_off` (`shipping(49)` is 5), passed with `MUTRUN_COPY`:

| Case | Result |
|---|---|
| `s/>= limit/> limit/`, both tests | `FAIL: test_on`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED …; revert proven: scratch diff empty, suite green, user tree unchanged`, exit 0 |
| `s/>= limit/>= limit - 1/`, only `test_on` | `SURVIVED; revert proven …`, exit 1 |
| `s/limit/LIMIT/` | `mutation must change exactly one line, got +2 -2 in src/pricing.py; …`, exit 3 |
| scratch directory `<repo>/mutdir` | `scratch dir inside the repository: …`, exit 3; no directory created |
| test command that appends to the tracked `README` in the worktree | `revert failed: scratch diff not empty; the mutant ran, verdict withheld`, exit 4 |
| test command that passes twice and then fails (marker files in the worktree) | `suite not green after the revert; the mutant ran, verdict withheld`, exit 4 |
| test command that creates a file in the user's tree by its absolute path | `user tree changed; the mutant ran, verdict withheld`, exit 4; the file was in the user's `git status` until it was removed by hand |

After every case except the last, a checksum over `git status`, `git diff`, `HEAD`, the worktree list and the test file was unchanged; after the last, it was unchanged once the stray file was removed. No worktree was left.

The block of "Without a Git Repository", extracted from `manual-mutation.md` (20 lines, `zsh -n` passed) and run with `zsh` from the root of a project without git (`return 5 if total < limit else 0`, an ON and an OFF test, one file each in the six excluded directories):

| Case | Result |
|---|---|
| no `$TMPDIR/mutrun.zsh` | `extract the script first (How to call it)`, exit 1; `$TMPDIR` stayed empty |
| a version that checked for twice the size, `TMPDIR` on an 8 MB HFS+ disk image, a 4 MB random file in the project | the check passed (7956 KiB free, 7880 KiB needed); `git commit` in the copy failed with `No space left on device`, and that version went on: both mutants ended with `worktree add failed …`, exit 3, and the block printed `user tree unchanged`, exit 0 |
| the block of this run, which checked for three times the size, on the same disk image | `manual mutation not run: no git repository, copy failed: 7944 KiB free in $TMPDIR, need 11820`, exit 1; the disk held only the script afterwards |
| a file without read permission in the project | `rsync` reported `Permission denied`, then `manual mutation not run: no git repository, copy failed: rsync exit 23`, exit 1; `$TMPDIR` held only the script afterwards |
| the block of this run, enough space | `FAIL: test_off_49_pays`, `KILLED …`; `FAIL: test_on_50_ships_free`, `KILLED …`; `user tree unchanged`, exit 0; `$TMPDIR` held only the script afterwards |

The file list of the project was the same before and after all cases. Not measured: a failed `git commit` in the copy with the block of this run, the branch `copy failed: git commit in the copy`.

The baseline command of `testing`, "Coverage", "Baseline on `HEAD`", step 1, in a repository whose committed test file held `test_on` and whose uncommitted change added `test_off`, with an ignored `.venv`:

| Case | Result |
|---|---|
| `gtimeout 60 zsh -c 'git worktree add --quiet --detach <dir> HEAD && ln -s $PWD/.venv <dir>/.venv && cd <dir> && +supercov -- .venv/bin/python -m unittest -q tests.test_ship'` | `Ran 1 test`, `OK`, exit 0 after 0.5 s; `+supercov runs latest` in `<dir>` showed lines 100.00 % (2/2), branches 50.00 % (1/2), MC/DC 0.00 % (0/1), tests total 1; then `git worktree remove --force <dir>`, exit 0, worktree gone, `.venv` intact |
| the same with `sleep 120 &&` before the suite command | exit 124 after 60 s, no `sleep` left; the worktree was still listed; `git worktree remove --force <dir>`, exit 0, worktree and directory gone, `.venv` intact, the user's `git status` unchanged |

## Runs 2026-11-28 A to 2026-12-03 D

The scratch repositories below lie outside any real project. Unless a run says otherwise, each holds the committed `src/pricing.py` with `def shipping(total, limit=50):` and `return 0 if total >= limit else 5`, an uncommitted edit to `README`, and the untracked new test `tests/test_ship.py` with an ON test (`shipping(50)` is 0, message "50 EUR must ship free") and an OFF test (`shipping(49)` is 5, message "49 EUR must pay 5 EUR shipping").

Run 2026-12-03 A, with the script as it was copied from `manual-mutation.md` for that run (zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest -q`), `MUTRUN_COPY=tests/test_ship.py` unless a case says otherwise. After every case, a checksum over `git status`, `git diff`, `HEAD`, the worktree list and the new test was unchanged, and no worktree was left:

| Case | Result |
|---|---|
| `s/limit/LIMIT/`, which matches two lines of `src/pricing.py` | `mutation must change exactly one line, got +2 -2 in src/pricing.py; anchor the substitution to unique text`, exit 3 |
| `s/^(\s+return)/    pass\n$1/`, an inserted line | `mutation must change exactly one line, got +1 -0 in src/pricing.py; …`, exit 3 |
| `<file>` given as `pricing.py`, run from `src/` | `file not found in the worktree: pricing.py (the path is relative to the repository root)`, exit 3 |
| `s/>= limit/> limit/` | `AssertionError: 5 != 0 : 50 EUR must ship free`, then `KILLED (check that the failure points at the mutated decision); revert proven: scratch diff empty, suite green, user tree unchanged`, exit 0 |
| outward step `s/>= limit/>= limit - 1/`, only the ON test | `SURVIVED; revert proven …`, exit 1 |
| the same mutant, ON and OFF test | `AssertionError: 0 != 5 : 49 EUR must pay 5 EUR shipping`, `KILLED …`, exit 0 |
| the kill case without `MUTRUN_COPY` | `BROKEN: suite not green before the mutation`, exit 2 |
| scratch directory `<repo>/mutdir`, inside the repository | `scratch dir inside the repository: …/repo/mutdir; give a new path outside …/repo`, exit 3; no directory created |
| runner that exits 101 on a failing test, default `MUTRUN_KILL_EXIT` | `BROKEN: test exit 101 is no kill (MUTRUN_KILL_EXIT: 1); revert proven …`, exit 2 |
| the same runner, `MUTRUN_KILL_EXIT=101` | `KILLED …`, exit 0 |

Run 2026-12-03 B used the versions and the script of run A, and `python3 -m unittest` without `-q`. In the scratch repository described above: `s/>= limit/> limit/` with both tests gave `FAIL: test_on`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED …`, exit 0; the outward step `s/>= limit/>= limit - 1/` with only `tests.test_ship.Ship.test_on` gave `SURVIVED; revert proven …`, exit 1. The checksum over `git status`, `git diff`, `HEAD`, the worktree list and the new test was the same before and after.

Run B also tested a project without git (section "Without a Git Repository") and all four mutants of a `<` boundary. The project held `src/pricing.py` with `def shipping(total, limit=50):` and `return 5 if total < limit else 0`, the test `tests/test_ship.py` with an ON test `test_on_50_ships_free` (`shipping(50)` is 0, message "50 EUR must ship free") and an OFF test `test_off_49_pays` (`shipping(49)` is 5, message "49 EUR must pay 5 EUR shipping"), and a `build/` directory. The copy was made with the commands of that section as they were then (openrsync, protocol version 29), without `build/`. A checksum over every file of the original project was the same before and after all cases, and no worktree was left:

| Case | Result |
|---|---|
| the script run in the project itself, without git | git's `not a git repository` message (printed in German here), exit 3 |
| in the copy, inward one step `s/< limit/< limit - 1/` | `FAIL: test_off_49_pays`, `AssertionError: 0 != 5 : 49 EUR must pay 5 EUR shipping`, `KILLED …; revert proven: scratch diff empty, suite green, user tree unchanged`, exit 0 |
| outward one step `s/< limit/< limit + 1/` | `FAIL: test_on_50_ships_free`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED …`, exit 0 |
| inward 10 steps `s/< limit/< limit - 10/` | `FAIL: test_off_49_pays`, `KILLED …`, exit 0 |
| outward 10 steps `s/< limit/< limit + 10/` | `FAIL: test_on_50_ships_free`, `KILLED …`, exit 0 |
| operator swap `s/< limit/<= limit/`, run only to check that it equals the outward one-step mutant | `FAIL: test_on_50_ships_free`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED …`, exit 0 |

So the OFF test killed both inward mutants and the ON test both outward ones, as "Which mutant belongs to which test" predicts.

Run 2026-12-03 C used the versions of run A and the script extracted with the one-liner of "How to call it" (exit 0, 64 lines, byte-identical to the fenced block; `zsh -n` passed). In the scratch repository described above, `s/>= limit/> limit/` and the header example `s/>= limit/>= limit + 1/`, each with both tests, gave `FAIL: test_on`, `AssertionError: 5 != 0 : 50 EUR must ship free`, `KILLED …`, exit 0.

Run C also tested the four mutants of `!=` in a second scratch repository: committed `src/pricing.py` with `def shipping(total, limit=50):` and `return 5 if total != limit else 0`, an uncommitted edit to `README`, and the untracked test `tests/test_ship.py` with `test_on_50` (`shipping(50)` is 0), `test_off_49` (`shipping(49)` is 5) and `test_off_51` (`shipping(51)` is 5), passed with `MUTRUN_COPY`. Each mutant ran once with all three tests and once with each test alone:

| Mutant | All three tests | `test_on_50` alone | `test_off_49` alone | `test_off_51` alone |
|---|---|---|---|---|
| `s/!= limit/!= limit + 1/` | `test_on_50` and `test_off_51` fail, `KILLED …`, exit 0 | KILLED, exit 0 | SURVIVED, exit 1 | KILLED, exit 0 |
| `s/!= limit/!= limit - 1/` | `test_on_50` and `test_off_49` fail, KILLED, exit 0 | KILLED, exit 0 | KILLED, exit 0 | SURVIVED, exit 1 |
| `s/!= limit/< limit/` | `FAIL: test_off_51`, `AssertionError: 0 != 5 : 51 EUR must pay 5 EUR shipping`, KILLED, exit 0 | SURVIVED, exit 1 | SURVIVED, exit 1 | KILLED, exit 0 |
| `s/!= limit/> limit/` | `FAIL: test_off_49`, KILLED, exit 0 | SURVIVED, exit 1 | KILLED, exit 0 | SURVIVED, exit 1 |

So the ON test kills both one-step mutants, the OFF test at `limit + 1` the swap to `<`, and the OFF test at `limit - 1` the swap to `>`, as "Which mutant belongs to which test" predicts; each OFF test also kills the one-step mutant on its own side. In both repositories, the checksum over `git status`, `git diff`, `HEAD`, the worktree list and the new test was the same before and after all cases, and no worktree was left.

Run C also tested the steps of "Without a Git Repository" (`manual-mutation.md`) on a project without git: `src/pricing.py` with `return 5 if total < limit else 0`, the test file of the no-git part of run B, and one file each in `build/`, `target/`, `dist/`, `src/__pycache__/`, `.pytest_cache/` and `.gradle/`. The code block of that section, in a version with the fixed copy directory `$TMPDIR/proj-copy` and one mutant, extracted from this file and run unchanged from the project root with `TMPDIR` pointing to a scratch directory (GNU `sort` 9.11, openrsync protocol version 29, `/usr/bin/shasum`), gave `FAIL: test_off_49_pays`, `AssertionError: 0 != 5 : 49 EUR must pay 5 EUR shipping`, `KILLED …; revert proven …`, then `user tree unchanged`, exit 0, and removed the copy. The `rsync` line of the copy step (step 3 of `manual-mutation.md`, "Without a Git Repository", as numbered at the time of run G), run on its own, copied only `src/__init__.py`, `src/pricing.py`, `tests/__init__.py` and `tests/test_ship.py`; all six excluded directories were left out. macOS's `/usr/bin/sort -z` (2.3-Apple) gave the same checksum as GNU `sort`. A file written into the project after step 1 made step 6 print `user tree CHANGED`; after the file was removed, `user tree unchanged`.

Run 2026-12-03 D tested the copy made with `mktemp`, one scratch directory per mutant, the `<=` direction and the check for a mutant killed elsewhere, with the versions of run A. The script, extracted with the one-liner of "How to call it", gave exit 0, 64 lines, byte-identical to the fenced block, and passed `zsh -n`. Each case ran in a new scratch directory outside any real project, with `TMPDIR` pointing to a scratch directory:

| Case | Result |
|---|---|
| committed `return 5 if total <= limit else 0`, untracked ON test `shipping(50)` is 5 and OFF test `shipping(51)` is 0, inward one step `s/<= limit/<= limit - 1/` | `FAIL: test_on_50_pays`, `AssertionError: 0 != 5 : 50 EUR must pay 5 EUR shipping`, `KILLED …`, exit 0 |
| outward one step `s/<= limit/<= limit + 1/` | `FAIL: test_off_51_ships_free`, `AssertionError: 5 != 0 : 51 EUR must ship free`, `KILLED …`, exit 0 |
| inward 10 steps `s/<= limit/<= limit - 10/` | `FAIL: test_on_50_pays`, `KILLED …`, exit 0 |
| outward 10 steps `s/<= limit/<= limit + 10/` | `FAIL: test_off_51_ships_free`, `KILLED …`, exit 0 |
| inward one step, only the OFF test | `SURVIVED; revert proven …`, exit 1 |
| committed `return 0 if total >= limit else 5` and `invoice(total)`, which adds the shipping, with the committed test `test_invoice_49` (`invoice(49)` is 54, outside the set because it was not traced to the requirement); the untracked ON test `shipping(50)` is 0 as the only test of the decision; `s/>= limit/>= limit - 1/` | `SURVIVED; revert proven …`, exit 1 |
| the same mutant with the complete suite `python3 -m unittest discover -s tests -t .` | `FAIL: test_invoice_49`, `AssertionError: 49 != 54`, `Ran 2 tests`, `KILLED …`, exit 0: killed elsewhere |
| a project without git (`return 5 if total < limit else 0`, ON and OFF test, one file each in the six excluded directories), the block of "Without a Git Repository" extracted from this file and run unchanged from the project root | for `s/< limit/< limit - 1/`, `FAIL: test_off_49_pays`, `KILLED …`; for `s/< limit/< limit + 1/`, `FAIL: test_on_50_ships_free`, `KILLED …`; then `user tree unchanged`, exit 0; afterwards `$TMPDIR` held only the script: the copy, its checksum file and both scratch worktrees were gone |

So the ON test owns the inward mutants of `<=` and the OFF test the outward ones, as "Which mutant belongs to which test" predicts. In both git repositories, the checksum over `git status`, `git diff`, `HEAD`, the worktree list and the new test was the same before and after all cases, and no worktree was left; the file list of the project without git was the same as well.

Run 2026-12-02 B, with a version without the one-line and file checks (zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest -q`), in the scratch repository described above. Two fake runners stood in for a runner with another exit code: each runs the unittest command and, when a test fails, exits 101 or 2. After every case, `git status`, `git diff`, `HEAD`, the worktree list and the checksum of the new test were unchanged:

| Case | Result |
|---|---|
| scratch directory `<repo>/mutdir`, inside the repository | `scratch dir inside the repository: …/repo/mutdir; give a new path outside …/repo`, exit 3; no directory created |
| scratch directory `..`, run from `src/` (the repository root itself) | the same message, exit 3 |
| `MUTRUN_COPY=tests/test_ship.py`, `s/>= limit/> limit/` | `AssertionError: 5 != 0 : 50 EUR must ship free`, then `KILLED (check that the failure points at the mutated decision); revert proven …`, exit 0 |
| outward step `s/>= limit/>= limit - 1/`, only the ON test | `SURVIVED; revert proven …`, exit 1 |
| the first case without `MUTRUN_COPY` | `BROKEN: suite not green before the mutation`, exit 2 |
| runner that exits 101, default `MUTRUN_KILL_EXIT` | `BROKEN: test exit 101 is no kill (MUTRUN_KILL_EXIT: 1); revert proven …`, exit 2 |
| runner that exits 101, `MUTRUN_KILL_EXIT=101` | `KILLED (check that the failure points at the mutated decision); revert proven …`, exit 0 |
| runner that exits 2, `MUTRUN_KILL_EXIT=101` | `BROKEN: test exit 2 is no kill (MUTRUN_KILL_EXIT: 101); revert proven …`, exit 2 |
| runner that exits 101, `MUTRUN_KILL_EXIT="1 101"` | `KILLED …`, exit 0 |
| hang (`while True: pass` before the `return`), `MUTRUN_TIMEOUT=3` | `KILLED by timeout; revert proven …`, exit 0 after 3.6 s |
| a substitution that broke the syntax (the `while` on the same line as the `return`) | `SyntaxError: invalid syntax`, then `KILLED (check that the failure points at the mutated decision) …`, exit 0: a false kill, which only reading the failure reveals |

Run 2026-12-02 A, with a version without the scratch-directory check and without `MUTRUN_KILL_EXIT` (zsh 5.9.1, git 2.54.0, Python 3.13.17 with `python3 -m unittest -q`), in the scratch repository described above. After every case, `git status`, the index, `HEAD`, the log, the worktree list and the checksum of the new test were unchanged:

| Case | Result |
|---|---|
| `MUTRUN_COPY=tests/test_ship.py`, `s/>= limit/> limit/` | `AssertionError: 5 != 0 : 50 EUR must ship free`, then `KILLED …; revert proven …`, exit 0 |
| the same without `MUTRUN_COPY` | `BROKEN: suite not green before the mutation`, exit 2 |
| outward step `s/>= limit/>= limit - 1/`, only the ON test (`tests.test_ship.Ship.test_on`) | `SURVIVED; revert proven …`, exit 1 |
| the same mutant, ON and OFF test | `AssertionError: 0 != 5 : 49 EUR must pay 5 EUR shipping`, `KILLED …`, exit 0 |
| an uncommitted deletion of `docs/old.txt` in the user's tree, then the first case | `KILLED …`, exit 0; the deletion was still in `git status` |
| `MUTRUN_COPY` names the deleted `docs/old.txt` | `MUTRUN_COPY: no such file: docs/old.txt`, exit 3 |
| a `pre-commit` hook that exits 1 and a `post-commit` hook in the repository | `KILLED …`, exit 0; neither hook ran; `git log --all` showed no `mutrun` commit |

Run 2026-11-28 A, with a version without `MUTRUN_COPY` (zsh, git 2.54.0, git-lfs 3.8.1, Python 3.13 with `python3 -m unittest -q`, because pytest was not installed), in a scratch repository whose `src/pricing.py` carried an uncommitted user edit. After every case the user's edit, `git status` and the worktree list were unchanged:

| Case | Result |
|---|---|
| scratch path already exists | `worktree add failed: nothing mutated, user tree untouched`, exit 3 |
| survivor (`s/"EUR %d"/"EUR %x"/`, untested) | `SURVIVED; revert proven …`, exit 1 |
| killed (`s/>= limit/> limit/`) | `AssertionError: 5 != 0 : 50 EUR must ship free …`, then `KILLED …; revert proven …`, exit 0 |
| hang, `MUTRUN_TIMEOUT=3` | `KILLED by timeout; revert proven …`, exit 0 |
| SIGINT to the process group during the hang | `interrupted`, exit 130 at once, worktree removed |
| test command `python3 -m pytest` without pytest | `BROKEN: suite not green before the mutation`, exit 2 |
| git-lfs repository with a missing object | plain `git worktree add` failed (`smudge filter lfs failed`); the script: `KILLED …`, exit 0 |
| TypeScript clone, Vitest, `MUTRUN_LINK=web/node_modules` | `KILLED …`, exit 0; the linked `node_modules` survived the removal |

The script looks up `gtimeout` or `timeout` once, before the worktree add. Run 2026-11-28 B checked this (zsh, git 2.54.0, Python 3 with `zsh -c 'cd src && python3 -m unittest -q'`), with the same user edit: killed, exit 0; survivor, exit 1; scratch path already exists, exit 3; SIGINT to the process group of a hanging mutant (`s/n -= 2/n -= 3/` in a loop over `n` that was added to the scratch repository for this run and that the mutant made endless; the loop's condition was not recorded), `interrupted`, exit 130 after 4 s, worktree removed; a PATH with only GNU coreutils `timeout` 9.11 and no `gtimeout`, killed, exit 0; a PATH with neither, `need GNU timeout (gtimeout or timeout) on PATH`, exit 3, no worktree created. The user's edit, `git status` and the worktree list stayed unchanged in every case.
