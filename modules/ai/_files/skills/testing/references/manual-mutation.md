# Manual Mutation, Safely

Read this when you mutate code by hand to see a test fail: no mutation tool runs for the language, or you check one new test against the decision it covers. The rule is in the `testing` skill, section "Mutations"; triage of the result: [mutation.md](mutation.md).

Make the mutation in a new scratch worktree, never in the working tree that holds the user's changes. The script below touches files only inside that worktree. It stops before any mutation if the worktree cannot be created, removes the worktree through a trap installed before the add (also on an error or Ctrl-C), classifies the test command's exit code, and proves the revert: the scratch diff is empty, the suite is green again, and the user's `git status` and `git diff` are the same as at the start.

```zsh
#!/bin/zsh
# usage: mutrun.zsh <new-scratch-dir> <file> <perl-subst> -- <test command ...>
#   e.g. mutrun.zsh $TMPDIR/mut1 src/pricing.py 's/>= limit/> limit/' -- python3 -m pytest -q -p no:cacheprovider
# Run in the repository. Mutates committed code only, and only inside the new worktree.
# exit: 0 KILLED, 1 SURVIVED, 2 BROKEN run, 3 setup or revert failed, 130/143 interrupted
scratch=${1:A} file=$2 subst=$3
[[ $# -ge 5 && $4 == -- ]] || { print -u2 "usage: see header"; exit 3 }
shift 4; test_cmd=("$@")
to=${commands[gtimeout]:-${commands[timeout]}}  # GNU timeout: gtimeout on macOS with prefixed coreutils, timeout on Linux
[[ -n $to ]] || { print -u2 "need GNU timeout (gtimeout or timeout) on PATH"; exit 3 }
top=$(git rev-parse --show-toplevel) || exit 3
before=$(git -C $top status --porcelain=v1; git -C $top diff)  # the user's own changes, to compare at the end
made=
cleanup() { [[ -n $made ]] && { git -C $scratch checkout --quiet -- $file; git -C $top worktree remove --force $scratch } }
trap cleanup EXIT                       # installed first: revert and remove even on error
TRAPINT()  { print -u2 "interrupted"; exit 130 }
TRAPTERM() { print -u2 "terminated";  exit 143 }
# GIT_LFS_SKIP_SMUDGE=1: a failed LFS download must not abort the add (no effect without git-lfs).
GIT_LFS_SKIP_SMUDGE=1 git worktree add --quiet --detach $scratch HEAD ||
  { print -u2 "worktree add failed: nothing mutated, user tree untouched"; exit 3 }
made=1
[[ $(git -C $scratch rev-parse --show-toplevel) == $scratch && $scratch != $top ]] ||
  { print -u2 "not a separate worktree: $scratch"; exit 3 }
for d in ${=MUTRUN_LINK}; do ln -s $top/$d $scratch/$d || exit 3; done  # e.g. MUTRUN_LINK=web/node_modules
run() { (cd $scratch && $to --foreground ${MUTRUN_TIMEOUT:-300} "${test_cmd[@]}") }  # bound every run: a mutated loop can hang
unpyc() { find $scratch -name __pycache__ -prune -exec rm -rf {} + }  # stale bytecode outlives a revert

run >/dev/null 2>&1 || { print -u2 "BROKEN: suite not green before the mutation"; exit 2 }
perl -pi -e $subst $scratch/$file
git -C $scratch diff --quiet -- $file && { print -u2 "mutation did not apply: $subst"; exit 3 }
unpyc; run; rc=$?
case $rc in
  0)   verdict=SURVIVED code=1 ;;
  1)   verdict="KILLED (check that the failure points at the mutated decision)" code=0 ;;
  124) verdict="KILLED by timeout" code=0 ;;
  *)   verdict="BROKEN: test exit $rc is no kill (usage, collection or internal error)" code=2 ;;
esac
git -C $scratch checkout --quiet -- $file; unpyc
git -C $scratch diff --exit-code >/dev/null || { print -u2 "revert failed"; exit 3 }
run >/dev/null 2>&1 || { print -u2 "suite not green after the revert"; exit 3 }
[[ $(git -C $top status --porcelain=v1; git -C $top diff) == $before ]] ||
  { print -u2 "user tree changed"; exit 3 }
print "$verdict; revert proven: scratch diff empty, suite green, user tree unchanged"
exit $code
```

Run on 2026-11-28 (zsh, git 2.54.0, git-lfs 3.8.1, Python 3.13 with `python3 -m unittest -q`, because pytest was not installed) in a scratch repository whose `src/pricing.py` carried an uncommitted user edit. After every case the user's edit, `git status` and the worktree list were unchanged:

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

After the change to resolve `gtimeout` or `timeout` once, the script ran again on 2026-11-28 (zsh, git 2.54.0, Python 3 with `zsh -c 'cd src && python3 -m unittest -q'`), with the same user edit: killed, exit 0; survivor, exit 1; scratch path already exists, exit 3; SIGINT to the process group of a hanging mutant (`s/n -= 2/n -= 3/`), `interrupted`, exit 130 after 4 s, worktree removed; a PATH with only GNU coreutils `timeout` 9.11 and no `gtimeout`, killed, exit 0; a PATH with neither, `need GNU timeout (gtimeout or timeout) on PATH`, exit 3, no worktree created. The user's edit, `git status` and the worktree list stayed unchanged in every case.

- **If `git worktree add` fails, stop.** Never mutate or run `git checkout --` in the user's tree. Origin: a reproduction of the earlier version of this script on 2026-11-28: after a failed add, its `cd` failed, it mutated and reverted in the user's tree, discarded an uncommitted edit, and still printed "revert proven". Rationale: `git checkout -- <file>` restores the committed version, so in the user's tree it deletes the user's work.
- **Classify the exit code.** pytest: 0 passed, 1 tests failed, 2 interrupted, 3 internal error, 4 usage error, 5 no tests collected (<https://docs.pytest.org/en/stable/reference/exit-codes.html>, read 2026-11-28). Only 1 can be a kill, and only when the failing assertion is at the mutated decision. unittest returns 1 for failures and errors alike, so read the traceback. Do not wrap the must-fail step in `set -e`: it exits before the classification. The green run before the mutation turns a broken environment into BROKEN instead of a false kill.
- **GNU `timeout --foreground`.** The script takes `gtimeout` (GNU coreutils installed with the `g` prefix, as on macOS here) or else `timeout` (Linux), and stops before the worktree add if neither is on PATH. Without `--foreground`, GNU `timeout` runs the command in its own process group, so Ctrl-C does not reach the test: in the run above the script then waited for the full timeout. With `--foreground`, "any children of command will not be timed out" (<https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html>, read 2026-11-28), so a test runner that forks workers needs its own timeout as well.
- **git-lfs.** `GIT_LFS_SKIP_SMUDGE=1` leaves LFS files as pointer files in the worktree. A test that reads such a file fails in the green run before the mutation (BROKEN), not as a false kill.
- **JavaScript and TypeScript.** A new worktree has no ignored directories, so `node_modules` is missing. `MUTRUN_LINK` symlinks it from the user's tree; `git worktree remove --force` removes the link, not its target (checked above). Run the test command from the package directory, for example `zsh -c 'cd web && node_modules/.bin/vitest run <test file>'`.
- **Delete `__pycache__` after a revert in Python.** Origin: measured 2026-11-27 while writing the skill `coverage-closure`: a mutation of the same size, reverted within one second, stayed in the bytecode cache, which compares size and whole-second modification time, and the suite stayed red. Limit: other languages recompile from source; Python run with `PYTHONDONTWRITEBYTECODE=1` writes no cache.
- **`git worktree add … HEAD` copies only committed code.** To mutate uncommitted code, ask the user to commit first. Copying the files into the worktree makes its `git diff` non-empty before the mutation, so the revert check above no longer holds.
