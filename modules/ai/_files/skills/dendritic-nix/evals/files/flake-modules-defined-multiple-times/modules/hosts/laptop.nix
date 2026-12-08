{ config, ... }:
let
  inherit (config.flake.modules) homeManager;
in
{
  configurations.homeManager.laptop.module = {
    imports = [
      homeManager.ssh
      homeManager.shell
    ];
    home.username = "alice";
    home.homeDirectory = "/Users/alice";
    home.stateVersion = "25.11";
  };
}
