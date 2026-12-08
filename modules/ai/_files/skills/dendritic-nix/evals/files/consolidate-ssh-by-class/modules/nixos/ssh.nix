{ ... }:
{
  flake.modules.nixos.ssh = {
    services.openssh = {
      enable = true;
      ports = [ 2277 ];
      settings.PasswordAuthentication = false;
    };
    networking.firewall.allowedTCPPorts = [ 2277 ];
  };
}
