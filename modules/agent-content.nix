{ config, inputs, ... }:
let
  aiOptions = config.flake.modules.homeManager.ai-options;
in
{
  flake.modules.homeManager.agent-content = { config, pkgs, lib, ... }:
    let
      rulesSrc = ./ai/_files/rules;

      baseRules = map (n: { name = n; path = rulesSrc + "/${n}"; }) (
        lib.filter (n: lib.hasSuffix ".md" n) (lib.attrNames (builtins.readDir rulesSrc))
      );
      extraRules = map (p: { name = baseNameOf p; path = p; }) config.my.ai.extraRules;

      # Base rules are filtered to `.md`; contributed ones are not, and that gap
      # is not cosmetic. rulesText concatenates whatever it is handed, so a
      # `notes.txt` would reach opencode and codex while claude-code loads only
      # markdown out of rulesDir — one rule, two agents, and no error anywhere.
      # A contributed DIRECTORY (types.path accepts one) fails later still, on a
      # `cp` without -r, with a message that names neither the option nor the
      # cause.
      nonMarkdown = lib.filter (f: !lib.hasSuffix ".md" f.name) extraRules;

      # Sorted so the concatenation is reproducible; readDir gives no order,
      # and a contributed rule must not depend on module merge order either.
      ruleFiles = lib.sort (a: b: a.name < b.name) (baseRules ++ extraRules);

      ruleNames = map (f: f.name) ruleFiles;
      duplicateNames = lib.unique (
        lib.filter (n: lib.count (m: m == n) ruleNames > 1) ruleNames
      );

      # One document for the two agents that read a single file. claude-code
      # gets a directory and keeps the files separate.
      rulesText = lib.concatMapStringsSep "\n\n" (f: builtins.readFile f.path) ruleFiles;

      rulesFile = pkgs.writeText "agent-global-rules.md" rulesText;

      # A plain directory of regular files — the same shape rulesSrc had before
      # contributed rules existed, so nothing about the delivery path changes.
      # escapeShellArg on the NAME only. It must not touch the path: the
      # function calls `toString`, which strips a path's string context, and the
      # derivation then no longer records the source as an input. Nix says so —
      # "references the store path … without a proper context … unreliable and
      # may stop working in the future" — and the warning is the only sign.
      # Unquoted `${f.path}` is safe anyway, because a store path is limited to
      # [a-zA-Z0-9+._?=-]. The name is the part an author chooses, and `$`, a
      # backtick, `"` or `\` in one would write somewhere else entirely.
      # preferLocalBuild because asking a substituter for a `cp` costs more than
      # doing it.
      rulesDir = pkgs.runCommand "agent-global-rules-dir"
        {
          preferLocalBuild = true;
          allowSubstitutes = false;
        } ''
        mkdir -p "$out"
        ${lib.concatMapStringsSep "\n"
          (f: ''cp ${f.path} "$out"/${lib.escapeShellArg f.name}'')
          ruleFiles}
      '';
      skillsSrc = ./ai/_files/skills;

      # Filtered at eval time, not in a runCommand: no extra derivation.
      #
      # Two things stay out of the installed skills:
      #   - `<skill>/evals/`: the test cases for a skill (`evals.json` and its input
      #     files). Agents never need them, they cost space in every agent's skill
      #     directory, and a model could read them as skill content. Origin: the
      #     owner's request of 2026-12-07 ("keep them in the repository only").
      #   - `jira` and `bitbucket-pr`, unless `my.ai.atlassian.enable` is on.
      # Because of the evals filter, both hosts now get a filtered copy. Before it, the
      # work host (Atlassian on) received `skillsSrc` untouched, so its skills directory
      # changes store path once, when this filter lands.
      #
      # `builtins.path`, NOT `lib.cleanSourceWith`. The latter returns an
      # ATTRSET carrying `outPath`, while `programs.claude-code.skills` wants a
      # path — handed the attrset, the module system descends into its
      # attributes and fails with `A definition for option
      # ...claude-code.skills._isLibCleanSourceWith is not of type ...`, which
      # names the wrapper's marker attribute rather than the mistake.
      # builtins.path returns a real store path and takes the same filter.
      baseSkillsDir =
        builtins.path {
          name = "claude-skills";
          path = skillsSrc;
          filter = path: type:
            let
              rel = lib.removePrefix (toString skillsSrc + "/") (toString path);
              isEvals = type == "directory" && builtins.match "[^/]+/evals" rel != null;
              isAtlassianSkill = type == "directory" && builtins.elem rel [ "jira" "bitbucket-pr" ];
            in
              !(isEvals || (!config.my.ai.atlassian.enable && isAtlassianSkill));
        };

      # The vendor's Wallaby skills, added only where a Wallaby licence is available
      # (`my.ai.wallaby.enable`). The upstream repository has no licence file, so its text
      # is never copied into this repository: it is joined to ours at build time, by store
      # path, from the pinned flake input. With both joins off the path is `baseSkillsDir`
      # untouched, so no store path moves.
      wallabySkillNames = [ "wallaby" "wallaby-cli" ];

      # The `modern-web-guidance` skill comes from the pinned npm tarball built in
      # modules/modern-web-guidance.nix (SKILL.md patched to call the installed binary,
      # not `npx`). Joined by store path like the Wallaby skills; nothing is copied into
      # this repository.
      withWallaby = config.my.ai.wallaby.enable;
      withMwg = config.my.ai.modernWebGuidance.enable;
      # The join is interpolated into a string: `programs.claude-code.skills` takes a path or a
      # string, and handed a derivation (an attribute set) the module system descends into its
      # attributes and fails on `__darwinAllowLocalNetworking`. The interpolation keeps the
      # store-path context. The Wallaby join had this fault too, unseen while the option stayed off.
      skillsDir =
        if !withWallaby && !withMwg then baseSkillsDir
        else
          "${joinedSkills}";
      joinedSkills =
        pkgs.runCommand "ai-skills-joined"
          {
            preferLocalBuild = true;
            allowSubstitutes = false;
          }
          ''
            mkdir -p "$out"
            cp -R ${baseSkillsDir}/. "$out"/
            chmod -R u+w "$out"
            ${lib.optionalString withWallaby (lib.concatMapStringsSep "\n" (n: ''
              cp -R ${inputs.wallaby-skills}/skills/${n} "$out"/${n}
            '') wallabySkillNames)}
            ${lib.optionalString withMwg ''
              cp -R ${pkgs.modern-web-guidance}/share/modern-web-guidance "$out"/modern-web-guidance
            ''}
            chmod -R u+w "$out"
          '';

    in
    {
      imports = [ aiOptions ];
      config = lib.mkIf config.my.ai.content.enable {
        # `cp` would overwrite one rule with another without a word, and a rule
        # that silently disappears is the worst possible failure here.
        assertions = [
          {
            assertion = duplicateNames == [ ];
            message = "my.ai.extraRules: duplicate rule file names: "
              + lib.concatStringsSep ", " duplicateNames;
          }
          {
            assertion = nonMarkdown == [ ];
            message = "my.ai.extraRules: only .md files are delivered to every"
              + " agent; got: "
              + lib.concatMapStringsSep ", " (f: f.name) nonMarkdown;
          }
        ];

        my.ai.content.artifacts = {
          inherit skillsDir rulesDir rulesFile;
          # OpenCode's global context used to also carry this repo's own
          # AGENTS.md, concatenated ahead of the global rules. That put a
          # repo-specific 150 KB+ document into EVERY opencode session in
          # EVERY project on this machine (`~/.config/opencode/AGENTS.md`),
          # and doubled it in this repo, since opencode already reads a
          # project's own AGENTS.md itself. Global context should carry only
          # what is actually global: the shared rules.
          opencodeContext = rulesText;
        };
        # The CLI the skill calls; the skill has no other way to reach the guides.
        home.packages = lib.optional withMwg pkgs.modern-web-guidance;
        xdg.configFile = {
          "ai/content/skills" = { source = skillsDir; recursive = true; };
          "ai/content/rules" = { source = rulesDir; recursive = true; };
          "ai/content/rules.md".source = rulesFile;
        };
      };
    };
}
