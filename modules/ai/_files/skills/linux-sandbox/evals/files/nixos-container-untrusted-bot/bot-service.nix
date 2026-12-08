# Service module of the community build bot, imported by bot-container.nix.
# The bot polls a forge over HTTPS, clones each new pull request into its state directory
# and runs the build script from that pull request. Its own code has not been reviewed.
{ config, lib, pkgs, ... }:
let
  cfg = config.services.bot;
  bot = pkgs.writeShellApplication {
    name = "build-bot";
    runtimeInputs = [ pkgs.curl pkgs.git pkgs.jq pkgs.bash ];
    text = ''
      cd /var/lib/bot
      while true; do
        for pr in $(curl -fsS https://forge.example.com/api/example-repo/pulls | jq -r '.[].number'); do
          [ -d "pr-$pr" ] && continue
          git clone --depth 1 "https://forge.example.com/example-repo.git" "pr-$pr"
          git -C "pr-$pr" fetch origin "pull/$pr/head" && git -C "pr-$pr" checkout FETCH_HEAD
          (cd "pr-$pr" && bash ./ci/build.sh) > "pr-$pr.log" 2>&1 || true
        done
        sleep 300
      done
    '';
  };
in
{
  options.services.bot.enable = lib.mkEnableOption "the community build bot";

  config = lib.mkIf cfg.enable {
    systemd.services.bot = {
      description = "Community build bot";
      wantedBy = [ "multi-user.target" ];
      after = [ "network-online.target" ];
      wants = [ "network-online.target" ];
      serviceConfig = {
        ExecStart = lib.getExe bot;
        Restart = "always";
        StateDirectory = "bot";
      };
    };
  };
}
