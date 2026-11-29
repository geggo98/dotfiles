# Supercov State Files: `online.log` and `usage.db`

Read this when you read `online.log`, when stderr says `cannot write the online log` or `usage record not written`, or when `+supercov usage` exits 65 with a reason about a file. It also covers the record's size and why a failed record never blocks a call. The online gate: `supercov-online.md`. Signals and `sig=`: `supercov-signals.md`. The record itself: `supercov-usage.md`. The contract is the docstring of `modules/_files/supercov/supercov.py` in the nix-darwin repository. The lines below come from that wrapper, run with a fake binary in place of Supercov on 2026-11-28; `<state>` stands for `$XDG_STATE_HOME/supercov`.

## The Online Log

`<state>/online.log` (mode 0600, opened for appending only) gets a `status=started` line before the binary starts and a closing line after it. Fields: UTC time, `mode`, `approved` (the `--approved` flag), `key` (`sops` or `env`), `cmd` and `status`, and in the closing line `sig=` when a signal was forwarded. `cmd` is one of the fixed names `quality`, `quality patch`, `security`, `security patch`, `runs assertions assess`, never text from the arguments such as a path.

In the closing line, `status` is `dry-run` only for a dry run that finished with status 0 (the wrapper then exits 75). Otherwise it is the exit status of the call: the binary's own status (also after a forwarded signal that the binary handled), 78 for a binary that cannot start, 128+N when signal N ended the binary or stopped the start. The usage record holds the same number. ` sig=INT` (`TERM`, `HUP`, `QUIT`) names the first signal passed on to the binary. The log never holds the key, source code or repository name; the usage record holds the repository path. Lines of a finished dry run, a dry run that failed with status 3 (exit 3), an approved call, and a call whose binary handled a Ctrl-C and exited 0:

```text
2026-11-28T17:24:30Z mode=ask approved=0 key=sops cmd=quality status=started
2026-11-28T17:24:30Z mode=ask approved=0 key=sops cmd=quality status=dry-run
2026-11-28T17:24:30Z mode=ask approved=0 key=sops cmd=quality status=started
2026-11-28T17:24:30Z mode=ask approved=0 key=sops cmd=quality status=3
2026-11-28T17:24:30Z mode=ask approved=1 key=sops cmd=quality status=started
2026-11-28T17:24:30Z mode=ask approved=1 key=sops cmd=quality status=0
2026-11-28T23:21:15Z mode=always approved=0 key=sops cmd=quality status=started
2026-11-28T23:21:16Z mode=always approved=0 key=sops cmd=quality status=0 sig=INT
```

## What the Wrapper Accepts as a State File

The wrapper opens `online.log` and `usage.db` without waiting and without following a link (O_NONBLOCK, O_NOFOLLOW, O_NOCTTY), and uses them only if they are regular files on the open descriptor. It looks at the state directory `<state>` itself with lstat: it must be a real directory, not a link. The files SQLite opens beside the database, `usage.db-journal`, `usage.db-wal` and `usage.db-shm`, must be regular files where they exist. A missing directory is created with mode 0700, also when only the log is written. The wrapper sets 0700 on the directory and 0600 on `usage.db` only if it owns them; it leaves what belongs to someone else as it is.

Origin: a code review on 2026-11-28 (docstring). A FIFO named `online.log` held the wrapper for good, and Ctrl-C could not end it; a FIFO named `usage.db` held `usage`; a FIFO named `usage.db-journal` held every online call and `usage`, because SQLite opens the journal without waiting for it; a link was followed, so a foreign SQLite file got the tables of the record and a foreign directory got the files and the mode 0700. Rationale: the state directory is the user's, but anything may have written into it, and a call must neither hang nor change a file elsewhere.

What a refused file costs, measured 2026-11-28 at 23:21 UTC (the fake binary ran and exited 0 in each online case):

| In `<state>` | Online call | `+supercov usage` |
|---|---|---|
| a FIFO named `online.log` | `+supercov: cannot write the online log <state>/online.log: online.log is not a regular file; the call goes on`, once for each of the two lines; exit 0 | not affected |
| a FIFO named `usage.db` | `+supercov: usage record not written: usage.db is not a regular file`; exit 0 | exit 65: `+supercov: cannot read the usage record <state>/usage.db: usage.db is not a regular file` |
| a FIFO named `usage.db-journal` | `usage record not written: usage.db-journal is not a regular file`; exit 0 | exit 65, the same reason |
| `<state>` is a link to another directory | both log lines and the record refused: `supercov is a symbolic link, which is not followed`; exit 0. The other directory kept mode 0755 and stayed empty | exit 65, the same reason |
| `usage.db` is a link to a valid database | refused | exit 65: `usage.db is a symbolic link, which is not followed` |

`usage` still answers `no usage recorded` with exit 0 when the state directory or the database is missing, or when `$XDG_STATE_HOME` is a plain file.

## Limits

- A symbolic link above the state directory, such as `$XDG_STATE_HOME` itself on another disk, is followed (measured: the files landed in the link's target).
- SQLite opens the database name once more after the wrapper has checked it, so a name swapped within those microseconds is not caught.
- The key file of the sops secret is read as it is; a FIFO there would make `online` wait.

## A Broken stderr Changes Nothing

The wrapper's own messages never stop it. With stderr closed (`2>&-`) or a pipe whose reader has gone, a finished dry run still exits 75 and a refusal still exits 64 or 77, and a usage record that fails does not stop the binary from starting (measured 2026-11-28: dry run with `2>&-` exit 75, `security` with `2>&-` exit 64, an online call with a broken stderr pipe and a FIFO `usage.db` started the binary and exited 0). Origin: before the fourth review pass of 2026-11-28 the text left in the broken stream failed again when the process ended, and the exit status became 120 (docstring). So "A log or a record that cannot be written never changes the exit status" holds also with a broken stderr.

## Retention and Size

Nothing is deleted automatically. Measured 2026-11-28 with the same schema: 5,000 calls with 20 files each (100,000 file rows) took 14.1 MiB. Delete the file only when the user asks; the next online call creates a new one.

## The Record Never Blocks the Call

A record that cannot be written costs one stderr line, `+supercov: usage record not written: <reason>` (for example a locked, read-only or foreign database, or a `usage.db` that is no regular file). The binary's exit status is never changed and the run is never stopped. Rationale: the record is optional, the user's approved call is not.

A lock on `usage.db` delays the start of the binary by up to 2.0 s and the end of the call by up to 2.0 s more. The wait is a wall-clock loop of the wrapper's own; SQLite's busy timeout is off. Origin: with a lock held, SQLite's `timeout=2.0` took 2.19 s at normal priority and 7.4 s under `taskpolicy -b` (the priority of a Nix build), because SQLite adds up the sleeps it asks for, not the time that passes (measured 2026-11-28). Benchmark of the same day: a write took 0.28 ms per call; 8 parallel writers finished without a failure; a lock held by a living process made the second writer wait 2 s and then give up; a killed holder freed the lock at once.
