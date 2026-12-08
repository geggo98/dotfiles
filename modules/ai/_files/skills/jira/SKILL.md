---
name: jira
description: >
  Control JIRA Cloud tickets over the REST API v2: arbitrary status transitions,
  comments, assignee, create issues (including Epics), edit parent/summary/due date/components,
  set descriptions, upload/embed attachments, labels, links, watchers, JQL search,
  list an Epic's children in dependency order, and assignable-user lookup. A reliable
  fallback for the Atlassian MCP's gaps (no arbitrary transitions; comment Markdown
  gets mangled to wiki-markup; attachment upload can't see the host filesystem).
  Operations are split into read (no flag), write (--write), and dangerous/destructive
  (--dangerous) tiers, and every overwriting or deleting op is journaled locally so it
  can be undone. Long fields (description, comment bodies) can be read out to a file or a
  pipe and written back, so they can be edited with sed/perl without loading them into
  context. Use for: change ticket status / transition, comment, assign, create issue or
  Epic, attach a ticket to an Epic (--parent), edit parent/summary/due date, read or edit
  a description or comment body, upload/embed/delete attachment, add/remove labels,
  flag or unflag a ticket as an impediment (with a mandatory reason comment),
  link issues, list an Epic's children with their dependency order, search JQL, resolve
  an assignee, or undo a prior change.
argument-hint: "[--write|--dangerous] <command> [args...] | help"
allowed-tools: Read(references/*) Bash(./scripts/jira.sh *) Bash(zsh *) Skill(technical-writing) Read
dependencies: "uv, gtimeout"
---

# JIRA Skill

Controls JIRA Cloud tickets via the REST API v2 through a self-contained Python
(`uv`) client behind a thin zsh wrapper. It fills the gaps the Atlassian MCP leaves
open — most importantly **arbitrary status transitions** (the MCP cannot reach every
workflow status), a **predictable v2 wiki-markup** comment/description body (the MCP
mangles Markdown → wiki: `**x**`→`*x*`, backticks→`{{…}}`), assignee changes, issue
creation, and attachment upload/embed (the MCP server can't see the local filesystem).

## How to run (always use the helper script)

```bash
zsh ${CLAUDE_SKILL_DIR}/scripts/jira.sh $ARGUMENTS
```

> **Important:** Run the script directly (`${CLAUDE_SKILL_DIR}/scripts/jira.sh`). Do
> **not** prefix it with `bash` — it requires zsh and will fail under bash. It runs
> from **any** directory (no git, no `bb`).

## Operation tiers (read / write / dangerous)

Every command belongs to one tier, gated by global flags accepted **anywhere** in the
argument list. `--` ends **global** flag parsing only — per-command flags after it are
still interpreted, so it is *not* a way to pass a body that starts with a dash; use
`--file` or stdin for that:

| Tier | Flag | What it covers |
|---|---|---|
| **read** | *(none)* | Never changes anything. |
| **write** | `--write` | Creates or modifies ticket data. |
| **dangerous** | `--dangerous` (implies `--write`) | Irreversible deletes. |

Running a `write`/`dangerous` command without its flag prints a clear refusal and
does nothing — no partial mutation. This makes read-only inspection safe by default.

## Commands

```bash
J=${CLAUDE_SKILL_DIR}/scripts/jira.sh

# --- read (no flag; every read command also takes --output PATH|-) ---
$J whoami                                  # account behind the token (verify auth)
$J get JIRA-3052                         # status/type/assignee/labels/flagged/updated/description_chars
$J description JIRA-3052                 # the raw description body (read side of describe)
$J status JIRA-3052                      # current status name only
$J transitions JIRA-3052                 # available transitions (id, target, name)
$J comments JIRA-3052 --max 50           # newest comments first (idempotency pre-check)
$J comment-get JIRA-3052 121771          # one comment's raw body (read side of comment-edit)
$J search 'project = PROJ AND status = "In QA"' --max 20   # JQL search
$J links JIRA-3052                       # issue links: id, relation, key, status, summary
$J epic JIRA-3000                        # an Epic's children, dependency-sorted (see below)
$J epic JIRA-3000 --format json --open   # JSON, done children dropped from list and order
$J attachments JIRA-3052                 # id/filename/size/mime/content-url per attachment
$J components PROJ                       # a project's components (id, name); default JIRA_PROJECT_KEY
$J download JIRA-3052 crawllog.zip       # download an attachment (by id or filename)
$J user alex.beispiel@example.com        # resolve accountId (cached; see below)
$J users bob --issue JIRA-3052           # assignable-user search (paged + cached)
$J undo --list --issue JIRA-3052         # list undoable journal entries

# --- write (need --write) ---
# Ticket summaries, descriptions and comments are prose that other people read:
# write them with Skill(technical-writing), drafted by an Opus/Sol-class model —
# see "Writing the prose" below.
$J --write transition JIRA-3052 "In Code Review"   # any status, by name, idempotent
$J --write transition JIRA-3052 61                  # or by transition id
printf '%s' "<wiki body>" | $J --write comment JIRA-3052 -   # body via stdin (no escaping)
$J --write comment JIRA-3052 --file note.md
$J --write comment-edit JIRA-3052 121771 --file note.md      # replace a comment body
$J --write assign JIRA-3052 @me                     # email / accountId / alias / --unassign
$J --write label JIRA-3052 --add security --remove wip
$J --write flag JIRA-3052 "Waiting for team X's approval. Remove once JIRA-3060 is Done; re-check on 2026-12-15."
$J --write unflag JIRA-3052 "JIRA-3060 is Done; the approval arrived."
$J --write flag JIRA-3052 --no-comment              # only when the user wants no comment
$J --write link JIRA-3052 "Blocks" JIRA-3060        # -> 3052 blocks 3060
$J --write link JIRA-3052 "is blocked by" OPS-2328  # the inward phrasing too
$J --write unlink JIRA-3052 72461                      # remove a link (id from `links`)
$J --write watch JIRA-3052                          # add self as watcher (or unwatch)
printf '%s' "<description>" | \
  $J --write create --type Task --label security --summary "[ServiceA] High CVEs (netty)" -
$J --write create --summary "…" --description-file finding.wiki    # or from a file
$J --write create --type Epic --summary "Login Redesign"           # an Epic is just a type
$J --write create --summary "…" --parent JIRA-3000                 # attach to an Epic at creation
$J --write create --summary "…" --component "Beta Team" --component Alpha   # set components at creation
$J --write create --summary "…" --no-component                     # skip the project's default components
$J --write edit JIRA-3052 --parent JIRA-3000       # attach an existing ticket to an Epic
$J --write edit JIRA-3052 --no-parent                # detach it again
$J --write edit JIRA-3052 --title "…" --due 2026-10-01   # summary and/or due date
$J --write edit JIRA-3052 --no-due                   # clear the due date
$J --write edit JIRA-3052 --component Alpha --component "Beta Team"   # REPLACES the whole set
$J --write edit JIRA-3052 --no-component             # clear the components

# --- attachments (write) ---
$J --write attach JIRA-3052 screenshot.png crawllog.zip     # upload only
$J --write comment JIRA-3052 --embed screenshot.png "Error:" # upload + inline !screenshot.png!
$J --write comment JIRA-3052 --embed crawllog.zip "Log:"     # upload + link [^crawllog.zip]
$J --write describe JIRA-3052 --file description.wiki         # replace the description
$J --write describe JIRA-3052 --embed diagram.png "New desc:"

# --- dangerous (need --dangerous) ---
$J --dangerous comment-rm JIRA-3052 121771          # delete a comment (snapshot kept)
$J --dangerous attach-rm JIRA-3052 45231            # delete an attachment (bytes kept)

# --- undo (write) ---
$J --write undo --issue JIRA-3052                    # revert the last change on this ticket
$J --write undo --id 42                                 # revert a specific journal entry
```

- **`transition`** resolves the target status at runtime against the live
  `/transitions` endpoint (case-insensitive, matches the resulting status name) and is
  **idempotent** (already in the target status → no-op). Accepts a numeric transition id too.
- **`comment`** reads the body from **stdin** by default (`-`), so you post exactly the
  wiki-markup you intend without shell-quoting issues.
- **`link` / `unlink`** — the arguments read as a **sentence**: `link A "Blocks" B` means
  *A blocks B*. The middle argument may be the type name (`Blocks`), its outward
  description (`blocks`) or its **inward** one (`is blocked by`), which reverses the
  direction — so you never have to reason about which end of the REST payload is which.
  An ambiguous phrase is refused, not guessed: `"Used by"` is the outward description of
  `Used` **and** the inward one of `Depends`, and the error names both. `link` is
  **idempotent** — an identical link is reported with its id instead of being created a
  second time (Jira duplicates links silently). Every `link` **reads the result back**
  and prints what Jira actually stored, e.g. `JIRA-3333 is blocked by OPS-2328
  (link 72461, type Blocks)`; stdout gets the bare link id. `unlink <KEY> <link-id>`
  takes the id from `links`; `KEY` must be one of the link's two ends, which is the guard
  against deleting the wrong link from a stale id.
- **`comments`** shows the newest `--max` (default 50) and warns on stderr when the ticket
  has more (`Showing newest N of M …`) — raise `--max` before trusting a negative
  idempotency check on a long-history ticket.
- **`create`** defaults to project `$JIRA_PROJECT_KEY` (file `jira_project_key`) and prints the new
  key on stdout; the sizes it actually sent go to stderr (`summary: 37 chars, description:
  1183 chars`). Check that line — a description of `1 char` after a long heredoc means the
  body never arrived. Its description comes from exactly one of `--description TEXT`,
  `--description-file PATH`, `--description-file -` or a bare `-`; combining them is an
  error. `--description -` is honoured too but warns, because `-` is a *filename*
  convention and this used to be read as the literal text `-`.
- **`describe`** **replaces** the description (no merge). The prior text is journaled, so
  `undo` restores it.
- **`flag` / `unflag`** set and clear the Jira field **Flagged** (option `Impediment`).
  The field id differs per site, so the client looks it up by the exact name `Flagged`
  and stops if there is not exactly one match. Both commands are **idempotent**: a ticket
  already in the wanted state gets no PUT, no comment and no undo entry. Every write is
  **read back and verified**; a mismatch exits `3` and keeps the journal entry. The
  comment is posted **after** the field write, so a flag without its explanation can
  happen; the reverse cannot. Exit `3` has two causes (read-back mismatch, failed
  comment); the stderr message names which one, so read it before you act. After a failed
  comment the flag is already set, and running `flag` again posts nothing (idempotent).
  Choose one of the two paths the message prints: post the comment with plain `comment`,
  starting the text with the heading line (`(flag) Flag added` or `(flagoff) Flag
  removed`, then a blank line), or `undo --issue KEY` and run the full command again.
  If the field lookup finds no single `Flagged` field, the command exits `4`. On success
  with a comment, stdout carries only the comment id; with `--no-comment` or when nothing
  changed, stdout is empty. `get --format json` shows `flagged: true|false`; if the field
  lookup fails, `get` warns on stderr and omits the key.

  **The comment is mandatory.** `flag` without text, `--file` or `-` is refused (exit `1`,
  nothing written). `--no-comment` skips it and cannot be combined with text, so "no
  comment" is always a deliberate choice; use it only when the user asks for it. A comment
  that holds only whitespace counts as missing. The script checks that a comment exists,
  not what it says; what it must say is the rule below.

  - **Rule:** the `flag` comment states **why** the ticket is flagged and **when the flag
    can be removed**. Name a date, a condition (for example "once JIRA-3060 is Done") or a
    review interval. The `unflag` comment states why the flag is no longer needed.
  - **Origin:** the user's request of 2026-12-02, when `flag` was added.
  - **Rationale:** without a removal condition, whoever sees the flag later cannot tell
    whether the blocker still exists.
  - **Limits:** the removal condition is advice to the reader, not a timer; nothing
    removes the flag automatically. Write the comment as described under "Writing the
    prose". `flag` and `unflag` add the heading line (`(flag) Flag added` /
    `(flagoff) Flag removed`) themselves, so the text you pass must not repeat it.
- **`create --parent KEY`** attaches the new ticket to an Epic (or any issue) at creation.
  Jira has answered a `parent` write with success while silently not storing it
  ([JRACLOUD-78657](https://jira.atlassian.com/browse/JRACLOUD-78657)), so `create` always
  **reads the parent back**; a mismatch still prints the new key (the ticket exists) but
  exits `3` and tells you to fix it with `edit --parent`.
- **`edit <KEY>`** changes `parent`, `summary`/`title` (an alias for the same field — Jira
  has no separate title) and `due` (`--due YYYY-MM-DD` / `--no-due`) on an existing ticket.
  It is **idempotent**: a flag that already matches the current value is a no-op — no PUT,
  no undo entry — which matters for `--no-parent`, since a null-parent write 500s on an
  issue that has no parent to remove. Every change is **read back and verified**, for the
  same JRACLOUD-78657 reason as `create --parent`; a mismatch exits `3` with the field, the
  wanted value and what Jira actually has, and still journals the attempt so `undo` has
  something to work with. One `edit` call journals as **one** undo entry covering every
  field it changed, so `undo` restores them together.
- **`epic <EPIC-KEY>`** lists every ticket with `parent = EPIC-KEY`, ordered so that a
  blocker/dependency always appears before what needs it. Only four link types carry an
  ordering (measured on this site — not read from Jira's link-type metadata, which has no
  concept of "before"): `Blocks`, `Used`, `Depends`, `Follows`; everything else (`Relates`,
  `Cloners`, …) is shown under each ticket but never reorders anything. Ticket at position N
  is one you could start once everything at a lower `level` is done — `level` is the
  longest dependency chain ending at that ticket, so equal levels can run in parallel; ties
  within a level fall back to the tickets' own Rank (their backlog order), so the list stays
  close to the board unless a dependency forces a swap. A **dependency cycle** (A blocks B
  blocks A) cannot be ordered — those tickets are appended by Rank with `level: "cycle"` and
  a warning on stderr, not silently mis-sorted. `--open` drops `Done`/`Closed` children from
  both the list and the ordering (a finished blocker no longer blocks anything); links to
  tickets outside the Epic are still shown, marked `(outside epic, <status>)`. `--max`
  (default 500) caps how many children are fetched; a cap that truncates the real list warns
  on stderr rather than silently sorting a partial graph.

## Long fields: read, edit, write back

`-` is the stdin filename **everywhere** — a bare `-`, `--file -` and `--description-file -`
all mean the same thing. Inline text, a file and stdin are mutually exclusive; combining
them is an error rather than a silent winner.

Every read command takes `--output`:

| `--output` | Where the payload goes | Use it for |
|---|---|---|
| *(omitted)* | stdout, truncated above `$JIRA_OUTPUT_MAX_BYTES` (32 KiB) | the default — keeps big results out of context |
| `--output PATH` | `PATH`, byte-exact; stdout gets only `PATH<TAB>bytes` | editing a long body without ever loading it |
| `--output -` | stdout, byte-exact and untruncated | piping into `sed`/`perl` |

```bash
# via a file — the long body never enters the conversation
$J description JIRA-3052 --output /tmp/d.wiki
perl -pi -e 's/netty 4\.1\.\d+/netty 4.1.118/g' /tmp/d.wiki
$J --write describe JIRA-3052 --file /tmp/d.wiki

# or as a straight pipe
$J description JIRA-3052 --output - | sed 's/^h2\./h3./' \
  | $J --write describe JIRA-3052 --file -

# same for a single comment
$J comment-get JIRA-3052 121771 --output - | sed 's/typo/fixed/' \
  | $J --write comment-edit JIRA-3052 121771 --file -
```

> In a pipe you **must** spell out `--output -`. Without it the spill guard is active, and
> above 32 KiB it injects a truncation header into the stream. There is deliberately no
> `isatty()` auto-detection: under an agent harness stdout is always a pipe, which would
> disable the context protection entirely.

`get` reports `description_chars` rather than the description itself, so a body can be
size-checked in one call without paying for it: `$J get KEY --format json | jq
.description_chars`. Note that JQL `description IS EMPTY` will not find a ticket whose
description is a stray `-` — it is not empty.

## Attachments & embedding

`attach`, `--attach`, and `--embed` upload via `POST /rest/api/2/issue/<KEY>/attachments`
(multipart, `X-Atlassian-Token: no-check`). Each local file is validated first (regular,
readable, non-empty). ZIPs/binaries work.

| Purpose | Command | Body |
|---|---|---|
| Upload only | `attach <KEY> <file>…` | — |
| Upload while commenting/describing | `comment/describe … --attach <file>` | unchanged |
| Upload **and** embed | `comment/describe … --embed <file>` | wiki reference appended |

Reference syntax (Jira **v2** wiki-markup; `--embed` generates it automatically):
- **Image** (`png/jpg/jpeg/gif/webp/bmp/svg/tif/tiff/ico/heic`): `!name.png!` (inline).
- **Everything else** (ZIP/PDF/log/…): `[^name.zip]` (clickable file link).
- Order is upload-then-body, so a failed upload never leaves a dead reference.

## Components

`create --component NAME` (repeatable) and `edit --component NAME` (repeatable) set the
components of a ticket. `edit --no-component` clears them. Run `components PROJECT` first to see
the valid names. Without `--component` or `--no-component`, `create` sets the default
components that this client holds for the project, if any (next subsection).

- **Names are matched to the project's components without regard to case**, and the exact
  name is what the client sends. A name the project does not have is refused with exit 1 and
  the valid names; nothing is created or changed.
- **`edit --component` replaces the whole set.** To add one component, repeat the existing
  ones as well. No read command of this client shows a ticket's components: `get` omits
  them (checked in `modules/ai/_files/skills/jira/scripts/jira.py`, `cmd_get`, on
  2026-12-08). Read them in Jira or with the Atlassian MCP's `getJiraIssue` (section
  "Fallback"). A request that equals the current
  set changes nothing and says so.
- **Read-back:** `create` and `edit` read the components after the write, because Jira has
  answered success without storing a field (see `--parent`). A mismatch exits 3 and, for
  `create`, still prints the key. `undo` of an `edit` restores the previous components.

Origin: user request of 2026-12-04; before, neither `create` nor `edit` could set a component,
and an agent had to report "set the component by hand". The REST shape (`components` as a
list of `{"name": …}`, `GET /project/<KEY>/components`) is Jira Cloud's documented API v2.
Limits: tested against a mock that reproduces that shape, not against the real site. For
`edit`, the name lookup uses the project in the issue key (the part before the dash). For
`create`, it uses the target project (next subsection).

### Default components for `create`

The client can hold a list of default components per project. This is the client's own
setting, not a setting in Jira's project configuration. `create` sets these components when
the call names no component.

- **Where the default comes from:** the environment variable `JIRA_DEFAULT_COMPONENTS`, else
  the file `jira_default_components` in `$SOPS_SECRETS_DIR` (default
  `$XDG_CONFIG_HOME/sops-nix/secrets`, else `~/.config/sops-nix/secrets`). The value
  is a JSON object that maps a project key to a list of component names:
  `{"PROJ": ["Alpha", "Beta Team"]}`.
- **Which components `create` sets:**
  1. `--component NAME` given: exactly these names. The default is not read.
  2. `--no-component` given (it takes no value, and only `create` and `edit` accept it): no
     components. The default is not read.
  3. Neither: the default entry of the target project. The target project is `--project`,
     else `JIRA_PROJECT_KEY`, else the file `jira_project_key` in `$SOPS_SECRETS_DIR`. A
     project without an entry, or without any default at all, gets no components, and
     stderr says nothing about it. The project key in the JSON must match exactly, including
     case: an entry `"proj"` does not apply to project `PROJ`. An empty variable or an empty
     file counts as "not set".

  `--component` together with `--no-component` exits 1.
- **On success**, stderr names the source, for example
  `JIRA-1234: components set to Alpha, Beta Team (default from file <SOPS_SECRETS_DIR>/jira_default_components)`.
  With the environment variable, the source reads `$JIRA_DEFAULT_COMPONENTS (environment override)`.
- **Errors create no ticket:**
  - The value is no valid JSON, is no JSON object, or has an entry that is not a list of
    non-empty strings: exit 2. The check covers every entry, not only the target project's.
    The message names the source and, for a bad entry, its project key; it never prints the
    component names. The exit-1 message below and the success line do print component
    names: do not copy them into tracked files.
  - A default names a component that the target project does not have: exit 1. The message
    lists the valid names, names the source, and offers `--component NAME` or
    `--no-component` as the way out.
- **`edit` ignores the default.** It changes components only when `--component` or
  `--no-component` is given.

Origin: user request of 2026-12-08. Rationale: in a project where most tickets belong to the
same components, the agent otherwise has to repeat them on every `create`. This reason is
inferred; the request gave none. The names are stored with SOPS (Secrets OPerationS, the
encrypted secret files that sops-nix places in `$SOPS_SECRETS_DIR`) although they are no
credential. They show how the organisation is structured, and this repository is public.
Never write real component names into the repository; use placeholders such as `Alpha` and
`Beta Team`. A value that does not parse or has the wrong shape is an error.
It must not look like "no default", because otherwise tickets would be created without
components and nobody would notice. Limits: this check does not catch a project key with a
typo or the wrong case. Such a project silently gets no components. The feature is tested
only against the mock in `modules/ai/_files/skills/jira/tests/integration_test.sh`,
block "default components for create", not against the real site. At the real site, `components PROJECT` was run
read-only and listed the names (date not recorded; at the latest 2026-12-08).

## Assignable-user search (paged + cached)

`user` and `users` (and `assign`'s email resolution) page through
`/user[/assignable]/search` and cache results in a local SQLite DB. This avoids the
timeouts / **HTTP 429** you hit when repeatedly enumerating a huge user directory (e.g.
`check24`). Cache hits skip the API; `--refresh` forces a re-fetch. `users` needs a
`--project` or `--issue` scope. Tunables: `JIRA_USER_CACHE_TTL` (default 86400s),
`JIRA_USER_SEARCH_CAP` (default 1000), `JIRA_CACHE_DIR`.

## Undo journal

Before any op that **overwrites or deletes** data (`transition`, `comment-edit`,
`assign`, `describe`, `edit`, `label`, `flag`, `unflag`, `comment-rm`, `attach-rm`), the client snapshots the
prior value into a **durable local SQLite journal** (`JIRA_STATE_DIR`, default
`$XDG_STATE_HOME/jira-skill`); `attach-rm` also backs up the attachment bytes so the
delete is reversible. `edit` records only the fields it actually changed, so its undo
touches nothing it did not touch.

- `undo --list [--issue KEY]` — read; shows recent entries (id, time, key, op, status).
- `undo [--issue KEY] [--id N]` — write; applies the inverse of the most recent (or
  chosen) entry and marks it undone.

`undo` of `flag` or `unflag` restores the **field only**. Their comment stays, because
deleting is a dangerous operation; the undo message names the comment id and the
`--dangerous comment-rm` command that removes it.

Restores are honest about their limits: a deleted comment comes back as a **new**
comment (original id/author/timestamps can't be recreated); this is stated in the output.
`link` and `unlink` are journaled too, and their inverses are exact: undo of a `link`
deletes it, undo of an `unlink` re-creates it from the recorded type and both ends. Only
the link **id** changes (ids are not reusable), which the output says. The remaining
additive ops (`comment`, `attach`, `create`, `watch`) overwrite nothing and are not
journaled.

## Credentials

Same chain as the `bitbucket-pr` skill: **one env name, then one file.** The
`$SOPS_SECRETS_DIR` file is the default source; the environment variable is a
deliberate manual override.

- `JIRA_URL` | `jira_url` (required — no built-in default)
- `JIRA_USERNAME` | `jira_username`
- `JIRA_API_TOKEN` | `jira_api_token`
- `JIRA_CLOUD_ID` | `jira_cloud_id` (optional; see "Scoped token" below)
- `JIRA_DEFAULT_COMPONENTS` | `jira_default_components` (optional, `create` only; no
  credential, see "Default components for `create`")

### Scoped token: only the gateway with the Cloud ID works

The `jira_api_token` in use since 2026-12-04 is a scoped token. The site URL (`JIRA_URL`) rejects it
with HTTP 401; only the Atlassian gateway accepts it, at
`https://api.atlassian.com/ex/jira/<cloudId>`. The Cloud ID is the UUID that identifies the Jira site
(tenant) at Atlassian. The client (`modules/ai/_files/skills/jira/scripts/jira.py`) uses the gateway
by default and sends every request there. As a safeguard it also moves an absolute URL that
continues the site URL onto the gateway; a real attachment's `content` URL already points at the
gateway, so this rarely applies.

- **Where the Cloud ID comes from:** the client takes the first of `JIRA_CLOUD_ID`, the sops file
  `jira_cloud_id` (in `$SOPS_SECRETS_DIR`, default `~/.config/sops-nix/secrets`), the cache file
  `$JIRA_CACHE_DIR/cloud-ids.json` (default `~/.cache/jira-skill/cloud-ids.json`, keyed by the exact
  `JIRA_URL`), and a lookup at `<JIRA_URL>/_edge/tenant_info`, which needs no login. It caches a
  looked-up ID, so normally only the first run makes the request; if the cache cannot be written,
  every run repeats the lookup.
- **If the lookup fails** (no answer, or no UUID), the client exits 3 and says to set
  `JIRA_CLOUD_ID`. A `JIRA_CLOUD_ID` that is no UUID exits 2.
- **The Cloud ID needs no sops file, and it never goes into the repository.** It is no credential:
  anyone can read it from `tenant_info` without a login. But it names the
  tenant, and this repository is public. So keep it out of tracked files, command lines and
  documents; write `<cloudId>` in examples. The cache is enough; the sops file `jira_cloud_id` is
  optional and only saves the first lookup. The client masks the Cloud ID as `<cloudId>` in error
  messages, retry notes and the `attachments` listing. Raw JSON from `get --format json` is not
  masked: replace the ID before you copy such output anywhere.
- **`JIRA_API_ROUTE=site`** sends requests to the site URL again. Use it only with a classic,
  unscoped token. `JIRA_GATEWAY_URL` replaces the gateway host; only the tests set it.
- **With a scoped token, a 401 at the site means the wrong route, not an expired token.** Each
  401, 403 or 404 error names the route (`route: gateway` or `route: site`). On `site` it names
  the fix. On `gateway` it names where the Cloud ID came from (never the ID) and says that a
  classic token needs `JIRA_API_ROUTE=site`. Check the route and the Cloud ID before you replace
  the token: a valid Cloud ID of another site also gives 401.
- **Fixing a wrong Cloud ID:** if the error names the cache as its source, delete the entry for
  your `JIRA_URL` in `cloud-ids.json` (or the whole file); the next run looks it up again. If it
  names `$JIRA_CLOUD_ID` or the file `jira_cloud_id`, correct or remove that.

Origin: stated by the user on 2026-12-04, after every call with the new `jira_api_token` failed with
HTTP 401. Measured the same day against the real site, read-only: `/rest/api/2/myself` and
`/rest/api/3/myself` at the site gave 401; `/rest/api/2/myself` and `/rest/api/2/field` at the
gateway gave 200. The classification of the Cloud ID (no credential, but kept out of the public
repository) follows the rule on internal infrastructure in `AGENTS.md`, section "Public
repository: what needs explicit clearance", of the nix-darwin repository that ships this skill
(`modules/ai/_files/skills/jira/`).
Rationale: a scoped token carries no permission for the site URL (inferred from the measurement), so
the route, not the token, decides whether a call works. Caching the Cloud ID removes the need to store it anywhere tracked.
Limits: measured only for `whoami`, `search` and the endpoints named above, and for one attachment
download: its `content` URL was a gateway URL (`<gateway>/ex/jira/<cloudId>/rest/api/<n>/attachment/content/<id>`)
and answered 303 to a media host. Upload and the write commands went through the same
route in the tests against a mock, not against the real site. REST endpoints that the gateway does not serve are out of reach
for this token: the `dev-status` endpoint answered 401 at the gateway. That affects the Jira bridge
of the `bitbucket-pr` skill, not this skill.

There is deliberately **no generic alias tier** (no `ATLASSIAN_API_TOKEN`, no
`atlassian_c24_bitbucket_api_token`). It was removed on 2026-08-24: the shell
exported `ATLASSIAN_API_TOKEN` globally holding a *Bitbucket* token, and because
the chain tried every env name before any file, that dead alias outranked the
correct `jira_api_token` file and every call failed. Worse, it failed as **HTTP
404**, since Jira hides issue existence from unauthenticated callers — so it read
as "that ticket does not exist". Do not reintroduce it.

The client authenticates with HTTP Basic (`JIRA_USERNAME` and `JIRA_API_TOKEN`). It sends each
request to the gateway (subsection "Scoped token" above). httpx puts the token in a header, so it
never reaches the process argv. Missing credentials → exit 2 with a clear hint (no silent 401). A 401
or 404 also names the source the token came from (`$JIRA_API_TOKEN` vs. the file) and the
route, never the token itself. The same holds for a 403.
Exit codes: `0` ok, `1` bad args (also an unknown component name, including one from the default components), bad `JIRA_API_ROUTE` value or gating refusal, `2` missing prereq/credentials (also a `JIRA_CLOUD_ID` that is no UUID, and a malformed default-components value),
`3` API/auth/network, `4` not found, `124` timeout (killed by gtimeout).

## Security

- The client speaks **only issue-scoped endpoints** (`/issue/…`, `/user/…`, `/myself`,
  `/search`, `/issueLink`, `/issueLinkType`, `/attachment/<id>`). It knows **no**
  board/workflow-config endpoints — boards and the workflow itself cannot be changed,
  only individual tickets. `/issueLinkType` is read-only here: it is queried to resolve a
  relation phrase, never to create or edit a link type.
- `create` is pre-set to `$JIRA_PROJECT_KEY` (`--project` / env overrides deliberately).
- `describe` **replaces** the description (journaled for undo). Deletes require the
  explicit `--dangerous` flag and are journaled (with bytes, for attachments).

## Workflow statuses (project `PROJ`)

Global "Any status" transitions — reachable from **every** status, transition name equals
the target status. Runtime source of truth is the `/transitions` endpoint; the id table is
documented for humans in [`references/workflow.md`](references/workflow.md):

`Open, Backlog, To Do, In Progress, In Code Review, In QA, In Test PM, Ready for Release,
Done, Closed` (`In Review` is a decoupled legacy status — no global transition reaches it).

## Writing the prose

Everything this skill posts — summaries, descriptions, comments — is read by
colleagues, not by a machine. Compose it with **`Skill(technical-writing)`**,
which names **JIRA tickets** explicitly and asks for a **TL;DR summary first**.

Two reasons it matters more here than in most places:

- A JIRA description is often read once, by someone deciding whether the ticket
  concerns them. If the point is in the last paragraph, it is not read.
- Descriptions and comments here are **wiki markup**, and long bodies go through
  `--file` / `--output` round-trips (see "Long fields" above). Restructuring a
  finished body into a summary-first one after the fact means another
  read-edit-write cycle, so load the skill before writing, not after.

It covers German and English: match the language the ticket is already in
rather than switching.

**Which model writes:** an Opus- or Sol-class model drafts the text. On any other
model, delegate the draft with a short brief instead of writing it yourself; see
"Which Model Writes" in `technical-writing`. Post the returned draft with
`--file`.

## Fallback: the Atlassian MCP (server `atlassian`)

Use the MCP only when this script cannot do the job: a function is missing, the script has a
bug, or its token (`jira_api_token`) fails. The MCP has its **own token**
(`atlassian_mcp_token`), so one token failing does not take the other down.

- **Tools.** Load them through `ToolSearch`. On the v2 endpoint, 26 tools were listed on
  2026-12-04, among them `searchJiraIssuesUsingJql`, `getJiraIssue`, `transitionJiraIssue`,
  `addOrEditJiraIssueComment`, `listJiraIssueComments`, `editJiraIssue` and `createJiraIssue`.
  Most calls need a `cloudId`: take it from `getAccessibleAtlassianResources` and pick the
  entry that has the Jira product and the URL of `JIRA_URL`. The list holds other sites
  and a Confluence entry too.
- **Check with a real read, never with the tool list.** The list looked complete while every call
  failed with "You don't have permission to connect via API token. Please ask your organization
  admin for access." That message means an org admin has not yet allowed API token
  authentication for the Rovo MCP server. Run one small read first, for example
  `searchJiraIssuesUsingJql` with a bounded JQL.
- **A write through the MCP is as consequential as `--write`.** It has no undo journal here.
  Read the ticket first and report what you changed.

Origin: user request of 2026-12-04. Measured the same day: the v1 endpoint showed only 6
Teamwork Graph tools, v2 showed 26; Basic and Bearer both got HTTP 200 at v2; the first real call
failed with the permission message above. Rationale: two independent credentials and two code
paths make a failure of one recoverable. Limits: no attachment upload tool is among the 26. How the
MCP treats Markdown in comments is not measured. The org switch was still off on 2026-12-04;
remove that sentence once a real read succeeds.

## Related skills

- **`technical-writing`**: how to write the summaries, descriptions and comments
  this skill posts. TL;DR first — see "Writing the prose" above.
- **`bitbucket-pr`**: JIRA ↔ Bitbucket bridge (linked PRs/branches/repos for a ticket) and
  PR management. Shares this skill's credential chain.
