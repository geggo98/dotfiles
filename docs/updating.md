---
paths:
  - "flake.nix"
  - "flake.lock"
  - "scripts/supply-chain.toml"
  - "justfile"
---

# Updating the flake and every pin, release switches

Read this before you update `flake.nix`, `flake.lock`, `scripts/supply-chain.toml` or an update
recipe in the `justfile`; Claude loads it through `.claude/rules/updating.md`. This file lists
**what** to update and **in which order**; `docs/supply-chain.md` explains why the cooldown exists.

## TL;DR

An update run moves everything in a fixed order: release switch (when one is due),
`just update`, tag pins, hand pins, non-Nix locks, re-checks, hand checks, then builds and the
audit. Each step is built and committed on the run's local branch. The owner approves pushes
and raw `nix` commands; only the owner runs `just switch`. Each item gets a row in "Last run".
State versions never change.

## Procedure

### Terms

- **Bar:** the minimum age a release must have before this repository adopts it (the cooldown
  of `docs/supply-chain.md`). Defaults: 5 days for flake inputs, 14 days for npm packages and VS
  Code extensions (`[cooldown]` in `scripts/supply-chain.toml`), and 14 days for a hand pin
  whose `[[pins]]` entry has no `bar` key (`scripts/supply-chain.py:753`). The tables below
  give the bar of each item; for anything that `just update` or the audit enforces, the TOML
  file decides. nixpkgs channel branches have no bar, because Hydra (the NixOS build farm)
  tests them first (`docs/supply-chain.md`, "Updating flake inputs").
- **Serial of this Mac:** `ioreg -c IOPlatformExpertDevice -d 2 | perl -ne 'print $1 if /"IOPlatformSerialNumber" = "([^"]+)"/'`
  (the same lookup as `just switch`, `justfile:57-68`). `AGENTS.md`, "Hosts", lists the serials.

### Before you start

A. Read the section "Last run". Its first line names the run's branch. If it names none, or
   `git status` shows changes that no commit of the run holds, ask the owner first; if the
   owner says continue, create `update/<YYYY-MM-DD>` from the current state, commit, and name
   it there. Then apply the table.

   | A row says "in progress" | Date of the newest such row | Then |
   |---|---|---|
   | yes | 7 days ago or less | check out that run's branch, skip B and C, and continue at the lowest step marked "in progress"; repeat every later step, step 8 included |
   | yes | longer ago, or in doubt | ask the owner whether to continue the older run or start a new one |
   | no | any | start a new run |

   A new run replaces the rows but keeps (a) every row "waiting for the owner", (b) every row
   "waiting for the bar", in any step, and (c) every "in progress" row of steps 6 and 7. Each
   kept row is checked again in its step and gets a new date and note; its result "waiting for
   the owner" stays until the owner acts. The limit of 7 days is the owner's decision of
   2026-12-05.
B. Check for the weekly update pull request:
   `gh pr list --head automation/flake-update --state open` (`docs/supply-chain.md`, "Weekly
   update PR"). If it is open, ask the owner whether to build on it or to close it; the owner
   closes it. To build on it, check it out with `gh pr checkout automation/flake-update --force`
   and branch off from it (steps 2 and 3 then often find nothing; run them anyway); otherwise
   branch off from `main`. Name the run's branch
   `update/<YYYY-MM-DD>` (add `-2` if it exists) and write it into "Last run". Never commit on the
   pull request's branch; the weekly workflow force-pushes it.
C. Ask the owner whether a release switch is due. If so, the owner names the release `XX.YY`.

### Rules for every step

- When you start a step, add a row "Step N" with "in progress"; when it ends, replace that row
  with one row per item the step changed or checked. Allowed results: the list above the table in "Last run". Item rows marked "in progress" count too.
- After each step that changed files, build with `just build-host <serial of this Mac>`, then
  commit the step together with its rows: one commit per step, with a Conventional Commits
  subject (`AGENTS.md`, "Commits and pull requests"). Step 5 makes one commit per row of its
  table. A bare `just build` can pick the wrong configuration when macOS has renamed the host.
- If the build after step 1 fails, ask the owner and stop the run until the owner answers.
- If the build after one of the steps 2 to 7 fails, restore the step's files from the last
  commit (`git checkout -- <files>`; ask the owner first if earlier steps are not committed),
  re-apply the step's changes one at a time (one input, pin, lock or workaround per build), and
  leave out the change that breaks the build. Record it as failed. For an input,
  `just update-input <name>` may pick a newer revision; record the new one.
- A raw `nix` command needs the owner's approval first (`docs/commands.md`).

### Steps

1. **Release switch**, if the owner says it is due (section "Release switch").
2. **`just update`.** Run `just update-preview` first. If it moves `nvf` (the Neovim
   configuration framework, `modules/neovim.nix`), read the nvf release notes for renamed
   options (`docs/supply-chain.md`, bullet "nvf (Neovim)") and fix them in
   `modules/neovim.nix`; if a rename is unclear, ask the owner. Then run `just update`. If
   `nvf` moved, also test the nvf override of "Known 26.11 breakages".
3. **Tag pins:** `just brew-bump`, `just devenv-bump`, then `yt-dlp-src` and
   `agent-browser-src` (section "Tag pins and hand pins"). A recipe that exits 2 found no
   release past the bar: record "waiting for the bar (no release older than 5 days)". Ignore
   the recipes' hint "Now run: just build && just switch"; the rules above apply.
4. **Hand pins**, by the column "Audit" of section "Tag pins and hand pins"; pins under "Dated
   conditions" wait for step 7:
   - audited: run `just audit-pins` and bump each pin it reports as `PINNED`;
   - on hold: the audit shows it as held; record "not bumped (hold: <reason>)";
   - extension pin: run `just audit-extensions lucax88x.codeacejumper`; on `PINNED`, bump to the
     newest version at least 14 days old (the line also names younger versions);
   - not audited: look up the release dates yourself and bump;
   - report only: look up the newest release ("How to bump") and record "waiting for the owner"
     or "already newest".
5. **Non-Nix locks:** work through the table "Non-Nix locks" in its order. Then run
   `just audit-extensions`: record "already newest" if all are ok, otherwise ask the owner. Then
   run `just devdocs-list`, relock DevDocs where it reports drift,
   run `just devdocs-check`, and record `catalog.json` as "waiting for the owner" (section
   "Editor, fonts, DevDocs"). Show the DevDocs lock diff to the owner and keep it in a stash
   (`git stash push -- modules/_files/devdocs/docs.lock.json`, row "DevDocs: in progress
   (stashed)") until the owner approves; then `git stash pop`, build and commit it. Without approval
   by step 9, drop it and record "waiting for the owner".
6. **Re-checks**, after a release switch or while "Last run" shows step 6 in progress: the
   section "Re-check after each release switch" and the nvf entry of "Known 26.11 breakages".
7. **Hand checks:** the sections "Dated conditions" and "Model IDs".
8. **Build and audit:** `just build-host <serial>` for both Macs (`AGENTS.md`, "Hosts"),
   `just nixos-eval` for the NixOS host, `just check`, `just ai-check`, `just audit`. If a
   build, `just nixos-eval`, `just check` or `just ai-check` fails, record it, ask the owner and
   stop. One exception: if `just check` fails only in `errlog-check` tests, run
   `just errlog-check` alone; if it passes, record `just check` as passed.
   `just audit` exits 1 whenever it reports a finding; that alone is no failure. Its labels
   (`scripts/supply-chain.py:800-814`; background: `docs/supply-chain.md`, "`just audit` — the
   other half"):
   - `PINNED`: bump it as in step 4, build, commit, then repeat step 8.
   - `TOO NEW` for an input on its branch-off commit (section "Release switch"): expected. There
     is one such line per input that used the branch-off rule, until its commit is older than
     5 days. Record "waiting for the bar (branch-off rule)".
   - Any other `TOO NEW`, and every `WITHDRAWN UPSTREAM`: ask the owner.
   - `ok`, `already current`, `channel`, `held …`, `skipped …`: no action.
   - `ERROR` rows or exit code 2: a lookup failed, so the audit is incomplete. Stop and report.
9. **Record** the remaining rows in "Last run". Push only after `git push --dry-run` and the
   owner's approval (`AGENTS.md`, rule 5); the owner names the target branch. Ask the owner to
   run `just switch`, and whether to deploy the NixOS host (`just nixos-deploy <host>`, host in
   `AGENTS.md`, "Hosts"); every move of `nixpkgs`, `sops-nix` or `disko` reaches that host.
   Two messages of `just switch` are known: a cask added in the last weeks is "unavailable"
   while the local Homebrew cask API cache is older (`brew update` refreshes it; its closing
   message "update-report should not be called directly!" is expected), and `vscodeProfiles`
   refuses while extension directories wait in `~/.vscode/extensions/.obsolete` (start VS
   Code once). In both cases the owner runs `just switch` again.

### After the run

One task starts when the owner reports `just nixos-deploy`; you do it. Commit it on the run's
branch if it is not merged yet, else on `update/<YYYY-MM-DD>-after` (date of the commit) from
`main`, together with its row set to "fixed":

- **NixOS host `os` field:** set it to `nixos-XX.YY` (`infra/src/inventory.ts:334`; it records
  the operating system "as installed, not as desired", `:295`).

Other rows "waiting for the owner" end only by the owner: the Linux builder image (the owner
bumps or declines) and DevDocs `catalog.json` (the owner regenerates it or declines).

## Release switch (once per NixOS release)

Three inputs name the release in their branch, and all three must name the same release.
nix-darwin aborts evaluation when its release does not match the release of nixpkgs (owner's
statement of 2026-12-05, not recorded elsewhere).

| Input | URL in `flake.nix` | Compare base (switch step 2) | Bar | Branch-off commit message starts with |
|---|---|---|---|---|
| `nixpkgs` | `github:nixos/nixpkgs/nixos-XX.YY` | not needed | none (channel) | not needed |
| `darwin` | `github:nix-darwin/nix-darwin/nix-darwin-XX.YY` | `master` | 5 days | `version: branch off XX.YY` |
| `home-manager` | `github:nix-community/home-manager/release-XX.YY` | `master` | 5 days | `release: mark as release branch` |

`XX.YY` is the release the owner named. The steps below are "switch steps".

1. Check that the three branches exist (GitHub account, repository and branch from the column "URL"):
   `gh api repos/<owner>/<repo>/branches/<branch>` must answer for each. If one is missing, the
   release is not ready: tell the owner and skip step 1 of the procedure.
2. Find the branch-off commits of `darwin` and `home-manager`:
   `gh api 'repos/<owner>/<repo>/compare/master...<branch>' --jq '.commits[] | .sha+" "+.commit.committer.date+" "+(.commit.message|split("\n")[0])'`
   lists the commits that are only on the release branch, oldest first (at most 250; if
   `.total_commits` is larger, ask the owner). Take the newest commit whose title starts as in
   the table, and note its full commit hash and committer time. For `darwin` its title ends in
   `(#<pull request>)`: it merges the branch-off pull request. If no message matches, ask the owner.
3. Note `nodes.darwin.locked.rev` and `nodes.home-manager.locked.rev` from `flake.lock`, then
   edit the three URLs.
4. Run `just update-input nixpkgs`, `just update-input darwin` and `just update-input home-manager`.
5. For `darwin` and `home-manager`, read `nodes.<input>.locked.lastModified` in `flake.lock`
   (a Unix time; `date -u -r <lastModified>` converts it). If it is earlier than the committer
   time of the branch-off commit, or `locked.rev` equals the value from switch step 3, apply the
   branch-off rule with the owner's approval:

   ```bash
   nix flake lock \
     --override-input darwin github:nix-darwin/nix-darwin/<full hash> \
     --override-input home-manager github:nix-community/home-manager/<full hash>
   ```

   Pass only the inputs that need it. If the owner declines, restore both files
   (`git checkout -- flake.nix flake.lock`), record the release switch as failed, and stop the
   run until the owner decides how to go on.
6. Build, then commit, naming each input that uses the branch-off rule in the commit body; go
   on with step 2 of the procedure. A release switch always requires step 6 of the procedure.

**The branch-off rule.** A release input may be pinned to its branch-off commit even when that
commit is younger than the 5-day bar.

- Origin: the owner's decision of 2026-12-05. First used that day: `darwin` on `79e0e2699`
  (2026-12-01 02:31:11 UTC, `version: branch off 26.11 (#1918)`), `home-manager` on
  `2fc3d1853` (2026-11-30 16:16:20 UTC, `release: mark as release branch`).
- Rationale (owner's assessment of 2026-12-05): a branch-off is no security-relevant event.
  The maintainers stay the same, and the code is the code of the default branch from the day
  before. Without the rule, the bar picks a commit from before the branch-off, whose release
  version does not match nixpkgs, and nix-darwin aborts evaluation.
- Limits: only the branch-off commit itself. Every later commit on the release branch stays
  under the normal bar, and the next `just update` moves the input on as usual.

## Inputs that `just update` moves

`just update-preview` shows the decision without writing, `just update` writes `flake.lock`,
`just update-input <name>` moves one input; all three honour the bars. Never run
`nix flake update`; it ignores the bars (`AGENTS.md`, rule 3).

`just update-head` runs `nix flake update` and bypasses the cooldown. Run it only after
asking the owner, and write the owner's reason into the commit body (owner's decision of
2026-12-05; `docs/commands.md`).

| Input | Tracks | Bar |
|---|---|---|
| `nixpkgs` | `nixos-XX.YY` channel | none (channel) |
| `nixpkgs-yt-dlp` | `nixos-unstable` channel; build recipe for yt-dlp only (the only input left on `nixos-unstable`) | none (channel) |
| `darwin`, `home-manager` | release branch | 5 days |
| `determinate` | FlakeHub version range `/3` (any 3.x release); yanked releases are skipped | 5 days |
| `nixpkgs-llm-agents` | default branch; claude-code, codex, opencode, gemini-cli and others | 14 days |
| `nix-vscode-extensions` | default branch; pins extension versions by its own age | 14 days |
| `flake-parts`, `import-tree`, `nix-homebrew`, `sops-nix`, `disko`, `nix-index-database`, `nvf`, `worktrunk` | default branch (comments in `flake.nix`) | 5 days |
| `gradle-skills`, `superlite`, `wallaby-skills` | default branch, `flake = false` | 5 days |

The bars come from `scripts/supply-chain.toml:7-35`. `just update` never moves an input
backwards, and it skips the four tag pins of the next section.

## Tag pins and hand pins

A tag pin is a flake input whose URL names a release tag: `brew-src`, `devenv`, `yt-dlp-src`,
`agent-browser-src`. A hand pin is a version and hash written into a module or a script.
`just update` moves neither. Column "Audit" sorts the pins for step 4 of the procedure, which
says what to do with each value; "audited" and "on hold" refer to `[[pins]]` entries in
`scripts/supply-chain.toml` (`docs/supply-chain.md`, "Layer 4").

`python3 scripts/supply-chain.py [--days N] release <owner>/<repo>` prints the newest GitHub
release older than N days (default: `[cooldown] inputs`, 5 days; pass `--days 14` for a
14-day pin). Editing a tag by hand has no gate (`docs/supply-chain.md:72-74`): check the
release date before you set the tag; the audit checks it afterwards.

| Pin | Location | Value (2026-12-05) | Upstream | Bar | Audit |
|---|---|---|---|---|---|
| Homebrew `brew-src` (must not lag: comment above the input) | `flake.nix`, input `brew-src` | `7.0.18` | `Homebrew/brew` | 5 days | recipe `just brew-bump` (`justfile:415`) |
| `devenv` | `flake.nix`, input `devenv` | `v2.4.0` | `cachix/devenv` | 5 days | recipe `just devenv-bump` (`justfile:468`) |
| `yt-dlp-src` | `flake.nix`, input `yt-dlp-src` | `2026.11.23` | `yt-dlp/yt-dlp` | 5 days | audited |
| `agent-browser-src` | `flake.nix`, input `agent-browser-src`; hashes in `modules/agent-browser.nix` | `v0.43.0` | `vercel-labs/agent-browser` | 14 days | audited |
| Supercov (coverage tool behind `+supercov`) | `modules/supercov.nix:25`, hashes `:39-44` | `4.28.0` | `supercorp-ai/supercov` | 14 days | not audited |
| modern-web-guidance | `modules/modern-web-guidance.nix:27-28` | `1.0.1` | npm `modern-web-guidance` | 14 days | audited |
| Camoufox (a Firefox-based browser for automation) | `modules/camoufox.nix:16-18` | `159.0-beta.42` | `daijro/camoufox` (pre-releases only) | 14 days | audited |
| bitbucket-cli | `modules/bitbucket-cli.nix:8-21` | `0.18.7` | `gildas/bitbucket-cli` | 14 days | audited |
| Stream Deck plugins (the owner's own) | `modules/stream-deck.nix:5-20` | `v0.1.4`, `v1.4.0` | repositories in the module | none | report only |
| IoskeleyMono Nerd Font | `modules/macos.nix:9`, hash `:13` | `2.2.0` | `ahatem/IoskeleyMono` | 14 days | audited |
| mlx-whisper | `modules/voxscriber.nix:21` | `0.4.3` | PyPI `mlx-whisper` | 14 days | audited |
| voxscriber | `modules/voxscriber.nix:52` | `0.2.8` | PyPI `voxscriber` | 14 days | on hold |
| `ajv`, `ajv-formats` (stream-deck skill) | `modules/ai/_files/skills/stream-deck/scripts/streamdeck_manifest_lib.ts:4-5` | see the file | npm | 14 days | audited |
| VS Code `lucax88x.codeacejumper` | `modules/vscode.nix:54-58`, `scripts/supply-chain.toml:210-212` | `3.4.0` | VS Code Marketplace | 14 days | extension pin |
| `npx` MCP pins | `modules/mcp-servers.nix:15-18` | `mcp-remote` `0.16.7`, `context7-mcp` `4.7.3` | npm | 14 days | audited |
| Linux builder image | `modules/_files/linux-builder/linux-builder:45` (`IMAGE_VERSION`) | `2.35.2` | Docker Hub `nixos/nix` | none | report only |

How to bump, where it is more than "edit the version and build":

- **Tag edits by hand** (`yt-dlp-src`, `agent-browser-src`): after the build, `git diff flake.lock`
  must show the input's new revision; if it does not, ask the owner how to relock it.
- **`yt-dlp-src`:** `python3 scripts/supply-chain.py release yt-dlp/yt-dlp`, set that tag.
- **`agent-browser-src`:** `python3 scripts/supply-chain.py --days 14 release vercel-labs/agent-browser`,
  set that tag, run `just agent-browser-hashes <version>` (`justfile:506`; `<version>` without the leading `v`) and paste the
  printed hashes into `modules/agent-browser.nix`.
- **`devenv`:** after `just devenv-bump`, run
  `gh api repos/cachix/devenv/compare/19e4724...<new tag> --jq .status`. `19e4724` is the fix
  named in the "KNOWN BUG" note above the input; on `ahead` or `identical`, remove that note; otherwise keep it.
- **Supercov:** `just supercov-hashes <version>` (`justfile:522`). Before committing, work
  through the checklist in the comment `modules/supercov.nix:26-35`; the allowlists live in
  `modules/_files/supercov/supercov.py`. If the review needs a new allowlist entry, ask the
  owner.
- **modern-web-guidance:** the six steps in `docs/ai-tooling.md`, "Modern Web Guidance";
  step 3 and the `nix eval` used from step 5 on are raw `nix` commands.
- **Camoufox:** the four steps in the comment `modules/camoufox.nix:5-15`, building with
  `just build-host <serial>` instead of the `just build` named there. Replace only the
  `aarch64-darwin` hash, with the "got:" value of the failed build (see "Known 26.11
  breakages"); the other two stay `lib.fakeHash`.
- **bitbucket-cli:** edit `version` and `rev`, set `hash` to a wrong value, build, copy the
  reported hash; then the same for `vendorHash`.
- **IoskeleyMono:** `nix store prefetch-file --json --unpack <zip url>` with the URL of
  `modules/macos.nix:12` (raw `nix`). Checked 2026-12-05: for 2.2.0 the prefetch hash equals
  the pinned hash.
- **mlx-whisper, voxscriber:** set a wrong hash, build, copy the reported hash.
- **`ajv`, `ajv-formats`:** edit the specifier, then regenerate the Deno lock (next section).
- **`lucax88x.codeacejumper`:** first repeat the checks under "Audited 2026-09-27" in the
  comment above the `codeAceJumper` binding (`modules/vscode.nix:41-53`); both version copies
  must stay equal (an assertion in `modules/vscode.nix` checks it).
- **`npx` MCP pins:** never go below `mcp-remote` 0.1.38 (comment `modules/mcp-servers.nix:13-14`).
- **Stream Deck:** the owner bumps `tag` and its `shasum -a 256` (`modules/stream-deck.nix:3-4`).
- **Linux builder image:** report only. Nix release tags:
  `gh api 'repos/NixOS/nix/tags?per_page=5' --jq '.[].name'`; check that the image
  `nixos/nix:<tag>` exists on Docker Hub. A new tag takes effect only after
  `just linux-builder-destroy`, which only the owner runs (`docs/linux-builder.md`).

## Non-Nix locks

Work through the rows in this order.

| What | Location | Procedure | Bar |
|---|---|---|---|
| uv script locks | the 19 `modules/ai/_files/skills/*/scripts/*.py` with a `*.py.lock` beside them | `uv lock --script --upgrade <script>` for each (`docs/scripting.md`). The upper bounds in `browser-use.py` (`<0.13`) and in the two `web-research` scripts (`<3`) stay | 30 days (script header) |
| uv fixture | `modules/_files/supercov/fixtures/anonymise.py:7` | no action: no dependencies | fixed date `2026-11-28` |
| Playwright | `slidev/scripts/check-slide-overflow.*` and `isometric-explainer/scripts/smoke.*` under `modules/ai/_files/skills/` | the four steps below the table | must equal nixpkgs `playwright-driver` |
| Deno locks | `streamdeck_manifest.deno.lock` (script `streamdeck_manifest.ts`), `check-slide-overflow.lock` (`check-slide-overflow.ts`), `smoke.lock` (`smoke.ts`), each in its skill's `scripts/` | the three steps below the table, all three if the Playwright row changed nothing, otherwise only `streamdeck_manifest.deno.lock` | as the pinned packages |
| Pulumi SDKs | `infra/package.json` (the four `@pulumi/*` tilde ranges) | the plugin versions come from `pulumi-bin` in `nixpkgs`, installed only in the repository's dev shell (`modules/devshell.nix:23`, loaded by direnv from `.envrc`). If `nixpkgs` moved in this run, reload the dev shell, read the versions with the command in `docs/supply-chain.md`, bullet "Pulumi provider SDKs", match the ranges and run `cd infra && pnpm install`; otherwise nothing to do | `minimumReleaseAge: 4320` (3 days), `infra/pnpm-workspace.yaml:41` |
| Other `infra` packages | `infra/package.json`, `infra/pnpm-lock.yaml` | `cd infra && pnpm update` (it honours `minimumReleaseAge`), then `just pulumi-audit`, `pnpm audit`, `pnpm exec tsc --noEmit`; for an advisory, the escalation ladder in `docs/supply-chain.md`, "Closing a dependency advisory in `infra/`" | 3 days, as above |
| GitHub Actions | `.github/workflows/flake-update.yml`, each `uses:` a full commit hash with a `# vX` comment | edit a `uses:` line directly: full commit hash of the newest release that clears the bar, `# vX` comment updated (owner's decision of 2026-12-05). The owner merges any Dependabot pull request; the agent merges none | 14 days (Dependabot `cooldown`, `.github/dependabot.yml`) |
| Kotlin script | `modules/ai/_files/skills/bookfusion-api/scripts/bookfusion.main.kts:3-4` (`@file:DependsOn`) | bump each coordinate to the newest release on Maven Central that clears the bar. Without a Kotlin compiler, record "bumped (not run: reason)" | 14 days (default; not audited) |
| OpenTelemetry Java agent | `modules/ai/_files/skills/java-debug/scripts/otel-agent-download.sh:29` | **unpinned** (`VERSION="latest"`); no action | none |
| Mermaid CLI fallback | `modules/ai/_files/skills/diagram-renderer/scripts/render_diagram.py:338` | **unpinned** (`npx -y @mermaid-js/mermaid-cli`, used only without `mmdc`); no action | npm `min-release-age` (14 days), `modules/supply-chain-hardening.nix:27` |

Playwright, in one commit:

1. Read the revision locked for the root input `nixpkgs`: `nodes.root.inputs.nixpkgs` in
   `flake.lock` names the node; take its `locked.rev`.
2. Read the `playwright-driver` version at that revision:
   `gh api 'repos/NixOS/nixpkgs/contents/pkgs/development/web/playwright/driver.nix?ref=<rev>' --jq .content | base64 -d`.
3. Set `PW_VERSION` and `NIXPKGS_REF` (`github:nixos/nixpkgs/<rev>`) in
   `slidev/scripts/check-slide-overflow.sh:18-22` and `isometric-explainer/scripts/smoke.sh:17-21`,
   and the `npm:playwright@` specifier in `check-slide-overflow.ts:55` and `smoke.ts:24`.
4. Regenerate both Deno locks (steps below). `just audit-pins` shows the Playwright pin as held
   (`scripts/supply-chain.toml:507-513`).

Deno locks, for each lock in its skill's `scripts/` directory (options from `deno cache --help`
of deno 2.8.3, read on 2026-12-05):

1. Delete the lock.
2. Run `deno cache --lock=<lock> <script>`, then `deno cache --frozen --lock=<lock> <script>`.
3. If either fails, restore the lock and ask the owner.

## Editor, fonts, DevDocs

| Item | Where it comes from | Update |
|---|---|---|
| nvf | input `nvf`, default branch | `just update`; why it tracks the branch: "Re-check after each release switch" |
| VS Code extensions | input `nix-vscode-extensions`; profiles in `stackProfiles`, `modules/vscode.nix:266` | `just update`; `just audit-extensions [ids…]` checks them upstream |
| VS Code, Gram (an editor, a fork of Zed) | Homebrew casks, unpinned (`modules/vscode.nix:575-587`, `modules/homebrew-common.nix:69`) | not moved by an update run |
| Fonts | nixpkgs, `modules/macos.nix:78-93`; IoskeleyMono is a hand pin; plain `iosevka` is disabled (`:85-91`) | with `nixpkgs` |
| DevDocs | `modules/_files/devdocs/docs.lock.json` (`"generated": "2026-12-05T13:27:05+0100"`, line 284) | `just devdocs-list` reports drift without downloading; `just devdocs-lock [families…]` relocks (families: DevDocs doc names such as `openjdk go`); `just devdocs-check` tests the pipeline. No bar; the hash pin and the owner's review of the lock diff are the control (`scripts/supply-chain.toml:515-536`) |
| DevDocs catalog | `modules/_files/devdocs/catalog.json` | by hand only; no recipe regenerates it. `+devdocs --online` checks slugs against it (`modules/_files/devdocs/devdocs-cli.py:135-139`), so after a relock it can reject new slugs. Record "waiting for the owner"; the owner regenerates it or declines |

## Re-check after each release switch

Each row: a claim tied to a release, and the test that decides whether the workaround goes.
"Stable" is the `nixpkgs` input after the switch. Read channel versions with the agent skill
`nixos` (`modules/ai/_files/skills/nixos/SKILL.md`). When a row's action is done or its claim
no longer holds, delete or update the row in the same commit.

| Location | Claim | Test, and what to do |
|---|---|---|
| `modules/ai-tools.nix:8-49` | `+nix-query` (this repository's command-line wrapper around mcp-nixos, an MCP server for Nix package and option queries) reuses internals of `pkgs.mcp-nixos`; a guard fails the build when line 3 of mcp-nixos's entrypoint no longer carries its `sys.path` bootstrap | The build passes: nothing to do. It fails: follow the comment there |
| `flake.nix`, comment above `nvf` | The tag v0.8 bundles blink-cmp 1.8.0, which fails on 26.05's rustc, so `nvf` tracks its default branch | Ask the owner whether to test a tag: set it in `flake.nix`, build, restore the file. Record "tag <x> builds" or "tag <x> still fails"; the owner decides whether to pin it |
| `modules/voxscriber.nix:15-17` | `python313Packages` ships `mlx` and `pyannote-audio` in 26.05 | Both build in the stable default Python set: switch `py` to it. Otherwise keep it and change the comment to name the new release |
| `modules/packages.nix:84`, `:154`; `modules/camoufox.nix:89` | `python313Packages.markitdown`, `python312Packages.ftfy`, `python313` | An attribute is missing in stable: switch it to the default set |
| `modules/mcp-servers.nix:38`, `:57`, `:73`, `:81`, `:95`; `modules/modern-web-guidance.nix:60` | `nodejs_24` | Stable's default Node major is newer than 24: ask the owner whether to follow it |
| `modules/devdocs.nix:650-667` | `makeHome` (the helper in `modules/ai-checks.nix`) threw on any minimal configuration with the pins of the time the comment was written | See the steps below the table |
| `modules/nixos-base.nix:176-178` | Cites `nixos/modules/tasks/network-interfaces.nix:476` and `nixos/modules/config/sysctl.nix:63` of nixpkgs | Read both at the locked revision (`gh api 'repos/NixOS/nixpkgs/contents/<path>?ref=<rev>' --jq .content \| base64 -d`); update a line number that no longer points at the workaround or the `restartTrigger` |
| `modules/ai/_files/skills/nixos/SKILL.md:3` | `channel (unstable, 25.11, 26.05)` | Replace with `unstable` and the two newest releases |
| `modules/ai/_files/skills/devenv/references/nix-recipes.md:13-14`, `:77` | Measured on 2026-09-10 against 26.11pre-git | Add one sentence: measured on 26.11pre-git, not re-measured on the release |

`makeHome` retry: add `(builtins.isString (makeHome (allAspects ++ [ hm.devdocs ]) { }).config.home.activationPackage.drvPath)`
to the `assertions` list in `modules/ai-checks.nix:73` (`allAspects` and `hm` are bindings in
that file) and run `just ai-check`. If it passes, keep the check and delete the comment in
`modules/devdocs.nix`; if evaluation fails, remove the check again.


## Known 26.11 breakages

Fixes the switch to 26.11 needed; step 6 (and step 2 when `nvf` moves) tests the nvf entry.

| Location | Failure on 26.11 | Fix |
|---|---|---|
| `modules/voxscriber.nix:68-78` (`makeWrapperArgs`) | A single `"--prefix PATH : ..."` string fails with "makeWrapper doesn't understand the arg" | One list element per word; this form also works on older releases, so it stays |
| `modules/camoufox.nix` (`fetchzip` hashes) | For the Camoufox zip, the hash from `nix store prefetch-file --unpack` did not match (cause not investigated; for IoskeleyMono 2.2.0 the two hashes are equal, so this is no general rule) | Take the hash from the "got:" line of the failed build; part of the Camoufox bump |
| Five evaluation warnings | nvf `homeManagerModules`; fzf and atuin both bound Ctrl-R; `programs.claude-code.plugins` as a list; `stdenv.isDarwin`; `awscli` v1 (nixpkgs 27.05 removes it) | `homeModules`; atuin owns Ctrl-R (fzf's history widget off); plugins as an attribute set; `stdenv.hostPlatform.isDarwin` (also in the devenv skill example); `awscli2` |
| `modules/neovim.nix:294-303` (`nvfAvante`), used at `:380` | The cargo setup hook of 26.11 exports `AWS_LC_SYS_USE_SYSTEM=1` unless `dontCargoUseSystemLibs` is set; nvf's `avante-nvim-lib` has no `aws-lc`, so the build fails with "AWS_LC_SYS_USE_SYSTEM=1 requires a system-installed AWS-LC" | Override nvf's package with `dontCargoUseSystemLibs = true` |

Test the nvf override: delete `nvfAvante` and its use at `:380`, and build. If the build passes,
remove the override; if it fails, restore it and record "still needed" (measured against nvf
`36c2bc3`).

- Origin: three build failures measured on 2026-12-05 after the switch to 26.11; the comments at
  the voxscriber and neovim lines record theirs, the Camoufox one is recorded only here.
- Rationale: without these fixes, the Mac configurations do not build on 26.11.
- Limits: only the nvf override depends on upstream; the other two hold on any release.

## Dated conditions

The condition decides; the date is the earliest day on which it can hold. Until then, record
"eligible from <date>". Delete a row once its action is done.

| Date | Condition | Action |
|---|---|---|
| 2026-12-07 | Supercov v4.29.0 clears 14 days; it adds `supercov mutants` (`docs/ai-tooling.md:438-440`) | Bump only after the allowlist review ("Tag pins and hand pins") |
| 2026-12-07 | modern-web-guidance 1.0.2 clears 14 days (1.0.3 follows on 2026-12-14; `docs/ai-tooling.md:553-555`) | `just audit-pins` reports it; bump to the newest release that clears the bar |

## Never bump

| Setting | Location |
|---|---|
| `home.stateVersion` | each host module in `modules/hosts/` |
| `system.stateVersion` | the NixOS host module in `modules/hosts/`; nix-darwin: `modules/macos.nix:36` |
| test fixture `home.stateVersion = "25.11"` | `modules/ai-checks.nix:17` |

- Origin: the state versions follow the option descriptions in the NixOS, nix-darwin and
  Home Manager manuals. The fixture: the owner decided on 2026-12-05 to keep it at 25.11; no
  reason is recorded in the repository.
- Rationale: a state version records the data layout of the first installation, not the
  running release. Changing it can make modules migrate or misread existing state.
- Limits: an update run never changes any of these four. A state-version migration is a
  separate, deliberate task outside this document.

## Model IDs

`just update` does not move model IDs. In step 7 of the procedure, check each ID against the
vendor's models and deprecations pages (used on 2026-12-05: developers.openai.com/api/docs/models
and /deprecations, aistudio.google.com/docs/models and /docs/deprecations, openrouter.ai/models);
the owner checks the Claude Code alias and effort value. If the vendor has deprecated or retired
an ID, ask the owner; on approval, change the ID and its assertion in `modules/ai-checks.nix`, if
it has one. A newer model alone is no reason to change an ID; report it.

| Setting | Value (2026-12-05) | Vendor | Location |
|---|---|---|---|
| Codex default model | `gpt-6.2-sol` | OpenAI | `modules/ai-options.nix:32`; asserted in `modules/ai-checks.nix:84` |
| `llm` aliases and default model | `gemini` = `gemini-4-carbon`, `deepseek` = `openrouter/deepseek/deepseek-v4-pro`, `auto` = `openrouter/openrouter/auto`, default `gpt-6.1-terra` | Google, OpenRouter, OpenAI | `modules/ai-tools.nix:139-142` |
| Gemini models of the `web-research` skill | `MODEL` `gemini-3.8-flash`, `MODEL_DEEPER` `gemini-4-carbon` | Google | `modules/ai/_files/skills/web-research/scripts/gemini_research.py:51-52` |
| Claude Code `model` alias | `opusplan` | Anthropic | `modules/agents.nix:147`; asserted in `modules/ai-checks.nix:83` |
| Claude Code `effortLevel` (a setting, no model ID) | `xhigh` | Anthropic | `modules/agents.nix:201` |

## Last run

Branch of the run of 2026-12-05: committed on `main` as `893484d`, `dd9e54b`, `bdd22a6`,
`5426812`, `ebfca6a`; not pushed (the owner decides; the commit author is the repo-local git
identity `github-actions[bot]`, an open question for the owner). One row per item: an input group, a pin, a lock
group, a workaround, a check or a dated condition. Results, one per row: `bumped`,
`bumped (not run: reason)` (the changed code was not executed), `already newest`,
`eligible from <date>`, `waiting for the bar (reason)`, `not bumped (reason)`,
`failed (reason)`, `fixed (reason)`, `passed`, `waiting for the owner`, `in progress`,
`obsolete (removed)`.

| Step | Item | Result | Date |
|---|---|---|---|
| 1 | Release switch to 26.11 (`nixpkgs`, `darwin`, `home-manager`) | bumped; branch-off rule used for `darwin` (`79e0e2699`) and `home-manager` (`2fc3d1853`) | 2026-12-05 |
| 2 | `just update` | bumped: 11 inputs moved within their bars | 2026-12-05 |
| 3 | `brew-src` | bumped: 7.0.12 to 7.0.18 | 2026-12-05 |
| 3 | `yt-dlp-src` | bumped: 2026.10.26 to 2026.11.23 | 2026-12-05 |
| 3 | `agent-browser-src` | bumped: v0.39.3 to v0.43.0; hashes match the GitHub release digests; the comment above the input rewritten | 2026-12-05 |
| 3 | `devenv` | already newest (v2.4.0) | 2026-12-05 |
| 4 | Camoufox | bumped: 158.0-beta.40 to 159.0-beta.42 | 2026-12-05 |
| 4 | `mcp-remote`, `context7-mcp` | bumped: 0.15.2 to 0.16.7, 4.4.4 to 4.7.3 | 2026-12-05 |
| 4 | voxscriber | not bumped (0.3.0 needs `parakeet-mlx`, which nixpkgs 26.11 lacks; `hold` added) | 2026-12-05 |
| 4 | IoskeleyMono Nerd Font | already newest (2.2.0) | 2026-12-05 |
| 4 | Stream Deck plugins | already newest (v0.1.4, v1.4.0) | 2026-12-05 |
| 4 | Linux builder image | waiting for the owner: newest tag 2.36.0 (2026-11-19), pin 2.35.2 | 2026-12-05 |
| 5 | uv script locks | bumped: 11 of the 19 skill locks changed, 8 unchanged, 0 errors (the 20th lock, the fixture, needs no action) | 2026-12-05 |
| 5 | Playwright | bumped: 1.58.2 to 1.64.1, `NIXPKGS_REF` = locked `nixpkgs` (`dd3cfcafd`) | 2026-12-05 |
| 5 | Deno locks (three) | bumped: regenerated; the stream-deck lock lost a leftover `ajv` 8.12.0 entry | 2026-12-05 |
| 5 | Other `infra` packages | bumped: `@types/node` 24.19.4, `cross-spawn` 7.1.2 (advisory fix); `just pulumi-audit` no advisories, `pnpm audit` clean, `tsc` passed | 2026-12-05 |
| 5 | Pulumi SDK ranges (four) | in progress: `pulumi-bin` lives only in the dev shell, so the ranges can be matched without `just switch` | 2026-12-05 |
| 5 | GitHub Actions | bumped: `determinate-nix-action` v3.24.3 by a direct edit (v3.24.4 and v3.24.5 are younger than 14 days) | 2026-12-05 |
| 5 | Kotlin script | bumped (not run: no Kotlin compiler installed); gson 2.15.0, snakeyaml 2.7 | 2026-12-05 |
| 5 | DevDocs | bumped: 47 of 82 entries had drifted, 0 after the relock; `just devdocs-check` passed. Among them: python to `python~3.15` (3.15.0), postgresql to `postgresql~19` (19.0), typescript 6.0.3 to 7.0.2, spring_boot 3.1.3 to 4.2.0, redis 7.0.10 to 8.12.0 | 2026-12-05 |
| 5 | DevDocs `catalog.json` | waiting for the owner: not regenerated (no recipe) | 2026-12-05 |
| 5 | VS Code extensions | already newest: `just audit-extensions` 50 of 50 ok; `lucax88x.codeacejumper` 3.4.0 is the newest | 2026-12-05 |
| 6 | `unstable.git-branchless`, `mega-cmdparse`/`mega-logging` (Neovim plugins) and bitbucket-cli, then taken from the former input `nixpkgs-unstable` | obsolete (removed): stable 26.11 carries git-branchless 0.11.1, both plugins and Go 1.27.4 | 2026-12-05 |
| 6 | `permittedInsecurePackages` `pnpm-9.15.9` in both Mac host modules | obsolete (removed): `pnpm_9` no longer exists in 26.11; both Macs build without it | 2026-12-05 |
| 6 | Packages from the former input `nixpkgs-unstable` (`devbox`, `pulumi-bin`, `ollama`, `llm` with plugins, `mcp-nixos` from `nixpkgs-unstable`) | fixed (policy removed, input dropped; it had come in for CVE fixes, the owner confirmed the removal): all five come from `nixpkgs` 26.11; versions equal except `ollama` 0.40.17 against 0.40.18 | 2026-12-05 |
| 6 | Known 26.11 breakages (voxscriber, Camoufox, nvf avante) | fixed (section "Known 26.11 breakages") | 2026-12-05 |
| 6 | Re-checks: `+nix-query`, nvf tag, voxscriber Python set, Python attributes, `nodejs_24`, `makeHome`, `nixos-base.nix` references, `nixos` skill channels, devenv measurements | in progress | 2026-12-05 |
| 7 | `claudeBypass` (claude-code override in `modules/agents.nix`) | obsolete (removed): the lock carries claude-code 2.1.330 | 2026-12-05 |
| 7 | codex comment in `modules/ai-options.nix` | obsolete (removed): comment shortened; the lock carries codex 0.170.0 | 2026-12-05 |
| 7 | Supercov, modern-web-guidance | eligible from 2026-12-07 (v4.29.0; 1.0.2) | 2026-12-05 |
| 7 | Model IDs | fixed (owner approved each change): `llm` default `gpt-5-mini` (deprecated, shutdown 2026-12-11) to `gpt-6.1-terra`; alias `gemini` `gemini-2.0-pro-exp-02-05` (no longer listed) to `gemini-4-carbon`; alias `deepseek` (old slug 404) to `openrouter/deepseek/deepseek-v4-pro`; web-research `MODEL_DEEPER` `gemini-4-argon` (deprecated, earliest shutdown 2026-12-15) to `gemini-4-carbon`. Unchanged and available: Codex `gpt-6.2-sol`, alias `auto`, `MODEL` `gemini-3.8-flash`; `opusplan` and `xhigh` confirmed by the owner | 2026-12-05 |
| 8 | `just build-host` for both Macs, `just nixos-eval` | passed | 2026-12-05 |
| 8 | `just check`, `just ai-check` | passed. Under load next to other builds, `just check` failed five `errlog-check` tests: the timing test `test_statistics_are_plausible` (lower bound for the CPU time) and four whose names were not recorded; the owner adds the names at the next occurrence or code review. `just errlog-check` alone passed | 2026-12-05 |
| 8 | `just audit`: `darwin`, `home-manager` | waiting for the bar (branch-off rule): `TOO NEW` at 4.4 and 4.9 days; `home-manager` clears the 5-day bar on 2026-12-05 at 16:16 UTC, `darwin` on 2026-12-06 at 02:31 UTC | 2026-12-05 |
| 6 | Five 26.11 evaluation warnings | fixed (section "Known 26.11 breakages") | 2026-12-05 |
| 9 | `just switch`, personal Mac | passed on the second attempt, after `brew update` refreshed the cask cache for `rex-app`; `vscodeProfiles` waited once for VS Code to clear its queue | 2026-12-05 |
| 9 | `just switch`, work Mac | waiting for the owner | 2026-12-05 |
| 9 | `just nixos-deploy` (NixOS host) | passed: "confirmed reachable; rollback disarmed"; built under Rosetta emulation, 232 paths not on cache.nixos.org pushed to the repository's binary cache, 1 fixed-output path (113 MB) skipped | 2026-12-05 |
| 9 | NixOS host `os` field | bumped to `nixos-26.11` (`infra/src/inventory.ts:334`) | 2026-12-05 |
| 9 | Push of the five commits | waiting for the owner | 2026-12-05 |
