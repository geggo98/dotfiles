#!/usr/bin/env python3
"""Tests for plus_cli.py. Every expected value comes from the specification below
(what a reader of a man page, a --help text or a completion must find), not from the
output of the code under test.

Set PLUS_CLI_REQUIRE_TOOLS=1 (the Nix check does) to turn a missing mandoc or fish
into a failure instead of a skip.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plus_cli  # noqa: E402

REQUIRE = os.environ.get("PLUS_CLI_REQUIRE_TOOLS") == "1"

SPEC = {
    "name": "+demo",
    "summary": "copy files with a backup",
    "description": ["First paragraph with a dash - and a back\\slash.", ".leading dot line"],
    "usage": ["+demo [--out DIR] FILE…"],
    "options": [
        {"flags": ["-o", "--out"], "arg": "DIR", "desc": "Where output goes.", "complete": "dirs"},
        {"flags": ["--mode"], "arg": "MODE", "desc": "It's the mode.", "complete": {"choices": ["fast", "safe"]}},
        {"flags": ["-address"], "arg": "URL", "desc": "Old-style long option."},
        {"flags": ["-v"], "desc": "Verbose."},
    ],
    "positionals": [{"name": "FILE", "desc": "Input file."}],
    "environment": [{"name": "DEMO_HOME", "desc": "State directory."}],
    "exit_codes": [{"code": 0, "desc": "Done."}, {"code": 75, "desc": "Already running."}],
    "examples": [{"cmd": "+demo -o out a.txt", "desc": "Copy one file."}],
    "see_also": ["cp(1)"],
}

SUB_SPEC = {
    "name": "+tool",
    "summary": "tool with subcommands",
    "subcommands": [
        {"name": "list", "summary": "List things.",
         "options": [{"flags": ["--all"], "desc": "Include hidden."}]},
        {"name": "add", "summary": "Add a thing.", "options": [], "positionals": [{"name": "NAME"}]},
    ],
}

NEST_SPEC = {
    "name": "+nest",
    "summary": "tool with nested subcommands",
    "subcommands": [
        {"name": "tab", "summary": "Tab commands.", "subcommands": [
            {"name": "new", "summary": "Open a tab.", "options": [{"flags": ["--window"], "arg": "ID"}]},
            {"name": "close", "summary": "Close a tab.", "positionals": [{"name": "SESSION"}]},
        ]},
        {"name": "read", "summary": "Read a screen.", "positionals": [{"name": "SESSION"}]},
    ],
}

WRAP_SPEC = {"name": "+wrap", "summary": "wraps claude", "wraps": {"command": "claude", "help": ["claude", "--help"]}}


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def need(tool):
    if shutil.which(tool):
        return True
    if REQUIRE:
        raise AssertionError(f"{tool} is required (PLUS_CLI_REQUIRE_TOOLS=1) but not on PATH")
    return False


class HelpTest(unittest.TestCase):
    def test_every_spec_item_appears(self):
        text = plus_cli.render_help(SPEC)
        for needle in ["+demo — copy files with a backup", "Usage:", "+demo [--out DIR] FILE…",
                       "-o, --out DIR", "--mode MODE", "-address URL", "-v", "FILE", "Input file.",
                       "DEMO_HOME", "State directory.", "75", "Already running.",
                       "+demo -o out a.txt", "Copy one file.", "See also: cp(1)"]:
            self.assertIn(needle, text, f"help lacks {needle!r}")

    def test_help_option_is_added_once(self):
        self.assertEqual(plus_cli.render_help(SPEC).count("--help"), 1)
        own = {**SPEC, "options": [{"flags": ["-h", "--help"], "desc": "Own help text."}]}
        text = plus_cli.render_help(own)
        self.assertEqual(text.count("--help"), 1)
        self.assertIn("Own help text.", text)

    def test_wrap_note(self):
        self.assertIn("Every other argument goes to claude.", plus_cli.render_help(WRAP_SPEC))

    def test_subcommands_listed_with_their_options(self):
        text = plus_cli.render_help(SUB_SPEC)
        for needle in ["Commands:", "list", "List things.", "add", "Options of list:", "--all"]:
            self.assertIn(needle, text)


    def test_subcommand_shows_its_positionals(self):
        text = plus_cli.render_help(SUB_SPEC)
        self.assertIn("add NAME", text)           # `add` takes a NAME

    def test_long_text_wraps_and_keeps_hyphenated_words(self):
        # 70 letters, then "full-screen": the word starts at column 71 and does not fit, but
        # its first part "full-" would (76 columns). It must move to the next line whole.
        spec = {"name": "+w", "summary": "s",
                "description": ["x" * 70 + " full-screen terminal"],
                "options": [{"flags": ["--x"], "desc": "word " * 40}]}
        lines = plus_cli.render_help(spec).splitlines()
        for line in lines:
            self.assertLessEqual(len(line), 78, line)
        self.assertIn("full-screen terminal", lines)   # the whole word, alone at the start of a line

    def test_no_trailing_blanks(self):
        for spec in (SPEC, SUB_SPEC, NEST_SPEC, WRAP_SPEC):
            for line in plus_cli.render_help(spec).splitlines():
                self.assertEqual(line, line.rstrip(), f"trailing blank in {line!r}")


class ManTest(unittest.TestCase):
    def test_sections_and_hyphens(self):
        man = plus_cli.render_man(SPEC)
        for needle in [".SH NAME", ".SH SYNOPSIS", ".SH DESCRIPTION", ".SH OPTIONS", ".SH ENVIRONMENT",
                       ".SH EXIT STATUS", ".SH EXAMPLES", ".SH SEE ALSO",
                       "+demo \\- copy files with a backup",   # NAME is plain text, hyphen escaped
                       "\\fB\\-o\\fR, \\fB\\-\\-out\\fR \\fIDIR\\fR"]:
            self.assertIn(needle, man)

    def test_man_subcommand_lists_positionals(self):
        self.assertIn("\\fBadd\\fR \\fINAME\\fR", plus_cli.render_man(SUB_SPEC))

    def test_escaping_of_backslash_and_leading_dot(self):
        man = plus_cli.render_man(SPEC)
        self.assertIn("back\\\\slash", man)                 # one backslash in the text -> two in roff
        self.assertIn("\n\\&.leading dot line\n", man)       # a text line must not start a macro
        self.assertNotIn("\n.leading", man)

    def test_mandoc_lint_clean(self):
        if not need("mandoc"):
            self.skipTest("mandoc not installed")
        for spec in (SPEC, SUB_SPEC, NEST_SPEC, WRAP_SPEC):
            with tempfile.NamedTemporaryFile("w", suffix=".1") as f:
                f.write(plus_cli.render_man(spec))
                f.flush()
                result = run(["mandoc", "-T", "lint", "-W", "warning", f.name])
                # lint writes its findings to stdout, not stderr: read both
                lines = (result.stdout + result.stderr).splitlines()
                # The empty date is deliberate (the files are generated). Its warning must
                # appear: if it does not, this filter sees nothing and the test proves nothing.
                self.assertTrue(any("missing date" in l for l in lines), f"lint output not seen: {lines}")
                problems = [l for l in lines if "missing date" not in l]
                self.assertEqual(problems, [], f"{spec['name']}: {problems}")

    def test_mandoc_renders_text(self):
        if not need("mandoc"):
            self.skipTest("mandoc not installed")
        with tempfile.NamedTemporaryFile("w", suffix=".1") as f:
            f.write(plus_cli.render_man(SPEC))
            f.flush()
            out = run(["mandoc", "-T", "utf8", f.name]).stdout
        self.assertIn(".leading dot line", out)
        self.assertIn("--out", out)


class FishTest(unittest.TestCase):
    def test_flag_kinds(self):
        fish = plus_cli.render_fish(SPEC)
        self.assertIn("-s 'o'", fish)
        self.assertIn("-l 'out'", fish)
        self.assertIn("-o 'address'", fish)       # single-dash long option
        self.assertIn("-s 'v'", fish)

    def test_choices_dirs_and_quote_escaping(self):
        fish = plus_cli.render_fish(SPEC)
        self.assertIn("-a 'fast safe'", fish)
        self.assertIn("__fish_complete_directories", fish)
        self.assertIn("-d 'It\\'s the mode.'", fish)

    def test_wraps_inherits_target_completions(self):
        self.assertIn("complete -c '+wrap' -w 'claude'", plus_cli.render_fish(WRAP_SPEC))
        self.assertNotIn(" -w ", plus_cli.render_fish(SPEC))

    def test_subcommands_are_scoped(self):
        fish = plus_cli.render_fish(SUB_SPEC)
        self.assertIn("-n '__fish_use_subcommand' -f -a 'list' -d 'List things.'", fish)
        self.assertIn("-n '__fish_seen_subcommand_from list' -l 'all'", fish)
        self.assertNotIn("seen_subcommand_from add' -l", fish)

    def test_fish_accepts_the_file(self):
        if not need("fish"):
            self.skipTest("fish not installed")
        for spec in (SPEC, SUB_SPEC, NEST_SPEC, WRAP_SPEC):
            with tempfile.NamedTemporaryFile("w", suffix=".fish") as f:
                f.write(plus_cli.render_fish(spec))
                f.flush()
                result = run(["fish", "--no-execute", f.name])
                self.assertEqual(result.returncode, 0, f"{spec['name']}: {result.stderr}")

    def test_fish_offers_the_choices(self):
        if not need("fish"):
            self.skipTest("fish not installed")
        with tempfile.NamedTemporaryFile("w", suffix=".fish") as f:
            f.write(plus_cli.render_fish(SPEC))
            f.flush()
            result = run(["fish", "-c", f"source {f.name}; complete -C '+demo --mode '"])
        offered = {line.split("\t")[0] for line in result.stdout.splitlines()}
        self.assertTrue({"fast", "safe"} <= offered, result.stdout + result.stderr)


class NestedTest(unittest.TestCase):
    def test_help_and_man_list_nested_paths(self):
        help_text = plus_cli.render_help(NEST_SPEC)
        for needle in ["tab new", "tab close SESSION", "Options of tab new:", "--window ID", "read SESSION"]:
            self.assertIn(needle, help_text)
        self.assertIn("\\fBtab close\\fR \\fISESSION\\fR", plus_cli.render_man(NEST_SPEC))

    def offered(self, line):
        """Words fish offers after `line`, with the completion file loaded."""
        with tempfile.NamedTemporaryFile("w", suffix=".fish") as f:
            f.write(plus_cli.render_fish(NEST_SPEC))
            f.flush()
            out = run(["fish", "-c", f"source {f.name}; complete -C {line!r}"]).stdout
        return {l.split("\t")[0] for l in out.splitlines()}

    def test_fish_offers_only_what_fits(self):
        if not need("fish"):
            self.skipTest("fish not installed")
        self.assertTrue({"tab", "read"} <= self.offered("+nest "))
        self.assertNotIn("new", self.offered("+nest "))             # nested words wait for their parent
        self.assertTrue({"new", "close"} <= self.offered("+nest tab "))
        after_new = self.offered("+nest tab new ")
        self.assertNotIn("close", after_new)                         # a sibling was typed: stop offering
        self.assertIn("--window", self.offered("+nest tab new --"))
        self.assertNotIn("--window", self.offered("+nest tab close --"))   # option of another subcommand


class ArgparseTest(unittest.TestCase):
    def parser(self):
        p = argparse.ArgumentParser(prog="+ap", description="An argparse tool.")
        p.add_argument("--fmt", choices=["json", "text"], help="Format (default: %(default)s).", default="text")
        p.add_argument("--count", type=int, metavar="N", help="How many.")
        p.add_argument("--quiet", action="store_true", help="Be quiet.")
        sub = p.add_subparsers(dest="cmd")
        s = sub.add_parser("run", help="Run it.")
        s.add_argument("--fast", action="store_true", help="Go fast.")
        s.add_argument("target", help="What to run.")
        return p

    def test_choices_label_and_optional_positional(self):
        p = argparse.ArgumentParser(prog="+x")
        p.add_argument("--fmt", choices=["md", "json"])
        p.add_argument("file", nargs="?")
        p.add_argument("rest", nargs="*", metavar="REST")
        spec = plus_cli.spec_from_argparse(p, {"summary": "s"})
        self.assertEqual(spec["options"][0]["arg"], "md|json")      # the argument shows its legal values
        self.assertEqual([q["name"] for q in spec["positionals"]], ["[file]", "[REST]"])

    def test_options_arguments_and_choices(self):
        spec = plus_cli.spec_from_argparse(self.parser(), {"summary": "An argparse tool"})
        by_flag = {o["flags"][0]: o for o in spec["options"]}
        self.assertEqual(by_flag["--fmt"]["complete"], {"choices": ["json", "text"]})
        self.assertEqual(by_flag["--fmt"]["desc"], "Format (default: text).")   # %(default)s expanded
        self.assertEqual(by_flag["--count"]["arg"], "N")
        self.assertNotIn("arg", by_flag["--quiet"])                              # a switch takes no value
        self.assertNotIn("-h", [f for o in spec["options"] for f in o["flags"]])  # help is added by render

    def test_usage_of_a_parser_with_subcommands_is_the_default(self):
        spec = plus_cli.spec_from_argparse(self.parser(), {"summary": "x"})
        self.assertNotIn("usage", spec)                       # not argparse's `{run} ...`
        self.assertEqual(plus_cli.default_usage(spec), ["+ap [OPTION]… COMMAND [ARG]…"])

    def test_usage_without_subcommands_comes_from_argparse(self):
        p = argparse.ArgumentParser(prog="+flat")
        p.add_argument("--out", metavar="DIR")
        spec = plus_cli.spec_from_argparse(p, {"summary": "x"})
        self.assertEqual(spec["usage"], ["+flat [-h] [--out DIR]"])

    def test_subcommands(self):
        spec = plus_cli.spec_from_argparse(self.parser(), {"summary": "x"})
        (sub,) = spec["subcommands"]
        self.assertEqual((sub["name"], sub["summary"]), ("run", "Run it."))
        self.assertEqual([o["flags"] for o in sub["options"]], [["--fast"]])
        self.assertEqual([p["name"] for p in sub["positionals"]], ["target"])

    def test_extra_overrides_and_adds(self):
        spec = plus_cli.spec_from_argparse(self.parser(), {"summary": "S", "exit_codes": [{"code": 3, "desc": "d"}]})
        self.assertEqual(spec["summary"], "S")
        self.assertEqual(spec["exit_codes"], [{"code": 3, "desc": "d"}])

    def test_nested_subparsers(self):
        p = argparse.ArgumentParser(prog="+n")
        outer = p.add_subparsers(dest="cmd")
        tab = outer.add_parser("tab", help="Tab commands.").add_subparsers(dest="action")
        tab.add_parser("new", help="Open a tab.").add_argument("--window")
        spec = plus_cli.spec_from_argparse(p, {"summary": "s"})
        (tab_spec,) = spec["subcommands"]
        self.assertEqual([c["name"] for c in tab_spec["subcommands"]], ["new"])
        self.assertEqual(tab_spec["subcommands"][0]["options"][0]["flags"], ["--window"])

    def test_no_escape_codes_even_when_colour_is_forced(self):
        # Python 3.14 colours argparse output under FORCE_COLOR; seen in the Nix build
        # sandbox, where it put escape codes into the usage line.
        old = os.environ.get("FORCE_COLOR")
        os.environ["FORCE_COLOR"] = "1"
        try:
            flat = argparse.ArgumentParser(prog="+flat", description="Does a thing.")
            flat.add_argument("--out", metavar="DIR", help="Output (default: %(default)s).", default="x")
            nested = self.parser()
            specs = [plus_cli.spec_from_argparse(flat, {"summary": "s"}),
                     plus_cli.spec_from_argparse(nested, {"summary": "s"})]
        finally:
            if old is None:
                del os.environ["FORCE_COLOR"]
            else:
                os.environ["FORCE_COLOR"] = old
        def strings(obj):                      # json.dumps would hide ESC as the text \u001b
            if isinstance(obj, str):
                yield obj
            elif isinstance(obj, dict):
                for v in obj.values():
                    yield from strings(v)
            elif isinstance(obj, list):
                for v in obj:
                    yield from strings(v)

        seen = [text for spec in specs for text in strings(spec)]
        self.assertGreater(len(seen), 10)      # the walk really visits the spec
        self.assertEqual([t for t in seen if "\x1b" in t], [])

    def test_spec_is_json_serialisable(self):
        json.dumps(plus_cli.spec_from_argparse(self.parser(), {"summary": "S"}))


class CliTest(unittest.TestCase):
    def test_extract_and_render_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            tool = os.path.join(d, "tool.py")
            with open(tool, "w") as f:
                # a tool's main() sits behind this guard; extract must not run it
                f.write("def cli_spec():\n    return {'name': '+t', 'summary': 'from a tool'}\n"
                        "if __name__ == '__main__':\n    raise SystemExit('main ran')\n"
                        "raise_on_import = None\n")
            out = run([sys.executable, plus_cli.__file__, "extract", tool])
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout), {"name": "+t", "summary": "from a tool"})
            spec_file = os.path.join(d, "spec.json")
            with open(spec_file, "w") as f:
                f.write(out.stdout)
            for mode, needle in [("help", "+t — from a tool"), ("man", ".SH NAME"), ("fish", "complete -c '+t'")]:
                r = run([sys.executable, plus_cli.__file__, mode, spec_file])
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(needle, r.stdout)

    def test_extract_without_cli_spec_fails(self):
        with tempfile.TemporaryDirectory() as d:
            tool = os.path.join(d, "t.py")
            with open(tool, "w") as f:
                f.write("x = 1\n")
            r = run([sys.executable, plus_cli.__file__, "extract", tool])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("no cli_spec()", r.stderr)

    def test_usage_error_exits_2(self):
        self.assertEqual(run([sys.executable, plus_cli.__file__]).returncode, 2)
        self.assertEqual(run([sys.executable, plus_cli.__file__, "bogus", "x"]).returncode, 2)


if __name__ == "__main__":
    unittest.main()
