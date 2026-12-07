{ ... }:
let
  stateDir = ".local/share/assistant";
  servers = {
    docs = {
      command = "docs-mcp";
      args = [ "--offline" ];
    };
    search = {
      command = "search-mcp";
      args = [ ];
    };
  };
in
{
  flake.modules.homeManager.mcp-servers =
    { pkgs, config, ... }:
    {
      home.packages = [
        pkgs.assistant-cli
        pkgs.docs-mcp
        pkgs.search-mcp
      ];

      home.file."${stateDir}/settings.json".text = builtins.toJSON {
        model = "default";
        permissions.allow = [ "Read" ];
        mcpServers = servers;
      };

      programs.fish.shellAliases.ask = "assistant-cli --state ${config.home.homeDirectory}/${stateDir}";
    };
}
