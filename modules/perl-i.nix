{ ... }:
{
  # `+perl-i -pe '…' -- FILE…` runs `perl -i` after copying every file into a
  # fresh backup directory under $TMPDIR/perl-i. Same packaging as
  # modules/errlog.nix: standard library only, interpreter pinned by Nix.
  flake.modules.homeManager.perl-i = { pkgs, ... }:
    let
      perl-i = pkgs.runCommand "perl-i" { } ''
        mkdir -p $out/bin $out/libexec
        { echo '#!${pkgs.python3}/bin/python3'; cat ${./_files/perl-i/perl-i.py}; } > $out/libexec/perl-i.py
        chmod +x $out/libexec/perl-i.py
        cp ${./_files/plus-cli/plus_cli.py} $out/libexec/plus_cli.py   # for --help
        ln -s ../libexec/perl-i.py "$out/bin/+perl-i"
      '';
    in
    {
      home.packages = [
        perl-i
        ((import ./_files/plus-cli/lib.nix { inherit pkgs; }).docsFromPython { name = "+perl-i"; src = ./_files/perl-i/perl-i.py; })
      ];
    };

  perSystem = { pkgs, ... }: {
    # Runs the suite with the same python3 the tool ships with. The tests call
    # the system perl, so it must be on PATH inside the sandbox.
    checks.perl-i = pkgs.runCommand "perl-i-check" { nativeBuildInputs = [ pkgs.python3 pkgs.perl ]; } ''
      export PYTHONDONTWRITEBYTECODE=1
      cp ${./_files/perl-i/perl-i.py} perl-i.py
      cp ${./_files/plus-cli/plus_cli.py} plus_cli.py
      cp ${./_files/perl-i/test_perl_i.py} test_perl_i.py
      python3 test_perl_i.py
      touch $out
    '';
  };
}
