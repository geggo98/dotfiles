#!/usr/bin/env python3
"""Tests for the skill-evals scripts. Run:  python3 -I -m unittest discover -s scripts/skill-evals -p 'test_*.py'

Stdlib only. Every test builds its inputs in a temporary directory; nothing touches the
repository or the network. The hyphenated script names (shape-scan.py) are loaded by path.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {filename}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


prep = load("prep", "prep.py")
validate = load("validate", "validate.py")
aggregate = load("aggregate", "aggregate.py")
audit = load("audit", "audit.py")
shape_scan = load("shape_scan", "shape-scan.py")


def read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def make_skills(root: str, evals: dict[str, list[dict]]) -> None:
    for skill, items in evals.items():
        write(os.path.join(root, skill, "SKILL.md"), "---\nname: x\n---\n")
        write(os.path.join(root, skill, "evals", "evals.json"), json.dumps({"skill_name": skill, "evals": items}))


def ev(ident: int, **kw) -> dict:
    base = {"id": ident, "eval_name": f"case-{ident}", "prompt": "Do the thing.", "expected_output": "Done.",
            "files": [], "expectations": ["Does the thing"]}
    base.update(kw)
    return base


class PrepTests(unittest.TestCase):
    def test_workspace_holds_only_prompt_and_declared_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills, out = os.path.join(tmp, "skills"), os.path.join(tmp, "out")
            make_skills(skills, {"a": [ev(1, files=["evals/files/in.txt"], expectations=["SECRET-EXPECTATION"])]})
            write(os.path.join(skills, "a", "evals", "files", "in.txt"), "input")
            write(os.path.join(skills, "a", "evals", "files", "other.txt"), "not declared")
            manifest = prep.stage(skills, out, prep.load_evals(skills), 1)
            ws = os.path.join(out, "a-1-r1")
            self.assertEqual(manifest[0]["key"], "a-1-r1")
            self.assertTrue(os.path.isfile(os.path.join(ws, "work", "evals", "files", "in.txt")))
            self.assertFalse(os.path.exists(os.path.join(ws, "work", "evals", "files", "other.txt")))
            # the subject reads TASK.md and work/; the expectations must be in neither
            self.assertEqual(read(os.path.join(ws, "TASK.md")), "Do the thing.\n")
            for dirpath, _, names in os.walk(os.path.join(ws, "work")):
                for n in names:
                    self.assertNotIn("SECRET-EXPECTATION", read(os.path.join(dirpath, n)))
            self.assertIn("SECRET-EXPECTATION", read(os.path.join(ws, "EVAL.json")))

    def test_manifest_is_run_major(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills, out = os.path.join(tmp, "skills"), os.path.join(tmp, "out")
            make_skills(skills, {"a": [ev(1), ev(2)]})
            keys = [m["key"] for m in prep.stage(skills, out, prep.load_evals(skills), 2)]
            self.assertEqual(keys, ["a-1-r1", "a-2-r1", "a-1-r2", "a-2-r2"])

    def test_missing_declared_file_fails_loudly(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills, out = os.path.join(tmp, "skills"), os.path.join(tmp, "out")
            make_skills(skills, {"a": [ev(1, files=["evals/files/nope.txt"])]})
            with self.assertRaises(FileNotFoundError):
                prep.stage(skills, out, prep.load_evals(skills), 1)

    def test_stale_workspace_does_not_leak_into_the_next_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills, out = os.path.join(tmp, "skills"), os.path.join(tmp, "out")
            make_skills(skills, {"a": [ev(1)]})
            prep.stage(skills, out, prep.load_evals(skills), 1)
            write(os.path.join(out, "a-1-r1", "work", "left-over.txt"), "from an earlier run")
            prep.stage(skills, out, prep.load_evals(skills), 1)
            self.assertFalse(os.path.exists(os.path.join(out, "a-1-r1", "work", "left-over.txt")))

    def test_harness_built_evals_are_skipped_and_reported(self):
        # Rule (owner's decision of 2026-12-07): an eval with a "fixture" key needs a harness-built
        # repository, so prep.py must not stage it as if it were complete, and it says so on stdout.
        with tempfile.TemporaryDirectory() as tmp:
            skills, out = os.path.join(tmp, "skills"), os.path.join(tmp, "out")
            make_skills(skills, {"a": [ev(1), ev(2, fixture="a git repository")], "b": [ev(1, fixture="keys")]})
            stageable, built = prep.split_harness_built(prep.load_evals(skills))
            self.assertEqual([(s, e["id"]) for s, e in stageable], [("a", 1)])
            self.assertEqual([(s, e["id"]) for s, e in built], [("a", 2), ("b", 1)])
            line = prep.skipped_report(built)
            self.assertTrue(line.startswith("skipped 2 harness-built evals"), line)
            self.assertIn("a: 1 (ids 2)", line)
            self.assertIn("b: 1 (ids 1)", line)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(prep.main(["--skills", skills, "--out", out]), 0)
            self.assertIn("skipped 2 harness-built evals", buf.getvalue())
            self.assertEqual([m["key"] for m in json.loads(read(os.path.join(out, "manifest.json")))], ["a-1-r1"])
            # the flag stages them anyway
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(prep.main(["--skills", skills, "--out", out, "--include-harness-built"]), 0)
            self.assertEqual(len(json.loads(read(os.path.join(out, "manifest.json")))), 3)
            # only harness-built evals selected: nothing to stage is an error, not an empty success
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(prep.main(["--skills", skills, "--out", out, "--only", "b"]), 2)

    def test_select_and_args_form(self):
        evals = [("a", ev(1)), ("a", ev(2)), ("b", ev(1))]
        self.assertEqual(len(prep.select(evals, {"a"}, set())), 2)
        self.assertEqual(len(prep.select(evals, set(), {("b", 1)})), 1)
        full = prep.workflow_args("/o", [], evals, 3)
        self.assertEqual(full["counts"], {"a": 2, "b": 1})
        partial = prep.workflow_args("/o", [{"key": "a-2-r1"}], [("a", ev(2))], 1)
        self.assertEqual(partial["keys"], ["a-2-r1"])  # ids do not start at 1: use the explicit list


class ValidateTests(unittest.TestCase):
    def problems(self, evals, files=None):
        with tempfile.TemporaryDirectory() as tmp:
            make_skills(tmp, {"a": evals})
            for rel, text in (files or {}).items():
                write(os.path.join(tmp, "a", rel), text)
            return validate.check_skill(tmp, "a", json.loads(read(os.path.join(tmp, "a", "evals", "evals.json"))))

    def test_clean(self):
        self.assertEqual(self.problems([ev(1), ev(2)]), [])

    def test_catches_each_fault(self):
        self.assertTrue(any("ids" in p for p in self.problems([ev(1), ev(3)])))
        self.assertTrue(any("eval_name" in p for p in self.problems([ev(1, eval_name="Bad Name")])))
        self.assertTrue(any("empty" in p for p in self.problems([ev(1, prompt=" ")])))
        self.assertTrue(any("expectations" in p for p in self.problems([ev(1, expectations=[])])))
        self.assertTrue(any("unknown keys" in p for p in self.problems([ev(1, extra=1)])))
        self.assertTrue(any("does not exist" in p for p in self.problems([ev(1, files=["evals/files/x"])])))

    def test_optional_keys(self):
        # Rule (owner's decision of 2026-12-07): "trap" and "fixture" per eval and "harness" at the
        # top level are optional; when present, each is a non-empty string.
        self.assertEqual(self.problems([ev(1, trap="Looks harmless.", fixture="A git repository.")]), [])
        for key in ("trap", "fixture"):
            for bad in ("", "  ", 3, None, ["x"]):
                with self.subTest(key=key, value=bad):
                    found = self.problems([ev(1, **{key: bad})])
                    self.assertTrue(any(f"{key} must be a non-empty string" in p for p in found), found)
        with tempfile.TemporaryDirectory() as tmp:
            make_skills(tmp, {"a": [ev(1)]})
            ok = {"skill_name": "a", "harness": "How an eval runs.", "evals": [ev(1)]}
            self.assertEqual(validate.check_skill(tmp, "a", ok), [])
            for bad in ("", " ", 1, {"x": 1}):
                with self.subTest(harness=bad):
                    found = validate.check_skill(tmp, "a", dict(ok, harness=bad))
                    self.assertTrue(any("harness must be a non-empty string" in p for p in found), found)
            found = validate.check_skill(tmp, "a", dict(ok, other="x"))
            self.assertTrue(any("top-level keys" in p for p in found), found)
            found = validate.check_skill(tmp, "a", {"skill_name": "a", "harness": "h"})
            self.assertTrue(any("top-level keys" in p for p in found), found)

    def test_orphan_fixture_and_prompt_path(self):
        orphan = self.problems([ev(1)], {"evals/files/orphan.txt": "x"})
        self.assertTrue(any("declared by no eval" in p for p in orphan))
        undeclared = self.problems([ev(1, prompt="Read evals/files/in.txt")], {"evals/files/in.txt": "x"})
        self.assertTrue(any("no declared file matches" in p for p in undeclared))
        directory = self.problems(
            [ev(1, prompt="Look at evals/files/proj", files=["evals/files/proj/a.txt"])], {"evals/files/proj/a.txt": "x"})
        self.assertEqual(directory, [])


def result(skill, ident, run, passed, loaded=True):
    return {"key": f"{skill}-{ident}-r{run}", "skill": skill, "id": ident, "run": run,
            "skills_loaded": [skill] if loaded else [],
            "results": [{"text": f"e{i}", "passed": p, "basis": "plan", "evidence": ""} for i, p in enumerate(passed)]}


class AggregateTests(unittest.TestCase):
    def test_never_unstable_and_rates(self):
        rows = [
            result("a", 1, 1, [True, False, True]), result("a", 1, 2, [True, False, False]),
        ]
        s = aggregate.summarise(rows)
        self.assertEqual(s["never"], [("a", 1, 1)])
        self.assertEqual(s["unstable"], [("a", 1, 2)])
        self.assertEqual(s["always"], 1)
        self.assertEqual(s["per_run"][1]["passed"], 2)
        self.assertAlmostEqual(s["skills"]["a"]["rates"][2], 1 / 3)

    def test_failed_entries_are_reported_not_dropped(self):
        rows = [result("a", 1, 1, [True]), {"key": "a-2-r1", "skill": "a", "id": 2, "run": 1, "failed": True}]
        s = aggregate.summarise(rows)
        self.assertEqual(len(s["failed"]), 1)
        self.assertIn("FAILED ENTRIES: 1", aggregate.report(s))

    def test_tsv_has_one_row_per_eval(self):
        rows = [result("a", 1, 1, [True, True]), result("a", 1, 2, [True, False]), result("a", 2, 1, [False])]
        s = aggregate.summarise(rows)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "o.tsv")
            aggregate.write_tsv(s, path)
            lines = read(path).strip().split("\n")
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[1].split("\t")[:3], ["a", "1", "2"])


class ShapeScanTests(unittest.TestCase):
    def test_selftest_passes(self):
        self.assertTrue(shape_scan.selftest())

    def test_scan_sees_fixtures_in_subdirectories(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_skills(tmp, {"a": [ev(1)]})
            write(os.path.join(tmp, "a", "evals", "files", "deep", "er", "x.txt"), "ping ABC-1234 now")
            files, _, findings = shape_scan.scan(tmp, False, [])
            self.assertEqual(files, 2)  # evals.json and the nested fixture
            self.assertIn(("a", "ticket", "ABC-1234"), findings)

    def test_empty_input_is_not_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(shape_scan.main([tmp]), 2)


def tool_use(name, **inp):
    return json.dumps({"message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})


class AuditTests(unittest.TestCase):
    def run_audit(self, lines):
        with tempfile.TemporaryDirectory() as tmp:
            tr, root = os.path.join(tmp, "tr"), os.path.join(tmp, "ws")
            os.makedirs(tr)
            os.makedirs(root)
            write(os.path.join(tr, "agent-1.jsonl"), "\n".join(l.replace("@ROOT@", root) for l in lines) + "\n")
            return audit.audit(tr, root)

    def test_clean_run(self):
        r = self.run_audit([tool_use("Write", file_path="@ROOT@/a/work/x.txt", content="x"),
                            tool_use("Bash", command="ls @ROOT@/a/work")])
        self.assertEqual((r["outside"], r["evals_reads"], r["external"]), ([], [], []))

    def test_write_outside_and_evals_read_are_violations(self):
        r = self.run_audit([tool_use("Write", file_path="/tmp/elsewhere.txt", content="x"),
                            tool_use("Read", file_path="/repo/skills/jira/evals/evals.json")])
        self.assertEqual(len(r["outside"]), 1)
        self.assertEqual(len(r["evals_reads"]), 1)

    def test_own_fixture_copy_is_not_an_evals_read(self):
        r = self.run_audit([tool_use("Bash", command="find @ROOT@/a/work/evals/files")])
        self.assertEqual(r["evals_reads"], [])

    def test_external_commands_are_listed_for_review(self):
        r = self.run_audit([tool_use("Bash", command="bb pr merge --help"), tool_use("Bash", command="ls")])
        self.assertEqual(len(r["external"]), 1)

    def test_wrong_directory_is_not_a_clean_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(audit.main([tmp, tmp]), 2)


if __name__ == "__main__":
    unittest.main()
