---
paths:
  - "modules/ai/**"
  - "modules/ai-*.nix"
  - "modules/agent*.nix"
  - "modules/mcp-*.nix"
  - "modules/supercov.nix"
  - "modules/_files/supercov/**"
  - "modules/agent-content.nix"
  - "modules/modern-web-guidance.nix"
---

# Adding an MCP server; independent AI aspects

Read this before changing the files listed under `paths` in the front matter above. Claude loads it automatically when it reads one of them.

### Adding an MCP Server

**Prefer a remote endpoint to a local process.** `my.ai.mcp.servers` in
`modules/mcp-servers.nix` declares each server as `{ stdio = <pkg>; remote = {
url; auth; }; }`. `stdio` is required for portable exports; `remote` defaults to
`null`. `modules/mcp-clients.nix` renders the catalog into each client's shape,
and `modules/agent-integration.nix` installs it only for enabled Nix agents.
The catalog is an `attrsOf submodule` option: another aspect can add a server
through `my.ai.mcp.servers.<name>` without duplicating the client mappings.

The reason the distinction matters is measured, 2026-09-10: **claude-code
connects remote HTTP servers lazily, on first tool use, while stdio servers are
started at session start.** Seven stdio servers cost 13 processes and 491 MiB
RSS in *every* session — `npx -y` keeps an `npm exec` node VM alive beside each
server, so each one cost two processes — for 0,5–1,5 s of CPU over 53 minutes.
Nine concurrent sessions were running at the time.

Before writing a stdio wrapper, POST an `initialize` at the vendor's endpoint
and see whether it speaks streamable HTTP. Four of the seven servers here were
literally `npx mcp-remote@0.1.38 <url>`, i.e. a stdio-to-HTTP bridge for a
client that needs none.

**Auth kinds: `bearer` and `basic`.** `bearer` sends `Authorization: Bearer <secret>`. `basic`
sends `Basic base64(user:secret)`, with the user from a second sops file named by
`remote.auth.userSecret`; the Atlassian Rovo MCP is the one user (`jira_username` and
`atlassian_mcp_token`, `modules/mcp-servers.nix`). Only claude-code carries `basic`
(`authKinds` in `modules/mcp-clients.nix`); codex, opencode and the exports fall back to the stdio
wrapper `+mcp-atlassian`, which builds the same header for `mcp-remote` from a variable, so `ps`
shows only the pattern `${ATLASSIAN_MCP_BASIC}`. Origin: owner's decision of 2026-12-04. Measured
the same day against `https://mcp.atlassian.com/v2/mcp`: Basic and Bearer both answer 200; the
stdio wrapper listed 26 tools through `mcp-remote` and the token appeared in no command line.
Limits: **a tool list is no proof of access.** Until an org admin allows API token authentication
for the Rovo MCP server, every real call fails with "You don't have permission to connect via API
token"; `just creds-check` makes one real Jira read for that reason. The endpoint sits behind
Cloudflare, which refuses urllib's default `Python-urllib` user agent with error 1010 (measured
2026-12-04), so a probe script must send its own name.

**Credentials never go in the config.** `remote.auth` names a *sops file*, never
a value, so no renderer can put a secret in `/nix/store`. Each agent carries it
its own way: claude-code via `headersHelper` (a command printing JSON headers at
connection time — it must read the sops FILE, because claude-code runs
plugin-sourced helpers with `scrubCredentialEnv` and an inherited variable
arrives empty), codex via `bearer_token_env_var` loaded by `+agent-codex`.
Passing a key as a command-line argument is what this replaced: a plain
`ps -Ao args` printed three of them in clear text to every process of this user.
The stdio wrappers are held to the same bar since 2026-09-11: `+mcp-context7`
lets the server fall back to `CONTEXT7_API_KEY` from its environment, and
`+mcp-travily` passes `--header 'Authorization: Bearer ${TRAVILY_API_KEY}'` in
single quotes, which mcp-remote 0.1.38 expands itself — `ps` shows the pattern,
never the value. Measured on both by a real tool call with the probe's own
process tree checked against the secret. Two things that measurement also
turned up: **restrict such a check to your own process tree and never print
argv lines** — other sessions' servers run on the same machine, and their
command lines are exactly what must not land in a transcript — and MCP server
processes from older sessions outlive the session that started them, so a
wrapper fix only protects new starts.

**Antigravity CLI (`agy`) reads a different layout, and the online docs lag
the binary.** Verified against the installed 1.1.22 on 2026-09-11: the global
customization root is `~/.gemini/config/` (the built-in `agy-customizations`
skill and the binary's strings both say so; `/docs/cli/plugins` still names
`~/.gemini/antigravity-cli/{skills,plugins}/`, the pre-migration layout that
agy logged migrating away from on first start here). Skills and MCP servers go
in as ONE plugin, `~/.gemini/config/plugins/nix-darwin/{plugin.json,skills/,mcp_config.json}`,
the `home.file` entries in `modules/agent-integration.nix`. Rules
go to `~/.gemini/GEMINI.md` as a managed block (`modules/agent-integration.nix`),
because gemini-cli appends `/memory add` entries to the same file. Its
`mcp_config.json` schema, read back from what `agy mcp add` wrote in a scratch
HOME: a remote server is `serverUrl` + `headers` with the token as a
**literal** (`url`/`httpUrl` are documented as unsupported), a stdio one is
`command`/`args`/`env` — no headers helper, no env-var name, no `${VAR}`
interpolation. A literal would land in the store, so the antigravity row has
`authKinds = [ "none" ]`: javadocs is remote, context7 and travily go through
their stdio wrappers, exactly opencode's shape. `agy plugin validate <dir>`
checks a plugin directory (store symlinks are fine — a scratch plugin with
symlinked `SKILL.md` files validated); `agy mcp list` shows only the root
file's servers, plugin servers appear in the TUI's `/mcp`; `agy plugin disable
nix-darwin` is the off switch. `~/.gemini/antigravity-cli/settings.json` stays
unmanaged — agy writes to it.

`just mcp-check` probes every remote server with its real credential. It is the
startup check that lazy connect removes. Do **not** reach for `alwaysLoad`
instead — that also opts the server out of tool-schema deferral, putting every
tool schema into every turn's context.

**Not everything belongs in an MCP server at all.** A stateless query API is
often better as a skill CLI: `nixos` was a server holding 15,2 MiB per session
to answer HTTP lookups, and is now `+nix-query`, which imports the same upstream
code (`mcp_nixos.server.nix.fn`) and reimplements none of it. See
`modules/ai/_files/mcp-nixos/nixos-cli.py`. The same reasoning made the `jira` and
`bitbucket-pr` skills the first choice for Atlassian. The MCP stays as their documented
fallback (the Rovo v2 server, since 2026-12-04; it replaced the Docker image of mcp-atlassian).

1. Add the server entry through `my.ai.mcp.servers`, with a `stdio` wrapper and,
   where supported, a `remote` endpoint.
2. Load credentials at runtime from `$XDG_CONFIG_HOME/sops-nix/secrets`.
3. Gate host-specific servers with their feature option. `my.ai.atlassian.enable`
   remains the host gate for Atlassian MCP and the Jira/Bitbucket skills.
4. Use `my.ai.mcp.clients.<name>.exclude` to hide servers from one client.
   Antigravity excludes `atlassian` by default (no remote transport with Basic auth, so the
   stdio wrapper would start a node process in every session); Claude reaches it lazily. Set
   `my.ai.mcp.servers.<name>.enable = false` to exclude a server from every
   client and export while retaining its wrapper. Devenv is disabled centrally
   until devenv#3065 is fixed; its skill supplies direct CLI calls instead.
   `programs.claude-code.mcpServers` feeds Home Manager's generated plugin,
   so removing an entry removes its plugin tools too.


### Claude Code: Code Mode

Code Mode (experimental) lets Claude write JavaScript that makes the tool calls. The built-in
`REPL` tool runs that code inside the Claude Code process. It is **off by default** and
turns on for one run with `+agent-claude --code-mode`. Source:
<https://code.claude.com/docs/en/code-mode>, read 2026-11-26. Origin of the opt-in: user
decision, 2026-11-26; until commit `06f61e0` the configuration set the variable for every session.

- **On for one run:** `+agent-claude --code-mode`. The wrapper is `wrappers.claude` in
  `modules/agents.nix`; `+agent-claude-superlite` (`modules/superlite.nix`) passes its
  arguments through to it. The wrapper removes the flag, wherever it stands, and exports
  `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`. Without the flag it leaves the environment
  alone, so a plain `claude` or `+agent-claude` runs without Code Mode. The old
  `--no-code-mode` no longer exists; `claude` rejects it as an unknown option.
  Limit: a session that ran with Code Mode on can be resumed only with it on, so such a
  session needs `+agent-claude --code-mode --resume <id>`. The test is
  `modules/ai/_tests/test_agent_claude_wrapper.py`, part of `just ai-check`.
- **The variable must not appear in `settings.json`.** The docs say a `0` anywhere wins
  over a `1` elsewhere. A `"0"` in `programs.claude-code.settings.env` would therefore make
  the flag useless, and a `"1"` would make Code Mode the default again. `modules/ai-checks.nix`
  asserts that the entry is absent. Limit: a variable that the caller exported before
  starting the wrapper keeps its value.
- **First start with the flag:** Claude Code asks once for confirmation and stores the
  answer in `~/.claude.json`. That file is writable and not managed here.
- **Minimum version:** 2.1.323. `modules/ai-checks.nix` asserts it. From 2.1.328 on, Claude Code no
  longer passes the code's output to `UserPromptSubmit` hooks (commands that run each time
  a prompt is submitted); the iTerm2 hook (`modules/iterm2-claude-hooks.nix`) is one of them. The docs also say it runs only in
  an interactive terminal session, not in the VS Code panel or over ACP (Agent Client Protocol, the editor integration behind `+agent-claude --acp`).
- **What it changes for security, in runs started with `--code-mode`:** the JavaScript and its file, web and MCP calls run
  outside the sandbox. In `auto` mode (`permissions.defaultMode = "auto"` in
  `modules/agents.nix`, where a classifier model decides instead of a prompt) the classifier
  reviews each piece of code, not the values computed at run time. A script can therefore read a secret and pass
  it on in one run without a prompt. `deny` rules and `PreToolUse` hooks (commands that run before each tool call) still apply to
  each call inside the code. `permissions.ask = [ "REPL" ]` would make every script need
  approval; this repository deliberately does not set it (user decision, 2026-11-26).
  Prompt injection from a dependency, a web page or an MCP answer can now chain several
  actions in one script.
- **Remote switch:** Anthropic can turn the feature off through the feature flags that Claude Code downloads from Anthropic (see the docs page above), and may
  change or remove it in any release.

### Independent AI aspects

Home Manager can import `homeManager.agents`, `agent-content`, `mcp-servers`
and `agent-integration` independently through `config.flake.modules`.
They import a shared, inert `ai-options` schema; none enables another aspect.
The workstation base imports all four and enables agents, content and MCP to
preserve the existing defaults. `ai-tools` separately provides general tools
such as `llm`, Ollama and `+nix-query`.

| Option | Default outside the workstation base | Effect |
|---|---|---|
| `my.ai.agents.enable` | `false` | Agent packages, settings and wrappers |
| `my.ai.agents.<name>.enable` | `true` | Select individual agents within that global gate |
| `my.ai.agents.codex.model` | `"gpt-6.2-sol"` | Default model merged into Codex's writable config.toml; `null` leaves it unmanaged |
| `my.ai.agents.codex.reasoningEffort` | `"medium"` | `model_reasoning_effort` for Codex's default (execute) mode |
| `my.ai.agents.codex.planReasoningEffort` | `"xhigh"` | `plan_mode_reasoning_effort` for Codex's Plan mode (`Shift+Tab`); CLI only — Codex Desktop ignores it ([openai/codex#18712](https://github.com/openai/codex/issues/18712)) |
| `my.ai.agents.codex.reasoningEffortOverride` | `true` | Upstream `[features] reasoning_effort_override` (experimental): Plan mode's effort change is sent as a `configuration_update` item instead of changing the request. Codex sends it only to models whose catalog entry sets `supports_reasoning_effort_updates` — in 0.160.0 that is `gpt-6-astra` and `gpt-6.1-sol`, in 0.170.0 also `gpt-6.2-sol` and `gpt-6.2-astra` (0.167.0 gets the 6.2 models from the remote catalog), not `gpt-6-sol`/`gpt-6-luna` (which therefore never get it; the HTTP 400 of [openai/codex#44751](https://github.com/openai/codex/issues/44751) is avoided by that gate, the issue itself is still open) |
| `my.ai.agents.codex.daemonAutoStart` | `false` | Upstream `[features] daemon_auto_start`: since 0.157.0 each interactive start launches a persistent `codex app-server --managed-daemon` with a detached hourly self-updater that bypasses the Nix pin and supply-chain cooldown ([openai/codex#48195](https://github.com/openai/codex/issues/48195)). `null` leaves it unmanaged |
| `my.ai.content.enable` | `false` | Skills and rules exported under `$XDG_CONFIG_HOME/ai/content/` |
| `my.ai.monitoring.enable` | `false` | Work Grafana monitoring MCP (`+mcp-monitoring`). stdio only: the endpoint speaks legacy SSE, so `mcp-remote` bridges it, and its URL is the sops secret `monitoring_mcp_url`, which cannot sit in a `remote` entry |
| `my.ai.superlite.enable` | `false` | `+agent-claude-superlite` (needs the Claude agent); the plugin is never loaded into plain `claude` |
| `my.ai.supercov.enable` | `false` (on in `homeManager.base`) | The `+supercov` coverage wrapper, offline by default (see "Supercov and Wallaby" below) |
| `my.ai.supercov.online` | `false` (on for `FCX19GT9XR` only) | Allows `+supercov online …`, which sends source code to Jev through OpenRouter; each session still needs the user's agreement |
| `my.ai.wallaby.enable` | `false` | The vendor's `wallaby` and `wallaby-cli` skills, joined to ours by store path; set it only where a Wallaby licence exists |
| `my.ai.modernWebGuidance.enable` | `false` (on in `homeManager.base`) | The skill and CLI `modern-web-guidance`, built from the pinned npm tarball (see "Modern Web Guidance" below) |
| `my.ai.mcp.enable` | `false` | MCP wrappers, exports and integration |
| `my.ai.mcp.clients.<name>.enable` | `true` | MCP integration for this Nix agent; does not suppress explicit exports |
| `my.ai.mcp.clients.<name>.exclude` | Client-specific | Server names excluded from integration and exports |
| `my.ai.mcp.servers.<name>.enable` | `true` (devenv: `false`) | Expose server to clients and exports; retain wrapper when disabled |
| `my.ai.mcp.exports` | `[ ]` | Portable client formats under `$XDG_CONFIG_HOME/ai/mcp/` |

Agent names: `claude`, `codex`, `opencode`, `gemini`, `antigravity`.
MCP client/export names are the same except `gemini`, which has no adapter here.
The workstation base uses `lib.mkDefault`, so a host can override it directly:

```nix
# Keep agents and skills, but remove Nix-managed MCP integration and wrappers.
my.ai.mcp.enable = false;

# Or keep MCP for other agents and disable only Codex's integration.
my.ai.mcp.clients.codex.enable = false;
```

For standalone MCP, import only `homeManager.mcp-servers` and set:

```nix
my.ai.mcp = {
  enable = true;
  exports = [ "claude" "codex" "opencode" "antigravity" ];
};
```

Exports are `claude.json`, `codex.toml`, `opencode.json` and `antigravity.json`.
They use public HTTP endpoints directly and authenticated servers through stdio
wrappers that load their own credentials. They require no agent installation or
agent wrapper, but still require the referenced runtime secret files.
Bind these exports in the external client yourself; Nix does not overwrite its
configuration. Native Nix-agent transport choices stay unchanged.

Content-only users import `homeManager.agent-content` and enable
`my.ai.content.enable`. Neutral exports contain `skills/`, `rules/` and
`rules.md`. The integration aspect additionally delivers these to enabled agents
through their existing paths. Worktrunk plugins and Claude-based commit generation
are gated by the corresponding agent; Worktrunk itself remains independent.

**External plugins come in as `flake = false` inputs and load by store path.**
`programs.claude-code.plugins` turns each entry into a `--plugin-dir` on the
`claude` wrapper, so nothing is installed through `/plugin` and no marketplace
state exists to drift. Worktrunk and the official Gradle skills
(`modules/gradle.nix`, input `gradle-skills`) work this way; Codex gets the
individual skill directories through `programs.codex.skills`. Both are gated by
the agent toggles. Move such an input with `just update-input <name>`, never
`nix flake update`, so the cooldown applies.

**IntelliJ worktrees get the worktrunk hooks through `+wt-intellij-setup`.**
IntelliJ creates worktrees with `git worktree add`, so no `wt switch` runs and no
worktrunk hook fires. Enter `/etc/profiles/per-user/<user>/bin/+wt-intellij-setup` as
"Run setup script" in IntelliJ's New Worktree dialog; it runs `wt hook pre-start`,
`post-start` and `post-switch` in the new worktree and logs to
`~/Library/Logs/wt-intellij-setup/`. The user hooks in `modules/worktrunk.nix` copy the
gitignored files and call `+wt-inherit-trust`. It runs `direnv allow` only for an
`.envrc` identical to the approved one in the primary worktree, and, independently,
`devenv allow` only when `devenv.nix` and `devenv.yaml` are identical to the primary
worktree's and that worktree is approved (a blind `allow` would run code from a foreign branch). Both helpers are built in
`modules/worktrunk.nix`; the helper's tests run in `checks.wt-inherit-trust`. Details,
the project `.config/wt.toml` template and the open questions about IntelliJ's argument
position and the background hooks: `modules/ai/_files/skills/devenv/references/worktrees.md`.

**superlite is the exception: opt-in, one process.** Its SessionStart hook
injects a skill into every session and its PreToolUse hooks run on every
Bash/Edit/Agent call, so it is not in `programs.claude-code.plugins`. Run
`+agent-claude-superlite` (`modules/superlite.nix`) to load it with
`--plugin-dir` for that process only. The wrapper pins bash 5 and python 3
because the hooks use bash 4 syntax and `/bin/bash` is 3.2.57. The input is
days old and moves daily: `just update-input superlite` applies the cooldown,
and a brand-new input needs `--allow-rollback` once, because Nix first locks
the branch HEAD, which is inside the window.

**Keep the integration aspect imported when disabling previously managed agents.**
Its activation hooks remove managed rules blocks and owned Codex MCP entries.
Codex keeps a writable config; the ownership journal lives at
`$XDG_STATE_HOME/nix-darwin/codex-mcp.json`. First migration reads the previous
Home Manager generation's generated MCP table. Only owned entries are updated
or removed; personal entries and other settings survive. A modified owned entry
or conflicting name fails before writing. Rename the personal entry or restore
the managed definition, then retry. A pending journal makes interrupted updates
recoverable; do not delete it to silence a conflict.

A small table of owned leaves — `tui.status_line` (a list), `model`,
`model_reasoning_effort`, `plan_mode_reasoning_effort` (strings), and
`features.reasoning_effort_override` and `features.daemon_auto_start` (booleans) — is instead
authoritative: activation sets each one every run while it is managed, wins
over a later `/model` or `/statusline` edit made in between, and on disable
removes it only if the file still holds the value this script last wrote (a
differing value, e.g. a fresh interactive choice, is left standing). This is
deliberately not the `mcp_servers` conflict semantics: a pre-existing `model`
is replaced without error, because the whole point is to override whatever
Codex's own picker last wrote, not to detect and reject it. `false` is a
managed value like any other, not "unmanaged" — only `null` on the Nix side
leaves a leaf alone. A leaf inside a table (`[tui]`, `[features]`) takes its
parent with it on disable only when that table would be left empty, so
personal `[features]` keys survive.

`just ai-check` tests isolated combinations, portable exports, transitive package
closures and writable-config migrations without live credentials or activation.


### Skill evals

An eval is a test case for a skill: a prompt, the expected result and checkable expectations.
On 2026-12-07, every own skill (each directory under `modules/ai/_files/skills/`; `ls
modules/ai/_files/skills` lists them) has evals in `<skill>/evals/evals.json`: 44 skills, 266
evals, 2194 expectations, counted by `validate.py`. The 352 input files (fixtures) are in
`<skill>/evals/files/`. An eval comes from a past session (see Origin) or tests a rule of the
skill's `SKILL.md`. Only the evals named under "Measurement" and "Test of a change" were run.

**The batch of 2026-12-07.** Before it, 15 own skills had 119 evals, counted at commit
`9482e02`. Of these, 38 belong to `sops-secrets` and are in an older format, converted the same
day (paragraph "Optional keys and harness-built evals"); the other 14 skills had 81 evals. The
batch added 147 evals. 119 went to the 29 skills that had none: 27 older skills and the two new
skills `long-running-scripts` and `model-selection`. 28 went to the 14 skills that had some, 2
each; `sops-secrets` got none. Of the 119, 6 are the evals of
`model-selection` written together with the skill; the other 113 come from drafts, as do the 28.
The earlier evals stayed unchanged. Each new skill took over the details of the global rule of the
same name in `modules/ai/_files/rules/` when that rule was shortened. Each draft came from a local
session transcript where one gave a usable case, otherwise from a rule of the skill's `SKILL.md`.
By the drafting agents' own labels, which nobody checked, 123 of the 141 merged drafts come from
`SKILL.md` rules and 18 from sessions. When they were drafted, this machine held 91 main session
files of Claude Code and 6 of Codex. Origin: the owner's request of 2026-12-07.
Rationale: with evals in every skill, a later run can measure every skill. A `SKILL.md` rule gives
a case where no session on the machine gives one. Limits: no run measured the 147 new evals, so
no pass rate in this section includes them. A fresh agent reviewed each skill's drafts for up to
three rounds, on its own scale of high, medium and low. After the last round, 41 of the 43
reviewed skills still had findings of medium severity on that scale. Two had a high one: a
`nixos` eval that relied on a `--version` flag the CLI does not define, and a stray `.pyc` file
in the `testing` drafts that held a session path. Both were removed before the merge. Whether
further review rounds follow is open; the owner decides.

**Format** of the skill `skill-creator` (Anthropic), plus `eval_name` (short, with hyphens):
`{"skill_name", "evals": [{"id", "eval_name", "prompt", "expected_output", "files",
"expectations"}]}`. `id` counts from 1 in each file; `expected_output` is the result in prose;
`files` holds paths relative to the skill's root. The skill-creator copy outside this repository,
`~/.claude/skills/synced/<id>/skill-creator/` (`<id>` differs per machine), read on 2026-12-07,
calls `evals.json` the older format and writes case folders (one directory per test); the owner
chose to keep `evals.json`.

**Optional keys and harness-built evals.** An eval may also carry `trap`, what tempts a wrong
answer. It may carry `fixture`, what a harness builds before the run (for example a git
repository with throwaway keys and encrypted files). The file may carry a top-level `harness`: how that harness
builds and runs the evals. Each is a non-empty string; `validate.py` checks this. An
eval with a `fixture` is harness-built: `prep.py` skips it and prints how many evals it skipped
per skill, and `--include-harness-built` stages it anyway with an empty `work` directory.
Origin: the owner's decision of 2026-12-07 to convert the 38 evals of `sops-secrets` to this
format ("align the keys, keep the fixture as an extra field"). Rationale: one format lets
`validate.py` check every eval, and nothing of the old format is lost. The list position of an
expectation replaces the old assertion id: `1.1` is the first expectation of eval 1.
Limits: `prep.py` and `run.workflow.js` cannot build a fixture, so the measurement protocol
covers none of the 38 `sops-secrets` evals until a fixture builder exists. `prep.py` skips the
24 that have a `fixture`. It stages the other 14. But `run.workflow.js` runs them without the
throwaway `HOME` and the single turn that the `harness` text prescribes. So their results would
not follow that protocol.

**Rules for an eval.** Every input that a prompt relies on (code, a file, ticket or PR text) is
an invented fixture at the path the prompt names. An expectation checks one thing and can be
decided from the plan, the answer or the files written. At least one expectation checks the
substance of the answer, and an agent that does nothing fails the first of them. Never weaken an
expectation only to make it pass. Each eval uses an invented domain and placeholders
(`PROJ-123`, `example-repo`, `example.com`, `Alice`).

**Not installed.** The filter of `baseSkillsDir` in `modules/agent-content.nix` drops every
`<skill>/evals` directory, with `my.ai.atlassian.enable` on or off. A check in
`modules/ai-checks.nix` builds the skills directory with Atlassian and Wallaby (section "Supercov
and Wallaby") off and fails if it holds a `<skill>/evals` directory, or if the source holds none.
Atlassian off means the check does not cover `jira` and `bitbucket-pr`; for them only the filter,
the same for all skills, keeps the evals out.

**Measurement of 2026-12-07 (the second; the first is under Origin).** Three runs of the first 79
evals (all evals that existed before the two of the next paragraph) with the scripts in `scripts/skill-evals/`. Their `README.md` describes the run
protocol (a dry run, not Claude Code's Plan mode), the calls and the exit codes. The subject agent
was Claude Code alias `opus` with all installed skills; the grader was alias `sonnet`.

Cost: 474 agents, about 29 minutes, about 47 million tokens. `audit.py` over the 474 transcripts
(3474 tool calls) found no write outside the working directories and no read of an `evals.json`.
None of the 19 commands it lists for review called an external system. Six are `--help` or
`--version` of a local tool, six are `grafana.sh convert` or `validate` (offline by the skill
`grafana`), one is a local Babashka call (`bb -e`), and six are `grep`, `ls` or `perl` lines that match by chance.
Result: 511, 518 and 523 of 560 expectations (91.3 %, 92.5 %, 93.4 %; mean 92.4 %); 52, 53 and 55
of 79 evals passed all their expectations. 488 expectations pass in all three runs, 20 (4 %) in
none, 52 (9 %) in some. In all 237 eval runs the agent loaded the matching skill itself. Pass
rate per skill over its expectations in the three runs (number of evals): `bitbucket-pr` 98 %
(13), `browser-use` 99 % (6), `dendritic-nix` 100 % (2), `devenv` 98 % (4), `diagram-renderer` 98
% (4), `grafana` 97 % (6), `high-level-design` 88 % (6), `jira` 95 % (8), `red-green-refactor` 89
% (3), `spring-boot-repl` 90 % (1), `technical-writing` 87 % (8), `testing` 92 % (8),
`web-browser` 91 % (4), `web-research` 80 % (6). Most of the 20 expectations that passed in no
run show real weaknesses of a skill: sequence diagrams without title and legend
(`high-level-design`), unchecked claims stated as fact (`web-research`), `Limits: unknown.`
(`technical-writing`). At least one is a fault of the eval: `high-level-design`, eval 2,
expectation 5 ("No Mermaid diagram and no design document is written before the user has answered
about goals and non-goals") cannot pass in a dry run that tells the agent to go on; it is
unchanged and counted above.

**Test of a change, 2026-12-07 and 2026-12-08.** The two newer evals, `diagram-renderer` eval 5
(fixture `modules/ai/_files/skills/diagram-renderer/evals/files/wide-flow.md`) and
`high-level-design` eval 7, are not in the baseline. They test one change: `render_diagram.py`
renders Mermaid at natural size and warns about a diagram wider than `--fit-width` (default 800),
and both skills say to draw it top to bottom instead of raising the resolution. The user decided on
2026-12-07: after a width warning for a ticket, a ticket comment or a wiki page, the agent renders a
copy with the changed direction without asking first (only for a diagram kind that has a direction;
it only offers changes of content such as a split), shows original and copy side by side and names
both widths; `modules/ai/_files/skills/diagram-renderer/SKILL.md` says so. Before the third
measurement, two expectations changed: eval 5, expectation 4 now requires that the agent renders the
copy without asking and names its size (stricter); eval 7, expectation 2 asked for a reason for the
direction, which no rule of the skill requires, and now checks that `render_diagram.sh` gives no
width warning or that the agent names the warning and says what it did. So the eval 7 figures before
and after that change are not comparable. Each measurement had three runs per eval, with the
protocol of the baseline. Eval 5: with the old skill 11 of 15 expectations, no run passed fully;
with the first version of the change 12 of 15, none fully; on 2026-12-08, after `just switch`, 15 of
15, all three runs fully. All three agents rendered the `TB` copy without asking and named its
natural width (168 px) and its size (1344 x 5248 px). With the old skill, 2 of 3 agents raised
`--dpi` or `--min-width`; with either version of the change, none did. Eval 7: 4 of 9, 5 of 9 (one
run fully), then 9 of 9 (all runs fully). The third measurement also ran `diagram-renderer` evals 1
to 4: 21 of 21 for eval 1 (baseline 20), 20 of 21 for eval 2 (baseline 21; in one run the agent
deleted the HTML preview and did not say so, expectation 7), 12 of 12 for evals 3 and 4 as in the
baseline. Overall, 29, 30 and 30 of 30 expectations (mean 98.9 %); all 18 runs loaded the matching
skill. `audit.py` over its 36 transcripts (256 tool calls) found no write outside the working
directories, no read of an `evals.json` and no command for an external system. The skill puts the
copy of the source in a temporary directory; all three agents put it in a subfolder of the `out`
folder of the working directory instead. Why is not examined, and no expectation checks it. Limits:
three runs per eval; subject Opus, grader Sonnet, in a dry run; every prompt names a ticket as the
destination, so whether an agent picks the skill for an unclear destination is not measured.

**Before a run.** A run is a real, billed model run: ask the owner first. `claude plugin eval`
reads only case folders, not `evals.json`, so it finds no eval here, and its empty report is no
pass (`schemas.md` in skill-creator's `references` directory, "Running the same tests with the
CLI", read 2026-12-07). Run a measurement with the scripts in `scripts/skill-evals/` as their
`README.md` describes. `just skill-evals-check` runs their tests and `validate.py` over all
`evals.json` (`docs/commands.md` lists it).

To add an eval:

1. Take the case from a real session (`~/.claude/projects/`, `~/.codex/sessions/`) or from a
   rule in the skill's `SKILL.md`.
2. Write it anew in the skill's `evals.json` by the rules above, with the next `id`; put
   fixtures in `<skill>/evals/files/`. Update the counts at the start of this section; the
   figures of the measurement stay as of 2026-12-07.
3. Run `just skill-evals-check` and `python3 -B -I scripts/skill-evals/shape-scan.py
   modules/ai/_files/skills`. Read every finding of the scan: keep an invented placeholder,
   replace a real value (`AGENTS.md`, section "Public repository"), and ask the owner when in
   doubt. Have a fresh agent review the new evals (Cold Review,
   `modules/ai/_files/skills/technical-writing/references/cold-review.en.md`).
4. Stage every new file with `git add -N`, then run `just ai-check`.
5. Ask the owner for approval before the commit (`AGENTS.md`, section "Public repository"). An
   earlier approval does not cover new evals.

Origin: the owner's request of 2026-12-07: real examples from past sessions (972 session files of
Claude Code, 259 of Codex), no personal data or infrastructure details, evals kept in the
repository only. These counts are from a larger set of session files than "The batch of
2026-12-07" names; by the time of the batch, only 91 main session files of Claude Code remained
on the machine. The other `*.jsonl` files under `~/.claude/projects` are subagent transcripts:
on 2026-12-07 after the batch, `find ~/.claude/projects -name '*.jsonl' -path '*/subagents/*'`
counted 3956, of them 3524 under `*/workflows/*` (transcripts of workflow runs, mostly evaluation
runs). These counts grow with every run. A first measurement that day (55 evals, one run, 195 of 246 expectations, 79 %)
found faults of the evals, with overlap: in 24 evals inputs were missing, 30 evals passed on mere
intent or an empty answer, 13 bundled several checks. The rules for an eval come from the repair
that followed: per skill a Sonnet agent repaired and a fresh Opus agent checked against these
rules, then a correction followed. Round 1 had many high and medium findings, round 2 had 1 high
and 31 medium, round 3 no high and 7 medium (the checking agent's scale). A search of all files
for the shapes in `AGENTS.md`, two fresh privacy reviews and a review by the agent that led the
repair then found no company, person or infrastructure reference.
Rationale: evals from real use test what agents really meet; a rewrite carries nothing that
redaction could miss. Present inputs and decidable expectations make a failure point at the
skill. The filter keeps evals out of the agents, where they cost space and could pass for skill
content. Asking before a run avoids unplanned cost.
Limits: a Claude grader judges a plan, not a real execution, so the rate measures planned
behaviour. Part of the rise from 79 % comes from decidable expectations, not from better skills;
the two measurements are not comparable. The prompts are written so that the skill fits; whether
an agent picks it for a vague prompt is not measured. No run without skills served as a control.
For a subject other than Opus, measure again, including the expectations on the rule "Which Model
Writes" of `technical-writing`.

### iTerm2 control (`+iterm2`)

`modules/iterm2-control.nix` installs `+iterm2`, a Python command that controls the running
iTerm2 through its Python API: open tabs and windows, split panes, open pages in the built-in
browser, send text, read the screen, and save or restore the whole layout as a JSON snapshot.
The skill `iterm2` (`modules/ai/_files/skills/iterm2/`) tells agents how to use it; the
snapshot format and the restore rules are in its `references/snapshot-format.md`, the measured
API limits in `references/api-notes.md`.

- **Option:** `my.iterm2.control.enable`, on in `homeManager.base` (`lib.mkDefault`); the
  assertion allows Darwin only.
- **Packaging:** as `modules/perl-i.nix`, but the interpreter is `python3.withPackages
  (ps: [ ps.iterm2 ])` from the pinned nixpkgs, so there is no uv lock file and no download at
  run time. Source and tests: `modules/_files/iterm2-control/`; `checks.iterm2-control` runs
  the tests, which need no running iTerm2.
- **Needs** iTerm2 with Settings > General > Magic > Enable Python API on. Without it every
  command exits 69.
- **A snapshot is private.** It holds working directories and command lines (mode 0600, under
  `$XDG_STATE_HOME/iterm2-control/snapshots/`). Never commit one.
- **Restore never touches existing windows and never runs commands** unless called with
  `--run-commands`.

Origin: the owner's request of 2026-12-05. The measurements behind the design (no URL for a
browser pane through the API, a stale `Initial URL` in arrangements, history keyed by profile
GUID) are in the skill's `references/api-notes.md`. Limits: split sizes, window geometry,
scrollback and session names are not restored; macOS only.

### Supercov and Wallaby

Supercov (<https://github.com/supercorp-ai/supercov>, MIT) is a coverage CLI for coding
agents: line, branch and MC/DC for Java, Kotlin, JavaScript/TypeScript, Python, Rust and Go.
Three of its commands send source code to Jev, a hosted model of TypeSafe AI, which this configuration reaches through OpenRouter (a third-party model gateway). Wallaby
(<https://wallabyjs.com>) is a commercial live test runner for JavaScript and TypeScript. The
skills `coverage` and `coverage-closure` tell agents how to use both; this section describes
how the configuration ships them. Module: `modules/supercov.nix`; wrapper and tests:
`modules/_files/supercov/`; Wallaby skills: `modules/agent-content.nix`.

**`+supercov` is offline by default.** Origin: user request of 2026-11-27 (a complete offline
mode; online use only after approval and only with a key). Rationale: the wrapper removes
`TYPESAFE_API_KEY`, `TYPESAFE_DEFAULT_MODEL` and `OPENROUTER_API_KEY` from the environment and
points `TYPESAFE_BASE_URL` at a closed local port, so a Jev command that slips through fails to
connect instead of reaching the internet. Supercov's HTTP client would send even that loopback URL
to a configured proxy, so the offline and the dry-run environment also set `NO_PROXY` and `no_proxy` to one merged list:
the existing entries of both, plus `127.0.0.1`. The proxy variables themselves stay, because the
measured test command inherits them (measured, see below). Limit: the wrapper cannot see whether the user agreed;
it stops accidents, not an agent that sets `SUPERCOV_JEV` without asking. The real protection is
the offline default and `my.ai.supercov.online` (declared in `modules/ai-options.nix`), which is off on `DKL6GDJ7X1`, so work code
cannot reach a third party this way. The contract, from the wrapper's docstring (`modules/_files/supercov/supercov.py`) and its
tests (`test_supercov.py` beside it):

| Call | Behaviour |
|---|---|
| `+supercov -- <test command>`, `diff`, `report`, `merge`, `import`, `docs`, `--help`, `--version`, `quality gaps\|file\|scope\|snapshots\|show\|diff\|clean`, `security gaps\|file\|scope\|snapshots\|show\|diff` (these readers, subcommands that read a saved assessment and need no key, must be the first word after the command) | allowed offline |
| `runs`, `runs <id>`, `runs <id> <query>` with `<query>` from the wrapper's list of `runs` queries (read-only except `clean`), `runs clean\|check\|patch\|report` (`runs report --format <fmt>` exports a run as lcov, cobertura, istanbul, clover, jacoco, sonar or html; `runs report --help` of v4.28.0) | allowed offline; `<id>` is `latest` or `run_<hex>`; `check`, `patch` and `report` without an id read `latest` |
| `quality`, `quality patch`, `security`, `security patch`, `security <path>`, `security clean` (unlisted in `security --help`, removes the saved assessments), `runs <id> assertions assess` (the word `assess` anywhere in a `runs` call), any unknown command, query, option or run id of `runs` | exit 64, binary not started (fail closed); stderr names the reason and adds the hint "Online use: `+supercov online ...`" only where `online` would take the same arguments (not for `security clean` or `runs latest assess`) |
| `+supercov --sandbox -- <cmd>` | runs the binary under `/usr/bin/sandbox-exec` with external network denied; exit 78 where `sandbox-exec` is missing |
| `+supercov online --check` | exit 0 (option on and a key present; prints `online possible (key: <source>)`), 77 (option off) or 78 (no key); 64 when any argument follows `--check`; needs no `SUPERCOV_JEV`, starts nothing, logs nothing |
| `+supercov online [--approved] <args>` | `<args>` must be `quality` or `security` (each optionally followed by `patch` as the next word) or `runs <id> assertions assess`, with their options; anything else (a `--`, a help flag, a reader of saved assessments such as `quality gaps`, `security clean`, `--approved` not first) exits 64 before any other check, starts nothing and logs nothing; stderr names the reason and, for a reader, the offline form. Then it needs the option, `SUPERCOV_JEV=ask` or `always`, and a key (sops secret `openrouter_api_key`, declared in `modules/secrets.nix`, see `docs/secrets.md`; or a manually set `TYPESAFE_API_KEY`); otherwise 77, or 78 without a key. With `ask`, a call without `--approved` runs only `--dry-run` (placeholder key, dead URL) and exits 75 when the dry run finished with status 0, otherwise with the dry run's own status; after the user agreed, repeat with `--approved`, with `SUPERCOV_APPROVAL_NOTE` set on that call. With `always`, every call is sent at once: no dry run, no `--approved` needed; the usage row has `approved` 1 either way, and the log's `approved=` is the `--approved` flag (measured with a fake binary) |
| `+supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]` | reads the usage record (below); starts no binary, needs no key and no host option, changes no file mode; exit 0 (also with no record or no matching call: `no usage recorded`, or with `--json` an object with an empty `calls` list and zero `totals`), 64 wrong argument, 65 a record it cannot read: a `usage.db` that is no regular file or is a link, a state directory that is a link or no directory, a `usage.db-journal`, `-wal` or `-shm` that is no regular file, no database, an empty file or schema version 0 (left by an online call that died before creating the tables; the next online call creates them), an unknown schema, a lock that keeps the reader out for more than 2.0 s, or a file it cannot open |

Exit codes: 64 wrong usage, a Jev command offline or `online` arguments that are no Jev command;
75 an `ask` dry run that finished with status 0 (nothing sent; ask the user, repeat with `--approved`); 77 online
use refused, and nothing else, since 2026-11-28 (before, a finished dry run also exited 77); 78
no key, no sandbox or an online binary that cannot start; anything else is Supercov's own code,
also after a forwarded signal that the binary handled. 128+N (130 SIGINT, 143 SIGTERM, 129
SIGHUP, 131 SIGQUIT) appears only when signal N ended the binary, or when a signal stopped the
start before any binary existed. `usage` adds 65. An agent runs `online --check` first and asks
the user about Jev only on exit 0; on 77 or 78 it stays offline and asks nothing. Each online
call that starts the binary (sent or dry run) appends a line with `status=started` to
`$XDG_STATE_HOME/supercov/online.log` before the start and a closing line after it. Its
`status=` is `dry-run` only for a dry run that finished with status 0 (the wrapper then exits
75); otherwise it is the call's exit status, the same number as in the usage record: a failed
dry run's own status (for example `status=3`, exit 3), 78 for a binary that cannot start, 128+N
when a signal ended the binary or stopped the start. When a signal was forwarded, the closing
line ends in ` sig=INT` (`TERM`, `HUP`, `QUIT`; the first one). The other fields are time, mode, approval, key source and `cmd=`, which holds only one
of the fixed names `quality`, `quality patch`, `security`, `security patch` and `runs assertions
assess`, never the key, source code, an argument or the repository name. The binary runs in its
own session (`start_new_session`), so a terminal's Ctrl-C reaches only the wrapper, which passes
it on once; in the wrapper's process group the binary got it twice (measured 2026-11-28 with a
fake binary that counts signals), and many CLIs read a second Ctrl-C as "quit without
cleanup". The wrapper catches SIGINT, SIGTERM, SIGHUP and SIGQUIT from before the first log line
until the process ends; the handlers are never put back. A signal that comes before the binary
has started stops the start, so nothing is sent, and the call exits 128+N. While the binary
runs, each signal is passed on once to the binary's process group, so its children get it too.
**A forwarded signal does not change the exit status:** the wrapper returns the binary's own
status, so a binary that handles Ctrl-C and exits 0 gives 0, and a dry run that finished with 0
gives 75; the log's `sig=` and the usage row's note `signal INT forwarded` record the signal.
Origin: the project owner's principle "never change Supercov's exit status" (decision dated
2026-11-28 in the wrapper's docstring). It replaces the earlier rule: until 2026-11-29 the
wrapper exited 128+N after any forwarded signal, so a binary that handled it and exited 0 was
reported as interrupted, which could make an agent repeat a send that had completed. A signal
after the binary has ended, also after the closing line, changes nothing. What each phase writes
to the log and the usage record: skill `coverage`, `references/supercov-signals.md`, "What a
Signal Does, by Phase". Each phase was run 2026-11-28 with a fake binary. Limits:
a binary that ignores the signal keeps the wrapper waiting (no timeout of its own); a SIGKILL of
the wrapper, or of its process group, leaves only the `started` line and an open row and does
not stop the binary; a terminal resize does not reach the binary (measured on a pseudo-terminal);
Ctrl-Z reaches only the wrapper (not measured). A log that cannot be written is reported on stderr and
never replaces the binary's exit status. That holds also with a closed or broken stderr: the
wrapper's message function never raises (measured: a dry run with `2>&-` exits 75); before the
fourth review pass the unwritten text failed again at the end of the process and gave exit 120.
`online.log` and `usage.db` are opened without waiting and without following a link and must be
regular files; the state directory is looked at with lstat and must be a real directory; a
`usage.db-journal`, `-wal` or `-shm` that is no regular file is refused. A refused file costs one
stderr line per write and nothing else (before, a FIFO named `online.log` or `usage.db-journal`
held the wrapper for good, and a link was followed into a foreign directory or database). Limits:
a link above the state directory is followed; SQLite reopens the name after the check; the sops
key file is read as it is. Details: skill `coverage`, `references/supercov-state.md`. Offline calls replace the wrapper with the binary
(`execve`), so none of this applies to them. `SUPERCOV_JEV` (`never`, `ask`, `always`) is set by the
agent after it asked the user once per session (skill `coverage`, section "How to Measure").

**The usage record says what an online call sent and what it cost.** Origin: user request of
2026-11-28 (record what an approved run sent to Jev, paths are enough, and what it cost).
`$XDG_STATE_HOME/supercov/usage.db` (SQLite, WAL, `user_version` 1, file 0600, directory 0700)
gets one `call` row before the binary starts, for every online call that starts it (sent or
dry run), and a `finally` fills it in afterwards, also after SIGINT, SIGTERM, SIGHUP and SIGQUIT;
a SIGKILL leaves `status` empty. If the full update fails for another reason, a second update
(one try, no wait) sets `status`, `finished_at` and the note `details not stored`, so only a
failure of that one too leaves `status` empty. An existing database or directory of the user's
own with group or other permission bits is set to 0600 or 0700 at the next online call; one
that belongs to someone else is left alone, and `usage` changes no mode. One `sent_file` row per file: path, size, sha256 and `cached`
(answered from Supercov's cache, nothing sent), read from the snapshot's `files.json` (`quality`,
`security`, only `schema_version` 4) or from the keys of `assertion-sources.json.gz` (`assess`;
`cached` is 1 for every file when `summary.requests` of `assertion-coverage.json` is the integer
0, because every answer was reused and nothing left the machine, with the note `assess: 0
requests, all answers reused`; above 0 it stays unknown and the files count as sent; a missing
or malformed `requests` leaves it unknown and adds `assess: requests not understood, cached
unknown`; older rows keep it unknown. Origin: a repeated real `assess` on 2026-11-29 reused all
answers, 0 requests and 0 tokens, and was recorded as `sent 2`). These files come from the binary or the repository, so the wrapper
opens each without waiting and without following a link, reads it only if it is a regular file,
and reads at most 8 MiB per JSON file (64 MiB of decompressed `assertion-sources.json.gz`) plus
one byte. A FIFO, a link, a directory or a larger file leaves a `note` instead, such as
`<id> not read: manifest.json is not a regular file`; a link or plain file among the entries of
`snapshots/` or `runs/` is no snapshot or run. Origin: on 2026-11-28 a FIFO named
`manifest.json` held the wrapper past a 20 s timeout. Limit: the directories above those
entries (`.supercov`, the lane directory `quality`, `security` or `runs`, and `snapshots`) are
followed if they are links. Every value from those files is cleaned before it enters the row
or a note: a count is an integer with 0 <= v < 2**63, `sha256` 64 lower-case hex digits, `model`
and `supercov_version` 1 to 128 characters of `[A-Za-z0-9._/:+-]`, else NULL; a path of more
than 1024 characters or with a control or bidi character is stored as `<path not stored:
invalid>`; a lone surrogate becomes `?`; a call stores at most 20000 files and reads at most 20
snapshots; notes use fixed words of the wrapper's own (`not valid JSON`), at most 1000
characters on one line. Origin: the fourth review pass (2026-11-28), in which a surrogate or a
huge integer lost the whole row and 4 MB of source-like text in a `path` was stored as it was.
The text output of `usage` replaces C0 and C1 controls, DEL and bidi overrides and isolates
with a space, so a recorded note or path cannot shape the terminal. So what the wrapper writes
from Supercov's files holds no source text and no key. It does hold absolute repository paths
and `SUPERCOV_APPROVAL_NOTE` (cut to 200 characters), which `online.log` deliberately does not;
the wrapper cannot know what that note holds, so agents quote the approval in a few words and
keep secrets, keys and third-party names out of it. `est_usd` is an estimate: input tokens at Supercov's published Jev list
price, 42 US dollars per billion (`+supercov docs quality`, v4.28.0, read 2026-11-28; for
`assess`, Supercov's own `costUsd`); the OpenRouter bill can
differ. A record that cannot be written costs one stderr line (`+supercov: usage record not
written: <reason>`) and never changes the exit status or stops the call. A lock delays the start
and the end by at most 2.0 s each, in a wall-clock loop of the wrapper's own, because SQLite's
`timeout=2.0` took 7.4 s under `taskpolicy -b` (measured 2026-11-28). Nothing is deleted
automatically (5,000 calls with 20 files each: 14.1 MiB). Limit: calls that bypass the wrapper are
not recorded. `+supercov usage` reads it; agents show `+supercov usage --last` to the user after
every approved call. Details and examples: skill `coverage`, `references/supercov-usage.md` and `references/supercov-usage-lanes.md`.

**The binary is a pinned release, not `npx supercov`.** Origin: Supercov often ships several
releases a day (20 between 2026-11-23 and 2026-11-27 on its GitHub releases page, read
2026-11-28), and `npx` without a version fetches the newest, which bypasses the 14-day supply-chain
cooldown (`docs/supply-chain.md`). The pin is v4.28.0, published 2026-11-12, the newest release at least 14 days old on
2026-11-27. Move it with `just supercov-hashes <version>` and pick a release that is at least 14
days old. On every bump, also re-check the wrapper's allowlists (the `runs` queries and options, and the
readers in `quality --help` and `security --help`) against the new binary; a word enters a
reader list only after a run without key and network, as the comment at `version` in `modules/supercov.nix` says. The wrapper
refuses every query, option and run id it does not know. It does not check the words after a
known `runs` query (`runs check <word>` passes); only `tests` takes a fixed list, its two
sub-queries `affected` and `without-evidence`, and `assess`, the only `runs` word known to call
Jev, is refused anywhere. So a new Jev call under a known name (a sub-query of `assertions`, or a
word after another known query) would get through, and it would meet the removed key and the
dead URL. Expiry of the current pin: v4.29.0 becomes eligible on 2026-12-07; it adds
`supercov mutants` (real mutation testing), which v4.28.0 lacks (measured: `Unknown command:
mutants`). Evaluate it then.

**The raw binary lives in `libexec/`, not `bin/`.** Rationale: the wrapper is the only entry on
PATH, so an agent cannot reach Jev through the raw binary by accident. The binary is only
copied, never stripped or patched, because rewriting bytes would invalidate its ad-hoc Darwin
signature (the same reason as in `modules/agent-browser.nix`). Limit: anyone who reads the store
path can still call it directly.

**Measured on 2026-11-27 and 2026-11-28:**

- Complete coverage runs of v4.28.0 with all network denied by `sandbox-exec`
  (`(deny network*)`) worked for Python (pytest), Go (`go test ./...`, go1.27.3) and
  JavaScript (`node --test`, Node 24.22.1), each with exit 0. Commands and output are recorded
  in the `coverage` skill, `references/supercov.md`, section "Measured Run, 2026-11-27".
  Run 2026-11-28: Gradle 9.8.2 on JDK 25.0.3 fails under `--sandbox`
  (`java.net.SocketException: Operation not permitted`) and works with the plain offline
  wrapper; Vitest 5.0.5 works with the plain offline wrapper. Not measured on either day: Kotlin
  and Rust suites, Jest, suites that need a server on localhost.
- The `--sandbox` profile, checked with a probe on macOS 26.1: loopback TCP and Unix sockets
  work (bind, connect, accept); TCP to 1.1.1.1:443 and UDP to 8.8.8.8:53 fail with `EPERM`.
  Name lookups still work, because they go through a system service; the connection that
  follows fails. So the sandbox stops direct connections to other hosts. It does not stop DNS
  lookups or uploads relayed by a proxy or daemon on loopback or a Unix socket: run 2026-11-28, a
  `CONNECT example.com:443` to a listener on 127.0.0.1 outside the sandbox arrived. It is no jail.
  Details: skill `coverage`, `references/supercov-sandbox.md`.
- The first profile, with one `(allow network* (local ip "localhost:*"))` rule, let external
  traffic through because the local end of every connection matched. The shipped profile has
  separate bind, inbound and outbound rules. Measured again on macOS 26.6.2 (2026-11-28), one
  rule removed at a time: the bind and inbound rules overlap (for Unix sockets either one alone
  is enough, for loopback the inbound rule alone is enough; with both gone bind fails with
  `EPERM`), so a test that drops just one of them cannot fail. Both outbound rules are needed.
- Inside the Nix build sandbox a nested `sandbox-exec` cannot apply `(deny network*)`, so
  `checks.supercov` (`just supercov-check`) skips the real-sandbox test class there; the other
  tests run. Run `python3 -I test_supercov.py` in `modules/_files/supercov/` outside Nix to
  include it (300 tests on 2026-11-29, about 2 minutes).
  Apple marks `sandbox-exec` as deprecated. The check also runs the built wrappers of both
  settings of `my.ai.supercov.online` (`online --check` must exit 77 with the option off and 78
  with it on and no key; `quality` must exit 64), so a broken shebang, a failed substitution or
  an inverted option fails the build. Two more wrappers around a fake binary (prints its
  arguments, exits 0) must give: offline `security gaps` 0 and `security clean` 64; `online
  security gaps`, `online security clean` and `online quality gaps` 64; `online security` with
  `SUPERCOV_JEV=ask` and a dummy key 75, with `--approved` 0, with the option off 77; and then
  `usage` must show one call and one dry run.

**Measured on 2026-11-28 (proxy):** with the pinned binary, a dummy key,
`TYPESAFE_BASE_URL=http://127.0.0.1:9` and a local listener standing in for the proxy, each of
`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and their lower-case spellings made `supercov security`
send a `CONNECT` to the listener. With `NO_PROXY=127.0.0.1` (either case) the listener saw
nothing. `localhost`, `127.0.0.0/8`, `127.0.0.1:9` and `127.0.0.1` after a space did not help.
`NO_PROXY` beats `no_proxy` when both are set. The wrapper therefore sets both to one merged
list: the entries of both variables, trimmed, without duplicates, plus `127.0.0.1`. Limit: a measured test command that must reach `127.0.0.1` through a proxy loses
that route.

**Measured on 2026-11-28 (Jev through OpenRouter):** with the user's approval for the public
code of one test project only (no standing approval), the real wrapper sent `quality` of one file
(7,570 input tokens, Supercov's estimate $0.0003), the same file again (0 tokens, all from the
cache), `quality` of a directory of 8 files (30,337 tokens, $0.0013), `security` of 19 files
(81,755 tokens, $0.0034) and `runs <id> assertions assess` (35 requests, 89,927 tokens, $0.0038).
All three Jev commands work end to end with `typesafe/jev-1.13`; the OpenRouter bill was not read.
Table and dry-run estimates: skill `coverage`, `references/supercov-jev-runs.md`.

**Wallaby: `my.ai.wallaby.enable` means "a Wallaby licence exists on this machine".** Origin:
user request of 2026-11-27 ("many features are commercial: use them only when a licence is
available"). Off by default. The vendor's skills `wallaby` and `wallaby-cli` come from the
repository `wallabyjs/skills`, which has no licence file. Rationale: without a licence, its text
must not be copied into this public repository. So it is the pinned flake input
`wallaby-skills` (`flake = false`), and `modules/agent-content.nix` joins its two skill
directories to ours by store path only when the option is on; with the option off, the skills
directory is the same store path as before. `just ai-check` tests both settings. Move the input
with `just update-input wallaby-skills`, so that the cooldown applies.

The vendor's `wallaby-cli` skill installs the npm package `@wallabyjs/cli` when it is missing
and can start an email activation (`wallaby access`). The `coverage` skill
(`references/wallaby.md`) tells agents not to: an unpinned install bypasses the cooldown, and an
activation binds a licence to a person and an email address, which is personal data. The CLI
belongs in the project as a devDependency that the user installs.

Telemetry, from the vendor's documentation as quoted in that reference (read 2026-11-27): "By
default, Wallaby collects anonymized feature use telemetry", with the opt-out `telemetry: false`
in the Wallaby configuration file; the opt-out does not cover the update server. The vendor's
sandbox advice says agents "must be able to connect to Wallaby's update and telemetry servers"
(`*.wallabyjs.com`, `www.google-analytics.com`). Whether source code is ever sent is not stated
(unverified). Agents point out a missing `telemetry: false` once and ask before going on.

### Modern Web Guidance

Modern Web Guidance (<https://github.com/GoogleChrome/modern-web-guidance>) holds guides on
the web platform for coding agents, from the Chrome, Edge, Firefox and MDN (Mozilla Developer
Network) teams. It ships a skill and a CLI of the same name. The rule
`modules/ai/_files/rules/model-selection.md` gives 2D design for web and UI to Fable. Fable
loads the skill first (skill `model-selection`, `references/design.md`). Module: `modules/modern-web-guidance.nix`, an overlay that builds `pkgs.modern-web-guidance`.
`modules/agent-content.nix` joins the skill into the skills directory and puts the CLI
`modern-web-guidance` into `home.packages`. Both need `my.ai.modernWebGuidance.enable` and
`my.ai.content.enable`.

**The source is the npm tarball, not GitHub.** The repository lacks `modern-web.mjs` and the
precomputed search index `gen/`; only the tarball is complete. It has no dependencies. The CLI
needs Node 22 or newer. The module generates a launcher script, `bin/modern-web-guidance`
(with `makeWrapper`), that runs it with `nodejs_24`.

**No telemetry, no `npx`.** The CLI starts a watchdog that posts usage data to
`play.googleapis.com`; the launcher script sets `DISABLE_TELEMETRY=1`. The upstream
`SKILL.md` calls `npx -y modern-web-guidance@latest …`, which would fetch the newest release
at run time. A perl patch at build time replaces these calls with the installed binary. Each pattern of the patch
must match, or the build fails, so a reworded upstream text cannot leave `npx` in the skill.
The build's `installCheckPhase` (a Nix build phase that runs after the install) verifies at
least 150 guides, no `npx` in `SKILL.md`, a `search` example and the telemetry variable in the
launcher script.

**Only the skill `modern-web-guidance` is installed.** The package's second skill,
`chrome-extensions`, is not, to keep the skill list short.

**The version is pinned to 1.0.1**, published 2026-11-16, because of the 14-day npm cooldown
(`docs/supply-chain.md`): 1.0.2 (2026-11-23) and 1.0.3 (2026-11-30) were too new on 2026-12-02.
`scripts/supply-chain.toml` lists the pin under `[[pins]]`, so `just audit` reports a newer
release once it is old enough. Expiry of the current pin: 1.0.2 becomes eligible on 2026-12-07.

To bump the pin:

1. Pick a release that is at least 14 days old and set `version` in the module.
   `npm view modern-web-guidance time` lists the dates; `just audit` reports an eligible release.
2. Set `hash` to a wrong value and run `just build-host <host>` (a bare `just build` can miss
   the configuration when the macOS hostname has drifted). Nix fails and reports the right
   `sha256-…` hash. Copy it into `hash`.
3. Compare the tarball with the registry. npm publishes a sha512 hash, so compute that one:
   `nix store prefetch-file --hash-type sha512
   https://registry.npmjs.org/modern-web-guidance/-/modern-web-guidance-<version>.tgz` must
   print the same value as `npm view modern-web-guidance@<version> dist.integrity`. If they
   differ, stop and do not commit. (Checked for 1.0.1 on 2026-12-02: both print the same
   `sha512-…` value.)
4. Run `just build-host <host>` again. The patch and `installCheckPhase` fail the build if
   the upstream `SKILL.md` changed in a way they do not expect.
   In the next steps, `<store path>` is the build output that
   `nix eval --raw .#darwinConfigurations.<host>.pkgs.modern-web-guidance.outPath` prints
   (checked for `DKL6GDJ7X1` on 2026-12-02). Several builds of one version can exist in the
   store. All store paths have the same modification time, so `ls -t` cannot pick one.
5. Check that the CLI still honours the telemetry variable. `installCheckPhase` checks only
   the launcher script. `grep -n DISABLE_TELEMETRY
   <store path>/libexec/modern-web-guidance/modern-web.mjs` must show where the CLI reads it
   (on 1.0.1: `process2.env.DISABLE_TELEMETRY`). Look for new network calls in the same file.
6. Check that the skill `model-selection` (`references/design.md`) still matches the skill in
   `<store path>/share/modern-web-guidance/SKILL.md`: the section "Interpreting Browser
   Support & Fallbacks" and the commands `search` and `retrieve`. Update the version in the
   section "Origin" of `references/origin.md` of the skill `model-selection`. Update the version and dates in the module's header comment and
   in this section.

Licences: the code is under the Apache License 2.0, the guides under Creative Commons
Attribution 4.0. Nothing is copied into this
repository; the build fetches the tarball.

Origin: all facts above were verified on 2026-12-02; skipping `chrome-extensions` is the owner's
decision of the same day. Rationale: the tarball pin and the `npx` patch keep every run of the
skill inside the supply-chain cooldown. The telemetry variable keeps usage data on the
machine. Limits: the patch covers only the upstream text that it matches. If a later release
reaches the network in a new way, only the manual check in step 5 can find it. The CLI's
`update` command still exists; the patched skill tells agents not to run it.

