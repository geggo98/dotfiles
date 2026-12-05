{ ... }:
{
  # Man page, `--help` and fish completion of every `+` command come from one spec per
  # command (modules/_files/plus-cli/plus_cli.py). The Nix builders live in
  # modules/_files/plus-cli/lib.nix; modules import them directly, since import-tree
  # skips `_files`. This module only runs the tests of the generator and the builders.
  # Every `+` command that reaches the profile needs a man page and a fish completion. The
  # check runs while the profile is built, so a new command without them fails `just build`
  # instead of going unnoticed. Commands that are only fish functions have no file in bin/;
  # their docs package still carries both files, and modules list it in `home.packages`.
  # Origin: user request of 2026-12-05 (man page, --help and completion for every `+` command).
  flake.modules.homeManager.plus-cli = { ... }: {
    home.extraProfileCommands = ''
      missing=0
      for f in "$out"/bin/+*; do
        [ -e "$f" ] || continue
        name=$(basename "$f")
        for want in "share/man/man1/$name.1" "share/fish/vendor_completions.d/$name.fish"; do
          if [ ! -e "$out/$want" ]; then
            echo "plus-cli: $name has no $want" >&2
            echo "plus-cli: describe it with a CLI specification (modules/_files/plus-cli/lib.nix)" >&2
            missing=1
          fi
        done
      done
      [ "$missing" -eq 0 ] || exit 1
    '';
  };

  perSystem = { pkgs, ... }:
    let
      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };

      # A wrapper around `echo`: `+demo-wrap -h` prints its help and then echo's.
      demo = plusCli.shellApp {
        cli = {
          name = "+demo-wrap";
          summary = "demo wrapper around printf";
          options = [{ flags = [ "--shout" ]; desc = "Upper-case the text."; }];
          wraps = { command = "printf"; help = [ "printf" "%s\\n" "TARGET-HELP-MARKER" ]; };
        };
        text = ''
          exec printf '%s\n' "$*"
        '';
      };

      demoFish = plusCli.fishFunction {
        cli = {
          name = "+demo-fish";
          summary = "demo fish function";
        };
        body = ''
          echo ran $argv
        '';
      };
    in
    {
      # mandoc and fish are required, not optional: a skipped lint would look like a pass.
      checks.plus-cli = pkgs.runCommand "plus-cli-check"
        {
          nativeBuildInputs = [ pkgs.python3 pkgs.mandoc pkgs.fish ];
          PLUS_CLI_REQUIRE_TOOLS = "1";
        } ''
        export PYTHONDONTWRITEBYTECODE=1 HOME=$TMPDIR
        cp ${./_files/plus-cli/plus_cli.py} plus_cli.py
        cp ${./_files/plus-cli/test_plus_cli.py} test_plus_cli.py
        python3 test_plus_cli.py
        touch $out
      '';

      # The builders: the package carries all three artefacts, the first argument
      # -h/--help is intercepted, any later one is not.
      checks.plus-cli-lib = pkgs.runCommand "plus-cli-lib-check"
        { nativeBuildInputs = [ pkgs.mandoc pkgs.fish ]; } ''
        set -eu
        export HOME=$TMPDIR
        d=${demo}
        test -x "$d/bin/+demo-wrap"
        mandoc -T lint -W warning "$d/share/man/man1/+demo-wrap.1" 2>&1 | grep -v 'missing date' && exit 1
        grep -q "complete -c '+demo-wrap' -w 'printf'" "$d/share/fish/vendor_completions.d/+demo-wrap.fish"

        helptext=$("$d/bin/+demo-wrap" --help)
        echo "$helptext" | grep -q '^+demo-wrap — demo wrapper around printf'
        echo "$helptext" | grep -q 'TARGET-HELP-MARKER'          # the target's help follows

        # -h as a later argument belongs to the target
        test "$("$d/bin/+demo-wrap" go -h)" = 'go -h'

        # fish: the prelude is valid fish and intercepts the first argument only
        cat > fn.fish <<'EOF'
        function +demo-fish
        ${demoFish.function.body}
        end
        EOF
        fish --no-execute fn.fish
        fish -c 'source fn.fish; +demo-fish --help' | grep -q '^+demo-fish — demo fish function'
        test "$(fish -c 'source fn.fish; +demo-fish a -h')" = 'ran a -h'
        test -f ${demoFish.package}/share/man/man1/+demo-fish.1
        touch $out
      '';
    };
}
