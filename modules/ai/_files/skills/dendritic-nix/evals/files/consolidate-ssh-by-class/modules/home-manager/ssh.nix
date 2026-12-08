{ ... }:
{
  flake.modules.homeManager.ssh =
    { sshPort ? 2277, ... }:
    {
      programs.ssh = {
        enable = true;
        matchBlocks."*.lab.example.com" = {
          port = sshPort;
          user = "alice";
        };
      };
    };
}
