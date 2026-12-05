{ ... }:
{
  # `+iterm2` controls iTerm2 through its Python API (windows, tabs, splits, the
  # built-in browser) and saves or restores the whole layout as JSON. The skill
  # `iterm2` (modules/ai/_files/skills/iterm2) tells agents how to use it.
  # Packaging as in modules/perl-i.nix, except that the interpreter carries the
  # `iterm2` package from the pinned nixpkgs: no uv lock file, no download at run time.
  flake.modules.homeManager.iterm2-control = { config, lib, pkgs, ... }:
    let
      cfg = config.my.iterm2.control;
      python = pkgs.python3.withPackages (ps: [ ps.iterm2 ]);
      plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
      iterm2-control = pkgs.runCommand "iterm2-control" { } ''
        mkdir -p $out/bin $out/libexec
        { echo '#!${python}/bin/python3'; cat ${./_files/iterm2-control/iterm2_ctl.py}; } > $out/libexec/iterm2_ctl.py
        chmod +x $out/libexec/iterm2_ctl.py
        ln -s ../libexec/iterm2_ctl.py "$out/bin/+iterm2"
      '';
    in
    {
      options.my.iterm2.control.enable =
        lib.mkEnableOption "the +iterm2 command that controls iTerm2 and saves its layout";

      config = lib.mkIf cfg.enable {
        assertions = [{
          assertion = pkgs.stdenv.hostPlatform.isDarwin;
          message = "my.iterm2.control: iTerm2 exists on macOS only.";
        }];
        home.packages = [
          iterm2-control
          (plusCli.docsFromPython { name = "+iterm2"; src = ./_files/iterm2-control/iterm2_ctl.py; })
        ];
      };
    };

  perSystem = { pkgs, ... }: {
    # The tests need no running iTerm2; they call the pure functions and the
    # command line with an unreachable API (HOME points to an empty directory).
    checks.iterm2-control =
      let python = pkgs.python3.withPackages (ps: [ ps.iterm2 ]);
      in pkgs.runCommand "iterm2-control-check" { nativeBuildInputs = [ python ]; } ''
        export PYTHONDONTWRITEBYTECODE=1
        cp ${./_files/iterm2-control/iterm2_ctl.py} iterm2_ctl.py
        cp ${./_files/iterm2-control/test_iterm2_ctl.py} test_iterm2_ctl.py
        python3 test_iterm2_ctl.py
        touch $out
      '';
  };
}
