#!/usr/bin/env python3
"""plus_cli — one CLI specification per `+` command, three renderings of it.

A command describes itself once, as a plain dict (the "spec"). From that dict this
module renders the text of `--help`, a man(7) page and a fish completion file.

Spec fields (all optional except `name` and `summary`):

  name         command name, e.g. "+perl-i"
  summary      one line, no trailing full stop needed
  description  list of paragraphs
  usage        list of usage lines, e.g. ["+perl-i [OPTION]… -- FILE…"]
  options      [{flags: ["-h", "--help"], arg: "DIR", desc: "…",
                 complete: "files" | "dirs" | {choices: [...]} | {command: "…"}}]
  positionals  [{name: "FILE", desc: "…", complete: <as for options>}]
  subcommands  [{name, summary, options: [...], positionals: [...]}]
  environment  [{name, desc}]
  exit_codes   [{code, desc}]
  examples     [{cmd, desc}]
  see_also     ["perl(1)", …]
  wraps        {command: "claude", help: ["claude", "--help"]}: the command passes
               its arguments to another program. fish then inherits that program's
               completions (`complete -w`).

Use as a library (render_help, spec_from_argparse) or as a build-time CLI:

  plus_cli.py help|man|fish SPEC.json
  plus_cli.py extract TOOL.py        print the JSON of TOOL.py's `cli_spec()`
"""
import importlib.util
import json
import os
import re
import sys

HELP_OPTION = {"flags": ["-h", "--help"], "desc": "Show this help and exit."}


# ---------------------------------------------------------------------------
# Spec helpers
# ---------------------------------------------------------------------------

def _with_help(options):
    """Append the standard -h/--help option unless the spec already lists one."""
    flags = {f for o in options for f in o["flags"]}
    return list(options) if "--help" in flags else [*options, HELP_OPTION]


def _flag_text(opt):
    """'-o, --out DIR' — the flags with their argument."""
    text = ", ".join(opt["flags"])
    return f"{text} {opt['arg']}" if opt.get("arg") else text


def sub_label(sub, path=None):
    """'search QUERY' — a subcommand path with its positional arguments."""
    name = " ".join(path) if path else sub["name"]
    return " ".join([name, *[p["name"] for p in sub.get("positionals", [])]])


def flat_subcommands(subs, prefix=()):
    """Subcommands in document order, nested ones as 'parent child' with the path."""
    for sub in subs:
        path = (*prefix, sub["name"])
        yield path, sub
        yield from flat_subcommands(sub.get("subcommands", []), path)


def default_usage(spec):
    parts = [spec["name"], "[OPTION]…"]
    parts += [p["name"] for p in spec.get("positionals", [])]
    if spec.get("subcommands"):
        parts = [spec["name"], "[OPTION]…", "COMMAND", "[ARG]…"]
    return [" ".join(parts)]


# ---------------------------------------------------------------------------
# --help
# ---------------------------------------------------------------------------

def _wrap(text, indent, width=78):
    import textwrap
    # no break at a hyphen: "full-screen" must not split across two lines
    return textwrap.fill(text, width=width, initial_indent=indent, subsequent_indent=indent,
                         break_on_hyphens=False)


def _table(rows, indent="  ", total=78):
    """Two-column table. The description wraps inside its column; a term wider than the
    column gets the description on the following line."""
    import textwrap
    width = min(max((len(t) for t, _ in rows), default=0), 28)
    col = len(indent) + width + 2
    avail = max(total - col, 30)
    out = []
    for term, desc in rows:
        lines = textwrap.wrap(desc, avail, break_on_hyphens=False) or [""]
        if len(term) <= width:
            out.append(f"{indent}{term.ljust(width)}  {lines[0]}".rstrip())
        else:
            out.append(f"{indent}{term}")
            out.append(f"{' ' * col}{lines[0]}".rstrip())
        out += [f"{' ' * col}{ln}" for ln in lines[1:]]
    return out


def render_help(spec):
    lines = [f"{spec['name']} — {spec['summary']}", ""]
    lines.append("Usage:")
    lines += [f"  {u}" for u in spec.get("usage") or default_usage(spec)]
    for para in spec.get("description", []):
        lines += ["", _wrap(para, "")]
    if spec.get("positionals"):
        lines += ["", "Arguments:"]
        lines += _table([(p["name"], p.get("desc", "")) for p in spec["positionals"]])
    if spec.get("subcommands"):
        lines += ["", "Commands:"]
        lines += _table([(sub_label(s, path), s["summary"])
                         for path, s in flat_subcommands(spec["subcommands"])])
    lines += ["", "Options:"]
    lines += _table([(_flag_text(o), o.get("desc", "")) for o in _with_help(spec.get("options", []))])
    for path, sub in flat_subcommands(spec.get("subcommands", [])):
        if sub.get("options"):
            lines += ["", f"Options of {' '.join(path)}:"]
            lines += _table([(_flag_text(o), o.get("desc", "")) for o in sub["options"]])
    if spec.get("environment"):
        lines += ["", "Environment:"]
        lines += _table([(e["name"], e["desc"]) for e in spec["environment"]])
    if spec.get("exit_codes"):
        lines += ["", "Exit codes:"]
        lines += _table([(str(e["code"]), e["desc"]) for e in spec["exit_codes"]])
    if spec.get("examples"):
        lines += ["", "Examples:"]
        for ex in spec["examples"]:
            lines += [f"  {ex['cmd']}"] + ([f"      {ex['desc']}"] if ex.get("desc") else [])
    if spec.get("wraps"):
        lines += ["", f"Every other argument goes to {spec['wraps']['command']}."]
    if spec.get("see_also"):
        lines += ["", "See also: " + ", ".join(spec["see_also"])]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# man(7)
# ---------------------------------------------------------------------------

def _esc(text):
    """Escape for roff body text: backslash, hyphen, and a leading control character."""
    text = text.replace("\\", "\\\\").replace("-", "\\-")
    return "\\&" + text if text[:1] in (".", "'") else text


def _man_lines(text):
    """Escape each line separately: the leading-control-character rule is per line."""
    return "\n".join(_esc(line) for line in text.split("\n"))


def _man_usage(spec, line):
    name = spec["name"]
    if line.startswith(name):
        return f"\\fB{_esc(name)}\\fR{_esc(line[len(name):])}"
    return _esc(line)


def _man_option(opt):
    flags = ", ".join(f"\\fB{_esc(f)}\\fR" for f in opt["flags"])
    arg = f" \\fI{_esc(opt['arg'])}\\fR" if opt.get("arg") else ""
    return f".TP\n{flags}{arg}\n{_man_lines(opt.get('desc', ''))}"


def render_man(spec):
    name = spec["name"]
    out = [f'.TH "{_esc(name.upper())}" 1 "" "" ""', ".SH NAME",
           f"{_esc(name)} \\- {_man_lines(spec['summary'])}", ".SH SYNOPSIS"]
    usage = spec.get("usage") or default_usage(spec)
    out.append("\n.br\n".join(_man_usage(spec, u) for u in usage))
    if spec.get("description"):
        out.append(".SH DESCRIPTION")
        out.append("\n.PP\n".join(_man_lines(p) for p in spec["description"]))
    if spec.get("positionals"):
        out.append(".SH ARGUMENTS")
        for p in spec["positionals"]:
            out.append(f".TP\n\\fI{_esc(p['name'])}\\fR\n{_man_lines(p.get('desc', ''))}")
    if spec.get("subcommands"):
        out.append(".SH COMMANDS")
        for path, sub in flat_subcommands(spec["subcommands"]):
            args = "".join(f" \\fI{_esc(p['name'])}\\fR" for p in sub.get("positionals", []))
            out.append(f".TP\n\\fB{_esc(' '.join(path))}\\fR{args}\n{_man_lines(sub['summary'])}")
            if sub.get("options"):
                out.append(".RS")
                out += [_man_option(o) for o in sub["options"]]
                out.append(".RE")
    out.append(".SH OPTIONS")
    out += [_man_option(o) for o in _with_help(spec.get("options", []))]
    if spec.get("wraps"):
        out.append(f".PP\nEvery other argument goes to \\fB{_esc(spec['wraps']['command'])}\\fR.")
    if spec.get("environment"):
        out.append(".SH ENVIRONMENT")
        out += [f".TP\n\\fB{_esc(e['name'])}\\fR\n{_man_lines(e['desc'])}" for e in spec["environment"]]
    if spec.get("exit_codes"):
        out.append(".SH EXIT STATUS")
        out += [f".TP\n\\fB{_esc(str(e['code']))}\\fR\n{_man_lines(e['desc'])}" for e in spec["exit_codes"]]
    if spec.get("examples"):
        out.append(".SH EXAMPLES")
        for i, ex in enumerate(spec["examples"]):
            # a paragraph macro straight after .SH is redundant and draws a warning
            out.append(f"{'.PP' + chr(10) if i else ''}.nf\n{_man_lines(ex['cmd'])}\n.fi")
            if ex.get("desc"):
                out.append(f".RS\n{_man_lines(ex['desc'])}\n.RE")
    if spec.get("see_also"):
        out.append(".SH SEE ALSO")
        out.append(",\n".join(_esc(s) for s in spec["see_also"]))
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# fish
# ---------------------------------------------------------------------------

def _q(text):
    """fish single-quoted string: only backslash and the quote need escaping."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _fish_flag(flag):
    if flag.startswith("--"):
        return f"-l {_q(flag[2:])}"
    if len(flag) == 2:
        return f"-s {_q(flag[1:])}"
    return f"-o {_q(flag[1:])}"          # old-style long option such as -address


def _fish_complete_args(complete):
    """Argument-completion part for an option that takes a value."""
    if complete == "dirs":
        return "-r -f -a '(__fish_complete_directories)'"
    if isinstance(complete, dict) and "choices" in complete:
        return "-r -f -a " + _q(" ".join(complete["choices"]))
    if isinstance(complete, dict) and "command" in complete:
        return "-r -f -a " + _q(f"({complete['command']})")
    return "-r -F"                        # files, also the default for an unknown value


def _fish_option(cmd, opt, condition):
    parts = [f"complete -c {_q(cmd)}"]
    if condition:
        parts.append(f"-n {_q(condition)}")
    # fish takes one -s/-l/-o per `complete` call, so emit one line per flag
    lines = []
    for flag in opt["flags"]:
        p = [*parts, _fish_flag(flag)]
        if opt.get("arg"):
            p.append(_fish_complete_args(opt.get("complete")))
        if opt.get("desc"):
            p.append(f"-d {_q(opt['desc'])}")
        lines.append(" ".join(p))
    return lines


def _fish_positional(cmd, pos, condition):
    complete = pos.get("complete")
    if complete in (None, "files"):
        return []
    parts = [f"complete -c {_q(cmd)}"]
    if condition:
        parts.append(f"-n {_q(condition)}")
    if complete == "dirs":
        parts.append("-f -a '(__fish_complete_directories)'")
    elif "choices" in complete:
        parts.append("-f -a " + _q(" ".join(complete["choices"])))
    else:
        parts.append("-f -a " + _q(f"({complete['command']})"))
    if pos.get("desc"):
        parts.append(f"-d {_q(pos['desc'])}")
    return [" ".join(parts)]


def render_fish(spec):
    cmd = spec["name"]
    lines = [f"# fish completions for {cmd}, generated from its CLI specification; do not edit.",
             f"complete -c {_q(cmd)} -d {_q(spec['summary'])}"]
    if spec.get("wraps"):
        lines.append(f"complete -c {_q(cmd)} -w {_q(spec['wraps']['command'])}")
    subs = spec.get("subcommands", [])
    top_condition = "__fish_use_subcommand" if subs else None
    for opt in _with_help(spec.get("options", [])):
        lines += _fish_option(cmd, opt, None)
    for pos in spec.get("positionals", []):
        lines += _fish_positional(cmd, pos, top_condition)

    def emit(children, conds):
        """One level of subcommands; `conds` are the conditions of the levels above."""
        siblings = " ".join(c["name"] for c in children)
        for sub in children:
            name = sub["name"]
            if conds:
                # offered after the parent word, as long as no sibling was typed yet
                cond = "; and ".join([*conds, f"not __fish_seen_subcommand_from {siblings}"])
            else:
                cond = "__fish_use_subcommand"
            lines.append(f"complete -c {_q(cmd)} -n {_q(cond)} -f -a {_q(name)} -d {_q(sub['summary'])}")
            inside = [*conds, f"__fish_seen_subcommand_from {name}"]
            cond_in = "; and ".join(inside)
            for opt in sub.get("options", []):
                lines.extend(_fish_option(cmd, opt, cond_in))
            for pos in sub.get("positionals", []):
                lines.extend(_fish_positional(cmd, pos, cond_in))
            emit(sub.get("subcommands", []), inside)

    emit(subs, [])
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# argparse -> spec
# ---------------------------------------------------------------------------

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _plain(text):
    """Python 3.14 colours argparse output when the environment asks for it (FORCE_COLOR,
    a terminal at build time). Escape codes in a man page or a completion are garbage."""
    return ANSI.sub("", text)


def _uncolour(parser):
    """Switch colour off on a parser and on every parser below it."""
    parser.color = False
    for action in parser._actions:
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict):                  # the subparsers action
            for child in choices.values():
                _uncolour(child)


def _argparse_complete(action):
    if action.choices and not isinstance(action.choices, dict):
        return {"choices": [str(c) for c in action.choices]}
    return None


def _argparse_help(parser, action):
    if not action.help:
        return ""
    try:
        return _plain(parser._get_formatter()._expand_help(action)).strip()
    except (KeyError, TypeError, ValueError):   # a help string with an unexpandable % field
        return _plain(action.help).strip()


def _argparse_parts(parser):
    """(options, positionals, subcommand action or None) of one parser."""
    import argparse
    options, positionals, subs = [], [], None
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if isinstance(action, argparse._SubParsersAction):
            subs = action
        elif action.option_strings:
            opt = {"flags": list(action.option_strings), "desc": _argparse_help(parser, action)}
            if action.nargs != 0:
                if isinstance(action.metavar, str):
                    opt["arg"] = action.metavar
                elif action.choices:
                    opt["arg"] = "|".join(str(c) for c in action.choices)
                else:
                    opt["arg"] = action.dest.upper()
            complete = _argparse_complete(action)
            if complete:
                opt["complete"] = complete
            options.append(opt)
        else:
            name = action.metavar if isinstance(action.metavar, str) else action.dest
            if action.nargs in ("?", "*"):
                name = f"[{name}]"
            pos = {"name": name, "desc": _argparse_help(parser, action)}
            complete = _argparse_complete(action)
            if complete:
                pos["complete"] = complete
            positionals.append(pos)
    return options, positionals, subs


def _argparse_subcommands(subs_action):
    """Subcommands of one level; a subcommand with its own subparsers nests them."""
    helps = {a.dest: (a.help or "") for a in subs_action._choices_actions}
    out = []
    for name, parser in subs_action.choices.items():
        options, positionals, nested = _argparse_parts(parser)
        sub = {"name": name,
               "summary": helps.get(name) or (parser.description or name).strip(),
               "options": options, "positionals": positionals}
        if nested:
            sub["subcommands"] = _argparse_subcommands(nested)
        out.append(sub)
    return out


def spec_from_argparse(parser, extra):
    """Build a spec from an argparse parser; `extra` adds what argparse cannot know
    (summary, exit_codes, environment, examples, see_also, wraps, a longer description)."""
    _uncolour(parser)
    options, positionals, subs = _argparse_parts(parser)
    spec = {"name": parser.prog, "options": options, "positionals": positionals}
    if parser.description:
        spec["description"] = [_plain(parser.description).strip()]
    if not subs:
        # with subcommands argparse prints `{a,b,c} ...`, which no reader wants; default_usage does better
        usage = _plain(parser.format_usage()).replace("usage:", "", 1)
        spec["usage"] = [" ".join(usage.split())]
    if subs:
        spec["subcommands"] = _argparse_subcommands(subs)
    spec.update(extra)
    return spec


# ---------------------------------------------------------------------------
# build-time CLI
# ---------------------------------------------------------------------------

def extract(tool_path):
    """Import a tool file without running it and return its `cli_spec()`."""
    tool_dir = os.path.dirname(os.path.abspath(tool_path))
    sys.path.insert(0, tool_dir)
    module_spec = importlib.util.spec_from_file_location("plus_cli_tool", tool_path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    if not hasattr(module, "cli_spec"):
        raise SystemExit(f"plus_cli: {tool_path} has no cli_spec()")
    return module.cli_spec()


RENDERERS = {"help": render_help, "man": render_man, "fish": render_fish}


def main(argv):
    if len(argv) != 2 or argv[0] not in (*RENDERERS, "extract"):
        print(__doc__, file=sys.stderr)
        return 2
    mode, path = argv
    if mode == "extract":
        json.dump(extract(path), sys.stdout, indent=1, ensure_ascii=False)
        print()
        return 0
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    sys.stdout.write(RENDERERS[mode](spec))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
