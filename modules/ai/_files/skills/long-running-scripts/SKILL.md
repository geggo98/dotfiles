---
name: long-running-scripts
description: "Write a script that can run longer than about a minute (a batch over a list, a download, a migration, a conversion) so that it can be stopped, restarted, and asked whether it still runs and since when: SUCCESS, SKIP and ERROR per item plus a CLEANUP count of leftovers, state derived from the work products, atomic publish, SIGINT and SIGTERM that discard the unfinished item, progress lines with rate and ETA on stderr, a `flock` lock, a status file, `--status`, exit codes 0, 1, 2, 75 and 128+signal. Holds tested skeletons in perl and Python and the measurements behind each rule. Load before you write or change such a script, and when a long run of an agent must survive the harness. Triggers: long-running script, batch job, resumable, resume after interrupt, restart safely, idempotent rerun, skip already done, Ctrl-C, SIGINT, SIGTERM, progress, ETA, flock, lock file, already running, is it still running, since when, --status, etime, exit code 75, detach from harness, background job killed."
---

# Long-Running Scripts

Every script that can run longer than about a minute (a batch over a list, a download, a migration, a conversion)
**always** meets the five points below, not only after it hangs for the first time.
The goal: **stop it at any time, restart it, see whether it still runs and for how long**,
without guessing and without an investigation.
The short form of these points is the global rule `modules/ai/_files/rules/long-running-scripts.md`
in the nix-darwin repository; this skill holds the detail.

## What to Load

| If you ... | read |
|---|---|
| write or change such a script | this file |
| write a list job as a zsh/perl one-liner | [perl-skeleton.md](references/perl-skeleton.md) |
| write a list job in Python | [python-skeleton.md](references/python-skeleton.md) |
| want the numbers behind the ETA, `flock` and `etime` rules | [measurements.md](references/measurements.md) |

## 1. Resumable

A run gets interrupted: a quota fills, the connection drops, a timeout, Ctrl-C.
A script that cannot be restarted without thought turns that into an investigation.

- **Every item ends as SUCCESS (`ok` in the summary), SKIP or ERROR, or stays `übrig` (left) after an interrupt;
  each leftover removed at start counts as CLEANUP. Never two of these in one counter.**
  A skip is not an error. When you wrap a foreign tool, map its exit codes and messages deliberately;
  `|| fail` is where the difference dies.
  Measured on a case with 204 files: "exists, skipping" counted as an error gave "142 failed", then "148 failed",
  while the number of finished files rose.
- **Derive state from the work products, not from a file the script wrote.**
  A progress file and a marker are missing exactly when the run died badly.
- **"The output verifies" instead of "the output exists".**
  An interrupted write leaves a file that looks finished. Use a checksum, a manifest, or at least the expected size.
  The skeletons check only for a size above 0; that is a placeholder for the real check.
- **Publish atomically:** write under a temporary name in the same directory, then `mv`/`rename`.
  Then only complete output carries the final name, and "exists" becomes a usable criterion again.
  Clean up leftovers of earlier runs at start, only after the lock of point 4 is held, and count them as CLEANUP.
  A start that ends with 75 touches no file, so it cannot delete the temporary file of the active run.
- **A summary that speaks for itself:** all four counters plus what another run would do.
  `62 ok, 142 skip, 0 error, 0 cleanup, 0 übrig — nichts mehr zu tun` ends the discussion; `62 ok, 142 failed` starts it.
  After an ERROR, the next run tries that item again, so the summary says so
  (`… 1 error … — der nächste Lauf wiederholt die Fehler`) instead of `nichts mehr zu tun`.
- **Exit codes separate the cases:**

  | Exit code | Meaning |
  |---|---|
  | 0 | done, or nothing to do; `--status`: not running |
  | 1 | at least one ERROR |
  | 2 | wrong call (usage) |
  | 75 | already running; also `--status` while a run is active |
  | 128+signal | interrupted (130 SIGINT, 143 SIGTERM); wins over 1 |

  A second run after success ends with 0.

## 2. Interruptible at Any Time

Catch `SIGINT` and `SIGTERM`; the handler only sets a flag.
The script checks the flag before each item and again when the work step of an item ends, before it publishes.

- **Publish an item only when it is complete and verified.**
  If the flag is set when the work step ends, or the work step failed because it got the signal too,
  **discard** the item: delete its temporary file and do not count it as done, so the next run does it again.
  Then stop before the next item, print the summary (the discarded item counts as `übrig`, German for "left";
  the skeletons print German strings), and end with 130 or 143.
- **An interrupt costs at most the running item.** With long items, that is also the upper bound of the reaction time.
  When only the script gets the signal (`kill <pid>`), the skeletons wait until the child ends its item and then discard it.
  To react faster, pass the signal on to the running child; the skeletons do not.
  Give a long item its own safe points where it checks the flag,
  or cut items so that one takes at most the reaction time you accept.
- **Partial results only when each one stands on its own.** An item may publish partial results,
  such as finished chunks, only when each one is complete, verified and published atomically.
  A half-written file is never a partial result.
- **A work step in a child process that exits non-zero is never published.**
- **A child that died of SIGINT or SIGTERM, or exited with 130 or 143, sets the flag too.**
  Many tools catch SIGINT, clean up and exit with 130 themselves.
  The child and the script do not always get the same signal:
  Ctrl-C in a terminal reaches the whole process group, `kill <pid>` only the script, `kill <child-pid>` only the child.
  Without this check, an item whose child was killed would count as ERROR, and the run would go on.
  Perl's `system` ignores SIGINT in the script while it waits; use `fork`, `exec` and `waitpid`
  ([perl-skeleton.md](references/perl-skeleton.md), "Traps").

## 3. Progress with ETA

Per line the item number and the total, rate, ETA (estimated time to completion) and elapsed time, throttled (about every second up to every 10 s)
and **line by line on stderr**, no `\r`: an agent or a log file sees nothing or garbage of a carriage-return bar.
Do not pipe it through a block-buffering filter such as `ts` (moreutils, prefixes each line with a timestamp),
or the display stands still for minutes while the work goes on.

**Compute the rate only from items really processed in *this* run; SKIPs do not count.**
The naive form reports "almost done" while nearly everything is still ahead,
and the more successful the previous run was, the more wrong it is, that is, exactly on a restart.
Measurement: [measurements.md](references/measurements.md#rate-and-eta-with-skips).

## 4. "Is It Still Running?" Without Guessing a PID

**Take a lock with `flock` on a lock file that the process keeps open.**
The kernel releases it when the process dies, also on `kill -9`;
there is no stale state as with a PID file.
The command `flock(1)` **does not exist on macOS**, so take the lock in perl (`Fcntl :flock`) or Python (`fcntl.flock`).
Measurement: [measurements.md](references/measurements.md#flock).

A second start while the lock is held: report it clearly (`läuft bereits: pid=… läuft seit …`),
end with **75**, do not start in parallel.
Next to the lock, keep a status file with PID (process ID) and start time, **for display only**, never as the basis for a resume.

## 5. "Since When?"

Write the start time into the status file and cross-check with `ps -o etime= -p <pid>`
(format `[[dd-]hh:]mm:ss`; measurement: [measurements.md](references/measurements.md#etime)).
A `--status` switch turns this into a question instead of an investigation:
lock probe (try the lock without blocking; held means a run is active), then status file, then `etime`.
It ends with 75 while a run is active and with 0 (`läuft nicht`) otherwise.
If the lock is free, no run is active; a status file with a PID is then only a leftover.
Both skeletons have `--status`.

## For Agents

- **Detach a run that may take longer than about 10 minutes from the harness** (the reason follows the code).
  `setsid` does not exist on macOS (`command -v setsid` empty on 2026-12-08); use python3 with `os.fork()` and `os.setsid()` instead,
  with the output in a log file and the exit code in a file next to it.
  `./run.py liste out` stands for the script and its arguments; `run.py` must be executable.
  `run.log` and `run.exit` land in the current directory; use absolute paths if your shell changes its directory between calls.

  ```zsh
  rm -f run.exit
  python3 - ./run.py liste out <<'EOF'
  import os, subprocess, sys
  if os.fork(): sys.exit(0)                    # der Aufrufer kehrt sofort zurück
  os.setsid()                                  # eigene Sitzung: Signale an die Gruppe des Harness erreichen den Lauf nicht
  log = os.open("run.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
  os.dup2(os.open(os.devnull, os.O_RDONLY), 0); os.dup2(log, 1); os.dup2(log, 2)   # auch Fehler dieses Codes ins Log
  try:
      rc = subprocess.run(sys.argv[1:]).returncode
  except OSError as e:                         # Befehl fehlt oder ist nicht ausführbar
      print(e, file=sys.stderr); rc = 127
  if rc != 75:                                 # 75: ein anderer Lauf ist aktiv; dessen run.exit bleibt ihm
      open("run.exit.tmp", "w").write(f"{128 - rc if rc < 0 else rc}\n")
      os.replace("run.exit.tmp", "run.exit")   # atomar: run.exit existiert erst, wenn der Lauf zu Ende ist
  EOF
  ```

  While the run is active, `./run.py --status liste out` ends with 75 and `run.exit` does not exist;
  after the run, `run.exit` holds its exit code (127 if the command could not start; the reason is in `run.log`).
  A second launch while a run is active writes `läuft bereits` into `run.log` and no `run.exit`.
  Run on 2026-12-08 with the Python skeleton: the call returned after 0.05 s; `run.exit` held `0` after a full run,
  `130` after `kill -INT` of the script, `127` with `run.py` not executable;
  a second launch during a run left no `run.exit` until the first run ended.
  The reason is the owner's experience from November 2026, not a documented limit:
  the harness moved jobs to the background after about 10 minutes,
  and background jobs then died after about 10 minutes without any message.
  The exact date is not recorded, nobody checked it again on 2026-12-08, and the cause is unknown;
  it may have been a bug of the harness.
  Detaching stays the safe default: if the harness no longer kills such jobs, detaching does no harm.
- **Ask for the status; do not guess from the log:** `--status` or the lock probe,
  plus the modification time of the log (`stat -f %Sm run.log` on macOS) and the `elapsed` field of the last progress line.
- **After an interrupt, just restart** a script that meets point 1; that point exists for it.
  For a script that does not, check its state first. Do not clean up first, do not rebuild state.
- **Prefix noisy runs with `+errlog`** (`+errlog -- <command>`): stderr goes into a file whose path is printed at once,
  the exit code comes back unchanged, and known secrets can be masked.
  This holds for foreign tools as well as for your own scripts:
  their progress lines (point 3) then land in the file and are read with `tail` instead of being dumped into the context.
  A detached run needs no `+errlog`: `run.log` takes that role.
  See the global rule `errlog.md` (source: `modules/_files/errlog/rules/errlog.md`).

## Origin, Rationale, Limits

Origin: the global rule `modules/ai/_files/rules/long-running-scripts.md`; its own origin was not recorded.
The detail moved from that rule into this skill on 2026-12-07, at the owner's request of that day.
Section 2 was corrected on 2026-12-08 at the owner's request.
The old text said both "discard the running item" and "check the flag between items",
and the perl skeleton published the interrupted item: the signal ended its `sleep` early, and `rename` followed.
The owner's intent: never leave incomplete intermediate states behind, publish only meaningful ones.
A second correction the same day, at the owner's request after a review, made rule, skill and skeletons agree.
It added `--status` to the perl skeleton, the CLEANUP counter to both, and the cleanup at start to the Python one.
It also added one item per trimmed line, the retry hint after an ERROR, exit code 2,
a child's exit 130 or 143 as an interrupt, and the detach code.
The skeleton runs of 2026-12-08 are in the two skeleton files.
The 10 minutes in "For Agents" are the owner's experience from November 2026, marked as such on 2026-12-08 at the owner's request.
The other measurements are dated 2026-10-01 ([measurements.md](references/measurements.md));
the case with 204 files is described in the nix-darwin repository's `docs/scripting.md` (2026-08-20, 204 `.otrkey` files).
Rationale: the goal stated at the top; each point names the failure it prevents.
Limits: scripts that run shorter than about a minute are out of scope.
The skeletons are examples for the form "work through a list, one result file per item".
Other forms need their own state check and publish step.
These two sentences are new on 2026-12-07; they follow from the old rule's note that its example writes one file per item.
