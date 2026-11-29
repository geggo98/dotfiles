"""z3-solve.py: the JSON contract of the formal-verification skill's solver helper.

Run with an interpreter that has z3-solver installed. The tests call the script as a subprocess,
the way an agent would, and check standard output, exit code and standard error separately.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "_files/skills/formal-verification/scripts/z3-solve.py"

SAT = """\
(set-logic QF_LIA)
(declare-const stock Int)
(declare-const qty Int)
(assert (> qty 0))
(assert (<= qty stock))
(assert (>= stock 1))
(check-sat)
(get-model)
"""

NAMED_UNSAT = """\
(declare-const x Int)
(declare-const y Int)
(assert (! (> x 5) :named too_big))
(assert (! (< x 3) :named too_small))
(assert (! (> y 0) :named unrelated))
(check-sat)
"""

# 128-bit factoring: no solver finishes this within one millisecond.
HARD = """\
(declare-const a (_ BitVec 128))
(declare-const b (_ BitVec 128))
(assert (= (bvmul a b) #xc3a5c85c97cb3127b1dce9d6f6c6c0a9))
(assert (bvugt a #x00000000000000000000000000000001))
(assert (bvugt b #x00000000000000000000000000000001))
(assert (bvult a #x00000000000000010000000000000000))
(assert (bvult b #x00000000000000010000000000000000))
"""


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def run_script(self, text=None, args=(), stdin=None, name="in.smt2"):
        path = self.dir / name
        if text is not None:
            path.write_text(text)
        argv = [sys.executable, str(SCRIPT), *args]
        if text is not None and stdin is None:
            argv.append(str(path))
        return subprocess.run(argv, input=stdin, capture_output=True, text=True, timeout=120)

    def answer(self, text, args=()):
        result = self.run_script(text, args)
        self.assertEqual(result.stderr, "", result.stderr)
        self.assertTrue(result.stdout.endswith("\n"))
        self.assertEqual(len(result.stdout.splitlines()), 1, "exactly one JSON line")
        return result.returncode, json.loads(result.stdout)


class Contract(Case):
    def test_sat_prints_a_model_and_exits_0(self):
        code, answer = self.answer(SAT)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "sat")
        stock, qty = int(answer["model"]["stock"]), int(answer["model"]["qty"])
        self.assertTrue(qty > 0 and qty <= stock and stock >= 1, answer)
        self.assertNotIn("unsat_core", answer)
        self.assertNotIn("reason_unknown", answer)

    def test_model_values_are_strings(self):
        _, answer = self.answer(SAT)
        self.assertTrue(all(isinstance(v, str) for v in answer["model"].values()))

    def test_unsat_without_names_has_no_core(self):
        code, answer = self.answer("(declare-const x Int)(assert (> x 5))(assert (< x 3))(check-sat)")
        self.assertEqual(code, 0)
        self.assertEqual(answer, {"result": "unsat"})

    def test_unsat_with_names_reports_a_core_that_blames_the_conflict(self):
        code, answer = self.answer(NAMED_UNSAT)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "unsat")
        core = set(answer["unsat_core"])
        self.assertTrue({"too_big", "too_small"} <= core, core)
        self.assertTrue(core <= {"too_big", "too_small", "unrelated"}, core)
        self.assertNotIn("model", answer)

    def test_helper_names_stay_out_of_the_model(self):
        code, answer = self.answer(
            "(declare-const x Int)(assert (! (> x 5) :named lower))(assert (! (< x 9) :named upper))"
        )
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "sat")
        self.assertEqual(set(answer["model"]), {"x"})
        self.assertTrue(5 < int(answer["model"]["x"]) < 9)

    def test_timeout_gives_unknown_and_exit_1(self):
        code, answer = self.answer(HARD, ["--timeout-ms", "1"])
        self.assertEqual(code, 1)
        self.assertEqual(answer["result"], "unknown")
        self.assertTrue(answer["reason_unknown"])
        self.assertNotIn("model", answer)

    def test_standard_input_with_a_dash(self):
        result = self.run_script(None, ["-"], stdin=SAT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["result"], "sat")

    def test_commands_that_only_control_or_print_are_skipped(self):
        # (get-info) would print on standard output and a second set-logic is an error in Z3.
        text = "(set-option :produce-models false)(set-logic ALL)" + SAT + "(get-info :version)(echo \"done\")(exit)"
        code, answer = self.answer(text)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "sat")


class Reading(Case):
    def test_parentheses_in_comments_strings_and_quoted_symbols_do_not_count(self):
        text = """\
; (assert (! (> x 5) :named in_a_comment
(declare-const |odd(name| Int)
(declare-const s String)
(assert (= s "a(b"))
(assert (> |odd(name| 0))
"""
        code, answer = self.answer(text)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "sat")
        self.assertEqual(answer["model"]["s"], '"a(b"')

    def test_named_inside_a_string_symbol_or_comment_is_not_an_annotation(self):
        # Regression: the first version searched the raw form for ":named" and refused all three.
        for text in (
            '(declare-const s String)(assert (= s ":named"))',
            "(declare-const |a :named b| Int)(assert (> |a :named b| 0))",
            "(declare-const x Int)(assert (> x 0 ; :named in a comment\n))",
        ):
            with self.subTest(text=text):
                code, answer = self.answer(text)
                self.assertEqual(code, 0)
                self.assertEqual(answer["result"], "sat")

    def test_a_comment_at_the_end_of_a_named_body_does_not_swallow_the_closing_parentheses(self):
        # Regression: the rewrite appended "))" on the comment's line, so the comment ate them.
        text = "(declare-const x Int)\n(assert (! (> x 5) ; lower bound\n  :named lower))\n(assert (! (< x 3) :named upper))\n"
        code, answer = self.answer(text)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "unsat")
        self.assertEqual(set(answer["unsat_core"]), {"lower", "upper"})

    def test_an_assertion_spread_over_lines_is_read(self):
        text = "(declare-const x Int)\n(assert\n  (!\n    (> x 5)\n    :named\n    lower))\n"
        code, answer = self.answer(text)
        self.assertEqual(code, 0)
        self.assertEqual(answer["result"], "sat")


class Errors(Case):
    def assert_exit_2(self, result, fragment):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "", "nothing on standard output on exit 2")
        self.assertIn(fragment, result.stderr)

    def test_missing_closing_parenthesis(self):
        self.assert_exit_2(self.run_script("(declare-const x Int)\n(assert (> x"), "missing ')'")

    def test_extra_closing_parenthesis(self):
        self.assert_exit_2(self.run_script("(declare-const x Int))"), "extra ')'")

    def test_z3_rejects_an_ill_typed_assertion(self):
        self.assert_exit_2(self.run_script('(declare-const x Int)(assert (> x "a"))'), "z3-solve:")

    def test_missing_file(self):
        result = self.run_script(None, [str(self.dir / "absent.smt2")])
        self.assert_exit_2(result, "cannot read")

    def test_no_arguments(self):
        result = self.run_script(None, [])
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_negative_timeout(self):
        self.assert_exit_2(self.run_script(SAT, ["--timeout-ms", "-5"]), "must not be negative")

    def test_named_with_a_trailing_annotation_is_refused(self):
        text = "(declare-const x Int)(assert (! (> x 0) :named n :weight 1))"
        self.assert_exit_2(self.run_script(text), "unsupported :named form")

    def test_commands_that_change_the_question_are_refused_not_skipped(self):
        for command in ("(push 1)", "(pop 1)", "(check-sat-assuming (p))", "(assert-soft (> x 0))", "(minimize x)"):
            with self.subTest(command=command):
                text = "(declare-const x Int)(declare-const p Bool)" + command
                self.assert_exit_2(self.run_script(text), "unsupported command")

    def test_duplicate_names_are_refused(self):
        text = "(declare-const x Int)(assert (! (> x 0) :named n))(assert (! (< x 9) :named n))"
        self.assert_exit_2(self.run_script(text), "used twice")


if __name__ == "__main__":
    unittest.main(verbosity=2)
