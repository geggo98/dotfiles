{ config, lib, ... }:
let
  hm = config.flake.modules.homeManager;
in
{
  # Default home-manager aspect set imported by every DARWIN host. Composes the
  # cross-cutting aspects that have no host-specific dependencies. Hosts
  # add `homeManager.secrets-<host>` and any host-only aspects (boundary,
  # vault, tunnelblick-raycast) on top. NOT every host: p-ion-berlin-xs56r6
  # deliberately takes `homeManager.shell` and `neovim-server` instead, so
  # anything reasoned about as "every host" — the agent rules in
  # `modules/agent-content.nix`, for one — means the two workstations.
  flake.modules.homeManager.base = {
    # Preserve workstation defaults; the individual aspects default to off.
    my.ai = {
      agents.enable = lib.mkDefault true;
      content.enable = lib.mkDefault true;
      mcp.enable = lib.mkDefault true;
      superlite.enable = lib.mkDefault true;
      supercov.enable = lib.mkDefault true;
      modernWebGuidance.enable = lib.mkDefault true;
    };
    my.devdocs.enable = lib.mkDefault true;
    # iTerm2 is a Homebrew cask on both Macs (homebrew-common.nix).
    my.iterm2.claudeCodeHooks.enable = lib.mkDefault true;
    my.iterm2.control.enable = lib.mkDefault true;
    imports = [
      hm.shell
      # Split from `shell` so that aspect can be imported by hosts without
      # sops-nix (the NixOS VPS). Kept here so the workstations are unchanged.
      hm.shell-secrets
      hm.git
      hm.gpg
      # Which vaults the 1Password SSH agent may offer keys from. Per-machine
      # state that 1Password does not sync, so a new Mac starts without it —
      # and a key outside the personal vault is then never offered at all.
      hm.onepassword
      hm.gradle
      hm.neovim
      hm.devdocs
      hm.errlog
      hm.perl-i
      hm.plus-cli
      hm.agents
      hm.agent-content
      hm.mcp-servers
      hm.agent-integration
      hm.ai-tools
      hm.camoufox
      hm.packages
      hm.supply-chain-hardening
      hm.misc
      hm.iterm2-claude-hooks
      hm.iterm2-control
      hm.vscode
      hm.gram
      hm.voxscriber
      hm.yt-dlp
      hm.worktrunk
      hm.superlite
      hm.supercov
      hm.nix-tarball-cache-repack
    ];
  };
}
