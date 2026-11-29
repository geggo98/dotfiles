# Supercov Usage Record: How It Is Filled

Read this when a row of `+supercov usage` lacks files or tokens, or carries a `note`, or before you rely on the record for a call that was interrupted. What the record holds and how to read it: `supercov-usage.md`. Signals: `supercov-signals.md`. The contract is the docstring of `modules/_files/supercov/supercov.py` in the nix-darwin repository. The notes below were produced on 2026-11-28 by that wrapper with a fake binary that left the named files behind.

## Lifecycle

The row is inserted before the binary starts, with `status` empty, and filled in after the binary returns, also after a forwarded Ctrl-C, SIGTERM, SIGHUP or SIGQUIT: `status` is then the binary's own status (128+N only if the signal ended it), and the note ends in `signal INT forwarded`. A signal that comes while the row is being inserted stops the binary from starting; the row then gets 128+N (`supercov-signals.md`).

`status` stays empty after a SIGKILL of the wrapper. If the full update of the row fails for another reason, a second update sets `status`, `finished_at` and the note `details not stored`, with one try and no wait, so that such a row never looks like a killed run; only if that fails too does `status` stay empty. Measured 2026-11-28 with a test trigger that refused every `sent_file` row: stderr `+supercov: usage record not written: refused by a test trigger`, exit 0, the row `exit 0` with `note: details not stored`. A dry run gets a row with `phase` `dry-run`, no tokens and no files, and `status` is the dry run's own exit code (0 when it finished, although the wrapper then exits 75). A binary that cannot start gives `status` 78. Refused calls, `online --check`, offline calls and coverage runs write nothing.

## The Three Lanes

A lane is one of the three Jev commands, `quality`, `security` and `assess` (`runs <id> assertions assess`), each with its own evidence directory under `.supercov/`; `patch` uses the directory of its command. The wrapper compares what exists under `<cwd>/.supercov/` before and after the call and reads only what is new.

| Command | Read from | What it can tell |
|---|---|---|
| `quality`, `quality patch` | `.supercov/quality/snapshots/<id>/manifest.json` and `files.json`, only with `schema_version` 4 | every file with size, sha256 and `cached`; tokens of this run and from the cache |
| `security`, `security patch` | `.supercov/security/snapshots/<id>/`, same format | the same |
| `runs <id> assertions assess` | `.supercov/runs/<run id>/assertion-coverage.json` and the keys of `assertion-sources.json.gz` | the source and test files given as context, without size or sha256; `cached` from `summary.requests` (below); input tokens and Supercov's own cost |

A snapshot is a directory in `snapshots/` that was not there before the call. A run counts as changed when the modification time, size or inode of its `assertion-coverage.json` changed; with a run id other than `latest`, only that run counts. The file list comes from `files.json`, not from the arguments: a directory argument is one path in the manifest and 8 files in `files.json`.

**`assess` and `cached`.** The wrapper reads `summary.requests` of `assertion-coverage.json` as a count. The integer 0 means every answer was reused and no request left the machine: every file gets `cached` 1, and the note says `assess: 0 requests, all answers reused`. Above 0, `cached` stays unknown, because the record cannot tell which file went into which request, and the files count as sent. A `requests` that is missing, null or no count (a string, a float, a bool, a negative number, a list, an object, 2**63 or more) also leaves `cached` unknown, and the note adds `assess: requests not understood, cached unknown`. Rows written before this rule keep `cached` unknown. Origin: a repeated real `assess` on 2026-11-29 reused all answers and was recorded as `sent 2` (docstring; `supercov-jev-runs.md`). The answer cache (`.supercov/assertions/answers.json`) is not read. Measured with the fixture `assess-reused` (`requests` 0), `usage --last` showed `sent 0  cached 2`, `files from cache: 2`, and the two file lines as `cached`; `--json` gave `files_sent` 0, `files_cached` 2 and `cached` true. With the fixture `assess` (`requests` 35) it showed `sent 2  cached 0`.

**`cached`** is 1 when Supercov answered a file from its own cache and sent nothing for it. A call in which every file was cached has 0 input tokens and costs $0.0000 (measured: the second `quality` of the same file, 7,570 tokens from the cache).

`note` says why something is missing, for example `no snapshot found`, `no changed run found`, `snapshot schema N not understood` or `<id> not read: <reason>`; for `assess` it starts with `est_usd is costUsd from Supercov`. When `manifest.json` was read and `files.json` was not, the row keeps the tokens and has no files. Limit: two calls at the same time in one repository each record the other's new snapshot too.

## What the Wrapper Does Not Read

The files under `.supercov/` come from the binary or from the repository, which can hold a `.supercov/` of its own. The wrapper opens each file without waiting and without following a link, and reads it only if it is a regular file. Origin: on 2026-11-28, before this rule, a FIFO named `manifest.json` held the wrapper past a timeout of 20 s, and it never wrote its closing log line. Rationale: a FIFO, a device or a link to a file elsewhere would block the call or put another file's paths into the record.

| Left behind | `note` |
|---|---|
| a FIFO or a directory named `manifest.json` | `<id> not read: manifest.json is not a regular file` |
| `manifest.json` as a link to `/dev/zero` | `<id> not read: manifest.json is a symbolic link, which is not followed` |
| `files.json` as a link to a real `files.json` | `<id> not read: files.json is a symbolic link, which is not followed` |
| a `manifest.json` of 9,000,000 bytes | `<id> not read: manifest.json is larger than 8388608 bytes` |
| a FIFO named `assertion-coverage.json` | `assertion-coverage.json not read: assertion-coverage.json is not a regular file` |
| a FIFO named `assertion-sources.json.gz` | `est_usd is costUsd from Supercov; assertion-sources.json.gz not read: assertion-sources.json.gz is not a regular file` |
| a link or a plain file in `snapshots/` | `no snapshot found` |
| a link in `runs/` to a run directory elsewhere | `no changed run found` |

Limits: 8 MiB per JSON file (about 10,000 `files.json` entries), 64 MiB for `assertion-sources.json.gz` after decompression; the wrapper reads at most the limit plus one byte, so a file of any size costs at most that much. The directories above those entries, `.supercov`, the lane directory, `snapshots` and `runs`, are followed if they are links.

## What Enters the Row

Values from those files are cleaned before they enter the row or a note. Origin: the fourth review pass of 2026-11-28 (docstring): a lone surrogate or an integer of 2**63 or more lost the whole row, which then looked like the row of a SIGKILL, and 4 MB of source-like text in a `path` was stored as it was. Rationale: the files are the binary's or the repository's and may hold anything; the record must hold paths and counts only.

- A count (tokens, `bytes`) is an integer with 0 <= v < 2**63, else NULL; a bool or a float is none, and so is a sum over snapshots beyond that range.
- `sha256` is 64 lower-case hex digits, else NULL. `model` and `supercov_version` are 1 to 128 characters of `[A-Za-z0-9._/:+-]`, else NULL. `cached` is a JSON boolean, else unknown (counted as sent). A `costUsd` beyond the range of a float is NULL.
- A path is stored only with at most 1024 characters and no C0, DEL or C1 control and no bidi override or isolate (U+202A to U+202E, U+2066 to U+2069). In its place the row gets `<path not stored: invalid>`, and the note says `N file paths not stored (invalid)`. A lone surrogate becomes `?`, also in `repo` and the approval note.
- A call stores at most 20000 files (`N files over the limit of 20000 not stored`) and reads at most 20 new snapshots (`N snapshots over the limit of 20 not read`). A snapshot or run name that is no plain word is shown as `<id not stored: invalid>`.
- A note holds the wrapper's own words, never a byte of a file: `not valid JSON`, `not valid UTF-8`, `not valid gzip data`; a file error names the file by its own name (`No such file or directory: files.json`); a schema note shows a number, `None` or the type (`snapshot schema of type str not understood`). The note is one line without control or bidi characters, at most 1000 characters.

Measured 2026-11-28 at 23:21 UTC with 22 hostile snapshots. The row had `supercov_version` NULL (`"4.28.0\n"`), input tokens NULL (2**63), output tokens 218. The file rows were `ok/file.py` 10 bytes, `<path not stored: invalid>` twice (a newline, 1025 characters) with NULL size and sha256, and `sur?rogate.py`. The note began `2 snapshots over the limit of 20 not read; <id not stored: invalid> not read: No such file or directory: files.json; snapshot schema of type str not understood; q_d not read: not valid JSON` and ended `2 file paths not stored (invalid)`.

Retention, size, and why a record that cannot be written never blocks the call: `supercov-state.md`.
