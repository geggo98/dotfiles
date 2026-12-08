{ ... }:
{
  flake.modules.homeManager.shell =
    { pkgs, ... }:
    {
      programs.fish.enable = true;
      programs.fish.shellAliases.ll = "ls -lah";
      home.packages = [ pkgs.ripgrep ];
    };
}
