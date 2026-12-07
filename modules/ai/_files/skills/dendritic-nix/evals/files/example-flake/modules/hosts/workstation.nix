{ config, ... }:
let
  inherit (config.flake.modules) homeManager;
in
{
  configurations.homeManager.workstation.module = {
    imports = [ homeManager.mcp-servers ];
  };
}
