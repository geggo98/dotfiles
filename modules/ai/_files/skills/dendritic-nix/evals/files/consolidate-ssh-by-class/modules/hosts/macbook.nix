{ inputs, config, ... }:
let
  inherit (config.flake.modules) darwin;
in
{
  flake.darwinConfigurations.macbook = inputs.nix-darwin.lib.darwinSystem {
    modules = [
      darwin.ssh
      {
        nixpkgs.hostPlatform = "aarch64-darwin";
        system.stateVersion = 6;
      }
    ];
  };
}
