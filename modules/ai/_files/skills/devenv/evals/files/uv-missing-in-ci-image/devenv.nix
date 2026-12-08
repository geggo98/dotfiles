{ pkgs, ... }:
{
  packages = [
    pkgs.git
    pkgs.zsh
  ];

  enterShell = ''
    echo "example-repo dev shell"
  '';
}
