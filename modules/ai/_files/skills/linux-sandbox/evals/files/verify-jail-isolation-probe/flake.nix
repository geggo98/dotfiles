{
  description = "Jailed note-sync CLI";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    jail-nix.url = "sourcehut:~example/jail.nix";
  };

  outputs = { nixpkgs, jail-nix, ... }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      jail = jail-nix.lib.init pkgs;

      # Stand-in for the third-party note-sync CLI.
      note-sync = pkgs.writeShellScriptBin "note-sync" ''
        echo "syncing notes in $PWD"
      '';
    in
    {
      packages.x86_64-linux.notes-jail =
        jail "notes-jail" note-sync (c: with c; [
          mount-cwd
          (persist-home "notes")
        ]);
    };
}
