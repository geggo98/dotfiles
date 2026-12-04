---
name: bitbucket-pr
description: "Read and manage Bitbucket Cloud pull requests, comments, and tasks via the `bb` CLI (gildas/bitbucket-cli v0.18.7+), plus build/pipeline status via direct REST (bb has no command for this — see §13). Use when reviewing PR feedback, replying to comments, creating tasks/PRs, marking review tasks done, or checking whether a PR's CI build is green. Also bridges JIRA issues to their linked Bitbucket PRs/branches/repos via Jira's dev-status API — find the PR(s) for a JIRA key (e.g. JIRA-1234), even in repos that aren't cloned locally."
allowed-tools: Bash(./scripts/bitbucket_pr.sh *) Bash(./scripts/bitbucket_pr_comments.sh *) Bash(./scripts/bitbucket_pr_tasks.sh *) Bash(./scripts/bitbucket_jira.sh *) Bash(./scripts/bitbucket_pr_reviewers.py *) Bash(./scripts/bitbucket_pr_status.py *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py *) Bash(${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_status.py *) Bash(zsh *) Skill(technical-writing)
dependencies: "bb (Bitbucket CLI, installed via Nix on this host), jq, curl (JIRA bridge), uv (runs the reviewer REST helper bitbucket_pr_reviewers.py and the build-status REST helper bitbucket_pr_status.py — httpx/pyyaml, each pinned in its own .py.lock). REST credentials reuse bb's config-cli.yml profile (or BITBUCKET_USER / BITBUCKET_APP_PASSWORD). JIRA bridge credentials: files jira_url / jira_username / jira_api_token in ~/.config/sops-nix/secrets, overridable per invocation via JIRA_URL / JIRA_USERNAME / JIRA_API_TOKEN"
---

# Bitbucket Pull Request Skill

A wrapper around `bb` (Bitbucket Cloud CLI) exposing **stable, read- and safe-write** operations on PRs, comments, and tasks. Destructive operations (`merge`, `decline`, any `delete`) are intentionally **not** wrapped — use raw `bb` with explicit user approval if you really need them.

> **Agent sandbox limitation in this environment:** `bb` does not work reliably inside agent sandboxes. This also affects the wrappers that invoke it. For sandbox failures, run the same command through an approved execution mechanism **outside the sandbox**, in a normal shell with access to the usual configuration and credentials. Starting another `zsh` inside the sandbox does not remove its restrictions. Preserve the target repository, working directory, and existing authorization requirements. If outside-sandbox execution is unavailable or denied, give the user the exact command and working directory to run in their terminal; do not bypass the restriction. Do not change credentials merely because the sandboxed call failed.

> **⚠ Run these scripts from inside the target repository's git working tree, by their absolute `${CLAUDE_SKILL_DIR}/scripts/…` path — never `cd` into the skill directory.** `bb` resolves the workspace and repository from the **git remote of the current directory** (`--workspace`/`--repository` default to *"determined from the git configuration"*). A wrong CWD — the skill dir, `/tmp`, or any repo whose remote isn't `bitbucket.org` — fails with `Error: Argument repository is missing`. The scripts self-locate their own helpers (`${0:A:h}`), so the absolute path works from any CWD; just keep your shell in the repo you're operating on. The scripts emit a non-fatal warning when the current directory has no `bitbucket.org` remote.

> **Two exceptions to "run inside the repo":**
> 1. Pass `--repo <workspace>/<slug>` (or the native `--workspace`/`--repository` pair) to any `bitbucket_pr*.sh` command to target a specific repo regardless of CWD — needed for PRs in repos you haven't cloned (e.g. ones surfaced by `bitbucket_jira.sh`). It also silences the no-remote warning. See [§11](#11-jira--bitbucket-bridge).
> 2. **`bitbucket_jira.sh` is workspace-global:** it talks to the Jira REST API directly, runs from **any CWD**, and ignores git/`bb` entirely.

## 1. Capability surface

| Resource | Read | Write (safe) | Hidden (raw `bb` only) |
|---|---|---|---|
| PR      | `list`, `get` | `create` (opt. `--draft`, `--reviewer`), `update` (title / description / `--add-reviewer` / `--remove-reviewer`) — reviewers applied via the REST helper (see [§12](#12-reviewers-rest-bypass)) | `merge`, `decline`, `approve`, `unapprove`, `request-changes` |
| Comment | `list`, `get` | `create`, `update`, `resolve`, `reopen` | `delete` |
| Task    | `list`, `get` | `create`, `update`, `resolve`, `reopen` | `delete` |
| Build status | `status` (overall + per-stage, `--watch`; see [§13](#13-build--pipeline-status)) | — | — |

Bitbucket's hierarchy: **PR → comment → task** (tasks may also live on the PR with no parent comment).

## 2. Helper scripts

| Script | Purpose |
|---|---|
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh`          | PR-level operations |
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh` | Comment operations |
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh`    | Task operations    |
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh`        | JIRA → Bitbucket bridge (find PRs/branches/repos for a JIRA key); see [§11](#11-jira--bitbucket-bridge) |
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py`| Reviewer REST helper (`uv`+httpx) — sets reviewers by account_id/uuid, bypassing bb's hanging `--reviewer`; see [§12](#12-reviewers-rest-bypass). Called automatically by `bitbucket_pr.sh create/update`; also usable directly (`get`/`set`/`check-auth`). |
| `${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_status.py`   | Build-status REST helper (`uv`+httpx) — reads Jenkins-posted commit statuses for a PR/commit/branch; `bb` has no equivalent. Called via `bitbucket_pr.sh status`; also usable directly (`get`/`check-auth`). See [§13](#13-build--pipeline-status). |

The four **zsh** scripts source `${CLAUDE_SKILL_DIR}/scripts/_lib.sh` for shared helpers (logging, prerequisite checks, stdin reading, output buffering, `--repo` target parsing). Run them directly — they refuse to run under bash. Run any script with `--help` for its full grammar. The three `bb` wrappers share the same exit codes and env vars (see §6, §7); `bitbucket_jira.sh` reuses the same exit-code scheme but talks to Jira, not `bb` (see §11). `bitbucket_pr_reviewers.py` and `bitbucket_pr_status.py` are each a self-contained **uv** script (PEP-723 header + its own `.py.lock`) that talks REST, not `bb` (see §12, §13).

## 3. Usage by resource

> **Targeting another repo (any command below):** by default each command resolves the workspace/repository from the current git remote. Add `--repo <workspace>/<slug>` — or the native pair `--workspace <W> --repository <R>` — to operate on a different repo, **including one you haven't cloned**. The `<workspace>/<slug>` is exactly what `bitbucket_jira.sh repos` prints. This is the bridge from a JIRA lookup to reading that PR's comments/tasks (see [§11](#11-jira--bitbucket-bridge)).

### Pull requests

```bash
# List open PRs in the workspace/repo configured for bb
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh list                       # default state OPEN, formatted JSON
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh list MERGED                # OPEN | MERGED | DECLINED | SUPERSEDED
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh list --format tsv          # ~10x smaller for browsing
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh list MERGED --format tsv

# Fetch one PR as JSON
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh get 1234

# Create a PR (description is optional, supplied via stdin)
echo "Closes #999. Background: …" | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh create "Add foo bar" feature/foo main

# Create a draft PR (--draft may go before or after the positional args)
echo "WIP, do not merge yet." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh create --draft "Add foo bar" feature/foo main

# Create a PR with reviewers. --reviewer is optional, repeatable, and comma-separated.
# Reviewers MUST be an account_id (557058:… or a 24-hex legacy id) or a uuid ({…}) —
# NOT a name (see §12: bb's own --reviewer hangs on large workspaces; this uses REST).
echo "Closes #999." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh create \
    --reviewer 557058:0c8e… --reviewer '{00000000-0000-4000-8000-000000000000}' \
    "Add foo bar" feature/foo main
# 'default' is accepted but ignored — Bitbucket applies the repo's default reviewers
# automatically on every PR, so a plain create already gets them.

# Rename a PR
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh update 1234 --title "Better title"

# Add / remove reviewers on an existing PR (repeatable, comma-separated; account_id/uuid)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh update 1234 \
  --add-reviewer 557058:0c8e… --remove-reviewer 1234567890abcdef12345678

# Replace the description (multiline markdown via stdin)
cat <<'MD' | ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh update 1234 --description-from-stdin
## Summary
- Did X
- Did Y

## Test plan
- [ ] Manual smoke
MD
```

> **⚠ Draft state is write-only through `bb` (v0.18.1).** `create --draft` sets it,
> but `bb pr get` / `pr list` **omit the `draft` field entirely** and `bb pr update`
> has **no `--draft` flag** — so this skill can neither read back nor toggle (publish /
> un-publish) draft status. To confirm a PR is a draft, query the REST API directly:
> `GET repositories/<ws>/<slug>/pullrequests/<id>?fields=id,draft,state` with the same
> credentials `bb` stores (Basic auth, user + app password from `config-cli.yml`).

**Build/pipeline status** — `bb` has no command for this (see [§13](#13-build--pipeline-status) for why and the full flag reference):

```bash
# Default: PR's head commit only, deduped, human table
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234

# Machine-readable, and poll until every stage is terminal (or 15m)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234 --watch --format json
```

#### PR description conventions (attribution)

When **you (the agent) create a PR via `create`** (or replace its description via
`update`), compose the body, then apply these conventions.

> **Write the prose with `Skill(technical-writing)`.** It names pull request
> descriptions explicitly and asks for a **TL;DR summary first** — which matters
> more here than in most places, because a reviewer decides whether to open the
> diff from the description alone. Load it before composing, not after:
> rewriting a finished description into a summary-first one is more work than
> writing it that way.
>
> **An Opus- or Sol-class model drafts it.** On any other model, delegate the
> draft with a short brief (see "Which Model Writes" in `technical-writing`)
> instead of writing it yourself. Name the attribution footer as a required
> part in that brief.

**Attribution footer (on by default, opt-out).** Make the **very last line** of
the description a single footer line: a robot emoji plus a note that the PR was
created with help from this skill. **Match the language of the PR description:**

- English body → ``🤖 Created with assistance from the `bitbucket-pr` skill.``
- German body  → ``🤖 Erstellt mit Unterstützung des `bitbucket-pr` Skills.``

Put a `---` separator on the line above the footer. Omit the footer only if the
user asks you to.

**No other AI attribution.** This footer is the *only* provenance line. Do **not**
add `Co-Authored-By: Claude`, `Generated with Claude Code`, or any other AI/model
byline anywhere in the PR description (commits are already covered by the global
`attribution.commit = ""` Claude Code setting).

> **Tip:** route `create` *and* `update` through these scripts — they pipe the
> description to `bb` via stdin, sidestepping the heredoc escaping problems that
> bite when calling `bb pr create/update --description "..."` inline.

### Comments

> **Review comments and task text are prose too** — use
> `Skill(technical-writing)` for anything you post here. The skill names review
> comments explicitly, and its TL;DR-first rule applies to any comment long
> enough to have a point buried in it. It covers German and English, so match
> the thread's language rather than switching to English. The same model rule
> applies: an Opus- or Sol-class model drafts the text, others delegate it
> (see "Which Model Writes" in `technical-writing`).

```bash
# All comments on a PR — JSON filtered to {id, content, inline}
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh list 1234
# Or compact TSV (bb's native columns: id, created_on, updated_on, file, user, content)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh list 1234 --format tsv

# Raw markdown of one comment
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh get 1234 5678

# Top-level comment
echo "**Heads up:** depends on #1230." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh create 1234

# Inline comment on a file/line — line 42 of the NEW version (right-hand side of the diff)
echo "Consider extracting this." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh create 1234 --file src/main.go --line 42

# Inline comment on a line the PR deletes — line 17 of the OLD version
echo "This validation moved, right? Make sure it still runs somewhere." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh create 1234 --file src/main.go --from 17

# Reply to an existing comment
echo "Agreed, will fix." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh create 1234 --parent 5678

# Edit a comment you (or the bot) wrote
echo "Updated wording." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh update 1234 5678

# Resolve / reopen
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh resolve 1234 5678
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh reopen  1234 5678
```

### Tasks (new in `bb` v0.18.0)

```bash
# All tasks on a PR — formatted JSON
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh list 1234
# Or compact TSV (id, state, creator, created_on, updated_on, resolved_on, resolved_by, content)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh list 1234 --format tsv

# One task
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh get 1234 4242

# Standalone PR task
echo "Update CHANGELOG for the release." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh create 1234

# Task attached to a comment (e.g., turn review feedback into an actionable item)
echo "Rename `foo` to `fooBar`." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh create 1234 --comment 5678

# Edit task text
echo "Rename `foo` to `fooBaz` (renamed in spec)." | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh update 1234 4242

# Mark done / reopen
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh resolve 1234 4242
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh reopen  1234 4242
```

## 4. Common review workflow

```bash
# 1. Pull the discussion surface
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh list 1234 > /tmp/comments.json
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh    list 1234 > /tmp/tasks.json

# 2. For each unresolved task, decide: fix in code, reply in thread, or close.
#    After implementing each fix:
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh resolve 1234 4242
echo "Fixed in <commit-hash>" | \
  ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh create 1234 --parent <task-comment-id>
```

## 5. Output format

- **Default: pretty-printed JSON.** Every `list` / `get` / `create` / `update` / `resolve` / `reopen` call goes through `bb --output json` and the JSON is emitted verbatim (already indented by `bb`).
- **TSV opt-in on `list`:** every `list` command accepts `--format json|tsv`. TSV is `bb`'s native tab-separated output — roughly **10× smaller** than JSON for `pr list` (measured: 256 KB → 26 KB), **7×** for `comment list`, **12×** for `task list`. Use it when you only need to browse / pick an id and don't need to filter with `jq`.
- `bitbucket_pr_comments.sh list` (JSON path) is **filtered** down to `{id, content, inline}` per comment for compactness; pipe further through `jq` for selection: `... list 1234 | jq 'map(select(.inline))'`. The TSV path keeps `bb`'s columns: `id, created_on, updated_on, file, user, content`.
- `bitbucket_pr_comments.sh get` returns the raw markdown body only (no JSON wrapper); when spilled, the tempfile suffix is `.md`.
- **Spillover for large outputs.** If a command's output exceeds `BB_OUTPUT_MAX_BYTES` (default **32 768**), it is written to `${TMPDIR:-/tmp}/bb-<label>.XXXXXX.<ext>` (`<ext>` ∈ `json` / `tsv` / `md`) and stdout shows a header (size, line count, full path) followed by a 10-line preview. Read the full result with `jq . <path>` (JSON) or `column -t -s $'\t' <path>` (TSV). Raise the threshold if needed: `BB_OUTPUT_MAX_BYTES=65536 ${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh get 1234`.
- **`status` is the exception to the JSON default:** it renders a human table by default (`--format json|tsv` to switch, `--json` as a shortcut). Under `--watch`, poll progress goes to **stderr**; the final table/JSON prints to **stdout exactly once**, so `--watch --format json | jq …` still works. Spillover to a tempfile does not apply to `status`.

## 6. Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Invalid arguments / missing stdin / bad flag |
| 2 | `bb` / `jq` / `curl` / `uv` / reviewer or status helper not on PATH (JIRA bridge & reviewer/status REST: also missing credentials) |
| 3 | `bb` invocation, reviewer/status REST call, or JIRA REST call failed (network, auth, server error) |
| 4 | PR / comment / task / commit / branch / JIRA issue not found |

`status` additionally supports an opt-in `--exit-code` (defaulted **on** under `--watch`; `--no-exit-code` to opt out) that maps the build result **without changing 0–4 above**:

| Code | Meaning |
|---|---|
| 10 | Build is red — `FAILED` or `STOPPED` (overall or any stage) |
| 11 | Still `INPROGRESS`, or `--watch` hit its `--deadline` |
| 12 | No statuses at all on the target — "nothing found" must never read as a green build |

## 7. Environment variables

| Variable               | Description                                                                                  |
|------------------------|----------------------------------------------------------------------------------------------|
| `BITBUCKET_CLI`        | Path to the `bb` binary (default `bb`)                                                       |
| `JQ_PATH`              | Path to `jq` (default `jq`)                                                                  |
| `BB_TIMEOUT`           | Timeout guard around every `bb`/reviewer-helper/status call (default `120s`; a `timeout` DURATION). Under `status --watch`, auto-widened to `--deadline + 60s` unless set explicitly. See [§12](#12-reviewers-rest-bypass), [§13](#13-build--pipeline-status). |
| `BB_OUTPUT_MAX_BYTES`  | Spill output larger than this to a tempfile (default `32768`; matches `database` skill)      |
| `BB_PROFILE`           | Which `bb`/`config-cli.yml` profile to use (read by `bb` **and** the reviewer REST helper)   |
| `BITBUCKET_USER`       | (Reviewer REST) override the Basic-auth user; else the active `config-cli.yml` profile's `user` |
| `BITBUCKET_APP_PASSWORD` | (Reviewer REST) override the app password; else the profile's `password`. `BITBUCKET_CONFIG` overrides the config path. |
| `BB_OUTPUT_FORMAT`     | (Documented for `bb` — but see warning below)                                                |
| `CURL_PATH`            | (JIRA bridge) Path to `curl` (default `curl`)                                                |
| `JIRA_URL`             | (JIRA bridge) Jira base URL; else file `jira_url` in `$SOPS_SECRETS_DIR`                     |
| `JIRA_USERNAME`        | (JIRA bridge) Jira account email for Basic auth; else file `jira_username`                   |
| `JIRA_API_TOKEN`       | (JIRA bridge) Atlassian API token; else file `jira_api_token`. Manual override only          |
| `JIRA_API_ROUTE`       | (JIRA bridge) `gateway` (default, scoped token) or `site` (classic token)                    |
| `JIRA_CLOUD_ID`        | (JIRA bridge) the site's Cloud ID; else file `jira_cloud_id`, else looked up at `<JIRA_URL>/_edge/tenant_info` |
| `SOPS_SECRETS_DIR`     | (JIRA bridge) sops-nix secrets dir (default `~/.config/sops-nix/secrets`)                    |
| `JIRA_DEV_APPLICATION_TYPE` | (JIRA bridge) dev-status `applicationType` (default `bitbucket`)                        |

`bb` resolves the **workspace and repository from the git remote of the current directory** (its `--workspace`/`--repository` flags default to *"determined from the git configuration"*), falling back to the active profile's defaults. **This is why the scripts must run from inside the target repo's working tree** — see the callout at the top. Credentials and any profile-level defaults come from `bb`'s own config (`~/.config/bitbucket/config-cli.yml` or `~/Library/Application Support/bitbucket/config-cli.yml`) and its keychain-stored credentials.

> **⚠ `BB_OUTPUT_FORMAT` is silently ignored by `bb` v0.18.0.** Running `env BB_OUTPUT_FORMAT=json bb pr list` falls back to the default `table` output (with ASCII borders) instead of JSON. Only the explicit `-o/--output` flag is honoured. The wrapper scripts always pass `--output` per call, so this does not affect them — but raw `bb` invocations need the flag too.

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `bb: command not found` | `bb` not on PATH | `bb` is installed via Nix on this host; rebuild: `just build && just switch` |
| `jq: command not found` | `jq` not on PATH | Already in `home.packages`; same rebuild fix |
| `create`/`update` **hangs** for ~minutes when reviewers are involved | You called **raw `bb pr create --reviewer` / `bb pr update --add-reviewer`** — bb enumerates the entire workspace member list client-side (hangs + HTTP 429 on huge workspaces like `check24`), for names AND uuids | Use this skill's `bitbucket_pr.sh create/update` (routes reviewers through the REST helper, never bb's flag). See [§12](#12-reviewers-rest-bypass). |
| `Reviewer '…' is not an account_id or uuid` | Passed a display name/nickname as a reviewer | Reviewers must be an account_id (`557058:…` or 24-hex legacy) or uuid (`{…}`). Find them: `bitbucket_pr.sh get <id>` (reviewers/participants) or `bb user me`. |
| `uv not found` / reviewer helper missing | `uv` not on PATH, or the `.py` helper isn't deployed | `uv` is in `home.packages`; rebuild. The helper lives beside the other scripts. |
| `Error: Invalid PR ID` | Non-numeric input | Use numeric PR/comment/task ID |
| `This command expects … on stdin` | Forgot to pipe content | `echo "text" \| ${CLAUDE_SKILL_DIR}/scripts/...` (or use a here-doc) |
| `pr task --help` unknown command | `bb` is pre-v0.18.0 | Confirm `bb --version` reports `0.18.0`; tasks require v0.18.0+ |
| `bb` or its wrapper fails inside an agent sandbox | Known sandbox limitation in this environment | Use approved outside-sandbox execution, or hand the command to the user for their terminal; see the sandbox callout above. A nested `zsh` does not help. |
| Auth / 401 errors | May be a transient Bitbucket outage; persistent failures may involve the profile or token | Wait briefly and retry before investigating credentials. Before retrying a write with an uncertain outcome, read back its state to avoid duplicates. If the error persists, check the execution environment and `BB_PROFILE`, then investigate credentials; do not immediately recreate the profile. |
| `Error: Argument repository is missing` (or operates on the wrong repo) | CWD has no Bitbucket remote — script run from the skill dir, `/tmp`, or a non-Bitbucket repo; **or `bb` older than v0.18.7 with a `git@ssh.bitbucket.org:` remote** (Bitbucket moved SSH to that host on 2026-11-12; fixed upstream in v0.18.7, #136 — check `bb --version`, workaround: `--workspace`/`--repository`) | Invoke via `${CLAUDE_SKILL_DIR}/scripts/…` from **inside the target repo's working tree**; never `cd` into the skill directory. (You'll also see the non-fatal "No bitbucket.org git remote" warning.) |
| `task resolve`/`reopen` rejected / invalid state | Used `needs_work`/`complete`/`pending` from `bb`'s `--state` help | Those values are wrong; the API only accepts `RESOLVED`/`UNRESOLVED` — the wrapper's `resolve`/`reopen` already send the correct ones. See [§9](#9-known-quirks). |
| Output goes to a tempfile (header + preview only) | Output exceeded `BB_OUTPUT_MAX_BYTES` (default 32 KB) | Read the tempfile with `jq . <path>` / `column -t -s $'\t' <path>`, or raise the cap: `BB_OUTPUT_MAX_BYTES=65536 …`. For `list`, try `--format tsv` first — it's usually small enough to stay inline. |
| `ERROR: This script requires zsh but is running under bash.` | Invoked via `bash ${CLAUDE_SKILL_DIR}/scripts/...` | Run the script directly (`${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh ...`) or with `zsh ${CLAUDE_SKILL_DIR}/scripts/...`. |
| `bb pipeline list` prints `No pipelines found` and exits 0 | Wrong API — `bb pipeline` queries Bitbucket's own Pipelines, not the commit-statuses a webhook-based CI (e.g. Jenkins) posts to | Use `bitbucket_pr.sh status --pr <id>` instead. See [§13](#13-build--pipeline-status) and [§9](#9-known-quirks). |
| `status` shows "(no stage statuses)" / 0 on head | The build for the current push hasn't started yet, or the PR was force-pushed | Wait and retry, or add `--all-commits` to see statuses from earlier commits too. |
| `status --watch` never returns until `--deadline` | The CI never posts an "overall" status, only stages | Add `--no-require-overall` so `--watch` terminates once no stage is `INPROGRESS`, without waiting for one. |
| `status` reports `stopped after N pages … with more to come` | More than `--max-pages` (default 20 ≈ 2000 statuses) exist on the target | Raise `--max-pages`. This is a hard error on purpose — a silently truncated page could be hiding a `FAILED` stage. |
| (JIRA bridge) `Missing Jira credentials` | `JIRA_URL`/`JIRA_USERNAME`/token absent from env **and** `$SOPS_SECRETS_DIR` | Set the env vars, or ensure the `jira_url`/`jira_username`/`jira_api_token` sops-nix secrets exist; confirm with `bitbucket_jira.sh whoami`. |
| (JIRA bridge) empty `pullRequests` / `detail: []` | `--application-type stash` against a Cloud site, or the issue has no linked dev data | Use the default `bitbucket`; verify the issue really has a linked branch/PR. |
| (JIRA bridge) `HTTP 401/403` | Wrong account/token, or token lacks access | `bitbucket_jira.sh whoami` shows the token's account; use the Jira token via Basic auth (not a Bitbucket Bearer token). The error names the route: with a scoped token, `route: site` means the wrong route (unset `JIRA_API_ROUTE`). |
| (JIRA bridge) `prs`/`repos`/`branches` fail with 401 and say "dev-status … not served to a scoped token" | The scoped `jira_api_token` reaches the gateway, but the gateway answers 401 for the dev-status endpoint (measured 2026-12-04) | `whoami` and issue lookups work; the linked PRs do not. Open the ticket's Development panel, or give `bb` the repo and branch name directly. |
| (JIRA bridge) PR URL full of `%7B…%7D` UUIDs | `--no-resolve-repo` used, or multiple repos linked to the issue | Run without `--no-resolve-repo`; for multi-repo issues take the slug from `bitbucket_jira.sh repos`. |

## 9. Known quirks

> The `bb pr update` "unsupported protocol scheme" bug
> ([gildas/bitbucket-cli#92]) is **fixed in v0.18.1** — the version installed via
> Nix on this host. `update` now works through the script directly; no workaround
> needed.

[gildas/bitbucket-cli#92]: https://github.com/gildas/bitbucket-cli/issues/92

### `bb pr task update --state` help lists the wrong values

`bb pr task update --help` (through v0.18.1) advertises:

```
--state string   Updated state of the task. Can be one of needs_work, complete or pending
```

Those values are **wrong**: the Bitbucket Cloud REST API only accepts `RESOLVED`
and `UNRESOLVED` for task state, and passing `needs_work` / `complete` /
`pending` is rejected. The `resolve` / `reopen` subcommands of
`bitbucket_pr_tasks.sh` already send `--state RESOLVED` / `--state UNRESOLVED`,
so this only bites if you edit the wrapper or call raw `bb` — **do not** "fix"
the mapping to match the help text. Unlike the now-fixed `pr update` bug noted
above, this is a documentation defect, not tied to a release: the `RESOLVED` /
`UNRESOLVED` API contract is permanent, so this note stays even after `bb`
upgrades.

### `bb pr comment create --line` anchors on the OLD side

`bb`'s `--line` flag (through v0.18.2, unchanged upstream in v0.18.6) is not its
own thing — it's a second name for `--from`:

```go
// cmd/pullrequest/comment/create.go
createCmd.Flags().IntVar(&createOptions.From, "line", 0, "From line to comment on. …")
createCmd.Flags().IntVar(&createOptions.From, "from", 0, "From line to comment on. …")
createCmd.Flags().IntVar(&createOptions.To,   "to",   0, "To line to comment on. …")
```

`--help`'s wording ("From/To line") suggests a range; it isn't one. Per
Bitbucket's own API spec, `inline.from` and `inline.to` are the two **diff
sides** — `from` anchors on the file's old version, `to` on the new one. So raw
`bb pr comment create --file F --line 42` anchors comment 42 on the **old**
version, which is wrong for anything on the new/added side of the diff — the
common case when reviewing.

`bitbucket_pr_comments.sh create` fixes this: its `--line` (and `--to`) map to
`bb`'s `--to` (new version); use its `--from` explicitly for a line the PR
deletes. **Only raw `bb`, not the wrapper, has this trap** — do not "simplify"
the wrapper back to passing `--line` through to `bb`.

### `bb` cannot read build/pipeline status

Checked against `bb` v0.18.2 (installed) and upstream v0.18.6 (2026-09-18):
there is no statuses command. `bb pullrequest merge-status` is the
closest-sounding name, but it reports the **merge task** state (whether the
PR's own merge button/queue succeeded), not CI. `bb pipeline` exists and
queries Bitbucket's own Pipelines API — the wrong tool for a repo whose CI
reports through the commit-statuses webhook (e.g. Jenkins): run against a
real PR carrying 7 Jenkins-posted statuses, `bb pipeline list` printed
`No pipelines found` and **exited 0**. Use `bitbucket_pr.sh status` instead —
see [§13](#13-build--pipeline-status).

## 10. What this skill does NOT do

By design, the scripts **do not** wrap these operations. If a user explicitly requests one, run raw `bb` and **always confirm before executing**:

- **`bb pr merge`** — merges PR code into the destination branch (irreversible)
- **`bb pr decline`** — closes a PR
- **`bb pr approve` / `unapprove` / `request-changes`** — review state changes that show up as you, the operator
- **`bb pr comment delete`** / **`bb pr task delete`** — destroy review history

For everything else (anything not listed in §1 as "Read" or "Write (safe)"), prefer raw `bb <subcommand> --help` and surface the command to the user before running it.

## 11. JIRA → Bitbucket bridge

`bitbucket_jira.sh` answers **"which Bitbucket PRs/branches belong to this JIRA
issue?"** — something `bb` cannot do (it only sees the current repo's git remote).
Bitbucket reports development data back to Jira; this script reads it from Jira's
**dev-status** REST endpoint. It is **workspace-global**: it talks to the Jira REST
API directly, runs from **any CWD**, and uses `curl` + `jq` (no `bb`, no git).

### Credentials (env first, then sops-nix files)

Resolved in this order — the first non-empty wins; missing values produce a clear
error listing what to set:

| Value          | env (manual override)                      | file in `$SOPS_SECRETS_DIR` — the default source                        |
|----------------|--------------------------------------------|------------------------------------------------------------------------|
| Base URL       | `JIRA_URL`                                 | `jira_url`                                                              |
| Username/email | `JIRA_USERNAME`                            | `jira_username`                                                         |
| API token      | `JIRA_API_TOKEN`                           | `jira_api_token`                                                        |

Auth is **HTTP Basic** (`"$JIRA_USERNAME:$JIRA_API_TOKEN"`) against the Jira site —
an Atlassian API token works for Jira this way. (The same token does **not** work as
a Bearer token against `api.bitbucket.org`; use the bridge, not raw Bitbucket API
calls.) The Atlassian MCP uses its own token (`atlassian_mcp_token`), not these.

**The token is scoped, so the bridge calls the gateway:** `https://api.atlassian.com/ex/jira/<cloudId>`
instead of the site (site 401, gateway 200, measured 2026-12-04). The Cloud ID comes from
`JIRA_CLOUD_ID`, the file `jira_cloud_id`, or `<JIRA_URL>/_edge/tenant_info`; error text shows
`<cloudId>`, never the ID. `JIRA_API_ROUTE=site` restores the direct URL for a classic token.
**Limit:** the dev-status endpoint, which `prs`, `branches` and `repos` read, answered 401 at the
gateway with this token, so those three commands cannot list linked PRs until a token exists that
the endpoint accepts. `whoami` works.

**Fallback:** if the bridge or the `jira` skill fails or lacks a function, the Atlassian MCP
(server `atlassian`) can read and write tickets. It needs an org admin to allow API token
authentication, and a tool list does not show whether that happened: check with a real read. See
the `jira` skill, section "Fallback: the Atlassian MCP". The MCP has no dev-status tool among the
26 it listed on 2026-12-04, so it does not replace this bridge for linked PRs.

### Commands

```bash
# Resolve a Jira key to its numeric issue id (dev-status needs the id, not the key).
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh id JIRA-2978              # → 123456
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh id JIRA-2978 --format json # → {id,key,summary}

# Pull requests linked to an issue (key OR numeric id). By default also resolves the
# repo slug and rewrites the UUID-based PR URL to a clean one (single-repo case).
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh prs JIRA-2978
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh prs JIRA-2978 --state MERGED   # client-side filter
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh prs JIRA-2978 --format tsv      # id, status, source, dest, repo, url, title
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh prs JIRA-2978 --no-resolve-repo # skip the extra repository call (raw UUID URL)

# Linked branches and repositories
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh branches JIRA-2978
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh repos    JIRA-2978              # prints the <workspace>/<slug>

# Which account does the token belong to? (verifies auth; don't guess the login)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh whoami
```

`prs` JSON shape: `{ issue: {id, key}, repositories: [{name, url, slug}], pullRequests:
[{id, status, title, source, destination, author, lastUpdate, url, repo, reviewers}] }`.
With a single linked repo, each PR's `repo` is the `<workspace>/<slug>`, and `url` is
rewritten to `https://bitbucket.org/<slug>/pull-requests/<id>` whenever dev-status
returned a UUID-shaped one. `--format tsv` emits one PR per row (columns unchanged: id,
status, source, dest, repo, url, title — `reviewers` is JSON-only). Output spills to a
tempfile past `BB_OUTPUT_MAX_BYTES`, same as the `bb` wrappers.

**`reviewers` is the only reliable approval source.** Each entry is `{name, approved}`,
covering both assigned reviewers and anyone who approved without being one. Prefer it
over `bb pr get`, which returns `participants: null` and lists only *assigned* reviewers —
a PR approved by a non-reviewer looks unapproved there. Raw `bb pullrequest activities <id>`
(not wrapped by this skill) adds timestamps when you need to know *when* an approval
happened (e.g. whether it predates the last push).

> **Slug and URL caveat.** dev-status does not reliably return human-readable repository
> URLs: for some workspaces the path is `…/{workspace-uuid}/{repo-uuid}` and the
> workspace component comes back empty, yielding `{}/{uuid}`. Such values are rejected,
> and the `<workspace>/<slug>` is taken from the repository *name* instead. The raw
> `repositories[].url` is passed through unchanged and may still be UUID-shaped — use
> `slug`, not `url`, when feeding `--repo`.

### End-to-end: from a JIRA key to that PR's review surface

The repo is usually **not** cloned locally, so feed the slug into the `bb` wrappers via
`--repo` (see [§3](#3-usage-by-resource)) — no checkout required:

```bash
# 1. Find the PR id + repo slug for the ticket
${CLAUDE_SKILL_DIR}/scripts/bitbucket_jira.sh prs JIRA-2978 --format tsv
#    42   OPEN   feature/x   master   acme/example-service   https://…/pull-requests/42   …

# 2. Read its comments / tasks from anywhere, targeting that repo explicitly
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_comments.sh list 42 --repo acme/example-service
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_tasks.sh    list 42 --repo acme/example-service
```

### Notes & gotchas

- **`applicationType` must be `bitbucket`** (Bitbucket Cloud), the default. `stash`
  (Bitbucket Server) returns an empty `detail: []` against a Cloud site. Override with
  `--application-type T` or `$JIRA_DEV_APPLICATION_TYPE` only if you know you need it.
- **Numeric issue id required by dev-status.** The script resolves a key → id for you
  via `/rest/api/3/issue/{KEY}`; pass either a key or an id.
- **UUID URLs.** dev-status PR URLs contain workspace/repo **UUIDs**, not slugs. `prs`
  resolves the slug (one extra `dataType=repository` call) and cleans the URL when a
  single repo is linked; with multiple repos it leaves the raw URL and lists the repos.
- Exit codes match the rest of the skill (§6): `2` = missing prereq/credentials,
  `3` = API/auth/network (run `whoami` to check the token), `4` = issue/resource not found.

## 12. Reviewers (REST bypass)

**Why reviewers don't go through `bb`.** `bb pr create --reviewer` and
`bb pr update --add-reviewer` / `--remove-reviewer` validate each reviewer value
by fetching the **entire workspace member list** on the client side (paginated
50 at a time). On a small workspace that's a blip; on a very large one — e.g.
`check24`, thousands of members — it never finishes: it pages for minutes and
trips Bitbucket's **HTTP 429** rate limiter. This happens **whether the reviewer
is given as a name, a nickname, an account_id, or a uuid** — the enumeration is
unconditional, so IDs do *not* avoid it. (Verified against `bb` v0.18.2. `bb`
does not cache the member list, so there's nothing to "prime" either.)

**What this skill does instead.** `bitbucket_pr.sh create` / `update` run `bb`
**without** any reviewer flag (that part is fast — a plain create even gets the
repo's default reviewers automatically) and then set the requested reviewers via
the Bitbucket **REST API** through `bitbucket_pr_reviewers.py`. The REST API
accepts reviewers by `account_id`/`uuid` and validates them server-side with **no
enumeration**. It does GET → merge → PUT: it reads the PR's current reviewers
(so default reviewers are preserved), applies your adds/removes, and PUTs the
result together with the PR's title/description/destination (a Bitbucket PUT
drops any field you omit, so those are re-sent). Every `bb` and helper call is
wrapped in a `timeout`/`gtimeout` guard (`$BB_TIMEOUT`, default `120s`) so a hang
can never block.

**Reviewer identifiers.** Must be an Atlassian `account_id` — either the modern
`557058:0c8e…` form or a 24-hex legacy id (`1234567890abcdef12345678`) — or a
`uuid` in braces (`{3bed4537-…}`). Plain names are rejected (resolving them is
the very enumeration we avoid). Find IDs with `bitbucket_pr.sh get <id>` (look
under `reviewers`/`participants`) or `bb user me` for your own.

**Credentials.** The helper reuses what `bb` already stores — the `user` /
`password` (app password) of the active profile in `config-cli.yml` — or the env
overrides `BITBUCKET_USER` / `BITBUCKET_APP_PASSWORD`. `BB_PROFILE` selects the
profile; `BITBUCKET_CONFIG` overrides the config path.

**Calling the helper directly** (it's a self-contained `uv` script — PEP-723
header pinned by `bitbucket_pr_reviewers.py.lock`, run with `uv … --frozen`):

```bash
R=acme/example-service
# Read a PR's current reviewers (account_id + uuid + display_name)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py get --pr 1234 --repo "$R"
# Add / remove reviewers directly (repeatable)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py set --pr 1234 --repo "$R" \
  --add 557058:0c8e… --remove 1234567890abcdef12345678
# Preview the exact PUT without sending it
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py set --pr 1234 --repo "$R" \
  --add 557058:0c8e… --dry-run
# Verify credentials (GET /user)
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr_reviewers.py check-auth
```

> **⚠ Lockfile is read-only in the Nix store.** `bitbucket_pr_reviewers.py.lock`
> is deployed into `/nix/store` (read-only), so the shebang runs `uv … --frozen`
> — it reads the lock but never tries to update it (an update would fail on the
> RO store). To change dependencies, edit the PEP-723 header and regenerate with
> `uv lock --script bitbucket_pr_reviewers.py`, then commit the refreshed lock.

## 13. Build / pipeline status

**Why this isn't `bb pipeline`.** `bb` has no command for build/pipeline
status at all — checked against v0.18.2 (installed) and upstream v0.18.6
(2026-09-18). `bb pipeline` exists but queries Bitbucket's own Pipelines API,
which is the wrong tool for a repo whose CI reports through the
**commit-statuses** webhook (Jenkins does this): run against a real PR
carrying 7 Jenkins-posted statuses, `bb pipeline list` printed `No pipelines
found` and **exited 0** — see [§9](#9-known-quirks). `bitbucket_pr.sh status`
talks to `GET /pullrequests/{id}/statuses` (or `GET /commit/{sha}/statuses`
for a `--commit`/`--branch` target) directly.

**Two kinds of entry share one flat list**, told apart by `refname`: exactly
one **overall** entry per commit (`refname` set to the branch name, `name`
carries a build number `… #N`) and N **stage** entries (`refname` null,
`description` **is** the stage name — e.g. `Checkout Code`, `Build`, `Test`).

**`key` is not a stable stage identifier.** Jenkins mints a fresh random key
per post — a re-run's stages get entirely new keys — so dedup is by
`(name, description)`, newest `created_on` wins. `--history` skips the dedup
and shows every raw status, including repeated posts from re-runs.

**Head-commit default.** A PR's own `source.commit.hash` field is truncated
to 12 characters while statuses carry the full 40 — comparison is by prefix,
never `==`. By default `--pr` only shows statuses on the PR's current head
commit; `--all-commits` includes every commit ever pushed to the PR. `--commit
<sha>` (a 7+ char prefix resolves server-side) and `--branch <name>` target a
single commit directly, with no "other commits" concept.

**Pagination is real** (measured: `pagelen=3` returns a `next` link) and is
followed up to `--max-pages` (default 20 ≈ 2000 statuses); hitting the cap is
a **hard error**, not a silent truncation — a cut-off page could be hiding
the one `FAILED` stage.

**`--watch`** polls every `--interval` (default 15s, minimum 5s) until no
stage is `INPROGRESS` and an overall status exists and is terminal (or
`--no-require-overall` to skip waiting for the overall), up to `--deadline`
(default 15m). For a `--pr` target, the head commit is re-checked every poll
— a force-push mid-watch is announced, not silently ignored. Poll progress
goes to **stderr**; the final table/JSON prints to **stdout exactly once**.
`SIGTERM` (e.g. from the surrounding `gtimeout` guard) still prints the last
snapshot before exiting.

**The `gtimeout` guard auto-widens for `--watch`.** `bitbucket_pr.sh` wraps
every call in `$BB_TIMEOUT` (default 120s) — too short for a 15-minute watch.
When `$BB_TIMEOUT` is **not** set explicitly, `status --watch` sizes the
guard to `--deadline + 60s` instead, so the Python side's own deadline always
fires first and produces a clean report; the guard is only the backstop
against a genuine hang. An explicit `$BB_TIMEOUT` is trusted and never
widened automatically.

**Exit codes.** 0–4 are unchanged (§6). `--exit-code` (default **on** under
`--watch`; `--no-exit-code` to opt out) additionally maps the build result:
`10` red (`FAILED`/`STOPPED`, overall or any stage), `11` still `INPROGRESS`
or `--watch` hit its deadline, `12` no statuses at all on the target — "no
statuses" must never look like a green build.

**Credentials** are the same as [§12](#12-reviewers-rest-bypass)'s — `bb`'s
`config-cli.yml` profile, or `BITBUCKET_USER`/`BITBUCKET_APP_PASSWORD`.

```bash
R=acme/example-service
# Default: head commit only, deduped, human table
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234 --repo "$R"
# Machine-readable
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234 --repo "$R" --format json
# Every commit ever pushed to the PR, not just the head
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234 --repo "$R" --all-commits
# A specific commit or branch, no PR needed
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --commit a1b2c3d --repo "$R"
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --branch feature/example --repo "$R"
# Poll until the build finishes (or 15m), then exit 10/11/0 accordingly
${CLAUDE_SKILL_DIR}/scripts/bitbucket_pr.sh status --pr 1234 --repo "$R" --watch --exit-code
```

> **⚠ Lockfile is read-only in the Nix store**, same as [§12](#12-reviewers-rest-bypass)'s:
> `bitbucket_pr_status.py.lock` is deployed into `/nix/store`, so the shebang
> runs `uv … --frozen` — it reads the lock but never tries to update it. To
> change dependencies, edit the PEP-723 header and regenerate with
> `uv lock --script bitbucket_pr_status.py`, then commit the refreshed lock.
