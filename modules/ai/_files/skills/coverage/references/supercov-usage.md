# Supercov Usage Record

Read this after an approved `+supercov online` call, or when the user asks what was sent to Jev or what it cost. The online gate: `supercov-online.md`. How the record is filled, the three lanes (one per Jev command: `quality`, `security`, `assess`) and what the wrapper refuses to read: `supercov-usage-lanes.md`. The contract is the docstring of `modules/_files/supercov/supercov.py` in the nix-darwin repository. The outputs below come from that wrapper on 2026-11-28, with a fake binary that copies the anonymised snapshots in `modules/_files/supercov/fixtures/` (real token counts and sizes, placeholder names); `<repo>` is the working directory.

## What the Agent Does

1. Set `SUPERCOV_APPROVAL_NOTE` on the `online --approved` call itself, as in the example below: the user's approval, quoted in a few words. Keep secrets, keys and the names of third parties out of it. It is stored with that call, cut to 200 characters; set on `usage`, it records nothing.
2. After every approved call, whatever its exit status, show the user the output of `+supercov usage --last`: the paths sent, the tokens and the estimated cost.

```zsh
SUPERCOV_JEV=ask SUPERCOV_APPROVAL_NOTE='"yes, send file01.py"' +supercov online --approved quality scripts/dir02/file01.py
+supercov usage --last
```

Origin: user request of 2026-11-28 ("record what an approved run sent to Jev, paths are enough, and what it cost"). Rationale: the user approves a command, not a file list; a directory argument expands to files nobody named, and the record shows what went out. Limit: the note is the agent's quote, and the wrapper cannot check it; it only replaces a lone surrogate with `?` and cuts it. Rationale for keeping secrets and third-party names out: the note is stored and shown like the rest of the record (global rule `third-party-data.md`).

## Where It Is and What It Holds

`$XDG_STATE_HOME/supercov/usage.db` (default `~/.local/state/supercov/usage.db`): SQLite in WAL mode (`usage.db-wal` and `usage.db-shm` beside it), `user_version` 1, mode 0600, in a directory of mode 0700. An existing database or directory of the user's own with group or other permission bits is set to 0600 or 0700 at the next online call; one that belongs to someone else is left alone, and `+supercov usage` changes no mode (measured 2026-11-28: 0644 and 0755 stayed after `usage` and became 0600 and 0700 after the next online call). Links and other files that are no regular file are refused: `supercov-state.md`.

Table `call` has one row per online call that starts the binary: UTC start and end, `phase` (`online` or `dry-run`), `mode` (`SUPERCOV_JEV`), `approved` (1 for `--approved` or `always`), `approval_note`, `subcommand` (`quality`, `quality patch`, `security`, `security patch`, `assess`), `repo`, snapshot id, Supercov version, model, input, output and cached tokens, `est_usd`, `status` (the call's exit status), `note`. `sent_file` has one row per file Supercov reports for the call: path, size in bytes, sha256 and `cached`.

What the wrapper writes from Supercov's files holds no source text and no key. Of `assertion-sources.json.gz`, which holds the text of every file sent as context, the wrapper reads the keys (the paths) only, and every value from those files is cleaned before it is stored: counts, sha256, model and version must have a fixed form, a path must be short and plain, and notes use the wrapper's own words (rules: `supercov-usage-lanes.md`, "What Enters the Row"). Limit: the approval note is the agent's text, and the wrapper cannot know what it holds.

It does hold the absolute repository path (the working directory of the call) and the approval note. `online.log` deliberately holds neither. Rationale: the record answers "what did which repository send", which needs the path, and it stays local with mode 0600. Limit: those paths can name internal repositories, so do not paste the record into a ticket, a commit or a public repository (global rule `third-party-data.md`).

## Reading It

```zsh
+supercov usage                              # totals, then one line per call, newest first, 20 at most
+supercov usage --last                       # only the newest online call, with its files
+supercov usage --files                      # every listed call with its files
+supercov usage --since 2026-11-28 --repo .  # calls from that UTC day on, from this directory
+supercov usage --last --json                # the same as JSON: {calls, totals}
```

`usage` only reads: it starts no binary and needs no key, no host option and no network. The totals cover every matching call, also those beyond the 20 listed lines. `--repo` compares the real path of the directory. With no database, or no matching call, it exits 0, creates nothing and prints `no usage recorded`; with `--json` (alone or with `--last`) it prints instead:

```json
{
  "calls": [],
  "totals": {
    "calls": 0,
    "dry_runs": 0,
    "files_sent": 0,
    "files_cached": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "cached_input_tokens": 0,
    "est_usd": 0.0
  }
}
```

After a dry run, a directory of 8 files, one file (with an approval note) and the same file again:

```text
calls: 3, dry runs: 1
files sent: 9, files from cache: 1
input tokens: 37907, output tokens: 1962, from cache: 7570
estimated cost: $0.0016 (input tokens at list price; the OpenRouter bill can differ)

2026-11-28T14:32:08Z  #4  online  quality  exit 0  sent 0  cached 1  in 0  out 0  $0.0000  <repo>
2026-11-28T14:32:08Z  #3  online  quality  exit 0  sent 1  cached 0  in 7570  out 218  $0.0003  <repo>
    approval: "yes, send file01.py"
2026-11-28T14:32:08Z  #2  online  quality  exit 0  sent 8  cached 0  in 30337  out 1744  $0.0013  <repo>
2026-11-28T14:32:08Z  #1  dry-run  quality  exit 0  sent 0  cached 0  in -  out -  -  <repo>
```

`+supercov usage --last` on the same record; the file line gives `cached` or `sent`, the size in bytes and the path:

```text
calls: 1, dry runs: 0
files sent: 0, files from cache: 1
input tokens: 0, output tokens: 0, from cache: 7570
estimated cost: $0.0000 (input tokens at list price; the OpenRouter bill can differ)

2026-11-28T14:32:08Z  #4  online  quality  exit 0  sent 0  cached 1  in 0  out 0  $0.0000  <repo>
    cached      20883  scripts/dir02/file01.py
```

`--json` prints every column, plus `files` (`path`, `bytes`, `sha256`, `cached`) with `--files` or `--last`. The text output keeps each recorded text on one line: it replaces C0 controls (U+0000 to U+001F, newline and escape among them), DEL, C1 controls (U+0080 to U+009F) and the bidi overrides and isolates (U+202A to U+202E, U+2066 to U+2069) with a space. Rationale: a note or path comes from the repository and the binary, and a terminal may read U+009B as the start of an escape sequence (measured: an approval note with U+009B, DEL, ESC and a newline printed as one line of spaces and text).

| Exit of `usage` | Meaning |
|---|---|
| 0 | printed, also with no database or no matching call |
| 64 | a wrong argument, such as `--since` without a date; the usage line is on stderr |
| 65 | the record cannot be read: `+supercov: cannot read the usage record <path>: <reason>`; causes below |

Causes of 65, each measured 2026-11-28 at 23:21 UTC:

- a `usage.db` that is no regular file: a FIFO, a directory or a link, also a link to a valid database (`usage.db is not a regular file`, `usage.db is a symbolic link, which is not followed`); `usage` answers at once and never waits for it;
- a state directory that is a link or no directory (`supercov is a symbolic link, which is not followed`, `supercov is not a directory`);
- a `usage.db-journal`, `-wal` or `-shm` that is no regular file (`usage.db-journal is not a regular file`);
- a file that is no SQLite database (`file is not a database`);
- an empty file, or a database with schema version 0 and no tables (`<path> has schema version 0, this +supercov knows 1`). An online call that died after creating the file and before creating the tables leaves this behind; the next online call creates the tables, and `usage` works again;
- a schema version this wrapper does not know, such as 2;
- a lock that keeps the reader out longer than 2.0 s (`database is locked`, after 2.1 s with an exclusive lock on a database in rollback-journal mode). In WAL mode, which the wrapper sets, a writer does not block `usage`: it read at once while another process held an exclusive transaction;
- a file it cannot open: `Permission denied: <path>` for mode 000.

What stays unguarded: `supercov-state.md`, "Limits".

## The Estimate

For `quality` and `security`, `est_usd` is the input tokens at Supercov's published Jev list price, 42 US dollars per billion input tokens (`input_tokens × 42e-9`); output tokens are not priced. Source: `+supercov docs quality`, v4.28.0, read 2026-11-28: "Jev charges for what it reads and nothing for what it writes, at $42 per billion input tokens". It matches Supercov's printed estimate (7,570 tokens: $0.0003). For `assess` it is Supercov's `costUsd`. The OpenRouter bill can differ, and OpenRouter states no price for the model (`supercov-jev-runs.md`). Quote `est_usd` as "estimate", never as the cost.

## What Is Not Recorded

- Calls that bypass the wrapper: the raw binary by its store path, `npx supercov`, another machine.
- Tokens of a dry run: Supercov prints its estimate only to the terminal (`supercov-jev-runs.md`).
- Refused calls, `online --check`, offline calls and coverage runs.
