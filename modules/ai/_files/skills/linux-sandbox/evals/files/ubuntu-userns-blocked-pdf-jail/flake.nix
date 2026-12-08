{
  description = "Jailed PDF converter for the workstation";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    jail-nix.url = "sourcehut:~example/jail.nix";
  };

  outputs = { nixpkgs, jail-nix, ... }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      jail = jail-nix.lib.init pkgs;

      # Stand-in for the third-party converter we do not trust.
      pdf-convert = pkgs.writeShellScriptBin "pdf-convert" ''
        echo "converting $1 to $2"
      '';
    in
    {
      packages.x86_64-linux.pdf-jail =
        jail "pdf-jail" pdf-convert (c: with c; [
          network
          mount-cwd
        ]);
    };
}
