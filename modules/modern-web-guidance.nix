# modern-web-guidance (https://github.com/GoogleChrome/modern-web-guidance): the Chrome, Edge,
# Firefox and MDN teams' web-platform guides for coding agents, as a `modern-web-guidance`
# CLI plus the skill of the same name. Built from the npm tarball, so no agent ever runs
# `npx` at run time.
#
# Why the npm tarball and not the GitHub repository: the repository holds the guides and
# SKILL.md, but not `modern-web.mjs` and `gen/` (the precomputed search index). Only the
# tarball is complete. It has no dependencies; the CLI needs Node 22 or newer.
#
# Three changes to what upstream ships:
#   1. `DISABLE_TELEMETRY=1` in the wrapper. Without it the CLI starts a watchdog process
#      that posts usage data to play.googleapis.com (modern-web.mjs, `isTelemetryEnabled`).
#   2. SKILL.md calls `npx -y modern-web-guidance@latest ...`. The patch below replaces
#      that with the installed binary. Each replacement uses a pattern that must match, so
#      a changed upstream text fails the build instead of leaving `npx` in the skill.
#   3. Only SKILL.md and guides/ go into the skill directory. The CLI lives in libexec/.
#
# Version pin: 1.0.1, published 2026-11-16, because the repository's npm cooldown is 14
# days (docs/supply-chain.md). 1.0.2 (2026-11-23) and 1.0.3 (2026-11-30) were too new on
# 2026-12-02. The pin is listed in scripts/supply-chain.toml, so the audit reports a newer
# release that cleared the bar.
#
# Bump: see "Modern Web Guidance" in docs/ai-tooling.md. The hash is sha256, `dist.integrity` on
# npm is sha512: compare `nix store prefetch-file --hash-type sha512 <tarball url>` with it.
{ lib, ... }:
let
  version = "1.0.1";
  hash = "sha256-cT09NE1vrVySZ/se2Nr/Xdct9GNOmtayvTsMoX+EOKM=";
in
{
  # Picked up automatically by modules/overlays.nix. The `prev ? stdenv` guard is the one
  # from modules/agent-browser.nix: flake-schemas calls the overlay with empty arguments.
  flake.overlays.modern-web-guidance = final: prev:
    lib.optionalAttrs (prev ? stdenv) {
      modern-web-guidance = prev.stdenvNoCC.mkDerivation {
        pname = "modern-web-guidance";
        inherit version;

        src = prev.fetchurl {
          url = "https://registry.npmjs.org/modern-web-guidance/-/modern-web-guidance-${version}.tgz";
          inherit hash;
        };

        # The tarball unpacks to `package/`.
        sourceRoot = "package";

        nativeBuildInputs = [ prev.makeWrapper prev.perl ];

        dontBuild = true;

        installPhase = ''
          runHook preInstall

          skill=skills/modern-web-guidance

          # The CLI: everything upstream ships for it, unchanged.
          mkdir -p "$out/libexec"
          cp -R "$skill" "$out/libexec/modern-web-guidance"

          makeWrapper ${lib.getExe prev.nodejs_24} "$out/bin/modern-web-guidance" \
            --add-flags "$out/libexec/modern-web-guidance/modern-web.mjs" \
            --set DISABLE_TELEMETRY 1

          # The skill: SKILL.md and guides/ only.
          mkdir -p "$out/share/modern-web-guidance"
          cp -R "$skill/guides" "$out/share/modern-web-guidance/guides"
          cp "$skill/SKILL.md" "$out/share/modern-web-guidance/SKILL.md"
          chmod -R u+w "$out/share/modern-web-guidance"

          # `s///` on its own would pass silently when upstream rewords a line, so every
          # pattern is counted: a pattern that matches nothing aborts the build.
          perl -0777 -i -pe '
            my $n;
            $n = s{\bnpx -y modern-web-guidance\@latest }{modern-web-guidance }g;
            die "SKILL.md: no npx command left to replace\n" unless $n;
            $n = s{directly with `npx` using}{using};
            die "SKILL.md: Step 1 sentence not found\n" unless $n;
            # From the heading up to the next heading: the section is about npx only.
            $n = s{^## Using npx / pnpx\n.*?(?=^## )}{## Using the CLI\n\n- **Installed by Nix:** `modern-web-guidance` is on the PATH and works offline. The guides and the search index are part of the installed version.\n- **No `update`:** Nix pins the version. Do not run `modern-web-guidance update`; it fetches a new version over the network.\n\n}ms;
            die "SKILL.md: npx section not found\n" unless $n;
          ' "$out/share/modern-web-guidance/SKILL.md"

          runHook postInstall
        '';

        doInstallCheck = true;
        installCheckPhase = ''
          runHook preInstallCheck

          skill="$out/share/modern-web-guidance"

          # A filter that finds nothing proves nothing, so count what it saw first.
          guides=$(find "$skill/guides" -name '*.md' | wc -l)
          if [ "$guides" -lt 150 ]; then
            echo "only $guides guides in $skill/guides; expected at least 150" >&2
            exit 1
          fi

          if grep -n -i 'npx\|pnpx' "$skill/SKILL.md"; then
            echo "SKILL.md still mentions npx" >&2
            exit 1
          fi

          searches=$(grep -c '^modern-web-guidance search ' "$skill/SKILL.md" || true)
          if [ "$searches" -lt 1 ]; then
            echo "SKILL.md has no 'modern-web-guidance search' example" >&2
            exit 1
          fi

          grep -q 'DISABLE_TELEMETRY' "$out/bin/modern-web-guidance"

          runHook postInstallCheck
        '';

        meta = {
          description = "Web platform guides for coding agents (Chrome, Edge, Firefox and MDN teams)";
          homepage = "https://developer.chrome.com/docs/modern-web-guidance";
          # Code Apache-2.0; the guides are CC-BY 4.0 (upstream README).
          license = [ lib.licenses.asl20 lib.licenses.cc-by-40 ];
          mainProgram = "modern-web-guidance";
        };
      };
    };
}
