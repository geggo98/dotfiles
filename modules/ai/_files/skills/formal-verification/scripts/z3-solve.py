#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["z3-solver"]
#
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""Solve an SMT-LIB 2 file with Z3 and print the answer as one JSON object.

usage: z3-solve.py [--timeout-ms N] FILE.smt2     (FILE may be - for standard input)

Output, one JSON object on standard output:
  {"result": "sat",     "model": {"x": "3", "y": "-1"}}
  {"result": "unsat",   "unsat_core": ["lower", "upper"]}      core only for named assertions
  {"result": "unknown", "reason_unknown": "timeout"}

Exit code: 0 for sat and unsat, 1 for unknown, 2 for a usage error or an input Z3 cannot read.
On exit 2 nothing is printed on standard output; the reason goes to standard error.

Named assertions: write `(assert (! EXPR :named NAME))` with `:named` as the last annotation and
NAME a plain symbol. The script rewrites each one to `(declare-const NAME Bool)` and
`(assert (=> NAME EXPR))`, and solves under the assumption that every NAME is true. That is what
makes an unsat core possible. These assertion names do not appear in the model.

Model values are the str() of Z3's Python API: integers and bit-vectors in decimal, reals as
p/q, Booleans as True/False, strings with their quotes, arrays as K(...) or Store(...), and every
function (declare-fun with arguments, define-fun) as an interpretation such as [else -> 5].
Read back only constants.

The file declares its own constants and asserts its own constraints. Commands that only control or
print (`check-sat`, `get-model`, `get-value`, `get-info`, `set-logic`, `set-option`, `set-info`,
`echo`, `exit`) may stay in the file; the script skips them and decides itself what to check and
report. Commands that change what is being solved (`push`, `pop`, `reset`, `check-sat-assuming`,
`assert-soft`, `minimize`, `maximize`, `eval`, `simplify`) are refused with exit 2, because
skipping them would change the answer.

Origin: the skill `formal-verification` (reference tools/z3.md) wants one stable JSON contract
for agents, so that a result is never read from free text. Limit: one `check-sat` over the whole
file; no incremental solving and no optimisation.
"""
import argparse
import json
import re
import sys

import z3

ATOM = r"[A-Za-z0-9_.$~!@%^&*+=<>?/-]+"
NAMED_ASSERT = re.compile(
    r"^\(\s*assert\s+\(\s*!\s+(?P<body>.*?)\s+:named\s+(?P<name>" + ATOM + r")\s*\)\s*\)$",
    re.DOTALL,
)


def top_level_forms(text):
    """Split SMT-LIB text into its top-level parenthesised forms, keeping their source text.

    Handles comments (`;` to end of line), string literals ("" is an escaped quote) and quoted
    symbols (|...|), so parentheses inside them do not count.
    """
    forms, depth, start, i, n = [], 0, None, 0, len(text)
    while i < n:
        c = text[i]
        if c == ";":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == '"':
            i += 1
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    break
                i += 1
        elif c == "|":
            i += 1
            while i < n and text[i] != "|":
                i += 1
        elif c == "(":
            if depth == 0:
                start = i
            depth += 1
        elif c == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced parenthesis: extra ')'")
            if depth == 0:
                forms.append(text[start : i + 1])
        i += 1
    if depth != 0:
        raise ValueError("unbalanced parenthesis: missing ')'")
    return forms


SKIPPED = {
    "check-sat", "get-model", "get-value", "get-unsat-core", "get-proof", "get-assignment",
    "get-assertions", "get-info", "get-option", "get-objectives", "set-option", "set-info",
    "set-logic", "echo", "exit",
}
REFUSED = {
    "push", "pop", "reset", "reset-assertions", "check-sat-assuming", "get-unsat-assumptions",
    "assert-soft", "minimize", "maximize", "eval", "simplify",
}
COMMAND = re.compile(r"^\(\s*(?P<name>[^\s()]+)")
# matches:  "a "":named"" b"   |odd :named|   ; a :named comment
LITERAL = re.compile(r'"(?:[^"]|"")*"|\|[^|]*\||;[^\n]*')


def rewrite(forms):
    """Return (SMT-LIB text for Z3's parser, names of named assertions)."""
    out, names = [], []
    for form in forms:
        command = COMMAND.match(form)
        command = command.group("name") if command else ""
        if command in SKIPPED:
            continue
        if command in REFUSED:
            raise ValueError(f"unsupported command: {command}")
        if ":named" in LITERAL.sub("", form):  # ignore :named inside strings, |symbols|, comments
            match = NAMED_ASSERT.match(form)
            if not match:
                raise ValueError("unsupported :named form; write (assert (! EXPR :named NAME))")
            name = match.group("name")
            if name in names:
                raise ValueError(f"assertion name used twice: {name}")
            names.append(name)
            out.append(f"(declare-const {name} Bool)")
            out.append(f"(assert (=> {name} {match.group('body')}\n))")  # newline ends a ; comment in the body
        else:
            out.append(form)
    return "\n".join(out), names


def solve(text, timeout_ms):
    forms = top_level_forms(text)
    smt, names = rewrite(forms)
    assertions = z3.parse_smt2_string(smt)
    solver = z3.Solver()
    if timeout_ms:
        solver.set("timeout", timeout_ms)
    solver.add(assertions)
    status = solver.check(*[z3.Bool(name) for name in names])
    if status == z3.sat:
        model = solver.model()
        helper = set(names)
        values = {str(d.name()): str(model[d]) for d in model.decls() if str(d.name()) not in helper}
        return {"result": "sat", "model": dict(sorted(values.items()))}
    if status == z3.unsat:
        answer = {"result": "unsat"}
        if names:
            answer["unsat_core"] = sorted(str(c) for c in solver.unsat_core())
        return answer
    return {"result": "unknown", "reason_unknown": solver.reason_unknown()}


def main(argv):
    parser = argparse.ArgumentParser(description="Solve an SMT-LIB 2 file with Z3; print JSON.")
    parser.add_argument("--timeout-ms", type=int, default=0, help="stop after this many milliseconds (default: no limit)")
    parser.add_argument("file", help="SMT-LIB 2 file, or - for standard input")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if args.timeout_ms < 0:
        print("z3-solve: --timeout-ms must not be negative", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    except OSError as exc:
        print(f"z3-solve: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 2
    try:
        answer = solve(text, args.timeout_ms)
    except (ValueError, z3.Z3Exception) as exc:
        print(f"z3-solve: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(answer, sort_keys=True))
    return 1 if answer["result"] == "unknown" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
