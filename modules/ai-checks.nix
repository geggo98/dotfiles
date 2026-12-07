{ config, inputs, lib, ... }:
let
  hm = config.flake.modules.homeManager;
in
{
  perSystem = { system, ... }:
    let
      pkgs = import inputs.nixpkgs { inherit system; config.allowUnfree = true; };
      # z3-solver: test_z3_solve.py runs the formal-verification skill's solver helper.
      python = pkgs.python3.withPackages (ps: [ ps.tomli-w ps.z3-solver ]);
      # Deliberately no workstation base, secrets, or agent package overlays.
      makeHome = aspects: settings: (inputs.home-manager.lib.homeManagerConfiguration {
        inherit pkgs;
        modules = aspects ++ [{
          home.username = "example";
          home.homeDirectory = if pkgs.stdenv.hostPlatform.isDarwin then "/Users/example" else "/home/example";
          home.stateVersion = "25.11";
          my.ai = settings;
        }];
      });
      allAspects = [ hm.agents hm.agent-content hm.mcp-servers hm.agent-integration hm.worktrunk ];
      allOff = makeHome allAspects { };
      agentsOnly = makeHome allAspects { agents.enable = true; };
      mcpOnly = makeHome [ hm.mcp-servers ] {
        mcp.enable = true;
        mcp.exports = [ "claude" "codex" "opencode" "antigravity" ];
      };
      devenvReenabled = makeHome [ hm.mcp-servers ] {
        mcp.enable = true;
        mcp.servers.devenv.enable = true;
      };
      contentOnly = makeHome [ hm.agent-content ] { content.enable = true; };
      wallabyOn = makeHome [ hm.agent-content ] { content.enable = true; wallaby.enable = true; };
      full = makeHome allAspects {
        agents.enable = true;
        content.enable = true;
        mcp.enable = true;
        atlassian.enable = true;
        monitoring.enable = true;
      };
      withoutCodexMcp = makeHome allAspects {
        agents.enable = true;
        mcp.enable = true;
        mcp.clients.codex.enable = false;
      };
      withoutClaude = makeHome allAspects {
        agents.enable = true;
        agents.claude.enable = false;
        mcp.enable = true;
      };
      withoutCodex = makeHome allAspects {
        agents.enable = true;
        agents.codex.enable = false;
      };
      codexLeafHooks = pkgs.writeText "codex-leaf-hooks.json" (builtins.toJSON (
        map
          (home: {
            enabled = home.config.programs.codex.enable;
            hook = home.config.home.activation.codexConfig.data;
          }) [ agentsOnly withoutCodexMcp full allOff withoutCodex ]
      ));
      noAgents = c: !c.programs.claude-code.enable && !c.programs.codex.enable && !c.programs.opencode.enable;
      noMcp = c: c.programs.claude-code.mcpServers == { }
        && !(c.programs.opencode.settings ? mcp)
        && c.my.ai.agents.codex.environmentScript == ""
        && !(c.home.file ? ".gemini/config/plugins/nix-darwin/mcp_config.json");
      names = c: map lib.getName c.home.packages;
      noAgentWrappers = c: !(builtins.any (n: lib.hasPrefix "+agent-" n) (names c));
      noMcpWrappers = c: !(builtins.any (n: lib.hasPrefix "+mcp-" n) (names c));
      claudeWrapper = lib.findFirst (p: lib.getName p == "+agent-claude")
        (throw "ai-checks: +agent-claude missing from agentsOnly")
        agentsOnly.config.home.packages;
      assertions = [
        # Code Mode is off by default; +agent-claude --code-mode turns it on per run. The
        # variable must not appear in settings.json: a `0` there would beat the flag
        # (docs: a `0` anywhere wins), a `1` would make Code Mode the default.
        (!((agentsOnly.config.programs.claude-code.settings.env or { }) ? CLAUDE_CODE_EXPERIMENTAL_CODE_MODE))
        # The flag needs >= 2.1.323 (docs: code.claude.com/docs/en/code-mode); the locked
        # nixpkgs-llm-agents input carries it (2.1.330 on 2026-12-05).
        (lib.versionAtLeast agentsOnly.config.programs.claude-code.package.version "2.1.323")
        (noAgents allOff.config && noAgentWrappers allOff.config && noMcpWrappers allOff.config)
        (noMcp allOff.config && noMcp agentsOnly.config && noMcpWrappers agentsOnly.config)
        (agentsOnly.config.programs.claude-code.settings.model == "opusplan")
        (agentsOnly.config.my.ai.agents.codex.model == "gpt-6.2-sol")
        (agentsOnly.config.my.ai.agents.codex.reasoningEffort == "medium")
        (agentsOnly.config.my.ai.agents.codex.planReasoningEffort == "xhigh")
        (agentsOnly.config.my.ai.agents.codex.reasoningEffortOverride == true)
        (noAgents mcpOnly.config && noAgentWrappers mcpOnly.config)
        (!(mcpOnly.config.home.file ? ".claude/settings.json"))
        (!(mcpOnly.config.home.activation ? codexConfig))
        (noAgents contentOnly.config && noAgentWrappers contentOnly.config && noMcpWrappers contentOnly.config)
        (contentOnly.config.xdg.configFile ? "ai/content/skills")
        (!(contentOnly.config.home.file ? ".agents/skills"))
        (builtins.all (client: !(client ? devenv)) (lib.attrValues full.config.my.ai.mcp.rendered))
        (builtins.all (client: client ? devenv) (lib.attrValues devenvReenabled.config.my.ai.mcp.rendered))
        (builtins.elem "+mcp-devenv" (names mcpOnly.config))
        (full.config.my.ai.mcp.rendered.claude ? context7)
        # Claude reaches Atlassian remote and lazily, with a Basic-auth headersHelper.
        (full.config.my.ai.mcp.rendered.claude.atlassian.type == "http")
        (full.config.my.ai.mcp.rendered.claude.atlassian ? headersHelper)
        (!(full.config.my.ai.mcp.rendered.antigravity ? atlassian))
        (full.config.my.ai.mcp.rendered.codex ? atlassian)
        (!(full.config.my.ai.mcp.rendered.codex.atlassian ? url))
        (full.config.my.ai.mcp.rendered.claude ? monitoring)
        (full.config.my.ai.mcp.rendered.codex ? monitoring)
        (builtins.all (client: !(client ? monitoring)) (lib.attrValues mcpOnly.config.my.ai.mcp.rendered))
        (full.config.my.ai.mcp.rendered.codex.context7.bearer_token_env_var == "CONTEXT7_API_KEY")
        (withoutCodexMcp.config.my.ai.agents.codex.environmentScript == "")
        (withoutCodexMcp.config.programs.claude-code.mcpServers ? context7)
        (!withoutClaude.config.programs.claude-code.enable)
        (!(builtins.elem "+agent-claude" (names withoutClaude.config)))
      ];
      # Real closure tests catch transitive agent/ACP dependencies, not only
      # packages directly installed by the aspect.
      # Host names that must not occur in the public skill sops-secrets (test_sops_secrets_skill.py).
      hostNames = lib.unique ((map (lib.removeSuffix ".nix") (builtins.attrNames (builtins.readDir ./hosts)))
        ++ (builtins.attrNames (lib.filterAttrs (_: t: t == "directory") (builtins.readDir ../hosts))));
      mcpClosure = pkgs.closureInfo { rootPaths = [ mcpOnly.activationPackage ]; };
      disabledClosure = pkgs.closureInfo { rootPaths = [ allOff.activationPackage ]; };
      exports = mcpOnly.config.xdg.configFile;
      worktrunkWithoutClaude = withoutClaude.config.xdg.configFile."worktrunk/config.toml".source;
    in
    {
      checks.ai-composition =
        assert lib.assertMsg (builtins.all (x: x) assertions) "AI aspect composition invariant failed";
        pkgs.runCommand "ai-composition-check"
          {
            nativeBuildInputs = [ python pkgs.zsh pkgs.perl pkgs.bash pkgs.sops pkgs.age pkgs.git pkgs.openssh ];
            # test_jmx_sample.py talks to a fake Jolokia endpoint on 127.0.0.1,
            # test_startup_bench.py polls a fake application on 127.0.0.1.
            __darwinAllowLocalNetworking = true;
          } ''
          export PYTHONDONTWRITEBYTECODE=1
          cp -R ${./ai/_tests} tests
          mkdir -p _files
          cp ${./ai/_files/codex-merge-config.py} _files/codex-merge-config.py
          # The source tests use the same relative layout as the repository.
          cp ${./ai/_files/merge-rules-block} _files/merge-rules-block
          mkdir -p _files/skills/devenv/scripts
          cp ${./ai/_files/skills/devenv/scripts/devenv-tools.sh} _files/skills/devenv/scripts/devenv-tools.sh
          chmod +x _files/skills/devenv/scripts/devenv-tools.sh
          patchShebangs _files/skills/devenv/scripts/devenv-tools.sh
          python3 tests/test_devenv_tools.py
          mkdir -p _files/skills/database
          cp -R ${./ai/_files/skills/database/scripts} _files/skills/database/scripts
          chmod -R u+w _files/skills/database/scripts
          chmod +x _files/skills/database/scripts/*.sh
          patchShebangs _files/skills/database/scripts
          python3 tests/test_database_secrets.py
          mkdir -p _files/skills/java-debug/scripts
          cp ${./ai/_files/skills/java-debug/scripts/jmx-sample.py} _files/skills/java-debug/scripts/jmx-sample.py
          python3 tests/test_jmx_sample.py
          cp ${./ai/_files/skills/java-debug/scripts/jmx-startup.sh} _files/skills/java-debug/scripts/jmx-startup.sh
          python3 tests/test_jmx_startup.py
          mkdir -p _files/skills/java-fast-startup/scripts
          cp ${./ai/_files/skills/java-fast-startup/scripts/startup-bench.py} _files/skills/java-fast-startup/scripts/startup-bench.py
          python3 tests/test_startup_bench.py
          cp ${./ai/_files/skills/java-fast-startup/scripts/checkpoint-secret-scan.py} _files/skills/java-fast-startup/scripts/checkpoint-secret-scan.py
          python3 tests/test_checkpoint_secret_scan.py
          AGENT_CLAUDE_WRAPPER=${claudeWrapper}/bin/+agent-claude python3 tests/test_agent_claude_wrapper.py
          mkdir -p _files/skills/formal-verification/scripts
          cp ${./ai/_files/skills/formal-verification/scripts/z3-solve.py} _files/skills/formal-verification/scripts/z3-solve.py
          python3 tests/test_z3_solve.py
          # technical-writing: the precheck script, and references to the skill's sections.
          mkdir -p _files/skills/technical-writing/scripts
          cp ${./ai/_files/skills/technical-writing/scripts/prose-precheck.py} _files/skills/technical-writing/scripts/prose-precheck.py
          python3 tests/test_prose_precheck.py
          # specification: the checker script and its test (the lock file is read by uv only).
          mkdir -p _files/skills/specification/scripts
          cp ${./ai/_files/skills/specification/scripts/spec-check.py} _files/skills/specification/scripts/spec-check.py
          python3 tests/test_spec_check.py
          cp -R ${./ai/_files} skill_refs_root
          chmod -R u+w skill_refs_root
          SKILL_REFS_ROOT=$PWD/skill_refs_root python3 tests/test_skill_refs.py
          # sops-secrets: unit tests, end-to-end tests (real sops, throwaway age keys, pty) and structure checks.
          # SOPS_SECRETS_REQUIRE_TOOLS=1 turns a missing tool or pty into a failure instead of a skip.
          cp -R ${./ai/_files/skills/sops-secrets} _files/skills/sops-secrets
          chmod -R u+w _files/skills/sops-secrets
          for t in lib scripts skill; do
            SOPS_SECRETS_REQUIRE_TOOLS=1 SOPS_SKILL_FORBIDDEN=${lib.concatStringsSep "," hostNames} python3 tests/test_sops_secrets_$t.py
          done
          python3 tests/test_codex_config.py
          python3 - ${codexLeafHooks} <<'PY'
          import json, re, sys, tomllib
          for case in json.load(open(sys.argv[1])):
              # Matches the generated /nix/store/...-codex-managed-settings argument.
              path = re.search(r"/nix/store/[^\s]+-codex-managed-settings", case["hook"])
              assert path, "managed settings missing from activation"
              with open(path.group(), "rb") as stream:
                  settings = tomllib.load(stream)
              items = settings.get("tui", {}).get("status_line")
              override = settings.get("features", {}).get("reasoning_effort_override")
              daemon = settings.get("features", {}).get("daemon_auto_start")
              if case["enabled"]:
                  assert items == [
                      "run-state", "model-with-reasoning", "current-dir", "git-branch",
                      "context-used", "five-hour-limit", "weekly-limit", "branch-changes",
                      "task-progress", "thread-title",
                  ], items
                  assert settings.get("model") == "gpt-6.2-sol", settings.get("model")
                  assert settings.get("model_reasoning_effort") == "medium", settings.get("model_reasoning_effort")
                  assert settings.get("plan_mode_reasoning_effort") == "xhigh", settings.get("plan_mode_reasoning_effort")
                  assert override is True, override
                  assert daemon is False, daemon
              else:
                  assert items is None, items
                  assert settings.get("model") is None, settings.get("model")
                  assert settings.get("model_reasoning_effort") is None, settings.get("model_reasoning_effort")
                  assert settings.get("plan_mode_reasoning_effort") is None, settings.get("plan_mode_reasoning_effort")
                  assert override is None, override
                  assert daemon is None, daemon
          PY
          python3 tests/test_rules.py
          # Wallaby skills: delivered only with my.ai.wallaby.enable, next to our own skills.
          skills_on=${wallabyOn.config.my.ai.content.artifacts.skillsDir}
          skills_off=${contentOnly.config.my.ai.content.artifacts.skillsDir}
          test -f "$skills_on/wallaby/SKILL.md"
          test -f "$skills_on/wallaby-cli/SKILL.md"
          test -f "$skills_on/testing/SKILL.md"
          test ! -e "$skills_off/wallaby"
          test ! -e "$skills_off/wallaby-cli"
          test -f "$skills_off/testing/SKILL.md"
          # Skill evals stay in the repository: the delivered skills hold no `<skill>/evals`.
          # The source must hold some, or the check below proves nothing (docs/ai-tooling.md, "Skill evals").
          test "$(find ${./ai/_files/skills} -mindepth 2 -maxdepth 2 -type d -name evals | wc -l)" -gt 0
          test -z "$(find "$skills_off" -mindepth 2 -maxdepth 2 -name evals)"
          python3 ${./ai/_tests/check_exports.py} \
            ${exports."ai/mcp/claude.json".source} \
            ${exports."ai/mcp/codex.toml".source} \
            ${exports."ai/mcp/opencode.json".source} \
            ${exports."ai/mcp/antigravity.json".source} \
            ${worktrunkWithoutClaude} \
            ${mcpClosure}/store-paths ${disabledClosure}/store-paths
          touch "$out"
        '';
    };
}
