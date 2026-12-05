# supercov (https://github.com/supercorp-ai/supercov): line, branch and MC/DC coverage for
# coding agents, from upstream's prebuilt release binaries, behind the offline-by-default
# wrapper `+supercov` (modules/_files/supercov/supercov.py).
#
# Why a pinned release and not `npx supercov`: `npx` without a version fetches the newest
# release, and Supercov ships two or three patch releases a day. That bypasses the 14-day
# cooldown of modules/supply-chain-hardening.nix. The pin below is the newest release that
# was at least 14 days old when it was chosen (v4.28.0, published 2026-11-12, chosen
# 2026-11-27). Move it with `just supercov-hashes <version>` and apply the same rule.
#
# The binary is a standalone, ad-hoc (linker-)signed Mach-O or a static musl ELF. Anything
# that rewrites bytes (strip, patchelf) invalidates the Darwin signature, so it is only
# copied, as in modules/agent-browser.nix. It lands in libexec/, not bin/: the wrapper is
# the only entry point on PATH, so an agent cannot reach Jev through the raw binary by
# accident.
#
# Offline versus online: coverage never contacts a service. `quality`, `security` and
# `runs <id> assertions assess` send source code to Jev. The wrapper refuses them unless
# `my.ai.supercov.online` is set, a key exists and the user agreed (see the wrapper's
# docstring and the `coverage` skill).
{ config, lib, ... }:
let
  aiOptions = config.flake.modules.homeManager.ai-options;

  version = "4.28.0";
  # On every bump, before the new pin ships: re-check the wrapper's allowlists against the new
  # binary (`runs --help`, `runs <id> --help`, `runs <id> tests --help`,
  # `runs <id> assertions --help`, `quality --help`, `security --help`, `docs cli`) and update
  # RUNS_QUERIES, RUNS_TESTS_QUERIES, the `runs` option tables and the READ_ONLY_QUALITY and
  # READ_ONLY_SECURITY word lists in modules/_files/supercov/supercov.py and the matching tables
  # in test_supercov.py. A new query that calls Jev must stay out of RUNS_QUERIES; a word may
  # enter a READ_ONLY list only after a run without key and without network has shown that it
  # needs neither; an unknown word is refused with exit 64. The tables were read from 4.28.0 on
  # 2026-11-28. v4.29.0 adds `supercov mutants` (see docs/ai-tooling.md); the wrapper refuses it
  # as an unknown command until someone has checked that it never calls Jev and has added it.

  # One release asset per system. Linux uses the musl builds: statically linked, so no
  # autoPatchelfHook. Recompute after a version bump with `just supercov-hashes <version>`.
  assets = {
    aarch64-darwin = { suffix = "darwin-arm64"; hash = "sha256-y9pgmXwChjW5+4WcFLGvQDywIpLiMrFm+S7lWl2GKQk="; };
    x86_64-darwin = { suffix = "darwin-x64"; hash = "sha256-ggZiOkAK/WQEWBXzNM+Ftg5NIRjtZ95Db6Ho+t/In90="; };
    x86_64-linux = { suffix = "linux-x64-musl"; hash = "sha256-C4H1QjcfgxuSxNYJR7Pk9A45LKr6E9kqsGQRs7FSkCM="; };
    aarch64-linux = { suffix = "linux-arm64-musl"; hash = "sha256-HUWdwD7kauKn/FC9Qr3Hlm4AmbSnkjAKIRfADzgM4Uo="; };
  };

  # Shared by the home-manager aspect and the check, so the check tests what ships.
  mkWrapper = pkgs: { real, allowOnline }: pkgs.runCommand "supercov-wrapper" { } ''
    mkdir -p $out/bin
    substitute ${./_files/supercov/supercov.py} body \
      --subst-var-by real ${real} \
      --subst-var-by allowOnline ${if allowOnline then "1" else "0"} \
      --subst-var-by sandboxExec /usr/bin/sandbox-exec
    if grep -n '@[A-Za-z]*@' body; then
      echo "unreplaced placeholder in supercov.py" >&2
      exit 1
    fi
    # The source's own shebang is replaced by the pinned interpreter (same shape as errlog).
    { echo '#!${pkgs.python3}/bin/python3'; tail -n +2 body; } > $out/bin/+supercov
    chmod +x $out/bin/+supercov
  '';
in
{
  # Picked up by modules/overlays.nix (`lib.attrValues config.flake.overlays`). The
  # `prev ? stdenv` guard is the one from modules/agent-browser.nix: flake-schemas calls
  # the overlay with empty arguments just to see that it returns an attrset.
  flake.overlays.supercov = final: prev:
    lib.optionalAttrs (prev ? stdenv)
      (lib.optionalAttrs (assets ? ${prev.stdenv.hostPlatform.system})
        (
          let
            inherit (assets.${prev.stdenv.hostPlatform.system}) suffix hash;
          in
          {
            supercov = prev.stdenvNoCC.mkDerivation {
              pname = "supercov";
              inherit version;

              src = prev.fetchurl {
                url = "https://github.com/supercorp-ai/supercov/releases/download/v${version}/supercov-cli-${suffix}-${version}.tgz";
                inherit hash;
              };

              # The npm tarball holds one directory, `package/`, with `bin/supercov`.
              sourceRoot = "package";

              dontBuild = true;
              dontStrip = true;
              dontPatchELF = true;

              installPhase = ''
                runHook preInstall
                install -Dm755 bin/supercov "$out/libexec/supercov"
                runHook postInstall
              '';

              meta = {
                description = "Coverage, security and code quality CLI for coding agents";
                homepage = "https://github.com/supercorp-ai/supercov";
                license = lib.licenses.mit;
                platforms = lib.attrNames assets;
                sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
              };
            };
          }
        ));

  flake.modules.homeManager.supercov = { config, pkgs, lib, ... }: {
    imports = [ aiOptions ];

    home.packages = lib.optionals config.my.ai.supercov.enable [
      (mkWrapper pkgs {
        real = "${pkgs.supercov}/libexec/supercov";
        allowOnline = config.my.ai.supercov.online;
      })
      # man page and fish completion; `--help` still goes to the binary (see supercov.py)
      ((import ./_files/plus-cli/lib.nix { inherit pkgs; }).docsFromPython { name = "+supercov"; src = ./_files/supercov/supercov.py; })
    ];
  };

  perSystem = { pkgs, ... }:
    let
      # Prints its arguments and exits 0: stands in for the binary where the check must get past
      # the wrapper's own checks. It never touches the network.
      fakeSupercov = pkgs.writeShellScript "fake-supercov" ''echo "fake supercov: $*"'';
    in
    {
      # Runs the wrapper's tests with the interpreter the wrapper ships with.
      checks.supercov = pkgs.runCommand "supercov-check" { nativeBuildInputs = [ pkgs.python3 ]; } ''
        export PYTHONDONTWRITEBYTECODE=1
        cp ${./_files/supercov/supercov.py} supercov.py
        cp ${./_files/supercov/test_supercov.py} test_supercov.py
        cp -r --no-preserve=mode ${./_files/supercov/fixtures} fixtures
        python3 test_supercov.py

        # Run the wrappers the aspect installs, in both settings of the option. The tests above
        # use the unsubstituted source; `test -x` alone passes a broken shebang, a failed
        # substitution or an inverted allowOnline. The binary behind the first two does not exist,
        # so every call on them must end before it would start. The fake behind the other two
        # prints its arguments and exits 0; it never touches the network.
        off=${mkWrapper pkgs { real = "/nonexistent/supercov"; allowOnline = false; }}/bin/+supercov
        on=${mkWrapper pkgs { real = "/nonexistent/supercov"; allowOnline = true; }}/bin/+supercov
        offFake=${mkWrapper pkgs { real = fakeSupercov; allowOnline = false; }}/bin/+supercov
        onFake=${mkWrapper pkgs { real = fakeSupercov; allowOnline = true; }}/bin/+supercov
        export HOME=$PWD/home XDG_CONFIG_HOME=$PWD/config XDG_STATE_HOME=$PWD/state
        unset TYPESAFE_API_KEY SUPERCOV_JEV
        expect() {
          want=$1; shift
          status=0
          "$@" >/dev/null 2>&1 || status=$?
          if [ "$status" != "$want" ]; then
            echo "expected exit $want, got $status: $*" >&2
            exit 1
          fi
        }
        expect 77 "$off" online --check          # host option off
        expect 78 "$on" online --check           # host option on, no key
        expect 64 "$off" online --check extra    # usage error in either setting
        expect 64 "$on" online --check extra
        expect 64 "$off" quality                 # a Jev command is refused offline
        expect 64 "$on" quality
        expect 64 "$off" security
        expect 64 "$onFake" security clean       # exists, but `security --help` does not list it: refused
        expect 0 "$offFake" security gaps        # a reader of saved assessments runs offline
        expect 0 "$onFake" quality gaps
        expect 64 "$onFake" online security gaps # ... and is refused online: it needs no key
        expect 64 "$onFake" online quality gaps
        expect 64 "$onFake" online security clean # unlisted by `security --help`, and no Jev call
        # A finished dry run is 75, so that 77 always means "refused".
        export SUPERCOV_JEV=ask TYPESAFE_API_KEY=not-a-real-key
        expect 75 "$onFake" online security
        expect 0 "$onFake" online --approved security
        expect 77 "$offFake" online security     # host option off
        unset SUPERCOV_JEV TYPESAFE_API_KEY
        # The two calls above (a dry run and an approved call) left one row each in the usage record.
        # A python3 without sqlite3 would make every call above fail, and a record that was not
        # written would show here as a missing row.
        expect 0 "$off" usage
        expect 0 "$on" usage --last
        "$onFake" usage --json > usage.json
        python3 -c 'import json, sys; t = json.load(open("usage.json"))["totals"]; assert (t["calls"], t["dry_runs"]) == (1, 1), t'
        touch $out
      '';
    };
}
