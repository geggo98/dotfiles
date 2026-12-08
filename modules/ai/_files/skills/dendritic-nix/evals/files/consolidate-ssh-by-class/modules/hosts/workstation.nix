{ inputs, config, ... }:
let
  inherit (config.flake.modules) nixos homeManager;
in
{
  flake.nixosConfigurations.workstation = inputs.nixpkgs.lib.nixosSystem {
    modules = [
      nixos.ssh
      inputs.home-manager.nixosModules.home-manager
      {
        nixpkgs.hostPlatform = "x86_64-linux";
        networking.hostName = "workstation";
        users.users.alice.isNormalUser = true;

        home-manager.extraSpecialArgs = { sshPort = 2277; };
        home-manager.users.alice = {
          imports = [ homeManager.ssh ];
          home.stateVersion = "25.11";
        };
      }
    ];
  };
}
