#!/usr/bin/env python3
"""+supercov: Supercov with the network switched off unless online use is allowed.

Origin: user request of 2026-11-27. Supercov measures coverage locally, but three of its
commands (`quality`, `security`, `runs <id> assertions assess`) send source code to Jev, a
hosted model. The user wanted a complete offline mode, and online use only after approval and
only when a key is available.

Rationale: the offline default removes every provider variable from the environment and points
the provider URL at a closed local port, so a Jev command that slips through fails to connect
instead of reaching the internet. The key is read only by `online`, from the sops-nix file.
Supercov's HTTP client sends even a loopback URL through HTTP_PROXY, HTTPS_PROXY and ALL_PROXY
(measured 2026-11-28, see `bypass_proxy`), and a proxy would take the dead URL's connection. So
the offline and dry-run environments add `127.0.0.1` to NO_PROXY and keep the proxy variables:
the measured test command inherits them and may need them for its own downloads.

Allowlists, both fail closed (a word the wrapper does not know exits 64):
  offline  `runs` takes a run id (`latest` or `run_<hex>`) and one query of RUNS_QUERIES, or one
           of `clean`, `check`, `patch`, `report`; the word `assess` anywhere in a `runs` call is
           refused. `quality` and `security` take only the readers of saved assessments
           (READ_ONLY_QUALITY, READ_ONLY_SECURITY). Other commands: OFFLINE_COMMANDS.
  online   only `quality` and `security` (each with an optional `patch`) and
           `runs <id> assertions assess`. A `--`, a help flag, a reader of saved assessments
           and every other word exit 64 before the binary starts, so the key never reaches a
           measured test command; the message for a reader names the offline form. The log
           records only the fixed name of the command.
The tables come from the pinned binary: `runs --help`, `runs <id> --help`, `runs <id> tests
--help`, `runs <id> assertions --help`, `quality --help`, `security --help` and `docs cli`,
read 2026-11-28 on Supercov 4.28.0. Re-check them on every version bump
(modules/supercov.nix names the step): a new query that calls Jev must not enter RUNS_QUERIES,
a new reader must be checked to need no key and no network before it enters a READ_ONLY table,
and a new option of `runs` must enter the option tables, or the wrapper refuses it. Not checked:
the sub-queries of `assertions` and the words after any other query (`runs check <word>` passes);
`tests` takes only RUNS_TESTS_QUERIES. The `runs` options are checked, and `assess` is refused
wherever it stands; only `assess` is known to call Jev.
Readers of saved assessments, measured 2026-11-28 (Supercov 4.28.0, no key, no
`TYPESAFE_API_KEY` in the environment, `sandbox-exec` with `(deny network*)`, scratch snapshot):
`security snapshots`, `scope`, `gaps`, `show`, `file <path>` and `diff <a> <b>` each exited 0.
The list is the one in `security --help`. The binary also knows `security clean`, which that help
does not list: in a scratch copy it printed "Removed 22 saved security assessment(s)" and needed
no key. The wrapper does not run what the help does not list (UNLISTED), offline or online.
`quality clean` is listed in `quality --help` and stays a reader of `quality`.

Online log: `$XDG_STATE_HOME/supercov/online.log` gets a line with `status=started` before the
binary starts and a second line with its exit status after it. The word `dry-run` stands there
only for an `ask` dry run that finished with status 0 (the wrapper then exits 75); a dry run that
failed logs its own status, as the usage record does. The wrapper starts the binary in its own
session (`start_new_session`), so that a terminal's Ctrl-C, which goes to the whole foreground
process group, reaches the wrapper only and the wrapper passes it on once. Measured 2026-11-28
with a counting fake binary on macOS 26.6.2: same group, SIGINT to the group (`killpg`) or ^C on
a pty, 2 SIGINTs at the binary; own session, 1; own process group (`process_group=0`), 1 but the
binary stops on its first read from or write to the terminal (SIGTTIN, SIGTTOU), and the
wrapper waits for ever. A binary in its own session no longer gets the terminal's other
signals, so the wrapper passes on SIGHUP and SIGQUIT as well (without that, closing the
terminal or ^\\ ended the wrapper and left the binary running). SIGINT, SIGTERM, SIGHUP and
SIGQUIT go on to the binary's process group (`os.killpg`: the binary leads its own session, so
its group is its pid, and the children that it started get the signal once as well; before, only
the binary got it, and a child outlived it by seconds). The wrapper waits for the binary and
exits with ITS exit status (owner's decision 2026-11-28, reversing the rule of 2026-11-27 that a
passed-on signal gives 130, 143, 129 or 131): a binary that handled the signal and exited 0, or
trapped it and exited 2, has that status, and a finished dry run still exits 75, because the
status of a send must not read as an interruption (an agent might send again, and pay again).
128+N is only what the shell says of a binary that signal N really ended. The signal is
recorded beside the status: the closing log line gets ` sig=INT` (TERM, HUP, QUIT; the first
signal that was passed on) and the usage row's note says `signal INT forwarded`; a call in which
no signal was passed on has neither. A log that cannot be written is reported on stderr and never
replaces the binary's exit status.
The handlers (class `Signals`) are installed from before the first log line and are never put
back: they cover the start of the usage record, the run, the end of the record, the closing log
line and the last moments of the process. Before, they were put back as soon as the binary had
ended, and a Ctrl-C during the lock wait of the record's end killed the wrapper with the
signal's status, lost the closing line and left the row unfinished; and after the closing line
the same window was left (1 of 40 runs ended with -15 although the binary had exited 3).
A signal that comes while the record is begun, before the binary exists, stops the start:
nothing is sent, the status is 128+N (there is no binary status to keep) and nothing is logged
as passed on. A signal that comes after the binary has ended (the lock wait of up to 2 s, the
snapshot files) is noted and changes nothing: the record is finished, the closing line is
written and the wrapper exits with the binary's own status. Limits: SIGKILL of the wrapper
leaves only the started line and, since the binary no longer shares the group, does not stop the
binary (measured: `killpg` with SIGKILL killed both before, only the wrapper now). Ctrl-Z and a
terminal resize (SIGWINCH) reach only the wrapper, not the binary (follows from the session; the
resize measured 2026-11-28 on a pty with a counting fake binary, Ctrl-Z not measured). A binary
that ignores a forwarded signal keeps the wrapper waiting: the wrapper has no timeout of its own
for the binary.
Files in the state directory (`online.log`, `usage.db`, the directory itself) are opened without
waiting (O_NONBLOCK) and without following a link (O_NOFOLLOW, and an lstat of the directory), and
must be regular files and a real directory on the open descriptor or the lstat. Anything else (a
FIFO, a link, a directory, a terminal) costs one stderr line per write that did not happen and
nothing else: the call goes on without that log or record, and `+supercov usage` answers 65. Before,
a FIFO named `online.log` held the wrapper for good (Ctrl-C could not end it), a FIFO named
`usage.db` held `usage`, and a link was followed: a foreign SQLite file got the tables of the
record and a foreign directory got `online.log`, `usage.db` and the mode 0700 (measured
2026-11-28). The same goes for the files SQLite opens beside the database: a `usage.db-journal`,
`-wal` or `-shm` that is no regular file is refused by name (SQLite opens the journal for reading
without waiting, so a FIFO of that name held every call and `usage` for good). The wrapper changes
the mode only of a directory or file that it owns. A symbolic link above the state directory (a
state home on another disk) is still followed. Not guarded: SQLite itself opens the database name
once more after the wrapper has looked at it, so a name that is swapped within those microseconds
is not caught, and the key file of the sops secret is read as it is (a FIFO there would wait).
`say` never raises: a closed or broken stderr (`2>&-`, `| head`) changed the exit status (120
instead of 75) and could stop the binary from starting when a record failed.

Usage record: `$XDG_STATE_HOME/supercov/usage.db` (default `~/.local/state/supercov/usage.db`),
SQLite in WAL mode, directory mode 0700, file mode 0600 (a directory or a database made earlier
with group or other permission bits is tightened at the next write), `user_version` 1. Origin: user
request of 2026-11-28 ("record what a released run sent to Jev, paths are enough, and what it
cost"). One row in `call` per online call, one row in `sent_file` per file Supercov reports for
it: path, size, sha256, and whether the answer came from Supercov's cache (`cached`: then nothing
was sent). Never source text, never a key, and no value of `assertion-sources.json.gz`, whose keys
alone are read.
It holds absolute repository paths, which `online.log` deliberately does not; that is intended and
local. Nothing is deleted automatically (measured 2026-11-28: 14 MiB per 100,000 file rows).
Lifecycle: the row is inserted before the binary starts (`status` NULL), and a `finally` fills it in
after the binary returns, also after SIGINT, SIGTERM, SIGHUP or SIGQUIT. A call that never reaches
the `finally` (SIGKILL of the wrapper) keeps `status` NULL. An `ask` dry run gets a row with `phase`
'dry-run', no tokens and no files. Snapshot ids are compared before and after the call (`quality`,
`security`: `.supercov/<lane>/snapshots/<id>/manifest.json` and `files.json`, read only when
`schema_version` is 4; `assess`: the run directory whose `assertion-coverage.json` changed, with the
keys of `assertion-sources.json.gz`; a run is recognised by the modification time, size and inode
of that file). A snapshot of another schema, a missing or unreadable file or a file over the size
limit leaves the row without files and says why in `note`. The reading never waits and never
leaves the tree: a file is opened with O_NONBLOCK and O_NOFOLLOW and must be a regular file on the
open descriptor (`fstat`), so a FIFO, a link, a directory or a device gives a note
(`manifest.json is not a regular file`) instead of a hang, and a link to a file elsewhere is not
read. At most the limit plus one byte is read. A link or a plain file among the entries of
`snapshots/` and `runs/` is no snapshot and no run.
What comes out of those files is cleaned before it enters the row or a note (review 2026-11-28,
pass 4; the files are the binary's or the repository's, so they may hold anything, and a lone
surrogate or an integer of 2**63 or more used to lose the whole row, which then looked like the
row of a SIGKILL, while 4 MB of source-like text in a `path` was stored as it was). A count is an
integer with 0 <= v < 2**63 (a bool and a float are none), `sha256` is 64 lower-case hex digits,
`model` and `supercov_version` are at most 128 characters of [A-Za-z0-9._/:+-], else NULL. A path
is stored only if it has at most 1024 characters and no C0, DEL or C1 control character and no
bidi override or isolate (U+202A..U+202E, U+2066..U+2069); the row gets `<path not stored:
invalid>` in its place, and the note counts them. A lone surrogate becomes `?`. A call stores at
most 20000 files and reads at most 20 snapshots (the note counts the rest). A snapshot or run
whose name is no plain word is shown as `<id not stored: invalid>`. A note holds words of the
wrapper's own, never a byte of a file: the messages for damaged JSON, UTF-8 or gzip data are
fixed (`not valid JSON`, `not valid UTF-8`, `not valid gzip data`), a file error names the file
by its own name, and a note is one line of plain text of at most 1000 characters. If the full
update of the row fails for any reason, a second update (status, finished_at and the note
`details not stored`; one try, no wait) sets what a killed run lacks, so that the row never looks
like one. Limit: the directories above those entries
(`.supercov`, the lane, `snapshots`, `runs`) are followed if they are links. Limit: two calls at
the same time in one repository both see each other's new snapshot. `est_usd` is the input tokens
at Supercov's published list price (42e-9 USD per token for Jev); the OpenRouter bill can differ.
For `assess` it is Supercov's own `costUsd`, and `cached` follows `summary.requests` (found by an
end-to-end run on 2026-11-29, where a repeated call with every answer reused was recorded as
`sent 2`): the integer 0 means nothing left the machine, so every file is `cached` 1 and the note
says `assess: 0 requests, all answers reused`; above 0 `cached` stays NULL (which file went into
which request is not known); a `requests` that is missing or no count (a string, a float, a bool,
a negative) leaves it NULL and the note says `assess: requests not understood, cached unknown`.
A record that cannot be written (read-only or locked
database, unwritable directory, a file that is no database, a database of a newer schema) costs one
stderr line, `+supercov: usage record not written: <reason>`, and never changes the exit status or
stops the run. Each write waits at most `USAGE_WAIT` (2.0 s of wall-clock time) for a lock, in a
loop of the wrapper's own (`retrying`) and not in SQLite's busy timeout: SQLite adds up the sleeps
it asks for, not the time that passes. Measured 2026-11-28 with a lock held and `timeout=2.0`: 2.19 s
at normal priority, 7.4 s under `taskpolicy -b`, the priority of a Nix build, which made the
check's own timing test fail there. `SUPERCOV_APPROVAL_NOTE` (the user's own words for the
approval, cut to 200 characters) goes into `approval_note`.
`+supercov usage` reads the database; it starts no binary and needs no key.

Limit: the wrapper cannot see whether the user agreed. `SUPERCOV_JEV` is set by the agent after
it asked the user (see the `coverage` skill). The guard stops accidents; it does not stop an
agent that sets the variable without asking. Real protection is the offline default and the
Nix option `my.ai.supercov.online`.

Expiry: when Supercov has a documented offline switch of its own, drop the allowlist.

Usage:
  +supercov [--sandbox] <supercov arguments>     offline, the default
  +supercov online --check                       can online use work here? Starts nothing, logs nothing
  +supercov online [--approved] <arguments>      send to Jev; needs the host option, a key and
                                                 SUPERCOV_JEV=ask|always; `--approved` goes first
  +supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]
                                                 what online calls sent and cost (see above)
`--sandbox` runs the binary under macOS sandbox-exec with outgoing network denied.

Exit codes: 64 wrong usage, a Jev command offline, or `online` arguments that are no Jev command
(`online --check` takes no further argument); 65 `usage` found a database it cannot read (not a
database, or of a schema this version does not know); 75 an `ask` dry run that finished: nothing
was sent, ask the user and repeat with `--approved`; 77 online use refused (host option off or
SUPERCOV_JEV not ask or always), so 77 always means "refused"; 78 something to configure is
missing (no key, `--sandbox` without /usr/bin/sandbox-exec, or an online binary that cannot
start). Anything else is Supercov's own exit code (also a failing dry run's own code, passed on
unchanged), or 128+N when signal N ended the binary or stopped its start. A signal that the binary
handled does not change its status. `online --check` answers 0 (possible),
77 (host option off) or 78 (no key). `usage` answers 0 (also with no database), 64 or 65.

The constants REAL, ALLOW_ONLINE and SANDBOX_EXEC hold placeholders in at-sign form. They are
replaced at build time (modules/supercov.nix). The tests make the same substitution.
"""
import contextlib
import dataclasses
import errno
import gzip
import json
import math
import os
import re
import signal
import sqlite3
import stat
import subprocess
import sys
import time
import zlib
from pathlib import Path

REAL = "@real@"
ALLOW_ONLINE = "@allowOnline@" == "1"
SANDBOX_EXEC = "@sandboxExec@"

LOOPBACK = "127.0.0.1"
DEAD_URL = f"http://{LOOPBACK}:9"  # discard port: nothing listens, connect fails at once (bypass_proxy keeps a proxy out)
OPENROUTER_URL = "https://openrouter.ai/api"
OPENROUTER_MODEL = "typesafe/jev-1.13"
SECRET_NAME = "openrouter_api_key"
PROVIDER_VARS = (
    "TYPESAFE_API_KEY",
    "TYPESAFE_BASE_URL",
    "TYPESAFE_DEFAULT_MODEL",
    "OPENROUTER_API_KEY",
)

EX_USAGE, EX_DATAERR, EX_TEMPFAIL, EX_NOPERM, EX_CONFIG = 64, 65, 75, 77, 78

# The usage record (see the docstring). Limits: JSON_LIMIT holds about 10,000 `files.json` entries;
# SOURCES_LIMIT is on the decompressed `assertion-sources.json.gz`, which holds the text of every
# file sent as context and is only read for its keys.
USAGE_VERSION = 1
USAGE_WAIT = 2.0
JSON_LIMIT = 8 * 1024 * 1024
SOURCES_LIMIT = 64 * 1024 * 1024
NOTE_LIMIT = 200
# What may enter the record from the snapshot files, which the binary or the repository wrote (review
# 2026-11-28, pass 4): a count is an integer below COUNT_LIMIT (SQLite's INTEGER holds 63 bits), a path has
# at most PATH_LIMIT characters and no UNSAFE character, model and version are short plain words, and a
# call stores at most FILES_LIMIT files, reads at most SNAPSHOTS_LIMIT snapshots and keeps at most
# ROW_NOTE_LIMIT characters of notes. A path that may not be stored is replaced by PATH_PLACEHOLDER.
COUNT_LIMIT = 2 ** 63
PATH_LIMIT = 1024
FILES_LIMIT = 20000
SNAPSHOTS_LIMIT = 20
ROW_NOTE_LIMIT = 1000
PATH_PLACEHOLDER = "<path not stored: invalid>"
ID_PLACEHOLDER = "<id not stored: invalid>"
SHA256 = re.compile(r"[0-9a-f]{64}")
WORD = re.compile(r"[A-Za-z0-9._/:+-]{1,128}")
# C0 controls, DEL, C1 controls (U+009B is an escape for some terminals) and the bidi overrides and isolates.
UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
SNAPSHOT_SCHEMA = 4
JEV_USD_PER_INPUT_TOKEN = 42e-9
USAGE_LISTED = 20
USAGE_SCHEMA = (
    """CREATE TABLE call (
  id INTEGER PRIMARY KEY,
  started_at TEXT NOT NULL,
  phase TEXT NOT NULL,
  mode TEXT NOT NULL,
  approved INTEGER NOT NULL,
  approval_note TEXT,
  subcommand TEXT NOT NULL,
  repo TEXT NOT NULL,
  snapshot TEXT,
  supercov_version TEXT, model TEXT,
  input_tokens INTEGER, output_tokens INTEGER, cached_input_tokens INTEGER,
  est_usd REAL,
  status INTEGER,
  finished_at TEXT,
  note TEXT
)""",
    """CREATE TABLE sent_file (
  call_id INTEGER NOT NULL REFERENCES call(id),
  path TEXT NOT NULL, bytes INTEGER, sha256 TEXT,
  cached INTEGER
)""",
    "CREATE INDEX call_started ON call(started_at)",
    "CREATE INDEX sent_file_call ON sent_file(call_id)",
)
# Where each online command leaves its result, under `<cwd>/.supercov/`.
USAGE_LANES = {
    "quality": "quality", "quality patch": "quality",
    "security": "security", "security patch": "security",
    "assess": "assess",
}

# Loopback and Unix sockets stay open: the measured test command may need a local database.
# Measured on macOS 26.1 (2026-11-27) with a probe: bind, connect and accept on loopback and
# on a Unix socket work; TCP to 1.1.1.1:443 and UDP to 8.8.8.8:53 fail with EPERM. Separate
# bind, inbound and outbound rules are needed. A single `(allow network* (local ip
# "localhost:*"))` also let the external connect through, because its local end matched.
# Name lookups still work, since they go through a system service; connections fail.
# Measured again on macOS 26.6.2 (2026-11-28), one rule removed at a time: the bind and the
# inbound rule overlap. For a Unix socket either one alone is enough for bind, listen, accept
# and connect; for loopback the inbound rule alone is enough, but the bind rule alone is not
# (listen fails). With both removed, bind fails with EPERM. All of them stay, so that no single
# OS version decides. A test that drops only the loopback bind rule or only one Unix rule
# cannot fail (equivalent mutants). Both outbound rules and the loopback inbound rule are needed.
SANDBOX_PROFILE = """(version 1)
(allow default)
(deny network*)
(allow network-bind (local ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
(allow network-outbound (remote ip "localhost:*"))
(allow network-bind (local unix-socket))
(allow network-inbound (local unix-socket))
(allow network-outbound (remote unix-socket))
"""

# Words after `quality` and `security` that read a saved assessment and never ask Jev (Supercov
# changelog 1.0.0; for `security` run 2026-11-28 without key and network, see the docstring).
# `quality clean` is listed in `quality --help`. `security clean` exists but is missing from
# `security --help`; see UNLISTED.
READ_ONLY_QUALITY = {"gaps", "file", "scope", "snapshots", "show", "diff", "clean"}
READ_ONLY_SECURITY = {"gaps", "file", "scope", "snapshots", "show", "diff"}
READERS = {"quality": READ_ONLY_QUALITY, "security": READ_ONLY_SECURITY}
# Words the binary knows although its `--help` does not list them. `security clean` needs no key
# and no network and removes the saved assessments (measured 2026-11-28 in a scratch copy:
# "Removed 22 saved security assessment(s)"). Fail closed: refused offline, and refused online
# too, where it would be logged as a send although nothing goes to Jev.
UNLISTED = {"security": {"clean"}}
OFFLINE_COMMANDS = {"--", "--exact-attribution", "diff", "report", "merge", "import", "docs"}

# `runs`, from Supercov 4.28.0 (`runs --help`, `runs <id> --help`, `docs cli`; read 2026-11-28).
# Re-check every table below on each version bump. Shape: `runs [list options]`,
# `runs clean ...`, `runs <id> [query] [options]`; `check`, `patch` and `report` also work
# without an id and then read `latest`. The binary rejects a `--` and an `--option=value`.
RUN_ID = re.compile(r"latest|run_[0-9a-f]+")
RUNS_WITHOUT_ID = {"check", "patch", "report"}
RUNS_QUERIES = {
    "files", "gaps", "file", "line", "decision", "test", "kinds", "runners", "scope", "source",
    "minimize", "tests", "assertions", "check", "patch", "report",
}
RUNS_TESTS_QUERIES = {"affected", "without-evidence"}
RUNS_VALUE_OPTIONS = {
    "--filter", "--offset", "--limit", "--kind", "--runner", "--tag", "--title", "--test-file",
    "--test", "--metric", "--group", "--depth", "--sort", "--format", "--output", "--base",
    "--min-lines", "--min-statements", "--min-functions", "--min-branches", "--min-mcdc",
    "--annotate", "--max-annotations", "--keep", "--from-file", "--target",
}
RUNS_FLAG_OPTIONS = {
    "--json", "--files", "--names", "--ran-changed", "--asserting", "--all", "--weak",
    "--dry-run", "--force", "--per-file",
}
ASSESS_REASON = "`assertions assess` sends source code to Jev"
# Added to an offline refusal when `online` would take the same arguments (see main).
ONLINE_HINT = "Online use: `+supercov online ...` (see the coverage skill)"
# Signals that class Signals passes on to the binary. A terminal sends INT (Ctrl-C), QUIT (Ctrl-\)
# and HUP (terminal closed) to its foreground process group; TERM comes from `kill`.
FORWARDED = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)


def say(message):
    """One line on stderr. Never raises: a stderr that is closed (`2>&-`) or broken (`... 2>&1 | head` after
    `head` has left) must change neither the exit status nor what the wrapper does next. With no stderr at all
    `print(file=None)` would write to stdout, so the message is dropped instead."""
    if sys.stderr is None:
        return
    try:
        print(f"+supercov: {message}", file=sys.stderr)
    except (OSError, ValueError):
        # The text that did not go out stays in the stream, and the flush when the process ends would fail
        # again and turn the exit status into 120 (measured 2026-11-28). A stream that takes everything
        # replaces it; the binary keeps the descriptor 2 it was given.
        try:
            sys.stderr = open(os.devnull, "w")
        except OSError:
            sys.stderr = None


def runs_verdict(tokens):
    """Return (allowed, reason) for the arguments after `runs`. Fail closed."""
    if "assess" in tokens:
        # Also as the value of an option: a table error must not let `assess` slip through.
        return False, ASSESS_REASON
    positionals = []
    skip = False
    for token in tokens:
        if skip:
            skip = False
        elif token in RUNS_VALUE_OPTIONS:
            skip = True
        elif token in RUNS_FLAG_OPTIONS:
            pass
        elif token.startswith("-"):
            return False, f"unknown `runs` option `{token}`"
        else:
            positionals.append(token)
    if not positionals:
        return True, ""  # runs, runs --limit 5
    first, rest = positionals[0], positionals[1:]
    if first == "clean":
        if rest:
            return False, "`runs clean` takes no further word"
        return True, ""
    if first in RUNS_WITHOUT_ID:
        rest = positionals
    elif not RUN_ID.fullmatch(first):
        return False, f"unknown `runs` word `{first}`: expected a run id, `latest` or `clean`"
    if not rest:
        return True, ""  # runs <id>: the run summary
    query = rest[0]
    if query not in RUNS_QUERIES:
        return False, f"unknown `runs` query `{query}`"
    if query == "tests" and len(rest) > 1 and rest[1] not in RUNS_TESTS_QUERIES:
        return False, f"unknown `runs tests` query `{rest[1]}`"
    return True, ""


def offline_verdict(args):
    """Return (allowed, reason). Fail closed: an unknown command or `runs` query is refused.

    `--help` and `-h` before a `--` pass for every command: the binary prints its help and does
    nothing else (measured 2026-11-28 for quality, security, runs and `runs <id> assertions assess`).
    """
    head = args[: args.index("--")] if "--" in args else list(args)
    if "--" in args and not head:
        return True, ""  # supercov -- <test command>
    if not args:
        return False, "no command given"
    first = args[0]
    if first in ("--version", "-V") or "--help" in head or "-h" in head:
        return True, ""
    if first in OFFLINE_COMMANDS:
        return True, ""
    if first == "runs":
        return runs_verdict(args[1:])
    if first in READERS:
        if len(head) > 1 and head[1] in READERS[first]:
            return True, ""
        if len(head) > 1 and head[1] in UNLISTED.get(first, ()):
            return False, f"`{first} {head[1]}` is missing from `{first} --help`; it removes saved assessments"
        return False, f"`{first}` sends source code to Jev"
    return False, f"unknown command `{first}`"


def resolve_key():
    """Return (environment updates, source). Updates is None when no key exists."""
    if os.environ.get("TYPESAFE_API_KEY", "").strip():
        # Deliberate manual override: the caller's provider settings stay as they are.
        return {}, "env"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    try:
        value = (Path(base) / "sops-nix" / "secrets" / SECRET_NAME).read_text().strip()
    except OSError:
        value = ""
    if not value:
        return None, "none"
    return {
        "TYPESAFE_API_KEY": value,
        "TYPESAFE_BASE_URL": OPENROUTER_URL,
        "TYPESAFE_DEFAULT_MODEL": OPENROUTER_MODEL,
    }, "sops"


def state_dir():
    """`$XDG_STATE_HOME/supercov`, where `online.log` and `usage.db` live."""
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "supercov"


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def state_directory(create):
    """Return the state directory, which must be a real directory and no link.

    The name is looked at with lstat, so a link is refused and never followed: the directory it
    names is foreign, and the wrapper would write its files into it and change its mode (measured
    2026-11-28: a foreign directory went from 0755 to 0700 and got `online.log` and `usage.db`).
    With `create`, a missing directory is made (0700) and one of ours with group or other
    permission bits is tightened, through a descriptor opened without following a link. What
    belongs to someone else is left alone. Raises ValueError for a link or a non-directory, and
    OSError for the rest (FileNotFoundError, when there is no directory and no `create`).
    """
    directory = state_dir()
    try:
        info = os.lstat(directory)
    except FileNotFoundError:
        if not create:
            raise
        directory.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.mkdir(directory, 0o700)
        except FileExistsError:  # another call was first
            pass
        info = os.lstat(directory)
    if stat.S_ISLNK(info.st_mode):
        raise ValueError(f"{directory.name} is a symbolic link, which is not followed")
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"{directory.name} is not a directory")
    if create and info.st_mode & 0o077 and info.st_uid == os.geteuid():  # made earlier with the umask's mode
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_NOCTTY)
        try:
            os.fchmod(fd, 0o700)
        finally:
            os.close(fd)
    return directory


def open_regular_fd(path, flags=os.O_RDONLY, mode=0o600):
    """Open `path` and return a descriptor of a regular file. Never waits, never follows a link.

    The file system decides what a name is, and the name is in a directory that a call of Supercov
    (or a repository that holds a `.supercov/` of its own, or a state directory that something else
    wrote into) has filled. O_NONBLOCK: opening a FIFO waits for the other end for ever, and the
    wrapper would never write its closing line (measured 2026-11-28: a FIFO named manifest.json held
    the wrapper past a timeout of 20 s; a FIFO named online.log held it for good, and Ctrl-C could not
    end it, because PEP 475 retries an open that a handler interrupted). O_NOFOLLOW: a link as the
    last part of the name, to a device such as /dev/zero or to a file elsewhere, is refused. O_NOCTTY:
    a terminal that stands there never becomes the controlling terminal of the wrapper. The kind is
    checked on the descriptor (`fstat`), not on the name, so nothing can change between the check and
    the use. Raises ValueError for a link and for a file of another kind (directory, FIFO, socket,
    device), OSError for the rest.
    """
    name = Path(path).name
    try:
        fd = os.open(path, flags | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_NOCTTY, mode)
    except OSError as error:
        if error.errno == errno.ELOOP:  # what O_NOFOLLOW says about a link
            raise ValueError(f"{name} is a symbolic link, which is not followed") from None
        if error.errno in (errno.ENXIO, errno.EISDIR):  # a FIFO that nobody reads, a directory opened for writing
            raise ValueError(f"{name} is not a regular file") from None
        raise
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{name} is not a regular file")
    except BaseException:
        os.close(fd)
        raise
    return fd


def check_sidecars(path):
    """Refuse a database whose journal, -wal or -shm file is no regular file.

    SQLite opens `usage.db-journal` for reading (is there a hot journal?) before it reads anything
    else, without O_NONBLOCK: a FIFO of that name held `+supercov usage` and every online call for
    good (measured 2026-11-28, found while fixing the same hang for `online.log` and `usage.db`).
    A missing file is the normal case. Raises ValueError, OSError for the rest.
    """
    for suffix in ("-journal", "-wal", "-shm"):
        try:
            info = os.lstat(f"{path}{suffix}")
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"{Path(path).name}{suffix} is not a regular file")


def log_online(mode, approved, source, command, status, sig=None):
    """One line per log event. Never the key, the source or the repository name.

    Cannot raise: a log that is not writable (or no regular file, or in a state directory that is
    a link) is reported on stderr, and the caller keeps the exit status of the binary. `command` is
    a fixed name from online_command, never user text. `sig` is the number of the first signal that
    was passed on to the binary; the line then ends in ` sig=INT` (TERM, HUP, QUIT).
    """
    path = state_dir() / "online.log"
    tail = f" sig={signal.Signals(sig).name[3:]}" if sig else ""
    line = f"{utc_now()} mode={mode} approved={int(approved)} key={source} cmd={command} status={status}{tail}\n"
    try:
        state_directory(create=True)
        fd = open_regular_fd(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
        with os.fdopen(fd, "a") as stream:
            stream.write(line)
    except (OSError, ValueError) as error:
        say(f"cannot write the online log {path}: {getattr(error, 'strerror', None) or error}; the call goes on")


class UsageError(Exception):
    """The usage database cannot be used as it is (for example a schema this version does not know)."""


def reason(error):
    """One line that says what went wrong, for stderr and for `note`."""
    if isinstance(error, OSError) and error.strerror:
        text = f"{error.strerror}: {error.filename}" if error.filename else error.strerror
    else:
        text = str(error) or type(error).__name__
    return " ".join(text.split())[:300]


def retrying(operation):
    """Return operation(); while the database is locked, try again for up to USAGE_WAIT seconds.

    The deadline is read from the clock, not added up from the sleeps (see the docstring), so the
    wait stays about two seconds under any scheduling. Any other error, and the lock after the
    deadline, goes to the caller. `operation` must leave nothing behind when it fails.
    """
    deadline = time.monotonic() + USAGE_WAIT
    while True:
        try:
            return operation()
        except sqlite3.OperationalError as error:
            if "locked" not in str(error) or time.monotonic() >= deadline:
                raise
            time.sleep(0.02)


@contextlib.contextmanager
def write_transaction(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def open_usage_db(create):
    """Return a connection to usage.db (autocommit mode; use write_transaction for writes).

    With `create`, the directory (0700), the file (0600, created before SQLite can create it with
    the default mode; the -wal and -shm files get the mode of the main file), WAL mode and the
    schema are set up. A directory or a file that exists with group or other permission bits is
    tightened if it is ours (the file through its open descriptor, so that no other file is meant).
    A link in the place of the directory or of the file is refused, and so is anything that is no
    regular file (`state_directory`, `open_regular_fd`): a link used to be followed, and a foreign
    SQLite file got the tables of the record and a new mode (measured 2026-11-28). Without
    `create` the database must exist and is opened read-only. SQLite's own
    busy timeout is off: a caller that can meet a lock wraps the whole use in `retrying`. Raises
    sqlite3.Error, OSError or UsageError; the caller decides what that costs.
    """
    path = state_dir() / "usage.db"
    try:
        state_directory(create)
        check_sidecars(path)
        # Opened here without waiting and without following a link, and closed again: SQLite opens the name
        # itself afterwards, so this is the check that a FIFO, a link, a directory or a terminal stands there.
        fd = open_regular_fd(path, os.O_RDWR | os.O_CREAT if create else os.O_RDONLY)
    except ValueError as error:
        raise UsageError(str(error)) from None
    try:
        info = os.fstat(fd)
        if create and info.st_mode & 0o077 and info.st_uid == os.geteuid():  # made earlier, or by a tool that used another mode
            os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    if create:
        conn = sqlite3.connect(path, timeout=0, isolation_level=None)
    else:
        conn = sqlite3.connect(f"{Path(os.path.abspath(path)).as_uri()}?mode=ro", uri=True, timeout=0, isolation_level=None)
    try:
        if create:
            conn.execute("PRAGMA synchronous=NORMAL")
            if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
                conn.execute("PRAGMA journal_mode=WAL")
                with write_transaction(conn):
                    if conn.execute("PRAGMA user_version").fetchone()[0] == 0:  # another call may have been first
                        for statement in USAGE_SCHEMA:
                            conn.execute(statement)
                        conn.execute(f"PRAGMA user_version={USAGE_VERSION}")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version != USAGE_VERSION:
            raise UsageError(f"{path} has schema version {version}, this +supercov knows {USAGE_VERSION}")
    except BaseException:
        conn.close()
        raise
    return conn


@dataclasses.dataclass
class Found:
    """What a finished call left behind, as far as it could be read. Paths and counts only."""
    snapshot: str | None = None
    version: str | None = None
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    est_usd: float | None = None
    notes: list = dataclasses.field(default_factory=list)
    files: list = dataclasses.field(default_factory=list)  # (path, bytes, sha256, cached)


def open_regular(path):
    """Open `path` for reading if it is a regular file, and return the stream (`open_regular_fd` says how).

    Raises ValueError for a link and for a file of another kind (directory, FIFO, socket, device),
    OSError for the rest. The file is one that a call of Supercov (or a repository that holds a
    `.supercov/` of its own) has written; a FIFO named manifest.json held the wrapper past a
    timeout of 20 s (measured 2026-11-28 before this was made).
    """
    fd = open_regular_fd(path)
    try:
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def read_json(path, limit=JSON_LIMIT, compressed=False):
    """Parse a JSON file of at most `limit` bytes (decompressed, for `compressed`).

    Asks the stream for `limit + 1` bytes and no more, so that what the file holds, however large
    or endless, costs at most that much time and memory. Raises what open_regular raises, and
    ValueError for a file that is too large.
    """
    with open_regular(path) as raw:
        if compressed:
            with gzip.GzipFile(fileobj=raw) as stream:
                data = stream.read(limit + 1)
        else:
            data = raw.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{Path(path).name} is larger than {limit} bytes")
    return json.loads(data)


def count_of(value):
    """The count if it is an integer with 0 <= v < 2**63, else None: SQLite's INTEGER holds 63 bits (a value
    beyond lost the whole row, measured 2026-11-28), a bool is no count, and a float is none even when it is whole."""
    ok = isinstance(value, int) and not isinstance(value, bool) and 0 <= value < COUNT_LIMIT
    return value if ok else None


def number_of(value):
    """The number as a finite float, else None. An integer beyond the range of a float is none (not an error)."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def dict_of(value):
    return value if isinstance(value, dict) else {}


def word_of(value):
    """`model` and `supercov_version`: at most 128 characters of [A-Za-z0-9._/:+-], else None."""
    return value if isinstance(value, str) and WORD.fullmatch(value) else None


def digest_of(value):
    """`sha256`: 64 lower-case hex digits, else None."""
    return value if isinstance(value, str) and SHA256.fullmatch(value) else None


def plain_text(value):
    """`value` with what UTF-8 cannot encode (a lone surrogate) replaced by `?`, so that SQLite can bind it."""
    return value.encode("utf-8", "replace").decode("utf-8")


def stored_path(value):
    """The path as it may enter the record, or None: at most PATH_LIMIT characters, no UNSAFE character."""
    if len(value) > PATH_LIMIT:
        return None
    text = plain_text(value)
    return None if UNSAFE.search(text) else text


def plus(left, right):
    return right if left is None else left if right is None else left + right


def id_label(name):
    """A snapshot or run name as it may be shown: the name if it is a plain word, else a placeholder."""
    return word_of(name) or ID_PLACEHOLDER


def add_file(found, drops, path, size, digest, cached):
    """Append one file to `found.files`, or count why not: past the limit, or a path that may not be stored."""
    if len(found.files) >= FILES_LIMIT:
        drops["over the limit"] += 1
        return
    text = stored_path(path)
    if text is None:
        drops["invalid"] += 1
        text = PATH_PLACEHOLDER
    found.files.append((text, size, digest, cached))


def drop_notes(drops):
    notes = []
    if drops["invalid"]:
        notes.append(f"{drops['invalid']} file paths not stored (invalid)")
    if drops["over the limit"]:
        notes.append(f"{drops['over the limit']} files over the limit of {FILES_LIMIT} not stored")
    return notes


def read_reason(error):
    """Why a file was not read, in words of the wrapper's own: never a byte of the file.

    The messages of json, gzip and the codecs quote what they choke on (measured 2026-11-28:
    `Not a gzipped file (b'SE')`, and the byte that is no UTF-8), and a note is stored and shown.
    A file error names the file by its own name, not by the path with the snapshot's name in it.
    """
    if isinstance(error, json.JSONDecodeError):
        return "not valid JSON"
    if isinstance(error, UnicodeError):
        return "not valid UTF-8"
    if isinstance(error, (gzip.BadGzipFile, EOFError, zlib.error)):
        return "not valid gzip data"
    if isinstance(error, OSError) and error.strerror and error.filename:
        return f"{error.strerror}: {os.path.basename(error.filename)}"
    return reason(error)


def snapshot_ids(directory):
    """The names of the real directories in `directory`: a plain file or a link is no snapshot."""
    try:
        with os.scandir(directory) as entries:
            return {entry.name for entry in entries if entry.is_dir(follow_symlinks=False)}
    except OSError:
        return set()


def run_signatures(runs):
    """{run id: signature of its assertion-coverage.json}; a call changed the ones whose signature differs.

    Only real directories are runs. The file is looked at with lstat, which never waits and never
    follows a link; a link or a FIFO in its place still has a signature, so that reading it gives a
    note and not a silent "no changed run found". The modification time is part of the signature:
    a result rewritten in place with the same size is a change too.
    """
    signatures = {}
    try:
        with os.scandir(runs) as entries:
            runs_found = [entry for entry in entries if entry.is_dir(follow_symlinks=False)]
    except OSError:
        return signatures
    for entry in runs_found:
        try:
            info = os.lstat(os.path.join(entry.path, "assertion-coverage.json"))
        except OSError:
            continue
        signatures[entry.name] = (info.st_mtime_ns, info.st_size, info.st_ino)
    return signatures


def lane_state(subcommand, root):
    """What exists under `root` (`<cwd>/.supercov`) before the call, to tell later what is new."""
    lane = USAGE_LANES.get(subcommand)
    if lane == "assess":
        return run_signatures(root / "runs")
    if lane:
        return snapshot_ids(root / lane / "snapshots")
    return None


def read_snapshots(directory, before):
    """Read every snapshot of `quality` or `security` that is new since `before`."""
    found = Found()
    new = sorted(snapshot_ids(directory) - before)
    if not new:
        found.notes.append("no snapshot found")
        return found
    if len(new) > SNAPSHOTS_LIMIT:
        found.notes.append(f"{len(new) - SNAPSHOTS_LIMIT} snapshots over the limit of {SNAPSHOTS_LIMIT} not read")
        new = new[:SNAPSHOTS_LIMIT]
    understood = []
    skipped = 0
    drops = {"invalid": 0, "over the limit": 0}
    for snapshot_id in new:
        label = id_label(snapshot_id)  # the name comes from the directory listing: it may be anything
        try:
            manifest = read_json(directory / snapshot_id / "manifest.json")
            schema = manifest.get("schema_version")
            if schema != SNAPSHOT_SCHEMA:
                # The value is the file's: a number is shown, anything else by its type (never its text).
                shown = schema if schema is None or count_of(schema) is not None else f"of type {type(schema).__name__}"
                found.notes.append(f"snapshot schema {shown} not understood")
                continue
            ran = dict_of(manifest.get("usage_this_run"))
            cached = dict_of(manifest.get("usage_from_cache"))
            found.input_tokens = plus(found.input_tokens, count_of(ran.get("input_tokens")))
            found.output_tokens = plus(found.output_tokens, count_of(ran.get("output_tokens")))
            found.cached_input_tokens = plus(found.cached_input_tokens, count_of(cached.get("input_tokens")))
            found.version = found.version or word_of(manifest.get("supercov_version"))
            found.model = found.model or word_of(manifest.get("model"))
            understood.append(label)
            entries = read_json(directory / snapshot_id / "files.json")["files"]
            for entry in entries:
                if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                    skipped += 1
                    continue
                flag = entry.get("cached")
                add_file(found, drops, entry["path"], count_of(entry.get("bytes")), digest_of(entry.get("sha256")),
                         int(flag) if isinstance(flag, bool) else None)
        except Exception as error:  # the structure is the binary's, not ours: whatever is wrong, keep the row
            found.notes.append(f"{label} not read: {read_reason(error)}")
    if skipped:
        found.notes.append(f"{skipped} file entries not understood")
    found.notes.extend(drop_notes(drops))
    if understood:
        found.snapshot = ",".join(understood)
    # Added up as Python integers, which cannot overflow, and only then checked against what SQLite holds.
    found.input_tokens = count_of(found.input_tokens)
    found.output_tokens = count_of(found.output_tokens)
    found.cached_input_tokens = count_of(found.cached_input_tokens)
    if found.input_tokens is not None:
        found.est_usd = found.input_tokens * JEV_USD_PER_INPUT_TOKEN
    return found


def read_assessment(runs, run_id, before):
    """Read the run whose assertion-coverage.json changed during an `assess` call."""
    found = Found()
    after = run_signatures(runs)
    changed = sorted(name for name, signature in after.items() if before.get(name) != signature)
    if run_id != "latest":
        changed = [name for name in changed if name == run_id]
    if len(changed) != 1:
        found.notes.append(f"{len(changed)} runs changed during the call, not one" if changed
                           else "no changed run found")
        return found
    name = changed[0]
    found.snapshot = id_label(name)
    cached = None  # unknown: with requests the record cannot tell which file went into which request
    try:
        coverage = read_json(runs / name / "assertion-coverage.json")
        summary = dict_of(coverage.get("summary"))
        found.model = word_of(coverage.get("model"))
        found.input_tokens = count_of(summary.get("inputTokens"))
        found.est_usd = number_of(summary.get("costUsd"))
        found.notes.append("est_usd is costUsd from Supercov")
        # `requests` is what left the machine. 0 (found by an end-to-end run, 2026-11-29: `requests` 0 and
        # `answersReused` 330) means that every answer came from Supercov's cache and nothing was sent, so
        # every listed file is cached. Anything that is no count (a bool is none) says nothing.
        requests = count_of(summary.get("requests"))
        if requests is None:
            found.notes.append("assess: requests not understood, cached unknown")
        elif requests == 0:
            found.notes.append("assess: 0 requests, all answers reused")
            cached = 1
    except Exception as error:
        found.notes.append(f"assertion-coverage.json not read: {read_reason(error)}")
        return found
    try:
        sources = read_json(runs / name / "assertion-sources.json.gz", SOURCES_LIMIT, compressed=True)
        if not isinstance(sources, dict):  # a list would hand its values, the source text, to list()
            raise ValueError("not a mapping of path to text")
        drops = {"invalid": 0, "over the limit": 0}
        for path in sources:  # the keys only, never a value
            add_file(found, drops, path, None, None, cached)
        found.notes.extend(drop_notes(drops))
    except Exception as error:
        found.notes.append(f"assertion-sources.json.gz not read: {read_reason(error)}")
    return found


def collect(subcommand, run_id, root, before):
    lane = USAGE_LANES.get(subcommand)
    try:
        if lane == "assess":
            return read_assessment(root / "runs", run_id, before)
        if lane:
            return read_snapshots(root / lane / "snapshots", before)
    except Exception as error:
        return Found(notes=[f"result not read: {read_reason(error)}"])
    return Found(notes=[f"no reader for {subcommand}"])


class UsageRecord:
    """The row of one online call. No method raises: the record is optional, the call is not.

    `begin` inserts the row before the binary starts, `finish` fills it in afterwards. Either one
    that fails prints one line on stderr (`finish` is skipped when `begin` failed) and the run goes on.
    """

    def __init__(self, command, phase, mode, approved, run_id=None):
        self.subcommand = "assess" if command == "runs assertions assess" else command
        self.phase = phase
        self.mode = mode
        self.approved = approved
        self.run_id = run_id
        self.row = None
        self.before = None
        self.root = None

    def fail(self, error):
        say(f"usage record not written: {reason(error)}")

    def begin(self):
        try:
            self.root = Path(os.getcwd()) / ".supercov"
            if self.phase == "online":
                self.before = lane_state(self.subcommand, self.root)
            note = os.environ.get("SUPERCOV_APPROVAL_NOTE")
            if note is not None:  # a lone surrogate from a bad byte in the environment cannot be stored
                note = plain_text(note)[:NOTE_LIMIT]
            repo = plain_text(os.getcwd())  # and no more can one from a directory name that is no UTF-8
            self.row = self.write(lambda conn: conn.execute(
                "INSERT INTO call (started_at, phase, mode, approved, approval_note, subcommand, repo)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (utc_now(), self.phase, self.mode, int(self.approved or self.mode == "always"),
                 note, self.subcommand, repo)).lastrowid)
        except Exception as error:  # sqlite3.Error and OSError by design; anything else is no reason to stop either
            self.fail(error)

    @staticmethod
    def write(work, wait=True):
        """Return work(conn), run in one write transaction on usage.db; wait while the database is locked (not with `wait` off)."""
        def attempt():
            conn = open_usage_db(create=True)
            try:
                with write_transaction(conn):
                    return work(conn)
            finally:
                conn.close()
        return retrying(attempt) if wait else attempt()

    def finish(self, status, forwarded=None):
        """Fill in the row. `forwarded` is the number of the first signal that was passed on to the binary, if any:
        the note then says `signal INT forwarded`, and the status is still the binary's own."""
        if self.row is None:
            return
        try:
            found = Found()
            if self.phase == "online":
                found = collect(self.subcommand, self.run_id, self.root, self.before)
            if forwarded is not None:
                found.notes.append(f"signal {signal.Signals(forwarded).name[3:]} forwarded")
            # One line of plain text, whatever a note was made from.
            note = plain_text(UNSAFE.sub(" ", "; ".join(found.notes)))[:ROW_NOTE_LIMIT] or None

            def update(conn):
                conn.execute(
                    "UPDATE call SET snapshot = ?, supercov_version = ?, model = ?, input_tokens = ?,"
                    " output_tokens = ?, cached_input_tokens = ?, est_usd = ?, status = ?,"
                    " finished_at = ?, note = ? WHERE id = ?",
                    (found.snapshot, found.version, found.model, found.input_tokens, found.output_tokens,
                     found.cached_input_tokens, found.est_usd, status, utc_now(), note, self.row))
                conn.executemany(
                    "INSERT INTO sent_file (call_id, path, bytes, sha256, cached) VALUES (?, ?, ?, ?, ?)",
                    [(self.row, *entry) for entry in found.files])
        except Exception as error:
            self.fail(error)
            return
        try:
            self.write(update)
        except Exception as error:
            self.fail(error)
            self.close_row(status)

    def close_row(self, status):
        """The full update failed: set what a row needs not to look like a killed run (status, finished_at).

        One try and no wait: when the failure was a lock, the full update has just waited for it for two seconds.
        The note says that the rest is missing. Failing too costs nothing more: the line for the first failure is out.
        """
        try:
            self.write(lambda conn: conn.execute(
                "UPDATE call SET status = ?, finished_at = ?, note = ? WHERE id = ?",
                (status, utc_now(), "details not stored", self.row)), wait=False)
        except Exception:
            pass


def run_recorded(argv, env, record, signals=None):
    """Run the binary between the record's `begin` and `finish`; return run_child's (status, finished).

    `signals` is the Signals object that has been catching since before the record began, and goes
    on catching until the caller has written the last log line. Without one, the call catches for
    its own duration only.
    """
    if signals is None:
        with Signals() as own:
            return run_recorded(argv, env, record, own)
    record.begin()
    status = None
    try:
        status, finished = run_child(argv, env, signals)
    finally:
        record.finish(status, signals.forwarded[0] if signals.forwarded else None)
    return status, finished


def run_logged(argv, env, record, mode, approved, source, command, dry_run):
    """Run the binary between the two lines of online.log; return run_child's (status, finished).

    The signal handlers are installed before the first line and stay until the process ends, so
    that no part of the call in between, neither the record nor the log, and no moment after the
    last line, can be ended by a signal. The closing line holds the binary's exit status and, when
    a signal was passed on to the binary, the first one as `sig=INT`; `dry-run` takes the place of
    the status only for a dry run that finished with status 0, which the caller turns into exit 75.
    A dry run that failed logs its own status, so that the log and the usage record say the same.
    """
    with Signals() as signals:
        log_online(mode, approved, source, command, "started")
        status, finished = run_recorded(argv, env, record, signals)
        log_online(mode, approved, source, command,
                   "dry-run" if dry_run and finished and status == 0 else status,
                   signals.forwarded[0] if signals.forwarded else None)
    return status, finished


def exit_status(returncode):
    return returncode if returncode >= 0 else 128 - returncode


def bypass_proxy(env):
    """Add `127.0.0.1` to NO_PROXY and no_proxy in `env` and return it. The proxy variables stay.

    Supercov 4.28.0 embeds ureq 3.4.2, which sends even the loopback URL to the proxy that
    HTTP_PROXY, HTTPS_PROXY or ALL_PROXY names. Run 2026-11-28 against the pinned binary with a
    dummy key, TYPESAFE_BASE_URL=http://127.0.0.1:9 and a listener standing in for the proxy:
    each of the six spellings (upper and lower case) made the binary send a CONNECT to the
    listener; with NO_PROXY=127.0.0.1 the listener saw nothing. Entries that did not help:
    `localhost`, `127.0.0.0/8`, `127.0.0.1:9`, and `127.0.0.1` after a space in the list. When
    NO_PROXY is set, no_proxy is ignored. So the entry is exactly `127.0.0.1`, the existing
    entries of both spellings are kept and stripped, and both spellings get the same list.

    The proxy variables stay because the measured test command inherits the environment and may
    need the proxy for its own downloads. Limit: a test command that must reach 127.0.0.1
    through a proxy loses that route.
    """
    entries = []
    for name in ("NO_PROXY", "no_proxy"):
        for entry in env.get(name, "").split(","):
            entry = entry.strip()
            if entry and entry not in entries:
                entries.append(entry)
    if LOOPBACK not in entries:
        entries.append(LOOPBACK)
    env["NO_PROXY"] = env["no_proxy"] = ",".join(entries)
    return env


class Signals:
    """Catches the FORWARDED signals from `__enter__` to `__exit__` and passes them on to the binary.

    One object spans the whole online call: the first log line, the start of the usage record, the
    run, the end of the record and the closing log line. Without that, a Ctrl-C during the lock wait
    of the record's end (up to two seconds) or during the reading of the snapshot files ended the
    wrapper with the signal's status, lost the closing log line and left the row unfinished.
    Three kinds of signal are told apart:
      held      before the binary exists (during the start of the record, or while Popen runs):
                run_child passes them on once the binary exists, or does not start it at all
      received  while the binary lives: passed on at once, to the binary's process group (the
                binary and its children get it once); `forwarded` lists them, the first is the one
                the log and the record name. The exit status is the binary's own
      late      after the binary has ended: noted here and nothing else. The exit status stays the
                binary's, the record is finished and the closing line is written
    The handlers are never put back: the last moment of the process, after the closing log line,
    must not end it with the signal's status either (measured 2026-11-28: -15 in 1 of 40 runs,
    although the binary had exited 3 and the record was complete). The process ends right after.
    """

    def __init__(self):
        self.received = []  # in order
        self.held = []  # the part of `received` that came before the binary existed
        self.forwarded = []  # what was passed on to the binary, in order
        self.late = []
        self.child = None
        self.ended = False

    def forward(self, number):
        """Pass `number` on to the process group of the binary, which leads its own session (so the group
        is its pid): the binary and the children that it started get it once. The group may be gone."""
        self.forwarded.append(number)
        try:
            os.killpg(self.child.pid, number)
        except OSError:
            pass

    def handle(self, number, _frame):
        if self.ended:
            self.late.append(number)
            return
        self.received.append(number)
        if self.child is None:
            self.held.append(number)
        else:
            self.forward(number)

    def __enter__(self):
        for number in FORWARDED:
            signal.signal(number, self.handle)
        return self

    def __exit__(self, *_exception):
        pass  # the handlers stay: see the class docstring


def run_child(command, env, signals=None):
    """Run the binary and return (status, finished).

    The binary gets its own session, so a signal that a terminal sends to the whole foreground
    process group (Ctrl-C, Ctrl-\\, a hangup) reaches the wrapper only, and the wrapper passes
    each FORWARDED signal on exactly once. In the same group the binary got a Ctrl-C twice, and
    many CLIs read the second one as "quit without cleanup". A new process group instead of a
    session would stop the binary at its first terminal read or write (see the module
    docstring). The wrapper waits for the binary and returns its own exit status (128+N if
    signal N really ended it): a signal that was passed on does not replace the status (owner's
    decision 2026-11-28; before, a binary that handled the signal and exited 0 gave 128+N, and a
    send that had completed was reported as interrupted). `finished` is True for a binary that ran
    to its end, except when a signal was passed on and the status is not 0: such a call counts as
    interrupted, so that a dry run is no finished dry run and nobody is told to ask the user. A
    signal that came before the binary was started (while the usage record was begun) stops the
    start: nothing is sent, status 128+N, `finished` False, because there is no binary status to
    return. A binary that cannot start gives (78, False). `signals` is the Signals object of the
    caller; without one, the call catches for its own duration only. Limit: a binary that ignores
    the signal keeps the wrapper waiting; SIGKILL of the wrapper does not stop the binary.
    """
    if signals is None:
        with Signals() as own:
            return run_child(command, env, own)
    if signals.received:
        return 128 + signals.received[0], False
    try:
        child = subprocess.Popen(command, env=env, start_new_session=True)
    except OSError as error:
        say(f"cannot start {command[0]}: {error.strerror or error}")
        return EX_CONFIG, False
    signals.child = child
    for number in list(signals.held):  # each one exactly once; later ones the handler passes on itself
        signals.forward(number)
    code = child.wait()
    signals.ended = True  # a signal from here on is `late`: it no longer concerns the binary
    status = exit_status(code)
    return status, not (signals.forwarded and status != 0)


def online_verdict(args):
    """Return (command, reason): the fixed log name of the Jev command in `args`, or (None, why).

    Fail closed. Only Jev commands may run with the key in the environment. A `--` would start a
    measured test command with it, and a help flag or a reader of saved assessments needs no
    key; for those the reason names the offline form.
    """
    if "--" in args:
        return None, "a `--` would start a test command with the key; run it offline"
    if "--help" in args or "-h" in args:
        return None, "a help flag needs no key; run it offline"
    first, rest = args[0], args[1:]
    if first in READERS:
        if rest[:1] == ["patch"]:
            return f"{first} patch", ""
        if rest and rest[0] in READERS[first]:
            what = "removes saved assessments" if rest[0] == "clean" else "reads a saved assessment"
            return None, (f"`{first} {rest[0]}` {what} and needs no key or network; "
                          f"run it offline: +supercov {first} {rest[0]} (same arguments)")
        if rest and rest[0] in UNLISTED.get(first, ()):
            return None, (f"`{first} {rest[0]}` removes saved assessments and calls no Jev; "
                          f"`{first} --help` does not list it, so the wrapper does not run it")
        return first, ""
    if first == "runs" and rest[1:3] == ["assertions", "assess"] and RUN_ID.fullmatch(rest[0]):
        return "runs assertions assess", ""
    return None, f"`{first}` is no Jev command"


def check_online():
    """Side-effect-free probe: can online use work on this host at all? Starts nothing, logs nothing."""
    if not ALLOW_ONLINE:
        say("online use is off on this host (my.ai.supercov.online = false)")
        return EX_NOPERM
    updates, source = resolve_key()
    if updates is None:
        say(f"no key: set TYPESAFE_API_KEY or provide the sops file {SECRET_NAME}; staying offline")
        return EX_CONFIG
    print(f"online possible (key: {source})")
    return 0


USAGE_HELP = "usage: +supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]"
USAGE_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def parse_usage_args(args):
    """Return (options, error); error is None when the arguments are fine."""
    options = {"since": None, "repo": None, "last": False, "files": False, "json": False}
    rest = list(args)
    while rest:
        word = rest.pop(0)
        if word in ("--last", "--files", "--json"):
            options[word[2:]] = True
        elif word in ("--since", "--repo"):
            if not rest:
                return None, f"`{word}` needs a value"
            options[word[2:]] = rest.pop(0)
        else:
            return None, f"unknown argument `{word}`"
    since = options["since"]
    if since is not None:
        try:
            if not USAGE_DATE.fullmatch(since):
                raise ValueError(since)
            time.strptime(since, "%Y-%m-%d")
        except ValueError:
            return None, f"`--since` takes a date like 2026-11-28, not `{since}`"
    if options["repo"] is not None:
        options["repo"] = os.path.realpath(options["repo"])  # the record holds os.getcwd(), a real path
    return options, None


def printable(text):
    """A recorded text on one line: a newline or an escape sequence in a note must not shape the output.

    Replaces the C0 controls, DEL and the C1 controls (a terminal may read U+009B as an escape) and the
    bidi overrides and isolates (U+202E turns the rest of a line around), as the record's writer does.
    """
    return UNSAFE.sub(" ", text)


def usage_rows(conn, options):
    where, params = [], []
    if options["since"]:
        where.append("started_at >= ?")
        params.append(options["since"])
    if options["repo"]:
        where.append("repo = ?")
        params.append(options["repo"])
    if options["last"]:
        where.append("phase = 'online'")
    sql = "SELECT * FROM call" + (" WHERE " + " AND ".join(where) if where else "")
    sql += " ORDER BY started_at DESC, id DESC" + (" LIMIT 1" if options["last"] else "")
    cursor = conn.execute(sql, params)
    names = [column[0] for column in cursor.description]
    calls = [dict(zip(names, row)) for row in cursor.fetchall()]
    counts = {
        call_id: (sent, cached) for call_id, sent, cached in conn.execute(
            "SELECT call_id, SUM(cached IS NOT 1), SUM(cached IS 1) FROM sent_file GROUP BY call_id")}
    for call in calls:
        call["files_sent"], call["files_cached"] = counts.get(call["id"], (0, 0))
    return calls


def usage_totals(calls):
    totals = {
        "calls": sum(call["phase"] == "online" for call in calls),
        "dry_runs": sum(call["phase"] == "dry-run" for call in calls),
        "files_sent": sum(call["files_sent"] for call in calls),
        "files_cached": sum(call["files_cached"] for call in calls),
        "input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0, "est_usd": 0.0,
    }
    for key in ("input_tokens", "output_tokens", "cached_input_tokens", "est_usd"):
        totals[key] += sum(call[key] or 0 for call in calls)
    return totals


def format_usage(totals, listed, files, shown_files):
    lines = [
        f"calls: {totals['calls']}, dry runs: {totals['dry_runs']}",
        f"files sent: {totals['files_sent']}, files from cache: {totals['files_cached']}",
        f"input tokens: {totals['input_tokens']}, output tokens: {totals['output_tokens']}, "
        f"from cache: {totals['cached_input_tokens']}",
        f"estimated cost: ${totals['est_usd']:.4f} (input tokens at list price; the OpenRouter bill can differ)",
    ]
    if listed:
        lines.append("")
    for call in listed:
        status = "-" if call["status"] is None else call["status"]
        cost = "-" if call["est_usd"] is None else f"${call['est_usd']:.4f}"
        lines.append(
            f"{call['started_at']}  #{call['id']}  {call['phase']}  {call['subcommand']}  exit {status}  "
            f"sent {call['files_sent']}  cached {call['files_cached']}  "
            f"in {call['input_tokens'] if call['input_tokens'] is not None else '-'}  "
            f"out {call['output_tokens'] if call['output_tokens'] is not None else '-'}  {cost}  "
            f"{printable(call['repo'])}")
        if call["approval_note"]:
            lines.append(f"    approval: {printable(call['approval_note'])}")
        if call["note"]:
            lines.append(f"    note: {printable(call['note'])}")
        if shown_files:
            for path, size, _digest, cached in files[call["id"]]:
                lines.append(f"    {'cached' if cached == 1 else 'sent  '}  "
                             f"{'-' if size is None else size:>9}  {printable(path)}")
    return "\n".join(lines)


def run_usage(args):
    """`+supercov usage`: read the record. Starts no binary and needs no key and no network."""
    if args in (["--help"], ["-h"]):
        print(USAGE_HELP)
        return 0
    options, error = parse_usage_args(args)
    if error:
        say(f"{error}. {USAGE_HELP}")
        return EX_USAGE
    path = state_dir() / "usage.db"
    empty = {"calls": [], "totals": usage_totals([])}
    try:
        state_directory(create=False)  # a link or a FIFO in the place of the directory: 65, never followed
        os.lstat(path)  # the database itself is checked when it is opened (open_usage_db), without waiting
    except (FileNotFoundError, NotADirectoryError):
        print(json.dumps(empty, indent=2) if options["json"] else "no usage recorded")
        return 0
    except (OSError, ValueError) as error:
        say(f"cannot read the usage record {path}: {reason(error)}")
        return EX_DATAERR
    with_files = options["files"] or options["last"]

    def read():
        conn = open_usage_db(create=False)
        try:
            calls = usage_rows(conn, options)
            files = {
                call["id"]: conn.execute(
                    "SELECT path, bytes, sha256, cached FROM sent_file WHERE call_id = ? ORDER BY rowid",
                    (call["id"],)).fetchall()
                for call in calls[:USAGE_LISTED]} if with_files else {}
            return calls, files
        finally:
            conn.close()

    try:
        calls, files = retrying(read)
        listed = calls[:USAGE_LISTED]
    except (sqlite3.Error, OSError, UsageError) as error:
        say(f"cannot read the usage record {path}: {reason(error)}")
        return EX_DATAERR
    if not calls:
        print(json.dumps(empty, indent=2) if options["json"] else "no usage recorded")
        return 0
    totals = usage_totals(calls)
    if options["json"]:
        for call in listed:
            if with_files:
                call["files"] = [
                    {"path": p, "bytes": b, "sha256": h, "cached": None if c is None else bool(c)}
                    for p, b, h, c in files[call["id"]]]
        print(json.dumps({"calls": listed, "totals": totals}, indent=2))
    else:
        print(format_usage(totals, listed, files, with_files))
    return 0


def run_online(args):
    if args[:1] == ["--check"]:
        if len(args) > 1:
            say("usage: +supercov online --check (no further arguments)")
            return EX_USAGE
        return check_online()
    approved = args[:1] == ["--approved"]
    if approved:
        args = args[1:]
    if "--approved" in args:
        say("`--approved` goes first: +supercov online --approved <supercov arguments>")
        return EX_USAGE
    if not args:
        say("usage: +supercov online [--approved] <supercov arguments>")
        return EX_USAGE
    command, reason = online_verdict(args)
    if command is None:
        say(f"refused online: {reason}. Online runs only `quality`, `security` (each with "
            "`patch`) and `runs <id> assertions assess`; other commands go through the offline form, "
            "if it allows them")
        return EX_USAGE
    if not ALLOW_ONLINE:
        say("online use is off on this host (my.ai.supercov.online = false)")
        return EX_NOPERM
    mode = os.environ.get("SUPERCOV_JEV", "")
    if mode not in ("ask", "always"):
        say(f"SUPERCOV_JEV is {mode or 'unset'}; online needs `ask` or `always` after the user agreed")
        return EX_NOPERM
    updates, source = resolve_key()
    if updates is None:
        say(f"no key: set TYPESAFE_API_KEY or provide the sops file {SECRET_NAME}; staying offline")
        return EX_CONFIG
    if mode == "ask" and not approved:
        # Show what would be sent. A placeholder key and a dead URL make a send impossible.
        dry_env = bypass_proxy(dict(os.environ))
        dry_env.update({"TYPESAFE_API_KEY": "dry-run", "TYPESAFE_BASE_URL": DEAD_URL})
        dry_args = args if "--dry-run" in args else [*args, "--dry-run"]
        record = UsageRecord(command, "dry-run", mode, False)
        status, finished = run_logged([REAL, *dry_args], dry_env, record, mode, False, source, command, True)
        if not finished:
            return status
        say("dry run only. Ask the user, then repeat with `online --approved`")
        return EX_TEMPFAIL if status == 0 else status
    env = dict(os.environ)
    env.update(updates)
    run_id = args[1] if command == "runs assertions assess" else None
    record = UsageRecord(command, "online", mode, approved, run_id)
    status, _finished = run_logged([REAL, *args], env, record, mode, approved, source, command, False)
    return status


def cli_spec():
    """Source of the man page and the fish completion (plus_cli.py), called at build time.
    `--help` stays what it was: the binary's own help (see offline_verdict)."""
    return {
        "name": "+supercov",
        "summary": "Supercov coverage CLI with the network switched off",
        "usage": [
            "+supercov [--sandbox] -- TEST-COMMAND…",
            "+supercov COMMAND [ARG]…",
            "+supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]",
            "+supercov online --check",
            "+supercov online [--approved] quality|security [patch]",
            "+supercov online [--approved] runs ID assertions assess",
        ],
        "description": [
            "Measures line, branch and MC/DC coverage with Supercov. The wrapper removes every "
            "provider variable from the environment and points the provider URL at a closed "
            "local port, so a command that would send source code to Jev, a hosted model, "
            "fails to connect instead of reaching the internet.",
            "Both allowlists fail closed: a word the wrapper does not know exits 64 and the "
            "binary does not start. `--help` and `--version` go to the binary.",
            "`online` allows the three commands that call Jev (`quality`, `security`, "
            "`runs ID assertions assess`). It needs the Nix option my.ai.supercov.online, "
            "SUPERCOV_JEV set to `ask` or `always`, and a key. Ask the user before the first "
            "online call of a session.",
        ],
        "options": [
            {"flags": ["--sandbox"],
             "desc": "Run the binary under sandbox-exec with external network denied (macOS only)."},
        ],
        "subcommands": [
            {"name": "runs", "summary": "Query a stored run (`latest` or an id), or clean stored runs."},
            {"name": "quality", "summary": "Read saved quality assessments offline; assess online only."},
            {"name": "security", "summary": "Read saved security assessments offline; assess online only."},
            {"name": "report", "summary": "Open a portable interactive HTML report of a run."},
            {"name": "diff", "summary": "Compare two runs: diff OLDER NEWER."},
            {"name": "merge", "summary": "Combine runs; with none named, those on the current source."},
            {"name": "import", "summary": "Add line evidence measured where Supercov could not run: import TRACEFILE --test NAME."},
            {"name": "docs", "summary": "List the bundled guides, or print one as Markdown."},
            {"name": "usage", "summary": "Show what online calls sent to Jev and what they cost.",
             "options": [
                 {"flags": ["--since"], "arg": "YYYY-MM-DD", "desc": "Only calls since that date."},
                 {"flags": ["--repo"], "arg": "DIR", "complete": "dirs", "desc": "Only calls for that repository."},
                 {"flags": ["--last"], "desc": "Only the last call."},
                 {"flags": ["--files"], "desc": "List the files each call sent."},
                 {"flags": ["--json"], "desc": "Machine-readable output."},
             ]},
            {"name": "online", "summary": "Run a command that sends source code to Jev.",
             "options": [
                 {"flags": ["--check"], "desc": "Report whether online use is possible; send nothing."},
                 {"flags": ["--approved"], "desc": "The user agreed to this call (after an `ask` dry run)."},
             ]},
        ],
        "environment": [
            {"name": "SUPERCOV_JEV", "desc": "never, ask or always: how `online` treats Jev calls."},
            {"name": "SUPERCOV_APPROVAL_NOTE", "desc": "Short note on the user's approval, stored in the usage record (at most 200 characters)."},
            {"name": "XDG_STATE_HOME", "desc": "Holds supercov/online.log and supercov/usage.db."},
        ],
        "exit_codes": [
            {"code": 64, "desc": "Wrong usage, or a Jev command offline. The binary did not start."},
            {"code": 65, "desc": "`usage`: the record cannot be read."},
            {"code": 75, "desc": "`online` with `ask`: the dry run finished, nothing was sent. Ask the user, then repeat with --approved."},
            {"code": 77, "desc": "Online use refused (option off, or SUPERCOV_JEV not set)."},
            {"code": 78, "desc": "No key, no sandbox-exec, or the online binary cannot start."},
            {"code": "N", "desc": "Anything else is Supercov's own exit code."},
            {"code": "128+N", "desc": "Signal N ended the binary."},
        ],
        "examples": [
            {"cmd": "+supercov -- pytest", "desc": "Measure a test run offline."},
            {"cmd": "+supercov runs latest gaps", "desc": "List the uncovered decisions of the last run."},
            {"cmd": "+supercov online --check", "desc": "Is online use possible? Exit 0 means yes."},
        ],
        "see_also": ["+errlog"],
    }


def main(argv):
    args = list(argv)
    if args and args[0] == "usage":
        return run_usage(args[1:])
    if args and args[0] == "online":
        return run_online(args[1:])
    sandbox = bool(args) and args[0] == "--sandbox"
    if sandbox:
        args = args[1:]
    allowed, reason = offline_verdict(args)
    if not allowed:
        # The hint only where `online` would take these arguments: not for a word it refuses too.
        hint = f". {ONLINE_HINT}" if args and online_verdict(args)[0] else ""
        say(f"refused offline: {reason}{hint}")
        return EX_USAGE
    env = bypass_proxy({k: v for k, v in os.environ.items() if k not in PROVIDER_VARS})
    env["TYPESAFE_BASE_URL"] = DEAD_URL
    command = [REAL, *args]
    if sandbox:
        if not os.path.exists(SANDBOX_EXEC):
            say(f"--sandbox needs {SANDBOX_EXEC}, which exists on macOS only")
            return EX_CONFIG
        command = [SANDBOX_EXEC, "-p", SANDBOX_PROFILE, *command]
    os.execve(command[0], command, env)
    return 0  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
