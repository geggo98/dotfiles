---
name: iterm2
description: "Control the user's iTerm2 with the `+iterm2` command: open tabs and windows, split panes, open pages in iTerm2's built-in browser, send text to a pane and read its screen, and save or restore the whole layout (windows, tabs, splits, working directories, browser URLs) as a JSON snapshot. Use when the user says iTerm, open a tab, split the pane, browser tab, save or restore my terminal layout, arrangement, snapshot of my windows. Not for headless or throwaway interactive CLIs: use the `tmux` skill."
license: Vibecoded
allowed-tools: Read(references/*) Bash(+iterm2 *)
---

# iTerm2 Skill

`+iterm2` talks to the running iTerm2 through its Python API and prints JSON. It works on the
windows the user sees. Use `tmux` for a private session of your own; use `iterm2` when the user
should watch, or when the layout itself is the task.

## Before the first call

- iTerm2 must be running with **Settings > General > Magic > Enable Python API** on. If not,
  every command exits 69 with that hint. Do not change the setting yourself.
- Never type into, close or restart a session that you did not create, unless the user named it.
  `tree` shows which sessions exist; the user's own sessions run their work.

## Commands

| Command | What it does |
|---|---|
| `+iterm2 tree [--full]` | Windows, tabs, split tree, sessions with profile, working directory and foreground job. `--full` adds command lines, which can contain secrets. |
| `+iterm2 tab new [--window ID] [--profile P] [--cwd DIR] [--cmd C]` | A new tab, or a new window without `--window`. Prints the session id. |
| `+iterm2 split SESSION --vertical\|--horizontal [--profile P] [--cwd DIR]` | `--vertical`: the new pane stands beside the old one. `--horizontal`: below it. |
| `+iterm2 browse URL [--window ID] [--split SESSION]` | The URL in the built-in browser (profile `Web`), in a new window, a new tab or a split. |
| `+iterm2 send SESSION TEXT [--no-newline]` | Types the text and presses Return. |
| `+iterm2 read SESSION [--lines N]`, `wait SESSION --pattern RE [--timeout S]` | Prints the visible screen; waits for a regex (exit 3 on timeout). |
| `+iterm2 focus ID`, `close SESSION [--force]`, `title SESSION TEXT` | Activate a session, window or tab; close a session; set a session name. |
| `+iterm2 snapshot save [FILE]` | Saves the layout of all windows. Default file: `~/.local/state/iterm2-control/snapshots/<UTC time>.json`, mode 0600. |
| `+iterm2 snapshot list`, `show FILE` | List or print snapshots. `FILE` is a path, a name in the snapshot directory, or `latest`. |
| `+iterm2 snapshot restore FILE [--dry-run] [--run-commands]` | Opens the saved layout in new windows. See below. |
| `+iterm2 arrangement list\|save NAME\|restore NAME` | iTerm2's own saved arrangements (no browser URLs). |

Exit codes: 0 ok, 1 error, 2 wrong usage, 3 `wait` timed out, 69 iTerm2 API not reachable.

## Save and restore

```bash
+iterm2 snapshot save                      # prints the file, the window count and the pane count
+iterm2 snapshot restore latest --dry-run  # the plan, nothing changes
+iterm2 snapshot restore latest             # new windows; existing ones stay untouched
```

- Restore **always opens new windows**. It never closes or reuses an existing one, and a second
  run opens a second set.
- It rebuilds the split tree, the profile and the working directory of every terminal pane, and
  the page of every browser pane. It does **not** restore split sizes (equal shares), window
  position and size, scrollback or session names.
- `--run-commands` types the saved command line of every pane whose foreground job was not a
  shell. Use it only after the user agreed to it for this restore: a saved `ssh`, a migration
  or a deployment would start again.
- A browser pane whose page iTerm2 could not tell (`url_source` `host-only`) opens on its start
  page and counts as `skip`. The summary line reads `<n> ok, <n> skip, <n> error`.
- The first time the API loads a page from a domain, iTerm2 shows the dialog "A script wants to
  load a URL in this browser session" and the call waits. Tell the user before a restore that
  holds browser panes, and to tick "Remember my choice" and press OK (Cancel is the default
  button). Until they answer, the call ends in a timeout.
- A snapshot holds working directories and command lines. Treat it as private: never commit it,
  never paste it into a ticket or a message.

Format and the exact restore rules: [snapshot-format](references/snapshot-format.md).
What the API cannot do and how that was measured: [api-notes](references/api-notes.md).

## Typical tasks

Open a project layout (editor pane left, two shells right) and tell the user which sessions you made:

```bash
+iterm2 tab new --cwd ~/project            # {"window_id": …, "tab_id": …, "session_id": "A"}
+iterm2 split A --vertical --cwd ~/project # {"session_id": "B"}
+iterm2 split B --horizontal --cwd ~/project
```

Run a command in a pane and wait for it:

```bash
+iterm2 send A 'just build'
+iterm2 wait A --pattern 'BUILD (SUCCESSFUL|FAILED)' --timeout 300
+iterm2 read A --lines 30
```

Open documentation next to the work: `+iterm2 browse https://example.org/docs --split B`.

Origin: the owner's wish of 2026-12-05 for an iTerm2 skill managed through Home Manager that opens and splits tabs, opens browser tabs and saves and restores the state. Rationale for the rules above: the user's sessions run real work, and a restore that starts commands or closes windows without being asked can lose it. Limits: macOS only; needs the running app, so it does nothing over SSH or in a headless run.
