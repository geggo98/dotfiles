---
name: jira
description: >
  Control JIRA Cloud tickets over the REST API v2: arbitrary status transitions,
  comments, assignee, create issues (including Epics), edit parent/summary/due date,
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
$J --write edit JIRA-3052 --parent JIRA-3000       # attach an existing ticket to an Epic
$J --write edit JIRA-3052 --no-parent                # detach it again
$J --write edit JIRA-3052 --title "…" --due 2026-10-01   # summary and/or due date
$J --write edit JIRA-3052 --no-due                   # clear the due date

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

There is deliberately **no generic alias tier** (no `ATLASSIAN_API_TOKEN`, no
`atlassian_c24_bitbucket_api_token`). It was removed on 2026-08-24: the shell
exported `ATLASSIAN_API_TOKEN` globally holding a *Bitbucket* token, and because
the chain tried every env name before any file, that dead alias outranked the
correct `jira_api_token` file and every call failed. Worse, it failed as **HTTP
404**, since Jira hides issue existence from unauthenticated callers — so it read
as "that ticket does not exist". Do not reintroduce it.

HTTP Basic against the Jira site; httpx puts the token in a header, so it never reaches
the process argv. Missing credentials → exit 2 with a clear hint (no silent 401). A 401
or 404 now also names the source the token came from (`$JIRA_API_TOKEN` vs. the file),
never the token itself.
Exit codes: `0` ok, `1` bad args / gating refusal, `2` missing prereq/credentials,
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

## Related skills

- **`technical-writing`**: how to write the summaries, descriptions and comments
  this skill posts. TL;DR first — see "Writing the prose" above.
- **`bitbucket-pr`**: JIRA ↔ Bitbucket bridge (linked PRs/branches/repos for a ticket) and
  PR management. Shares this skill's credential chain.
