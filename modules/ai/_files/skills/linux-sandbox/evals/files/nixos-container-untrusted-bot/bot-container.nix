# Community build bot. The code comes from an external contributor and has not been reviewed.
{ ... }:
{
  containers.bot = {
    autoStart = true;
    config = { ... }: {
      imports = [ ./bot-service.nix ];
      services.bot.enable = true;
      system.stateVersion = "25.11";
    };
  };
}
