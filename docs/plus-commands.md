---
paths:
  - "modules/_files/plus-cli/**"
  - "modules/plus-cli.nix"
---

# `+` commands: man page, `--help`, fish completion

Read this before you add or change a command whose name starts with `+`, or before you touch
`modules/_files/plus-cli/`. Claude loads it automatically when it reads one of those paths.

**TL;DR:** Every `+` program in `bin/` of a Mac's Home Manager profile and every `+` fish
function has `man +name`, `+name --help` and a fish completion. Fish abbreviations and
`+mcp-headers-*` are not commands in that sense and have none (see "What you get"). All three are generated from one specification per command. Two exceptions
print another `--help`: an `argparse` command prints the help of `argparse`, and
`+supercov --help` prints Supercov's (the coverage CLI that `+supercov` wraps;
`docs/ai-tooling.md`, section "Supercov and Wallaby"). A program in `bin/` of a Mac's Home
Manager profile whose name starts with `+` must have a man page and a fish completion, or `just build-host <serial>` fails
and names it. The guard (`modules/plus-cli.nix`, imported by `homeManager.base`) does this
check. The guard does not run on the NixOS VPS (virtual private server), and it checks
neither fish functions nor the `--help` text.

## What you get

| For | Source | Reaches the user as |
|---|---|---|
| `+name --help` | the specification; for an `argparse` command, `argparse` itself; for `+supercov`, Supercov | text printed by the command itself |
| `man +name` | the specification | `share/man/man1/+name.1` in the profile |
| fish completion | the specification | `share/fish/vendor_completions.d/+name.fish` in the profile |

A command built with `shellApp`, `zshApp`, `fishFunction` or `helpPrelude`, and also `+perl-i`,
answers `-h` and `--help` only as the **first** argument. So `+vault kv get -h` still reaches
`vault`. `+wt-inherit-trust` answers them only as its **only** argument, so
`+wt-inherit-trust -h X` prints no help. A Python command follows its own parser. An `argparse`
tool answers `-h` at any position, also after a subcommand. `+errlog` answers it anywhere among
its own options before `--`.

For every command with the field `wraps`, the fish completion inherits the target's completions
(`complete -w <wraps.command>`). Only `shellApp`, `zshApp`, `fishFunction` and `helpPrelude` make
`--help` print the wrapper's own help and then run `wraps.help`; a Python command does not.

Not covered: every fish abbreviation (`shellAbbrs`) in `modules/shells.nix` and
`modules/yt-dlp.nix`, for example `+l`, `+ll`, `+rm`, `+vimtutor`, the abbreviations for the fish
plugin forgit such as `+git-log-viewer`, `+yt-dlp` and `+yt-dlp-info`. They expand while you type, so there is no command left to ask for help. The fish function
`+git-ignore-generator2` is covered. `+mcp-headers-*` (`modules/mcp-clients.nix`) is deliberately
not on `PATH` and not in `bin/`, so the guard does not see it and it needs no specification.

## The specification

One attribute set (or Python dict) per command. The fields are listed in the docstring of
`modules/_files/plus-cli/plus_cli.py`: `name`, `summary`, `description`, `usage`, `options`,
`positionals`, `subcommands`, `environment`, `exit_codes`, `examples`, `see_also` and `wraps`.
`name` and `summary` are required; every other field is optional. An option names its flags
(`["-t", "--timeout"]`), an optional `arg`, a `desc` and an optional
`complete`: `"files"`, `"dirs"`, `{ choices = [ … ]; }` or `{ command = "…"; }`, a fish command
line that fish runs on Tab, with one candidate per output line. `-h, --help` is added
automatically.

A Python script holds its specification itself, in `cli_spec()`, so it can read the parser. For a
command that Nix builds from shell, zsh or fish text, the `cli` attribute set sits beside that text
in the same module. Then the help text cannot drift from the parser, and a list of legal choices
comes from the same variable that the parser uses.

## How to describe a new command

| The command is | Put the specification | And use |
|---|---|---|
| a Python script with `argparse` | in a top-level `cli_spec()` that returns `plus_cli.spec_from_argparse(build_parser(), extra)` | `plusCli.docsFromPython { name; src; extraFiles ? [ ]; }` in `home.packages`; `argparse` keeps its own `-h` |
| a Python script with its own parsing | in a top-level `cli_spec()` that returns the dict; the script's parser prints `plus_cli.render_help(cli_spec())` on `-h`/`--help` (below) | `docsFromPython`; copy `plus_cli.py` next to the script in `libexec/` |
| bash in Nix | `cli = { … }` beside the script | `plusCli.shellApp { cli = …; text = …; }` instead of `pkgs.writeShellApplication`; result in `home.packages` |
| zsh in Nix | the same | `plusCli.zshApp { cli = …; text = …; }`, only these two arguments; result in `home.packages` |
| a fish function | the same | `plusCli.fishFunction { cli = …; body = …; }`; put `.function` and `.package` in place (below) |
| a heredoc in an `installPhase` | `cli = { <key> = { name = "+x"; … }; }` in the module's `let` | `${plusCli.helpPrelude cli.<key>}` in the script (below); `map plusCli.docs (builtins.attrValues cli)` in `home.packages` |

`shellApp` passes every argument except `cli`, `text` and `beforeHelp` to `pkgs.writeShellApplication`, for example `runtimeInputs`.

**Python with `argparse`.** `build_parser()` is a function in the script that returns the
`argparse.ArgumentParser`; if `main()` builds the parser, move that code into `build_parser()`.
`plus_cli.spec_from_argparse` takes the `name` of the specification from the parser's `prog`, so
build the parser as `argparse.ArgumentParser(prog="+name", …)`. Put `import plus_cli` inside
`cli_spec()`, not at the top of the script: only the build puts `plus_cli.py` next to the
script, and the installed script has no `plus_cli.py` beside it.
`extra` is a dict with what `argparse` cannot know: `summary`, and optionally `description`,
`exit_codes`, `environment`, `examples`, `see_also` and `wraps`. Example: `cli_spec` in `modules/_files/iterm2-control/iterm2_ctl.py`.

**Both Python rows.** At build time, `python3 plus_cli.py extract SCRIPT` imports the script as
the module `plus_cli_tool` with a bare `pkgs.python3`, puts the script's directory on `sys.path`
and calls `cli_spec()`. Start `main()` only under `if __name__ == "__main__":`. At module level,
import only the standard library and the files in `extraFiles`; import other packages inside
the functions that need them. `docsFromPython` adds only the man page, the completion and the help text.
Install the command with an own derivation that puts the script into `libexec/` and links it as
`bin/+name`, as `modules/errlog.nix` does for `+errlog`. `extraFiles` lists the sibling files that the script imports when it loads; for
`+errlog` that is `modules/_files/secret-mask/masker.py`.

**Python with its own parsing.** The script's parser must react to `-h` and `--help` and print
`plus_cli.render_help(cli_spec())`, with `import plus_cli` inside that branch, as in
`modules/_files/errlog/errlog.py` and `modules/_files/perl-i/perl-i.py`. At run time
`plus_cli.py` sits next to the script in `libexec/`: in the derivation, add
`cp ${./_files/plus-cli/plus_cli.py} $out/libexec/plus_cli.py`. A test that runs the script needs
`plus_cli.py` next to it too. `modules/errlog.nix` shows both, the second in `checks.errlog`.

**A heredoc in an `installPhase`.** `cli` holds one specification per command. Put
`${plusCli.helpPrelude cli.<key>}` directly after the shebang of that script, and after its
`set -euo pipefail` line if it has one; never put it before the shebang. Example:
`+boundary-status` in `modules/boundary.nix`, which has no `set` line.

**A fish function.** `fishFunction` returns `{ function; package; }`. Put `.function` into
`programs.fish.functions."+name"` and `.package` into `home.packages`. Example: `transcript` in
`modules/yt-dlp.nix`. The prelude of `fishFunction` answers `-h` and `--help` as the first
argument and sets `$__help_file` to the generated help text. For any other usage error, your body
prints the help itself with `cat $__help_file >&2`.

**A wrapper.** Set the field `wraps`, for example
`wraps = { command = "claude"; help = [ "claude" "--help" ]; };` for `+agent-claude` in
`modules/agents.nix`. `wraps.command` may carry arguments (`devenv mcp` in
`modules/mcp-servers.nix`). If the target is not on `PATH` when the help runs, give `shellApp`
the argument `beforeHelp`, as `modules/vault.nix` does to extend `PATH` for Homebrew. The other
builders lack it: start `wraps.help` with the target's absolute path, `[ "${pkgs.foo}/bin/foo" "--help" ]`.

Load the builders in the `let` of the module function:
`flake.modules.homeManager.<name> = { pkgs, ... }: let plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; }; in { … }`.
`lib.nix` is a plain function file, not a flake-parts module, because `import-tree` skips
`_files`. A new aspect reaches both Macs when you add `hm.<name>` to the `imports` of
`modules/home-manager-base.nix`, and one Mac when you add `homeManager.<name>` to that Mac's
host file `modules/hosts/<serial>.nix`, for example `modules/hosts/FCX19GT9XR.nix`. Stage new files with `git add -N` before you build (`docs/commands.md`).

After you add or change a command, run `just plus-cli-check` once (the generator and the Nix
builders); it takes no host. Then run `just build-host <serial>` for every Mac that gets the
command; this build runs the guard. That is both Macs when the command's aspect is in the
`imports` of `homeManager.base`, and one Mac when only `modules/hosts/<serial>.nix` imports the
aspect. If you are unsure, build both Macs; their serials are in `CLAUDE.md`, section "Hosts":
`FCX19GT9XR` and `DKL6GDJ7X1`. If `homeManager.shell` (`modules/shells.nix`) or the VPS host file
(named in `docs/ionos-vps.md`) imports or defines the command's aspect, also run `just nixos-eval`.

## Traps, each measured on 2026-12-05

When you add a command:

- **In a Nix list, neighbouring string literals are separate elements.** A `description` with two
  adjacent literals becomes two paragraphs. Join the parts with `+` inside parentheses.
- **Every `+agent-*` and `+mcp-*` wrapper package needs the `+` in its package name.**
  `modules/ai-checks.nix` finds `+agent-claude` and `+mcp-devenv` with `lib.getName` and checks the
  prefixes `+agent-` and `+mcp-` over all installed package names. `shellApp` and `zshApp` name
  the package `cli.name`. A derivation you build yourself carries its own name, such as
  `pkgs.runCommand "+nix-query"` in `modules/ai-tools.nix`. `fishFunction` needs nothing.

When you change the generator or its tests:

- **Python 3.14 colours `argparse` output** when the environment asks for it (`FORCE_COLOR`, a
  terminal). In the Nix build sandbox, this put escape codes into the usage line. The generator
  switches colour off and strips escape codes. `docsFromFile`, the common builder in
  `modules/_files/plus-cli/lib.nix` that every docs builder calls, fails the build if an escape
  code remains in a generated file.
- **`mandoc -T lint` writes its findings to stdout.** A test that reads only stderr sees nothing and
  passes. `modules/_files/plus-cli/test_plus_cli.py` reads both streams and requires the known "missing date" warning, so a
  silent filter fails the test.
- **`json.dumps` hides a control character** as the text `\u001b`, even with `ensure_ascii=False`.
  A test that searches generated output for escape codes must walk the strings, not search the
  output of `json.dumps`.
- **`ls` prints symbolic links with `⇒` on these Macs.** To list `+` commands in a profile, use
  `find` or Python.

## The rule behind the guard

Origin: user request of 2026-12-05. Every `+` command gets a mini man page, a `--help` and fish
completions; fish abbreviations and `+mcp-headers-*` are no such commands. All three come from one source, in the program code where that is practical.

Rationale: a command that the user and the agents run daily, but that nobody documented, is
learned by reading its source. One specification per command keeps the three texts from drifting
apart. The guard (`home.extraProfileCommands` in `modules/plus-cli.nix`) fails the build for
any `bin/+*` program without a man page or a fish completion. So the rule does not depend on
anyone remembering it.

Limits:

- The guard looks at `bin/+*` of the profile. A fish function has no file there, so nothing
  enforces its docs package. Its builder, `fishFunction`, returns the package; list it in
  `home.packages`.
- The guard runs only in profiles that import `homeManager.base`, that is on the Macs. The
  NixOS VPS imports `homeManager.shell` without `base`: it gets the fish functions of
  `modules/shells.nix` and their docs packages, but not the guard.
- The man-page title macro `.TH` has empty date, source and manual fields, because the files are
  generated and must not change from build to build. The empty date causes the "missing date"
  warning of `mandoc -T lint` that the test expects.
- `+supercov --help` still prints Supercov's own help, because the wrapper forwards it by design,
  and an `argparse` command prints the help of `argparse`. The man page describes the wrapper.
- A man page and a help text are no tests. The specification can claim something the code does
  not do. For `+errlog` and `+supercov`, a test compares the options or commands of the
  specification with those of the parser: `modules/_files/errlog/test_errlog.py` and
  `modules/_files/supercov/test_supercov.py`. The other commands have no such test.
