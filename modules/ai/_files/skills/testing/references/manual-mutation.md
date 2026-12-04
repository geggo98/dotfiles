# Manual Mutation, Safely

Read this when you mutate code by hand to see a test fail: for every new or changed test, against the decision it covers. The rules (the tests of a decision, which mutants must be killed, a red test) are in the `testing` skill, section "Mutations"; the report lines and their order are in [report-lines.md](report-lines.md); this file holds the examples and the procedure. Triage of the result: [mutation.md](mutation.md). The runs that measured the facts below: [manual-mutation-runs.md](manual-mutation-runs.md).

## Choosing the Mutant

Put one fault at a time into the decision, aimed at the domain cases (`testing`, "Mutations"). Examples of a domain case: "orders of 50 EUR or more ship free", "every order gets an audit entry". The mutant of a domain case without a boundary removes a call the domain needs (the tax, the audit entry, the notification) or returns early. A boolean operand that is itself a domain case, such as `!customer.isTrusted()` in `qty > limit && !customer.isTrusted()`, gets one mutant: its negation (`qty > limit && customer.isTrusted()`). "`total >= limit` ships free, otherwise 5 EUR" has only the two sides of one boundary as domain cases, so it gets the four boundary mutants and no more. Do not pick random operators: a mutant far from any domain case says little about the test.

**An ordered boundary** (`<`, `<=`, `>`, `>=`) moves **inward** when the range of inputs for which the decision is true shrinks, and **outward** when that range grows. The table shows `>=` and `<`; for `<=`, inward is `- step` (`total <= limit - 1`), and for `>`, inward is `+ step` (`total > limit + 1`):

| Mutant | Example for "`total >= limit` ships free" | Example for "`total < limit` pays shipping" | Shows that the tests see |
|---|---|---|---|
| one smallest step inward | `total >= limit + 1` | `total < limit - 1` | a true range that shrank by one step |
| one smallest step outward | `total >= limit - 1` | `total < limit + 1` | a true range that grew by one step |
| several smallest steps inward, for example 10 | `total >= limit + 10` | `total < limit - 10` | a larger shift inward, which a killed one-step mutant does not rule out |
| several smallest steps outward, for example 10 | `total >= limit - 10` | `total < limit + 10` | a larger shift outward, likewise |

Skip the operator swap (`>=` against `>`, `<` against `<=`): it gives the same decision as one of the one-step mutants, because every type here has a smallest step. For `>=` and `<=`, the swap is the inward one-step mutant (`total > limit` is `total >= limit + 1`); for `>` and `<`, it is the outward one (`total <= limit` is `total < limit + 1`; measured, [manual-mutation-runs.md](manual-mutation-runs.md)). This holds for integers, for floating point with one ulp as the step, and for dates and times with the resolution of the type as the step.

The smallest step and how to find the type: `testing`, "Sharp Boundary Conditions". The examples write `limit + 1` and `limit + 10` for integers; for other types, they mean one and 10 smallest steps of the type, not the literal `limit + 10`.

**Equality on an ordered type** (`==`, `!=` on numbers, dates and times): "inward" and "outward" have no meaning there, because the decision is true at one point (`==`) or everywhere except one point (`!=`). For `total == limit`, make `total == limit + 1`, `total == limit - 1`, and the swaps to `total <= limit` and `total >= limit`. For `total != limit`, make `total != limit + 1`, `total != limit - 1`, and the swaps to `total < limit` and `total > limit`. **Equality on any other type** (an enum, a string, a boolean, an identifier, or a number that the specification uses as a code or tag, such as `kind == 2`; `testing`, "Mutations"): `status == PAID` becomes `status == REFUNDED` when a test of the decision uses `REFUNDED` as its negative case; without such a test, any other legal value.

**Which mutant belongs to which test.** A test owns a mutant when, for the test's input, the mutant changes what the test asserts: the decision's outcome or a domain effect such as a call (`testing`, "Mutations"). With the limit 50, each test below asserts the shipping fee, so it owns the mutants that change the outcome for its input:

- At "`total >= limit` ships free", the ON test (`shipping(50)` is 0) owns the inward mutants `total >= limit + 1` and `total >= limit + 10`, under which 50 pays. The OFF test (`shipping(49)` is 5) owns the outward mutants `total >= limit - 1` and `total >= limit - 10`, under which 49 ships free.
- At "`total < limit` pays shipping", the ON test (`shipping(50)` is 0) owns the outward mutants `total < limit + 1` and `total < limit + 10`, under which 50 pays. The OFF test (`shipping(49)` is 5) owns the inward mutants `total < limit - 1` and `total < limit - 10`, under which 49 ships free.
- One test alone therefore cannot kill all four mutants of an ordered boundary; the ON and OFF tests together can (measured with all four mutants of `<`, `<=` and `>=`).
- At `total == limit`, the ON test (50) owns `total == limit + 1` and `total == limit - 1`, under which 50 makes the decision false. The OFF test at `limit - 1` (49) also owns `total == limit - 1`, under which 49 makes it true, and owns the swap to `<=`; the OFF test at `limit + 1` (51) also owns `total == limit + 1` and owns the swap to `>=`.
- At `total != limit` (true everywhere except at the limit), the ON test owns `total != limit + 1` and `total != limit - 1`, under which the limit itself makes the decision true. The OFF test at `limit + 1` also owns `total != limit + 1`, under which 51 makes it false, and owns the swap to `total < limit`, which turns false above the limit. The OFF test at `limit - 1` also owns `total != limit - 1` and owns the swap to `total > limit`, which turns false below the limit (measured).
- In `qty > limit && !customer.isTrusted()`, a test with `qty` 5, `limit` 10 and an untrusted customer owns no mutant of the trust operand: under its negation, `qty > limit` is still false, so the outcome does not change. A test with `qty` 11 owns it.
- A test whose input no boundary mutant crosses, such as a test with the input 500 at "`total >= limit` ships free", owns the mutant of its domain case if that mutant changes what it asserts, else none; a test that owns no mutant needs no red run of its own (`testing`, "Gate", item 1).

A mutant that the tests of the decision do not kill: `testing`, "Mutations", "Which mutants must be killed".

Origin: the skill owner's request of 2026-12-02; the directions, the equality mutants, the negation, the negative-case value and the ownership by outcome: decisions of 2026-12-02 and 2026-12-03 after cold reviews (skill `technical-writing`, `references/cold-review.en.md`) of the skills `testing`, `coverage` and `coverage-closure`; the reviews are not stored. Rationale: a tool's boundary mutator moves a boundary by one step only, and a branch test can pass with values far from the boundary; mutants chosen from the domain cases check exactly the conditions the specification fixes. Limits: a killed mutant shows that the test sees that fault, not that the suite is complete ([adequacy-limits.md](adequacy-limits.md)).

## Running It Safely

Make the mutation in a new scratch worktree, never in the working tree that holds the user's changes. The script below touches files only inside that worktree. It stops before any mutation if the scratch directory lies inside the repository, the worktree cannot be created or `<file>` is missing there, and before the mutated run if the substitution did not change exactly one line. A trap installed before `git worktree add` removes the worktree, also on an error or Ctrl-C. The script classifies the test command's exit code and proves the revert: the scratch diff is empty, the test command is green again, and the user's `git status` and `git diff` are the same as at the start. The check sees changed tracked files and, in the user's tree, new files that git does not ignore; it misses a new untracked file in the worktree and every ignored file. Its header lists its exit codes; their reasons in the report: [report-lines.md](report-lines.md); when to stop: `testing`, "Mutations", "How to Run and Report". Where the script's messages say "suite", they mean the test command. The script needs a git repository; without one, mutate a copy (section "Without a Git Repository"), and never mutate in the user's tree.

How to call it:

- Save the script to a file outside the repository, for example `$TMPDIR/mutrun.zsh`. This command copies it from this file, from the line `#!/bin/zsh` to the closing fence; `<skill>` is the directory of the skill `testing`:
  `perl -ne '$in = 1 if m{^#!/bin/zsh$}; exit if $in && /^\x60{3}$/; print if $in' <skill>/references/manual-mutation.md > $TMPDIR/mutrun.zsh`
- Find the tests that reach the decision with per-test coverage: after a run of the complete coverage suite under `+supercov --` (the coverage wrapper, skill `coverage`, `references/supercov.md`), `+supercov runs latest line <file>:<line>` lists the tests that reach that line. Without Supercov, search the tests that call the unit. Which of them belong to the set: `testing`, "Mutations", "Which Tests and Which Mutants".
- If every mutant of a decision survives, run the test command once on its own in a scratch worktree and check that its count of tests is above 0 (`testing`, "Gate", item 3). A runner that exits 0 on an empty selection gives a false SURVIVED verdict for every mutant.
- Run `zsh <script> <new-scratch-dir> <file> <perl-subst> -- <test command>` from anywhere in the repository. `<file>` is relative to the repository root.
- **The substitution must match exactly one place in `<file>`; anchor it to text that occurs once.** `perl -pi` changes every matching line. The script stops with exit 3 if the mutation changed more than one line, or if it added or removed a line instead of changing one. A mutation that only inserts a line is not a case for this script.
- `<new-scratch-dir>` is a path outside the repository that does not exist yet, for example `$TMPDIR/mut1`. One call makes one mutant; for several mutants, call the script several times, each time with a new directory.
- **The test command is the raw runner command, never wrapped in `+supercov --`, and runs exactly the tests of the decision** (`testing`, "Mutations"), except in the two checks after a verdict below. The script needs a green run before the mutation and reports BROKEN otherwise.
- The test command runs at the root of the scratch worktree. For a package in a subdirectory, wrap it: `zsh -c 'cd web && node_modules/.bin/vitest run <test file>'`.
- `MUTRUN_LINK` takes space-separated directories, relative to the repository root, that the worktree lacks because git ignores them, such as `web/node_modules` or `.venv`. The script symlinks each one from the user's tree into the worktree; removing the worktree removes the link, not its target.
- `MUTRUN_TIMEOUT` bounds each test run in seconds; the default is 300. A run that hits it counts as KILLED by timeout.
- `MUTRUN_KILL_EXIT` lists the exit codes of the test command that mean "a test failed", separated by spaces; the default is `1`. Exit 0 is SURVIVED, the timeout's 124 is a kill, and every other code is BROKEN. For Rust (`cargo test`), set `MUTRUN_KILL_EXIT=101` and read the failure before you accept a kill, because a compile error also ends cargo without completing (bullet "Classify the exit code" below the script).
- **A KILLED verdict needs a look at the failure.** The script prints "(check that the failure points at the mutated decision)" beside it. A syntax error, a missing import or a collection error is no kill (`testing`, "Gate", item 2): it is a false kill, which gives no verdict ([report-lines.md](report-lines.md)). Fix the substitution and run again.
- **Check that each new or changed test kills every mutant it owns.** After a KILLED verdict (exit 0), read which tests failed. If a new or changed test that owns the mutant did not fail, run the script once more with only that test in the test command. A survivor of that narrowed run, while the other tests of the decision kill the mutant, is no survivor of the decision; it shows that the narrowed test does not pin its own case, so strengthen that test. If you cannot strengthen it, report it as a finding.
- **After a SURVIVED verdict (exit 1) of the run with exactly the tests of the decision, re-run the mutant with the complete coverage suite.** A survivor of the narrowed run in the bullet above needs no such run. Run the script once more with the command of the complete coverage suite (`testing`, "Coverage", bullet "Suite"), again the raw runner command. Leave out the named red findings of other decisions at the runner, as a gating run does (forms per runner: `coverage-closure`, `references/evidence.md`, "Deselecting Red Tests per Runner"), not through `MUTRUN_COPY`. Set `MUTRUN_COPY` to every uncommitted file of the complete coverage suite and every file it needs. Handle the result as the table in `testing`, "Mutations", "Which mutants must be killed", says.
- **A new or changed test is usually uncommitted, so set `MUTRUN_COPY`** to the space-separated paths, relative to the repository root, of the uncommitted test and every uncommitted file it needs, such as a changed fixture or source file (regular files only: no directories, no globs, no spaces in paths).
- `MUTRUN_COPY` copies files; it cannot carry a deletion. A path missing from the user's tree stops the script with exit 3 before any mutation. If the test depends on a file the user deleted, ask the user.

```zsh
#!/bin/zsh
# usage: mutrun.zsh <new-scratch-dir> <file> <perl-subst> -- <test command ...>
#   e.g. MUTRUN_COPY=tests/test_ship.py zsh $TMPDIR/mutrun.zsh $TMPDIR/mut1 src/pricing.py 's/>= limit/>= limit + 1/' -- python3 -m unittest -q tests.test_ship
# Keep this file and <new-scratch-dir> outside the repository; <new-scratch-dir> must not exist yet, one per mutant.
# Run anywhere in the repository; <file> and MUTRUN_COPY paths are relative to the repository root.
# Mutates only inside the new worktree. exit: 0 KILLED, 1 SURVIVED; no verdict: 2 BROKEN (the run before the
#   mutation was red, or the mutated run's exit code is no kill), 3 setup or substitution failed before the mutated run, 4 the mutant
#   ran but the revert check failed (make no further mutant of the run; the report names it first), 130/143 interrupted
scratch=${1:A} file=$2 subst=$3
[[ $# -ge 5 && $4 == -- ]] || { print -u2 "usage: see header"; exit 3 }
shift 4; test_cmd=("$@")
to=${commands[gtimeout]:-${commands[timeout]}}  # GNU timeout: gtimeout on macOS when GNU coreutils is installed with the g prefix, timeout on Linux
[[ -n $to ]] || { print -u2 "need GNU timeout (gtimeout or timeout) on PATH"; exit 3 }
top=$(git rev-parse --show-toplevel) || exit 3
[[ $scratch != $top && $scratch != $top/* ]] ||
  { print -u2 "scratch dir inside the repository: $scratch; give a new path outside $top"; exit 3 }
kill_codes=(${=MUTRUN_KILL_EXIT:-1})    # exit codes of the test command that mean "a test failed"
before=$(git -C $top status --porcelain=v1; git -C $top diff)  # the user's own changes, to compare at the end
made=
cleanup() { [[ -n $made ]] && { [[ -f $scratch/$file ]] && git -C $scratch checkout --quiet -- $file; git -C $top worktree remove --force $scratch } }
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
if [[ -n $MUTRUN_COPY ]]; then          # uncommitted files the test needs, e.g. MUTRUN_COPY="tests/test_ship.py"
  for f in ${=MUTRUN_COPY}; do
    [[ -f $top/$f ]] || { print -u2 "MUTRUN_COPY: no such file: $f"; exit 3 }
    mkdir -p $scratch/${f:h} && cp -p $top/$f $scratch/$f || exit 3
  done
  # one scratch commit on the detached HEAD of the worktree, so that its git diff is empty again;
  # the user's branch, index and tree stay untouched, and no ref keeps the commit after the removal
  git -C $scratch add -f -- ${=MUTRUN_COPY} &&
    git -C $scratch -c user.name=mutrun -c user.email=mutrun@localhost -c commit.gpgsign=false \
      -c core.hooksPath=/dev/null commit --no-verify --allow-empty -q -m "mutrun: copied files" ||
    { print -u2 "MUTRUN_COPY: scratch commit failed"; exit 3 }
fi
run() { (cd $scratch && $to --foreground ${MUTRUN_TIMEOUT:-300} "${test_cmd[@]}") }  # bound every run: a mutated loop can hang
unpyc() { find $scratch -name __pycache__ -prune -exec rm -rf {} + }  # stale bytecode outlives a revert

run >/dev/null 2>&1 || { print -u2 "BROKEN: suite not green before the mutation"; exit 2 }
[[ -f $scratch/$file ]] ||
  { print -u2 "file not found in the worktree: $file (the path is relative to the repository root)"; exit 3 }
perl -pi -e $subst $scratch/$file
git -C $scratch diff --quiet -- $file && { print -u2 "mutation did not apply: $subst"; exit 3 }
ns=($(git -C $scratch diff --numstat -- $file))  # added, deleted, path
[[ ${ns[1]} == 1 && ${ns[2]} == 1 ]] ||  # perl -pi changes every matching line; one mutant changes one line
  { print -u2 "mutation must change exactly one line, got +${ns[1]} -${ns[2]} in $file; anchor the substitution to unique text"; exit 3 }
unpyc; run; rc=$?
if (( rc == 0 )); then verdict=SURVIVED code=1
elif (( rc == 124 )); then verdict="KILLED by timeout" code=0
elif (( ${kill_codes[(Ie)$rc]} )); then verdict="KILLED (check that the failure points at the mutated decision)" code=0
else verdict="BROKEN: test exit $rc is no kill (MUTRUN_KILL_EXIT: $kill_codes)" code=2
fi
git -C $scratch checkout --quiet -- $file; unpyc
withheld="the mutant ran; no verdict, make no further mutant of this run and report this first"
git -C $scratch diff --exit-code >/dev/null || { print -u2 "revert failed: scratch diff not empty; $withheld"; exit 4 }
run >/dev/null 2>&1 || { print -u2 "suite not green after the revert; $withheld"; exit 4 }
[[ $(git -C $top status --porcelain=v1; git -C $top diff) == $before ]] ||
  { print -u2 "user tree changed; $withheld"; exit 4 }
print "$verdict; revert proven: scratch diff empty, suite green, user tree unchanged"
exit $code
```

- **If `git worktree add` fails, stop.** Never mutate or run `git checkout --` in the user's tree. Origin: a reproduction on 2026-11-28 with a version of this script that did not stop after a failed add: its `cd` failed, it mutated and reverted in the user's tree, discarded an uncommitted edit, and still printed "revert proven". Rationale: `git checkout -- <file>` restores the committed version, so in the user's tree it deletes the user's work.
- **Keep the scratch directory and the script outside the repository.** Origin: the skill owner's decision of 2026-12-02 after a cold review named in "Choosing the Mutant". Rationale: in a run of 2026-12-02 with a version without the scratch-directory check and a scratch directory inside the repository, the mutation ran and was killed, but the new worktree appeared in the user's `git status`, so the script ended with `user tree changed` and the verdict was lost; a script file inside the repository appears there as well. Limit: the check compares paths after resolving symbolic links in the scratch path; it does not stop a path that a mount or a bind places inside the repository.
- **Classify the exit code.** pytest: 0 passed, 1 tests failed, 2 interrupted, 3 internal error, 4 usage error, 5 no tests collected (<https://docs.pytest.org/en/stable/reference/exit-codes.html>, read 2026-11-28). Only 1 can be a kill, and only when the failing assertion is at the mutated decision. unittest returns 1 for failures and errors alike, so read the traceback. A runner with another code for a failing test needs `MUTRUN_KILL_EXIT`. For cargo, the documentation lists only "`0`: Cargo succeeded" and "`101`: Cargo failed to complete" (<https://doc.rust-lang.org/cargo/commands/cargo-test.html>, "Exit Status", read 2026-12-03); it does not say that a failing test gives 101 (unconfirmed, not measured here, because no Rust toolchain was installed), and a compile error also ends cargo without completing. Do not wrap the must-fail step in `set -e`: it exits before the classification. The green run before the mutation turns a broken environment into BROKEN instead of a false kill.
- **Exit 4 has its own code.** Origin: decisions of 2026-12-03 after the cold reviews named in "Choosing the Mutant": one review found that exit 3 stood both for a setup failure and for a failed revert check. Rationale: a mutant that ran and a mutant that did not need different reasons in the report. Limit: the script cannot say which test wrote where; the cause is usually a test that writes into the worktree or into the user's tree.
- **GNU `timeout --foreground`.** The script takes `gtimeout` (on macOS when GNU coreutils is installed with the `g` prefix) or else `timeout` (Linux), and stops before `git worktree add` if neither is on PATH. Without `--foreground`, GNU `timeout` runs the command in its own process group, so Ctrl-C does not reach the test: in a run of 2026-11-28 without `--foreground`, the script waited for the full timeout. With `--foreground`, "any children of command will not be timed out" (<https://www.gnu.org/software/coreutils/manual/html_node/timeout-invocation.html>, read 2026-11-28), so a test runner that forks workers needs its own timeout as well.
- **git-lfs.** `GIT_LFS_SKIP_SMUDGE=1` leaves LFS files as pointer files in the worktree. Origin: run 2026-11-28 A ([manual-mutation-runs.md](manual-mutation-runs.md)), in which a plain `git worktree add` failed on a missing LFS object. Rationale: the worktree must exist before anything is mutated. Limit: a test that reads such a file fails in the green run before the mutation (BROKEN), not as a false kill.
- **JavaScript and TypeScript.** A new worktree has no ignored directories, so `node_modules` is missing. `MUTRUN_LINK` symlinks it from the user's tree; `git worktree remove --force` removes the link, not its target. Run the test command from the package directory, as in "How to call it". Origin: run 2026-11-28 A, Vitest with `MUTRUN_LINK=web/node_modules`. Rationale: a link costs no copy of `node_modules`. Limit: the test shares the user's `node_modules`, so a test that writes into it changes the user's tree.
- **Delete `__pycache__` after a revert in Python.** Origin: measured 2026-11-27 while writing the skill `coverage-closure`: a mutation of the same size, reverted within one second, stayed in the bytecode cache, which compares size and whole-second modification time, and the suite stayed red. Limit: other languages recompile from source; Python run with `PYTHONDONTWRITEBYTECODE=1` writes no cache.
- **One mutant changes one line.** The script checks `git diff --numstat` of the mutated file: one line added and one deleted, or it stops with exit 3. Origin: decision of 2026-12-03 after a cold review named in "Choosing the Mutant". Rationale: `perl -pi` applies the substitution to every matching line, so `s/limit/LIMIT/` changed two lines of `src/pricing.py` in the run of 2026-12-03, and two faults at once say nothing about either. Limit: the check counts lines, not places; two matches on one line pass it, so anchor the substitution all the same.
- **Uncommitted files go in through `MUTRUN_COPY` and a scratch commit.** `git worktree add … HEAD` copies only committed files, so the worktree lacks the new test. The script copies the files named in `MUTRUN_COPY` into the worktree and makes one scratch commit on the worktree's detached HEAD (user `mutrun`, no signing, no hooks), so the worktree's `git diff` is empty again before the mutation. The user's branch, index and tree stay untouched; after the worktree is removed, no ref points to the scratch commit. Never ask the user to commit for a mutation. Origin: the skill owner's decision of 2026-12-02, after a cold review named in "Choosing the Mutant" found that the required mutation of a new test could not run, because the worktree held only committed code. Rationale: files copied without a commit would make the worktree's `git diff` non-empty before the mutation, so the revert check could not tell the mutation from the copy; the scratch commit on the detached HEAD keeps that check exact and leaves the user's branch alone. Limit: the scratch commit holds the copied files only; a test that needs an uncommitted file not named in `MUTRUN_COPY` fails in the green run before the mutation (BROKEN), as in the run of 2026-12-02 without `MUTRUN_COPY`.

## Without a Git Repository

The script refuses a directory that is not in a git repository: git prints its `not a git repository` message, and the script ends with exit 3 before it creates anything. Never run `git init` in the user's tree, because the new `.git` directory changes that tree. Mutate a copy instead. Save the block below as a file outside the project, change the mutants, `<file>` and the test command of step 4, and run it with `zsh <file>` from the project root, the directory the test command runs from; the block holds one command per step. This command copies the block to `$TMPDIR/mutcopy.zsh`; `<skill>` is the directory of the skill `testing`:
`perl -ne '$n++ if /^\x60{3}zsh$/; if ($n == 2) { exit if /^\x60{3}$/; print unless /^\x60{3}zsh$/ }' <skill>/references/manual-mutation.md > $TMPDIR/mutcopy.zsh`

0. Extract the script to `$TMPDIR/mutrun.zsh` first (section "Running It Safely", "How to call it"); the block stops if it is missing.
1. Record a checksum over every file of the project. The script checks only the copy, so this checksum is what shows that the tests left the user's tree alone.
2. Check the free space: `$TMPDIR` needs at least three times the size of the project, because the copy, its git objects and the script's scratch worktree each hold the project once (the objects compressed). If it has less, or a later step of the copy fails, the block prints `manual mutation not run: no git repository, copy failed: <reason>`, removes what it made and ends with exit 1; report the decision with that reason ([report-lines.md](report-lines.md)). A long copy time alone is no reason to stop.
3. Copy the project to a new directory outside the project. Leave out build outputs (`build`, `target`, `dist`) and caches (`__pycache__`, `.pytest_cache`, `.gradle`). Keep the directories the tests need to run, such as `node_modules` or `.venv`.
4. In the copy, run `git init`, `git add -A` and one commit with user `mutrun`, no signing and no hooks. Then run the script from inside the copy, once per mutant, each time with a new scratch directory outside the copy (the block uses `$copy.mut1`, `$copy.mut2`, …). Change the mutants, `<file>` (`src/pricing.py` in the block) and the test command to those of your decision. After each mutant, the block prints `mutant <perl-subst>: exit <code>`; after exit 4 it runs no further mutant. `MUTRUN_COPY` is not needed, because the commit holds the new test. If the project's `.gitignore` excludes a directory the tests need, such as `.venv`, pass it in `MUTRUN_LINK`.
5. Remove the copy when the mutants are done or one ended with exit 4.
6. Compute the checksum of step 1 again and compare. Once step 4 has run, the block removes the checksum file and `$TMPDIR/mutrun.zsh` either way; after a failed copy the script stays (`testing`, "Coverage", bullet "Leftovers", removes it). If the checksum differs, a test wrote into the user's tree: the block prints `user tree changed`, and no mutant of the block has a verdict (reason `user tree changed`).

The block ends with exit 4 after its cleanup when a mutant ended with exit 4 or the user's tree changed; what that means for the report: `testing`, "Mutations", "How to Run and Report". It ends with exit 1 when step 0 or the copy failed. Exit 0 means that every mutant ran without exit 4 and the user's tree is unchanged; the verdicts are in the lines `mutant <perl-subst>: exit <code>` (exit codes: the header of the script). What to report and in which order: [report-lines.md](report-lines.md).

```zsh
[[ -f $TMPDIR/mutrun.zsh ]] || { print -u2 "extract the script first (How to call it)"; exit 1 }   # step 0
src=$PWD                                            # the project root: the directory the test command runs from
copy=$(mktemp -d "$TMPDIR/proj-copy.XXXXXX")        # new and empty, outside $src
fail() { print -u2 "manual mutation not run: no git repository, copy failed: $1"; cd $src; rm -rf $copy $copy.sha; exit 1 }
find "$src" -type f -print0 | sort -z | xargs -0 shasum | shasum > $copy.sha             # step 1
free=$(df -Pk "$TMPDIR" | perl -lane 'print $F[3] if $. == 2')                            # step 2, KiB
need=$(( 3 * $(du -sk "$src" | perl -lane 'print $F[0]') ))
(( free >= need )) || fail "$free KiB free in \$TMPDIR, need $need"
rsync -a --exclude build --exclude target --exclude dist --exclude __pycache__ \
  --exclude .pytest_cache --exclude .gradle $src/ $copy/ || fail "rsync exit $?"         # step 3
{ cd $copy && git init -q && git add -A &&                                               # step 4
  git -c user.name=mutrun -c user.email=mutrun@localhost -c commit.gpgsign=false \
    -c core.hooksPath=/dev/null commit --no-verify -q -m "scratch copy for manual mutation" } || fail "git commit in the copy"
stop=0 n=0; for s in 's/< limit/< limit - 1/' 's/< limit/< limit + 1/'; do              # once per mutant
  zsh $TMPDIR/mutrun.zsh $copy.mut$((++n)) src/pricing.py $s -- python3 -m unittest tests.test_ship
  rc=$?; print "mutant $s: exit $rc"
  (( rc == 4 )) && { stop=1; print -u2 "exit 4: no further mutant; the rest get no verdict: not run after exit 4"; break }
done
cd $src && rm -rf $copy                                                                  # step 5
find "$src" -type f -print0 | sort -z | xargs -0 shasum | shasum | cmp -s - $copy.sha   # step 6
same=$?; rm -f $copy.sha $TMPDIR/mutrun.zsh
(( same == 0 )) || { print -u2 "user tree changed: no verdict for any mutant of this block"; exit 4 }
print "user tree unchanged"
(( stop == 0 )) || exit 4
```

`--exclude build` leaves out every file or directory named `build` at any depth. If the tests need one, such as a source package named `build`, anchor the pattern to the root of the copy: `--exclude /build`. `df -P` and `du -sk` are POSIX, so step 2 reads the same columns on macOS and Linux.

Origin: decisions of 2026-12-03 after the cold reviews named in "Choosing the Mutant", for the copy, the checksum as a numbered step, the excludes, the project root, the copy made with `mktemp`, one scratch directory per mutant, the free-space check, step 0, the exit code printed per mutant, the stop after exit 4, the block's own exit 4 after an exit 4 of a mutant or a changed checksum, and the extraction command. The factor three: in a run of 2026-12-03 on an 8 MB volume, a check for twice the size passed (7956 KiB free, 7880 KiB needed) and the commit in the copy then failed with `No space left on device` ([manual-mutation-runs.md](manual-mutation-runs.md)). Rationale: the script's revert check needs git; a copy gives it git, and the user's tree stays untouched. A changed checksum means the same as the script's exit 4, a test that wrote where it should not, so the block ends with the same code. Limits: the script compares `git status` and `git diff` of the copy, not of the user's tree. A test that writes to an absolute path in the user's tree changes that tree unnoticed by the script; only the checksum of steps 1 and 6 shows it, and it does not say which file changed. The checksum covers regular files, not empty directories or permissions. The copy is a snapshot: an edit the user makes in the meantime is not in it, and the checksum of step 6 then differs as well. The free-space check counts the project with the excluded directories, so it can ask for more space than the copy needs.
