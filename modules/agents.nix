{ inputs, config, lib, ... }:
let
  aiOptions = config.flake.modules.homeManager.ai-options;
  llm-agents-pkgs = system: inputs.nixpkgs-llm-agents.packages.${system};

in
{
  flake.modules.homeManager.agents = { config, pkgs, lib, ... }:
    let
      enabled = name: config.my.ai.agents.enable && config.my.ai.agents.${name}.enable;
      llm-agents = llm-agents-pkgs pkgs.stdenv.hostPlatform.system;
      claude-code = llm-agents.claude-code;
      codex = llm-agents.codex;
      loadSecretsLib = builtins.readFile ./_files/shell/load-secrets.sh;
      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
      # `--acp` as the FIRST argument starts the Agent Client Protocol adapter that editors use.
      acpOption = what: {
        flags = [ "--acp" ];
        desc = "Start ${what} for editors (Agent Client Protocol) instead of the interactive agent. Must be the first argument.";
      };
      cli = {
        claude = {
          name = "+agent-claude";
          summary = "Claude Code with this configuration's defaults";
          usage = [ "+agent-claude [--code-mode] [--acp] [CLAUDE-ARGUMENT…]" ];
          description = [
            ("Starts the pinned Claude Code with `--thinking-display summarized`, the full-screen " + "terminal UI, and the auto-updater off. Every argument that is not described here goes to claude.")
          ];
          options = [
            {
              flags = [ "--code-mode" ];
              desc = "Turn Code Mode (experimental) on for this run. May stand at any position. Off by default; a session started with it can be resumed only with it.";
            }
            (acpOption "the claude-agent-acp adapter")
          ];
          wraps = { command = "claude"; help = [ "claude" "--help" ]; };
          see_also = [ "claude(1)" ];
        };
        opencode = {
          name = "+agent-opencode";
          summary = "OpenCode with API keys loaded from the sops secrets";
          usage = [ "+agent-opencode [--acp] [OPENCODE-ARGUMENT…]" ];
          description = [
            ("Loads GEMINI_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY and Z_AI_API_KEY from the " + "sops-nix secret files, then starts OpenCode. A variable that is already set keeps its value. " + "The wrapper exits with 1 when one of them is missing. " + "Every other argument goes to opencode.")
          ];
          options = [ (acpOption "`opencode acp`") ];
          wraps = { command = "opencode"; help = [ "opencode" "--help" ]; };
        };
        codex = {
          name = "+agent-codex";
          summary = "Codex with the API key loaded from the sops secret";
          usage = [ "+agent-codex [--acp] [CODEX-ARGUMENT…]" ];
          description = [
            ("Loads OPENAI_API_KEY from the sops-nix secret file, applies this configuration's " + "Codex environment, then starts Codex. A key that is already set keeps its value. The wrapper exits with 1 without a key. " + "Every other argument goes to codex.")
          ];
          options = [ (acpOption "the codex-acp adapter") ];
          wraps = { command = "codex"; help = [ "codex" "--help" ]; };
        };
        gemini = {
          name = "+agent-gemini";
          summary = "Gemini CLI with the API key loaded from the sops secret";
          usage = [ "+agent-gemini [--acp] [GEMINI-ARGUMENT…]" ];
          description = [
            ("Loads GEMINI_API_KEY from the sops-nix secret file, then starts Gemini CLI. " + "A key that is already set keeps its value. The wrapper exits with 1 without a key. Every other argument goes to gemini.")
          ];
          options = [ (acpOption "`gemini --experimental-acp`") ];
          wraps = { command = "gemini"; help = [ "gemini" "--help" ]; };
        };
        antigravity = {
          name = "+agent-antigravity";
          summary = "Antigravity CLI (agy) with its auto-update switched off";
          usage = [ "+agent-antigravity [AGY-ARGUMENT…]" ];
          description = [
            ("Starts agy with its background self-updater disabled (the binary lives in the Nix store and " + "cannot update itself). GEMINI_API_KEY is loaded when its secret exists but is not required: " + "the default sign-in is the Google account in the macOS keychain. There is no --acp mode. " + "Every argument goes to agy.")
          ];
          wraps = { command = "agy"; help = [ "agy" "--help" ]; };
        };
      };
      wrappers = {
        claude = plusCli.shellApp {
          cli = cli.claude;
          runtimeInputs = [ llm-agents.claude-agent-acp ];
          text = ''
            export DISABLE_AUTOUPDATER='1'
            # --code-mode, at any position, turns Code Mode on for this run
            # (https://code.claude.com/docs/en/code-mode). It is off by default:
            # settings.json deliberately does not carry the variable, because the docs
            # say a `0` anywhere wins over a `1` elsewhere, so a `0` there would make
            # this flag useless and a `1` would make Code Mode the default again.
            # Without the flag the wrapper leaves the environment alone; a variable
            # the caller already exported keeps its value. Limit: a session that ran
            # with Code Mode on can only be resumed with it on, so such a session needs
            # `--code-mode --resume <id>`.
            args=()
            for arg in "$@"; do
              if [[ "$arg" == "--code-mode" ]]; then
                export CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1
              else
                args+=("$arg")
              fi
            done
            set -- "''${args[@]+"''${args[@]}"}"
            if (( $# > 0 )) && [[ "''${1}" == "--acp" ]]; then
              export CLAUDE_CODE_EXECUTABLE="/etc/profiles/per-user/''${USER}/bin/claude"
              shift
              exec claude-agent-acp --thinking-display summarized "$@"
            fi
            # Enables Claude Code's full-screen TUI mode
            # (https://code.claude.com/docs/en/fullscreen). The name CLAUDE_CODE_NO_FLICKER
            # is misleading: it unlocks the full-screen TUI, not merely "no flicker".
            # Interactive mode only — intentionally NOT set for ACP.
            export CLAUDE_CODE_NO_FLICKER=1
            exec "/etc/profiles/per-user/''${USER}/bin/claude" --thinking-display summarized "$@"
          '';
        };
        opencode = plusCli.shellApp {
          cli = cli.opencode;
          runtimeInputs = [ ];
          text = ''
            export DISABLE_AUTOUPDATER='1'
            ${loadSecretsLib}
            load_from_secret GEMINI_API_KEY      gemini_api_key
            load_from_secret OPENAI_API_KEY      openai_api_key
            load_from_secret OPENROUTER_API_KEY  openrouter_api_key
            load_from_secret Z_AI_API_KEY        z_ai_api_key
            require_secrets GEMINI_API_KEY OPENAI_API_KEY OPENROUTER_API_KEY Z_AI_API_KEY
            if (( $# > 0 )) && [[ "''${1}" == "--acp" ]]; then
              shift
              exec "/etc/profiles/per-user/''${USER}/bin/opencode" acp "$@"
            fi
            exec "/etc/profiles/per-user/''${USER}/bin/opencode" "$@"
          '';
        };
        codex = plusCli.shellApp {
          cli = cli.codex;
          runtimeInputs = [ llm-agents.codex-acp ];
          text = ''
            ${loadSecretsLib}
            load_from_secret OPENAI_API_KEY openai_api_key
            require_secrets OPENAI_API_KEY
            ${config.my.ai.agents.codex.environmentScript}
            if (( $# > 0 )) && [[ "''${1}" == "--acp" ]]; then
              shift
              exec codex-acp "$@"
            fi
            exec codex "$@"
          '';
        };
        gemini = plusCli.shellApp {
          cli = cli.gemini;
          runtimeInputs = [ llm-agents.gemini-cli ];
          text = ''
            ${loadSecretsLib}
            load_from_secret GEMINI_API_KEY gemini_api_key
            require_secrets GEMINI_API_KEY
            if (( $# > 0 )) && [[ "''${1}" == "--acp" ]]; then
              shift
              exec gemini --experimental-acp "$@"
            fi
            exec gemini "$@"
          '';
        };
        antigravity = plusCli.shellApp {
          cli = cli.antigravity;
          # Google's Antigravity CLI (`agy`), from llm-agents.nix. A prebuilt
          # binary off Google Cloud Storage, not npm -- which is why it is dated
          # against its GitHub releases in scripts/supply-chain.toml rather than
          # a registry. Licence is `unfree` there; like every other closure it
          # ends up in the R2 cache, see docs/nix-cache.md, "The public cache
          # mirrors system closures".
          runtimeInputs = [ llm-agents.antigravity-cli ];
          text = ''
            # The binary carries a statically linked self-updater that runs in
            # the background on ordinary invocations. It cannot write into
            # /nix/store and must not try; this is the documented opt-out
            # (antigravity.google/docs/cli/troubleshooting). Should an old run
            # ever leave the updater wedged, the lock it holds is
            # ~/.gemini/antigravity-cli/updater/update.lock.
            export AGY_CLI_DISABLE_AUTO_UPDATE=true
            ${loadSecretsLib}
            # Deliberately NOT require_secrets, unlike +agent-gemini: the default
            # sign-in is the Google account held in the macOS keychain, and per
            # the docs GEMINI_API_KEY is only consulted once
            # ~/.gemini/antigravity-cli/settings.json carries
            # `"modelProvider": "gemini"`. Loading it keeps that headless route
            # one settings key away without forcing the key on interactive use.
            # settings.json stays unmanaged -- agy writes to it.
            #
            # What IS managed lives elsewhere, at agy's global customization
            # root ~/.gemini/config/ (not ~/.gemini/antigravity-cli/, which is
            # the pre-migration layout the online docs still show): the skills
            # and MCP servers as the plugin ~/.gemini/config/plugins/nix-darwin
            # (modules/agent-integration.nix), the global rules as a managed block
            # in ~/.gemini/GEMINI.md (modules/agent-content.nix), which
            # +agent-gemini reads as well.
            load_from_secret GEMINI_API_KEY gemini_api_key
            # No `--acp` branch: neither the docs, the changelog nor llm-agents
            # know an ACP mode or an antigravity-acp shim (checked 2026-09-11).
            exec agy "$@"
          '';
        };
      };
    in
    {
      imports = [ aiOptions ];
      programs.claude-code = lib.mkIf (enabled "claude") {
        enable = true;
        package = claude-code;
        settings = {
          # Opus for planning, Sonnet for execution.
          model = "opusplan";
          # Code Mode (experimental) is OFF by default and has NO entry here, on purpose:
          # CLAUDE_CODE_EXPERIMENTAL_CODE_MODE must stay out of `env`. The docs say a
          # `0` anywhere wins over a `1` elsewhere (https://code.claude.com/docs/en/code-mode,
          # read 2026-11-26), so "0" here would block `+agent-claude --code-mode`, and
          # "1" would turn it on in every session. ai-checks.nix asserts the absence.
          # One run turns it on with `+agent-claude --code-mode` (wrapper above);
          # needs Claude Code >= 2.1.323 (asserted in ai-checks.nix).
          # Limit: the JavaScript and its file, web and MCP calls run outside the
          # sandbox, and in auto mode the classifier reviews the code, not the values
          # computed at run time. Chosen deliberately, without `ask = [ "REPL" ]`.
          # No automatic attribution in commits or PRs.
          #
          # `attribution.commit = ""` replaces the deprecated `includeCoAuthoredBy`
          # ("Deprecated: Use attribution instead" in the settings schema). The two
          # are not additive: once `attribution` carries a `commit` or `pr` key,
          # MkS() stops consulting `includeCoAuthoredBy` altogether, because
          # pCs(e) = e.commit !== undefined || e.pr !== undefined. Leaving the old
          # key beside this block would be dead config that still reads as if it did
          # something. Same outcome either way: fCs(...) === "disabled".
          #
          # `sessionUrl = false` drops the "Claude-Session: https://claude.ai/code/..."
          # trailer and the matching link in PR bodies (anthropics/claude-code#77830).
          # That URL points straight at the account's session, so it is personal data
          # and has no business in the history of a public repository.
          #
          # Measured against claude-code 2.1.233, read out of the bundle:
          #   qMa(): if (env.CLAUDE_CODE_SUPPRESS_SESSION_ATTRIBUTION) return null;
          #          if (settings().attribution?.sessionUrl === false) return null;
          #   Ipt(): let e = MkS(), t = qMa(); if (!t) return e; return DkS(e, t.url)
          # One function feeds both the trailer and the "End git commit messages with"
          # line in the Bash tool's system prompt, so this removes the instruction as
          # well -- but only in sessions started after the switch. The issue reports
          # the key as ineffective; that was measured against an older version.
          #
          # The env var above is the equivalent gate and would work too. Deliberately
          # not set: one source per setting, as with every other credential path here.
          attribution = {
            commit = "";
            pr = "";
            sessionUrl = false;
          };
          # Default every session to "ultracode": xhigh reasoning effort + standing
          # dynamic-workflow orchestration. `ultracode` is a real persisted settings
          # key in claude-code (the resolver maps `settings.ultracode === true` to
          # xhigh effort and turns on standing workflow orchestration). It requires
          # workflows enabled and an xhigh-capable model (Opus 4.8 etc.). The
          # interactive `/effort` slider never writes this; a settings file does.
          # Set `enableWorkflows` explicitly since ultracode depends on it.
          ultracode = true;
          enableWorkflows = true;
          # Explicit default as well, so xhigh survives `ultracode` being switched
          # off. The settings schema accepts low|medium|high|xhigh here; "max" is
          # session-only and cannot be persisted.
          effortLevel = "xhigh";
          enabledPlugins = {
            "jdtls-lsp@claude-plugins-official" = true;
            "lua-lsp@claude-plugins-official" = true;
            "pyright-lsp@claude-plugins-official" = true;
            "rust-analyzer-lsp@claude-plugins-official" = true;
            "gopls-lsp@claude-plugins-official" = true;
            "pr-review-toolkit@claude-plugins-official" = true;
            "typescript-lsp@claude-plugins-official" = true;
            "frontend-design@claude-plugins-official" = true;
            "code-review@claude-plugins-official" = true;
            "commit-commands@claude-plugins-official" = true;
          };
          permissions = {
            defaultMode = "auto";
          };
          skipAutoPermissionPrompt = true;
          skipDangerousModePermissionPrompt = true;
          statusLine = {
            type = "command";
            command = "sh ~/.claude/statusline-command.sh";
          };
        };
      };

      programs.opencode = lib.mkIf (enabled "opencode") {
        enable = true;
        package = llm-agents.opencode;
        settings = {
          autoupdate = false;
        };
      };

      # No `programs.codex.settings` here: that would materialize
      # ~/.codex/config.toml as a read-only nix-store symlink, but Codex
      # must write to it (directory trust, model choice via
      # config/batchWrite). The managed part is merged into a regular
      # writable file by the integration aspect.
      programs.codex = lib.mkIf (enabled "codex") {
        enable = true;
        package = codex;
      };

      home.packages = lib.attrValues (lib.filterAttrs (name: _: enabled name) wrappers);
      home.file.".claude/statusline-command.sh" = lib.mkIf (enabled "claude") {
        source = ./ai/_files/statusline-command.sh;
      };
    };
}
