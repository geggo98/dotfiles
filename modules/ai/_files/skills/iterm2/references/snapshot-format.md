# Snapshot format and restore rules

This page defines the JSON file that `+iterm2 snapshot save` writes and
`+iterm2 snapshot restore` reads. The tests of `+iterm2`
(`modules/_files/iterm2-control/test_iterm2_ctl.py`) take their expected values from this page,
not from the output of the code.

## File

Default location: `$XDG_STATE_HOME/iterm2-control/snapshots/<UTC time>.json`
(`~/.local/state/…` without `XDG_STATE_HOME`). The directory has mode 0700, the file 0600, and
the file appears atomically (written under a temporary name, then renamed).

```json
{
  "v": 1,
  "created": "2026-12-05T16:11:28+00:00",
  "windows": [
    {
      "tabs": [
        {
          "layout": {
            "type": "split",
            "vertical": false,
            "children": [
              {"type": "pane", "kind": "terminal", "profile": "Default",
               "name": "build", "cwd": "/Users/example/project",
               "job": "fish", "command_line": "fish"},
              {"type": "pane", "kind": "browser", "profile": "Web",
               "name": "Docs", "url": "https://example.org/docs/",
               "url_source": "history"}
            ]
          }
        }
      ]
    }
  ]
}
```

## Fields

| Field | Meaning |
|---|---|
| `v` | Format version, always `1`. A reader refuses any other value. |
| `windows[].tabs[]` | Tabs of a window, in tab order. A window has at least one tab. |
| `layout` | A tree. A node is a `split` or a `pane`. |
| `split.vertical` | `true`: the children stand side by side (the divider is vertical). `false`: the children stand one above the other. |
| `split.children` | At least 2 nodes, in screen order (left to right, top to bottom). A tab with one pane has a `pane` as its `layout`, not a split with one child. |
| `pane.kind` | `terminal` or `browser`. iTerm2 marks a browser profile with the profile key `Custom Command` set to `Browser`. |
| `pane.profile` | Name of the iTerm2 profile. |
| `pane.name` | The session name when saved. Informational: a restore does not set it. |
| `terminal.cwd`, `terminal.job`, `terminal.command_line` | Working directory, name of the foreground job, and its command line. `command_line` can hold secrets. |
| `browser.url`, `browser.url_source` | The page and where the URL came from (next section). |

## Where a browser URL comes from

iTerm2 gives a script no URL for a browser pane (measured 2026-12-05 with iTerm2 3.7.4 and the
Python package `iterm2` 2.20): the session variables carry only the host name and the page title.
`+iterm2` therefore reads the newest row of `BrowserHistory` in iTerm2's own database
(`~/Library/Application Support/iTerm2/browserdb-*.sqlite`) for the profile GUID (globally
unique identifier) of the session. It uses the row only if its host equals the pane's live
host name.

| `url_source` | Meaning | Restore |
|---|---|---|
| `history` | The newest history row of this session, same host as the live pane. | The page is loaded. |
| `host-only` | No matching history row. `url` is `https://<host>/`. | Nothing is loaded; the pane stays on its start page and counts as `skip`. |
| `unknown` | Not even a host name. `url` is `null`. | As `host-only`. |

Origin: the owner's wish of 2026-12-05 to save and restore browser tabs; the measurements above
are from the same day. Rationale: the arrangement API stores an `Initial URL`, but it was stale
for one of three panes (it named the search start page where the pane showed a GitHub
repository), so restoring from it opens the wrong page without a sign. Limits: one of three
open panes had a history row on 2026-12-05; whether that depends on the profile or on how the
pane was opened is not measured. A page the user left by a link inside a single-page
application may not appear in the history.

## Restore plan

`snapshot restore` builds a plan first (`--dry-run` prints it) and then runs it. The plan is a
list of operations on symbolic references. A pane reference (`p1`, `p2`, …) is created by
exactly one `window`, `tab` or `split` operation and configured by exactly one `setup`
operation.

1. Every snapshot window becomes a new window. Restore never touches, closes or reuses an
   existing window.
2. The first tab of a window comes from a `window` operation, each further tab from a `tab`
   operation. Both create the first leaf of the tab's layout (the first pane when you follow
   `children[0]` down).
3. To build a `split`, restore first creates one anchor pane per child: the first child's
   anchor is the pane that exists already; each next anchor comes from a `split` operation on
   the previous anchor, in the direction of `split.vertical`. Only then does it descend into
   the children, and each child builds on its own anchor. Reason: at that moment every anchor
   fills the whole region of its child, so one split gives a sibling in the right direction.
4. A `split`, `window` or `tab` operation carries the `profile` of the pane it creates, and for
   a terminal its `cwd`. A browser pane has no `cwd`.
5. After the layout of a tab is built, the tab's `setup` operations follow, one per pane, in
   creation order. A `setup` loads the URL of a browser pane (only `url_source` `history`),
   and with `--run-commands` types the `command_line` of a terminal pane whose `job` is not a
   shell (`sh`, `bash`, `zsh`, `fish`, `dash`, `ksh`, `tcsh`, `csh`, `login`, `nu`) and not
   empty. Without the flag, no command runs.
6. Each pane ends as `ok`, `skip` (a browser pane that could not get its page) or `error` (an
   operation failed; the first message is kept, and every pane that depends on it fails with
   it). One failed pane never stops the others. The summary line reads `<n> ok, <n> skip,
   <n> error`, and the exit code is 1 if any pane is in error.

Origin: the owner's choice of 2026-12-05: a JSON snapshot of windows, tabs, splits, working
directories and browser URLs; commands run again only with `--run-commands`. Rule 3 and the
result classes: the author's design, checked on 2026-12-05 against a live iTerm2 with a nested
layout (3 panes in one tab, one browser tab). Rationale for the flag: a restored `ssh`, a
migration or a deployment would otherwise start without anyone asking for it. Limits:

- Split sizes are not stored or restored; every divider ends at an equal share.
- Window position and size, scrollback, environment, running processes and session names are
  not restored.
- Restore is not idempotent: a second run opens a second set of windows.
- A profile that no longer exists makes its pane an `error`.
- The first load of a domain through the API makes iTerm2 ask the user for approval. Until the
  user answers, the load times out (the pane then shows the error text, not a hang).
