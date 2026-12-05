{ pkgs }:
# Builders that turn one CLI specification (see plus_cli.py) into a man page, a fish
# completion and a `--help` text. Not a flake-parts module: import-tree skips `_files`,
# and modules load this file with
#   plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };
let
  inherit (pkgs) lib;
  generator = ./plus_cli.py;

  # `+perl-i` -> `perl-i`: Nix derivation names should not start with a sign.
  bare = name: lib.removePrefix "+" name;

  # Man page, fish completion and help text of one command, as a package.
  # `spec` is a Nix attribute set; `specFile` is a JSON file, for specs that a tool
  # extracts from its own source (docsFromPython).
  docsFromFile = { name, specFile }:
    pkgs.runCommand "plus-cli-docs-${bare name}" { nativeBuildInputs = [ pkgs.python3 ]; } ''
      mkdir -p $out/share/man/man1 $out/share/fish/vendor_completions.d $out/share/plus-cli
      python3 ${generator} man ${specFile} > "$out/share/man/man1/${name}.1"
      python3 ${generator} fish ${specFile} > "$out/share/fish/vendor_completions.d/${name}.fish"
      python3 ${generator} help ${specFile} > "$out/share/plus-cli/${name}.txt"
      # Terminal colour codes in a man page or completion are garbage. Python 3.14 emits them
      # from argparse when the build environment allows (seen in the Nix sandbox).
      if grep -rlq "$(printf '\033')" $out; then
        echo "plus-cli: escape code in the generated docs of ${name}" >&2
        exit 1
      fi
    '';

  docs = spec: docsFromFile {
    inherit (spec) name;
    specFile = pkgs.writeText "${bare spec.name}-cli-spec.json" (builtins.toJSON spec);
  };

  # Spec taken from the tool's own source: `cli_spec()` in a Python file.
  # `src` is the file, `extraFiles` are siblings it imports at load time.
  docsFromPython = { name, src, extraFiles ? [ ] }:
    let
      srcDir = pkgs.runCommand "plus-cli-src-${bare name}" { } ''
        mkdir -p $out
        cp ${src} $out/${baseNameOf src}
        ${lib.concatMapStringsSep "\n" (f: "cp ${f} $out/${baseNameOf f}") extraFiles}
        cp ${./plus_cli.py} $out/plus_cli.py
      '';
      specFile = pkgs.runCommand "${bare name}-cli-spec.json" { nativeBuildInputs = [ pkgs.python3 ]; } ''
        python3 ${generator} extract ${srcDir}/${baseNameOf src} > $out
      '';
    in
    docsFromFile { inherit name specFile; };

  # What `--help` as the first argument does: print the help text, then, for a wrapper,
  # the target's own help. Only the FIRST argument is intercepted, so
  # `+vault kv get -h` still reaches vault.
  bashPrelude = { spec, docsPkg }: ''
    case "''${1-}" in
      -h|--help)
        ${pkgs.coreutils}/bin/cat ${docsPkg}/share/plus-cli/${spec.name}.txt
        ${lib.optionalString (spec ? wraps && spec.wraps ? help) ''
          printf '\n--- %s ---\n' ${lib.escapeShellArg (lib.concatStringsSep " " spec.wraps.help)}
          ${lib.escapeShellArgs spec.wraps.help} || true
        ''}
        exit 0
        ;;
    esac
  '';

  fishPrelude = { spec, docsPkg }: ''
    # the body prints this file when it finds a usage error, so the text exists once
    set --local __help_file ${docsPkg}/share/plus-cli/${spec.name}.txt
    if test (count $argv) -ge 1; and contains -- $argv[1] -h --help
      ${pkgs.coreutils}/bin/cat ${docsPkg}/share/plus-cli/${spec.name}.txt
      ${lib.optionalString (spec ? wraps && spec.wraps ? help) ''
        printf '\n--- %s ---\n' ${lib.escapeShellArg (lib.concatStringsSep " " spec.wraps.help)}
        ${lib.escapeShellArgs spec.wraps.help}
      ''}
      return 0
    end
  '';
in
{
  inherit docs docsFromPython docsFromFile;

  # The shell text that answers `-h`/`--help` as the first argument, for scripts that a module
  # builds itself (a heredoc in an installPhase). Put it first in the script, after `set`.
  helpPrelude = cli: bashPrelude { spec = cli; docsPkg = docs cli; };

  # writeShellApplication with the help prelude, joined with the docs package.
  # `cli` is the spec, `beforeHelp` optional shell text that runs first; every other
  # argument goes to writeShellApplication.
  shellApp = { cli, text, beforeHelp ? "", ... }@args:
    let
      docsPkg = docs cli;
      app = pkgs.writeShellApplication (
        (removeAttrs args [ "cli" "text" "beforeHelp" ]) // {
          name = cli.name;
          # `beforeHelp` runs ahead of the help check, e.g. to extend PATH so that the
          # target's own help can be found
          text = beforeHelp + (bashPrelude { spec = cli; inherit docsPkg; }) + text;
        }
      );
    in
    pkgs.symlinkJoin {
      name = cli.name; # not `bare`: other modules find the package by lib.getName
      paths = [ app docsPkg ];
      # without it lib.getExe warns, and the name carries a `+`
      meta.mainProgram = cli.name;
    };

  # A zsh script (writeTextFile, pinned interpreter) with the help prelude, joined with the
  # docs package. The prelude is plain POSIX `case`, so it is the same text as for bash.
  zshApp = { cli, text }:
    let
      docsPkg = docs cli;
      script = pkgs.writeTextFile {
        name = cli.name;
        destination = "/bin/${cli.name}";
        executable = true;
        text = ''
          #!${pkgs.zsh}/bin/zsh
          ${bashPrelude { spec = cli; inherit docsPkg; }}
          ${text}
        '';
      };
    in
    pkgs.symlinkJoin {
      name = cli.name; # not `bare`: other modules find the package by lib.getName
      paths = [ script docsPkg ];
      # without it lib.getExe warns, and the name carries a `+`
      meta.mainProgram = cli.name;
    };

  # A fish function with the help prelude. Returns the function definition for
  # `programs.fish.functions` and the docs package for `home.packages`.
  fishFunction = { cli, body }:
    let docsPkg = docs cli;
    in {
      function = {
        description = cli.summary;
        body = (fishPrelude { spec = cli; inherit docsPkg; }) + body;
      };
      package = docsPkg;
    };
}
