---
paths:
  - "modules/_files/plus-cli/**"
  - "modules/plus-cli.nix"
---

# `+` commands: man page, `--help`, fish completion

Read this before you add or change a command whose name starts with `+`, or before you touch
`modules/_files/plus-cli/`. Claude loads it automatically when it reads one of those paths.

**TL;DR:** Every `+` command in the profile has `man +name`, `+name --help` and a fish
completion. All three are generated from one specification per command. A command without
specification does not build: `just build-host <serial>` fails and names it.

## What you get

| For | Source | Reaches the user as |
|---|---|---|
| `+name --help` | the specification | text printed by the command itself |
| `man +name` | the specification | `share/man/man1/+name.1` in the profile |
| fish completion | the specification | `share/fish/vendor_completions.d/+name.fish` in the profile |

`--help` answers only when it is the **first** argument. `+vault kv get -h` still goes to
`vault`. For a wrapper that passes its arguments on (`+agent-claude`), `--help` first prints the
wrapper's own help and then the help of the target. Fish completion of such a wrapper also inherits
the completions of the target (`complete -w`).

Not covered: the fish abbreviations in `modules/shells.nix` (`+ll`, `+git-*`, `+yt-dlp` and so
on). They expand while you type, so there is no command left to ask for help.
`+mcp-headers-*` is deliberately not on `PATH`.

## The specification

One attribute set (or Python dict) per command. The fields are listed in the docstring of
`modules/_files/plus-cli/plus_cli.py`: `name`, `summary`, `description`, `usage`, `options`,
`positionals`, `subcommands`, `environment`, `exit_codes`, `examples`, `see_also` and `wraps`.
An option names its flags (`["-t", "--timeout"]`), an optional `arg`, a `desc` and an optional
`complete` (`"files"`, `"dirs"`, `{ choices = [ … ]; }` or `{ command = "…"; }`). `-h, --help`
is added automatically.

Write the specification where the code is. Take values from the code, not from memory: a list of
legal choices comes from the same variable that the parser uses.

## How to describe a new command

| The command is | Put the specification | And use |
|---|---|---|
| a Python script with `argparse` | in `cli_spec()`, built with `plus_cli.spec_from_argparse(build_parser(), extra)` | `plusCli.docsFromPython { name; src; }` in `home.packages`; `argparse` keeps its own `-h` |
| a Python script with its own parsing | in `cli_spec()` as a dict; `--help` prints `plus_cli.render_help(cli_spec())` | `docsFromPython`; ship `plus_cli.py` next to the script in `libexec/` |
| bash in Nix | `cli = { … }` beside the script | `plusCli.shellApp { cli = …; text = …; }` instead of `pkgs.writeShellApplication` |
| zsh in Nix | the same | `plusCli.zshApp { cli = …; text = …; }` |
| a fish function | the same | `plusCli.fishFunction { cli = …; body = …; }`; list `.package` in `home.packages` |
| a heredoc in an `installPhase` | `cli = { … }` in the `let` | `${plusCli.helpPrelude cli.x}` as first line of the script and `plusCli.docs cli.x` in `home.packages` |

Load the builders with `plusCli = import ./_files/plus-cli/lib.nix { inherit pkgs; };`. A flake-parts
module is not needed, because `import-tree` skips `_files`. Stage new files with `git add -N`
before you build (`docs/commands.md`).

In a fish function body, `$__help_file` holds the path of the generated help text. A usage error
prints it with `cat $__help_file >&2`, so the text exists once.

Test with `just plus-cli-check` (the generator and the Nix builders) and `just build-host <serial>`
(the profile guard). Do both for each of the two Macs when you add a command that only one of them has.

## Traps, each measured on 2026-12-05

- **Python 3.14 colours `argparse` output** when the environment asks for it (`FORCE_COLOR`, a
  terminal). In the Nix build sandbox, this put escape codes into the usage line. The generator
  switches colour off and strips escape codes, and `docsFromFile` fails the build if one remains.
- **`mandoc -T lint` writes its findings to stdout.** A test that reads only stderr sees nothing and
  passes. `test_plus_cli.py` reads both streams and requires the known "missing date" warning, so a
  silent filter fails the test.
- **`json.dumps` hides a control character** as the text `\u001b`, even with `ensure_ascii=False`.
  Walk the strings instead.
- **In a Nix list, neighbouring string literals are separate elements.** A `description` with two
  adjacent literals becomes two paragraphs. Join the parts with `+` inside parentheses.
- **Keep the `+` in the package name.** `modules/ai-checks.nix` finds `+agent-claude` through
  `lib.getName`, so `shellApp` and `zshApp` name their joined package like the command.
- **`ls` prints symbolic links with `⇒` here.** To list `+` commands in a profile, use `find` or Python.

## The rule behind the guard

Origin: user request of 2026-12-05. Every `+` command gets a mini man page, a `--help` and fish
completions. All three come from one source, in the program code where that is practical.

Rationale: a command that the user and the agents run daily, but that nobody documented, is
learned by reading its source. One specification per command keeps the three texts from drifting
apart. The guard in `modules/plus-cli.nix` (`home.extraProfileCommands`) fails the build for a
new command without them, so the rule does not depend on anyone remembering it.

Limits:

- The guard looks at `bin/+*` of the profile. A fish function has no file there, so nothing
  enforces its docs package. Its builder, `fishFunction`, returns the package; list it in
  `home.packages`.
- Man pages carry no date, source or manual name (`.TH` has empty fields), because the files are
  generated and must not change from build to build.
- `+supercov --help` still prints Supercov's own help, because the wrapper forwards it by design.
  The man page describes the wrapper.
- A man page and a help text are no tests. The specification can claim something the code does
  not do. For `+errlog` and `+supercov`, a test compares the options or commands of the
  specification with those of the parser. The other commands have no such test.
