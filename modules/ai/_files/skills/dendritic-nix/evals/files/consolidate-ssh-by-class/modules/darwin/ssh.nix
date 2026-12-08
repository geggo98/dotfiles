{ ... }:
{
  flake.modules.darwin.ssh = {
    services.openssh.enable = true;
    services.openssh.extraConfig = ''
      Port 2277
      PasswordAuthentication no
    '';
  };
}
