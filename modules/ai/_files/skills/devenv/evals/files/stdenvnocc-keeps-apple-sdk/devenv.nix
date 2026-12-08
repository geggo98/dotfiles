{ pkgs, ... }:
{
  # Slim the shell: this project compiles no C.
  stdenv = pkgs.stdenvNoCC;

  languages.java = {
    enable = true;
    jdk.package = pkgs.jdk21;
  };
  languages.kotlin.enable = true;

  packages = [ pkgs.gradle pkgs.git ];

  tasks."agent:build".exec = "gradle build";
}
