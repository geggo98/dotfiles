# Supercov Online Calls and Signals

Read this when an online call ended with 128+N or its log line carries `sig=`, when you are about to stop a running `+supercov online` call, or when its terminal was closed. The online gate and its exit codes: `supercov-online.md`. The usage record: `supercov-usage.md`. The contract is the docstring of `modules/_files/supercov/supercov.py` in the nix-darwin repository (class `Signals`). Offline calls are not affected: the wrapper replaces itself with the binary (`execve`), also with `--sandbox`, so signals reach the binary as usual.

## The Binary Runs in Its Own Session

For every online call that starts the binary, sent or dry run, the binary gets its own session. A terminal sends Ctrl-C to its whole foreground process group; now it reaches only the wrapper, which passes it on. The wrapper passes on SIGINT, SIGTERM, SIGHUP and SIGQUIT to the binary's process group, so the binary and the processes it started get each signal once (measured: a child of the fake binary got the SIGTERM). Then it waits and exits with the binary's own status.

**A forwarded signal does not change the exit status.** A binary that handles Ctrl-C and exits 0 gives 0, one that exits 2 gives 2, and a dry run that finished with status 0 still gives 75. 128+N appears only when signal N really ended the binary, or when a signal stopped the start before any binary existed. The signal is recorded beside the status: the closing log line ends in `sig=INT` (`TERM`, `HUP`, `QUIT`; the first signal passed on), and the usage row's note ends in `signal INT forwarded`. A call without a forwarded signal has neither. Origin: the project owner's principle "never change Supercov's exit status" (the docstring dates the decision 2026-11-28). It replaces the earlier rule: until 2026-11-29 the wrapper exited 128+N after any forwarded signal, so a binary that handled it and exited 0 was reported as interrupted, and an agent could repeat a send that had completed and pay again. So read the status as the binary's, and look at `sig=` to see whether someone interrupted the call.

Origin: a code review of the wrapper on 2026-11-28 (its record is not in this repository) found that the binary in the wrapper's process group got Ctrl-C twice, and many command-line tools read a second Ctrl-C as "quit without cleanup". Measured that day with a fake binary that counts signals: same group, 2 SIGINTs (with `killpg` and with ^C on a pseudo-terminal); own session, 1. A new process group also gave 1, but stopped the binary at its first read from or write to the terminal. A binary in its own session no longer gets the terminal's other signals, so the wrapper passes on SIGHUP (terminal closed) and SIGQUIT (`Ctrl-\`) as well.

## What a Signal Does, by Phase

The handlers are installed before the first line of `online.log` and are never put back, so no moment of the call, the closing line included, and no moment after it can end the wrapper with the signal's status. Origin: until 2026-11-28 they were put back as soon as the binary had ended, and a Ctrl-C during the lock wait at the end of the usage record lost the closing log line and left the row unfinished; on 2026-11-28 the moment after the closing line still ended 1 of 40 runs with -15 although the binary had exited 3 (docstring).

| The signal comes | Binary | Exit | `online.log` closing line | Usage row |
|---|---|---|---|---|
| while the usage record is begun (lock wait up to 2.0 s), before the binary exists | not started: nothing is sent to Jev | 128+N | `status=128+N`, no `sig=` | `status` 128+N; an online call has the note `no snapshot found`. If the lock stays past 2.0 s, no row and one stderr line `+supercov: usage record not written: database is locked` |
| while the binary runs | gets each signal once, with its process group | the binary's own status; 128+N if the signal ended it | `status=<status> sig=<first>` | `status` as the exit; note ends in `signal <first> forwarded` |
| after the binary has ended (lock wait up to 2.0 s, reading the snapshot files, closing line, the end of the process) | – | the binary's own status; 75 for a finished dry run | as without the signal | as without the signal |

A dry run in which a signal was forwarded counts as finished only with status 0: then the wrapper prints "dry run only. Ask the user, then repeat with `online --approved`" and exits 75. With any other status it prints nothing more and exits with that status.

Measured 2026-11-28 at 23:21 UTC with a fake binary in place of Supercov, `SUPERCOV_JEV=always` unless the case says dry run:

| Case | Exit | Closing line | Row `status`, note |
|---|---|---|---|
| SIGINT, binary handles it and exits 0 | 0 | `status=0 sig=INT` | 0, `no snapshot found; signal INT forwarded` |
| SIGINT, binary handles it and exits 2 | 2 | `status=2 sig=INT` | 2 |
| SIGTERM, binary keeps the default action | 143 | `status=143 sig=TERM` | 143 |
| SIGINT, binary ignores it and finishes after 1.5 s | 0 | `status=0 sig=INT` | 0 |
| dry run, SIGINT, binary handles it and exits 0 | 75 | `status=dry-run sig=INT` | 0, `signal INT forwarded` |
| dry run, SIGINT, binary handles it and exits 3 | 3, no "dry run only" line | `status=3 sig=INT` | 3 |
| SIGINT during the start, lock freed after 1 s | 130 after 1.0 s, binary never ran | `status=130` | 130, `no snapshot found` |

## Limits

- **A binary that ignores the signal keeps the wrapper waiting.** The wrapper has no timeout of its own (row "ignores it" above).
- **A SIGKILL of the wrapper does not stop the binary**, which may still send. The log keeps only the `started` line and the row keeps `status` empty (measured 2026-11-28). Stop the binary through its process group: it leads its own session, so the group id is its process id.
- **A terminal resize does not reach the binary.** Measured 2026-11-28 on a pseudo-terminal: a fake binary run directly on it saw one SIGWINCH after a resize, behind the wrapper none.
- **Ctrl-Z** reaches only the wrapper, because the binary is not in the terminal's foreground group. Not measured.
- The binary has no controlling terminal; reading and writing the inherited terminal still works (measured with a pseudo-terminal).
