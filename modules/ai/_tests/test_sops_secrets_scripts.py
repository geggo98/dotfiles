"""End-to-end tests of the scripts of the skill `sops-secrets`, with throwaway age keys and the real sops.

Every child runs in a minimal environment (PATH to the tools, HOME and TMPDIR in a temp tree, git identity, no
SOPS_* variable). Apply runs go through pty.fork(), so /dev/tty exists: the test reads the 4-hex code from the
terminal and types it back, then types the value. Under SOPS_SECRETS_REQUIRE_TOOLS=1 a missing tool or pty FAILS.
A fake sops (`--test-sops-bin`, under the child's TMPDIR) records, per call, only whether the sentinel appeared in
argv, in the environment and on stdin, then runs the real sops. Every output (stdout, stderr, the terminal
transcript) is searched for the sentinel, its base64 and hash prefixes. Expected values come from the design
(references/operations.md exit codes) and from decrypting with the test's own throwaway keys, never from the
scripts' own output.
"""
import json
import os
import pty
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import textwrap
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

from test_sops_secrets_lib import SCRIPTS, SENTINEL, Sandbox, L, leak_forms, need, REQUIRE, sops_yaml, armor_age, PQ, TAGPQ, X25519, ED, rsa, fake

FAKE = textwrap.dedent('''\
    #!{py}
    import json, os, subprocess, sys, time
    S = {sent!r}.encode()
    a = sys.argv[1:]
    sub = a[2] if a[:1] == ["--config"] and len(a) > 2 else (a[0] if a else "?")
    data = b"" if sys.stdin.isatty() else sys.stdin.buffer.read()
    rec = dict(sub=sub, argv=any(S in x.encode() for x in sys.argv), env=any(S in (k + v).encode() for k, v in os.environ.items()), stdin=S in data)
    open({log!r}, "a").write(json.dumps(rec) + "\\n")
    cfg = json.load(open({cfg!r}))
    time.sleep(cfg.get("sleep", {{}}).get(sub, 0))
    if sub in cfg.get("fail", []):
        sys.stderr.write("[SOPS] ERRO " + S.decode() + "\\n"); sys.exit(1)
    if sub in cfg.get("swap", []):
        data = b'"other-value"'
    p = subprocess.run([{real!r}] + a, input=data, capture_output=True)
    if sub in cfg.get("extra", {{}}) and p.returncode == 0:  # a second, unwanted change after the wanted one
        subprocess.run([{real!r}] + a[:-1] + [cfg["extra"][sub]], capture_output=True, stdin=subprocess.DEVNULL)
    sys.stdout.buffer.write(p.stdout); sys.stderr.buffer.write(p.stderr)
    sys.exit(p.returncode)
''')
CODE = re.compile(r"Type ([0-9a-f]{4}) to confirm")


class Base(unittest.TestCase):
    def setUp(self):
        need("sops", "age-keygen", "git")
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        self.log, self.fakecfg = self.sb.tdir / "fake.log", self.sb.tdir / "fake.json"
        self.fakecfg.write_text("{}")
        self.fk = self.sb.tdir / "sops"
        self.fk.write_text(FAKE.format(py=sys.executable, sent=SENTINEL, log=str(self.log), cfg=str(self.fakecfg), real=shutil.which("sops", path=self.sb.env()["PATH"])))
        self.fk.chmod(0o755)

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def clean(self, *outs):
        for n, out in enumerate(outs):
            for f in leak_forms():
                self.assertNotIn(f, out, f"a secret form appeared in output channel {n}")

    def script(self, name, *args, stdin=None, **env):
        """Run a script without a controlling terminal (new session); returns CompletedProcess."""
        p = subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True, env=self.sb.env(**env), cwd=self.sb.repo, timeout=240,
                           input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL, start_new_session=True)
        self.clean(p.stdout, p.stderr)
        return p

    def plan(self, op, *args, **env):
        return self.script("sops-plan.py", op, "--test-sops-bin", str(self.fk), *args, **env)

    def apply(self, name, *args, **kw):
        rc, out = self.pty(name, "--test-sops-bin", str(self.fk), *args, "--apply", **kw)
        self.clean(out)
        return rc, out

    def pty(self, name, *args, value=None, again=None, code=None, stdin_file=None, until=None, env=None, shell=None, cwd=None):
        """Run a script under a pseudo-terminal; type the confirmation code and the value. Returns (rc, transcript).

        With `shell`, run that command line through /bin/sh -c instead (name and args are ignored); `cwd` replaces the repo as start directory."""
        try:
            pid, fd = pty.fork()
        except OSError:
            if REQUIRE:
                raise
            raise unittest.SkipTest("no pty")
        argv = ["/bin/sh", "-c", shell] if shell else [sys.executable, str(SCRIPTS / name), *args]
        if pid == 0:
            try:
                os.chdir(cwd or self.sb.repo)
                if stdin_file:
                    os.dup2(os.open(stdin_file, os.O_RDONLY), 0)
                os.execve(argv[0] if shell else sys.executable, argv, self.sb.env(**(env or {})))
            finally:
                os._exit(127)
        out, sent, sig_sent = b"", {"code": 0, "value": 0, "again": 0}, False
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            if until and not sig_sent and until():
                os.killpg(pid, signal.SIGINT)
                sig_sent = True
            if not select.select([fd], [], [], 0.2)[0]:
                continue
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
            for key, rx in (("code", CODE), ("value", re.compile(r"Value \(no echo\): ")), ("again", re.compile("Again: "))):
                text = out.decode("utf-8", "replace")
                while sent[key] < len(rx.findall(text)):
                    if key == "code":
                        real = rx.findall(text)[sent[key]]
                        reply = code or real
                    else:
                        reply = again if key == "again" and again is not None else value
                    os.write(fd, (reply or "").encode() + b"\n")
                    sent[key] += 1
        else:
            os.kill(pid, signal.SIGKILL)
            raise AssertionError("pty run timed out")
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), out.decode("utf-8", "replace")

    def pq_setup(self, n=1):
        self.k = [self.sb.keygen(pq=True) for _ in range(n)]
        self.sb.config([[self.k[0]]])
        return self.k


class PlanTests(Base):
    """Plan mode through sops-plan.py: no decryption, no write, exit codes of the design."""

    def setUp(self):
        super().setUp()
        self.pq_setup(2)
        self.cl = self.sb.keygen()
        self.a = self.sb.encrypt("s/a.enc.yaml", {"db": {"pw": "old"}})
        self.before = self.a.read_bytes()

    def test_add_secret_plan_prints_the_apply_command_and_only_probes(self):
        p = self.plan("add-secret", "s/a.enc.yaml", "db/new")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("TEST SOPS BINARY", p.stdout)
        self.assertRegex(p.stdout, r"uv run --frozen \S+sops-add-secret\.py s/a\.enc\.yaml db/new --apply")
        self.assertIn("pbpaste | uv run", p.stdout)
        self.assertNotIn("--test-sops-bin", p.stdout.split("Apply", 1)[1])
        self.assertEqual({c["sub"] for c in self.calls()} - {"--version"}, set())
        j = json.loads(self.plan("add-secret", "s/a.enc.yaml", "db/new", "--json").stdout)
        self.assertEqual((j["schema"], j["exit"], j["key_path"]), (1, 0, "db/new"))
        self.assertIn("sops-add-secret.py", j["apply_command"])
        self.assertEqual(self.a.read_bytes(), self.before)

    def test_plan_entry_has_no_apply_option(self):
        self.assertEqual(self.plan("add-secret", "s/a.enc.yaml", "db/new", "--apply").returncode, 2)
        self.assertEqual(self.script("sops-plan.py", "nonsense").returncode, 2)

    def test_add_secret_refusals_and_overrides(self):
        for args, rc, text in ((("s/a.enc.yaml", "db/pw"), 4, "key path exists"), (("s/a.enc.yaml", "db"), 2, "collides"), (("s/a.enc.yaml", "a/0"), 2, "list indices"),
                               (("s/nope.enc.yaml", "x"), 2, "not found")):
            p = self.plan("add-secret", *args)
            self.assertEqual(p.returncode, rc, args)
            self.assertIn(text, p.stdout + p.stderr)
        self.assertIn("OVERRIDE by request: --replace", self.plan("add-secret", "s/a.enc.yaml", "db/pw", "--replace").stdout)
        self.sb.config([[self.cl]])
        weak = self.sb.encrypt("s/w.enc.yaml", {"k": "v"})
        self.assertEqual(weak.name, "w.enc.yaml")
        p = self.plan("add-secret", "s/w.enc.yaml", "db/new")
        self.assertEqual(p.returncode, 4)
        self.assertIn("weakest", p.stdout)
        p = self.plan("add-secret", "s/w.enc.yaml", "db/new", "--accept-weak-file")
        self.assertEqual(p.returncode, 0)
        self.assertIn("OVERRIDE by request: --accept-weak-file", p.stdout)

    def test_rotate_hint_is_a_runnable_command_from_the_repo_root(self):
        # Source: sops CLI facts: `--config` is a global flag before the subcommand; the rule lookup needs the repo root.
        # Coverage: the refusal text of add-secret (weak file).
        self.sb.config([[self.cl]])
        self.sb.encrypt("s/w.enc.yaml", {"k": "v"})
        p = self.plan("add-secret", "s/w.enc.yaml", "db/new")
        root = self.sb.repo.resolve()
        want = f"cd {root} && sops --config {root}/.sops.yaml rotate -i s/w.enc.yaml"
        self.assertIn(want, p.stdout + p.stderr)
        self.assertNotIn("run `sops rotate -i`", p.stdout + p.stderr)

    def test_plain_key_gate_needs_a_clearance_row_dated_today(self):
        short = L.classify_recipient_string(self.k[0]).short()

        def records(row_date):
            f = self.sb.repo / "rec.md"
            f.write_text(f"<!-- sops-plain-keys:begin -->\n| Recipient | Where | Key file |\n|---|---|---|\n| {short} | host | /k |\n<!-- sops-plain-keys:end -->\n"
                         f"<!-- sops-clearance:begin -->\n| File | Key path | Cleared on | Note |\n|---|---|---|---|\n| s/a.enc.yaml | db/new | {row_date} | n |\n<!-- sops-clearance:end -->\n")
            return str(f)
        p = self.plan("add-secret", "s/a.enc.yaml", "db/new", "--records", records(date.today() - timedelta(days=1)))
        self.assertEqual(p.returncode, 4)
        self.assertIn("no clearance row", p.stdout)
        p = self.plan("add-secret", "s/a.enc.yaml", "db/new", "--records", records(date.today().isoformat()))
        self.assertEqual(p.returncode, 0)
        self.assertIn("dated today: found", p.stdout)
        self.assertIn("plain-key record found; plain-key gate inactive", self.plan("add-secret", "s/a.enc.yaml", "db/new").stdout)

    def test_data_key_exposed_blocks_a_new_value_until_rotated(self):
        sb = self.sb
        sb.config([[self.cl]])
        sb.encrypt("s/h.enc.yaml", {"a": "1"})
        sb.commit("classical")
        sb.config([[self.k[1]]])
        sb.sops("updatekeys", "-y", "s/h.enc.yaml")
        sb.commit("pq recipients only")
        p = self.plan("add-secret", "s/h.enc.yaml", "b")
        self.assertEqual(p.returncode, 4)
        self.assertIn("data key exposed", p.stdout)
        self.assertEqual(self.plan("add-secret", "s/h.enc.yaml", "b", "--json").returncode, 4)
        sb.sops("rotate", "-i", "s/h.enc.yaml")  # uncommitted: the plan judges the file on disk
        p = self.plan("add-secret", "s/h.enc.yaml", "b")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("not exposed", p.stdout)

    def test_add_recipient_refuses_classical_unknown_and_private_keys(self):
        for rec, rc in ((self.cl, 4), ("age1garbage", 4), (ED, 4), (rsa(4096), 4)):
            p = self.plan("add-recipient", "--recipient", rec)
            self.assertEqual(p.returncode, rc, rec[:12])
            self.assertIn("refused", p.stderr)
        secret = [ln for ln in (self.sb.tmp / "key1.txt").read_text().splitlines() if ln.startswith("AGE-SECRET")][0]
        keyfile = self.sb.tmp / "only-secret.txt"
        keyfile.write_text(secret + "\n")
        p = self.plan("add-recipient", "--recipient-file", str(keyfile))
        self.assertEqual(p.returncode, 2)
        self.assertNotIn(secret, p.stdout + p.stderr)
        p = self.plan("add-recipient", "--recipient", self.cl, "--allow-classical", "user asked: colleague test")
        self.assertIn('OVERRIDE by request: --allow-classical "user asked: colleague test"', p.stdout)
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_add_recipient_plan_config_change_drift_and_clean_case(self):
        p = self.plan("add-recipient", "--recipient", self.k[1])
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("CONFIG CHANGE NEEDED", p.stdout)
        self.assertIn("probe ok", p.stdout)
        self.sb.config([[self.k[0], self.k[1]]])
        p = self.plan("add-recipient", "--recipient", self.k[1])
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("+++ ", p.stdout)
        root = self.sb.repo.resolve()
        self.assertIn(f"run `cd {root} && sops --config {root}/.sops.yaml rotate -i s/a.enc.yaml` afterwards", p.stdout)
        self.assertNotIn("run `sops rotate -i`", p.stdout)
        self.assertNotIn(self.k[1], p.stdout.split("Apply")[0])  # the report shows short forms only
        k3 = self.sb.keygen(pq=True)  # the file has a recipient the rule lacks: updatekeys would drop it
        self.sb.config([[self.k[0], k3]])
        self.sb.encrypt("s/d.enc.yaml", {"x": "1"})
        self.sb.config([[self.k[0], self.k[1]]])
        p = self.plan("add-recipient", "--recipient", self.k[1], "--file", "s/d.enc.yaml")
        self.assertEqual(p.returncode, 4)
        self.assertIn("DRIFT", p.stdout)
        self.assertEqual(self.plan("add-recipient", "--recipient", self.k[1], "--file", "s/d.enc.yaml", "--accept-drift").returncode, 0)

    def test_new_file_plan(self):
        self.assertEqual(self.plan("new-file", "s/n.enc.yaml").returncode, 0)
        for args, rc in ((("s/a.enc.yaml",), 4), (("s/n.txt",), 2), (("nodir/n.enc.yaml",), 2), (("s/n.enc.yaml", "--format", "json"), 2)):
            self.assertEqual(self.plan("new-file", *args).returncode, rc, args)
        self.sb.config([[self.cl]])
        self.assertEqual(self.plan("new-file", "s/n.enc.yaml").returncode, 4)
        self.assertEqual(self.plan("new-file", "s/n.enc.yaml", "--accept-weak-file").returncode, 0)

    def test_move_plan_new_readers_and_comparisons(self):
        sb = self.sb
        sb.config([[self.k[0]]], extra_rules=f"  - path_regex: ^s/wide\\.enc\\.yaml$\n    age: {self.k[0]},{self.k[1]}\n")
        sb.encrypt("s/wide.enc.yaml", {"x": "1"})
        p = self.plan("move", "s/a.enc.yaml", "db/pw", "s/wide.enc.yaml", "n/m")
        self.assertEqual(p.returncode, 4)
        self.assertIn("New readers", p.stdout)
        p = self.plan("move", "s/a.enc.yaml", "db/pw", "s/wide.enc.yaml", "n/m", "--accept-new-recipients")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("OVERRIDE by request: --accept-new-recipients", p.stdout)
        self.assertEqual(self.plan("move", "s/a.enc.yaml", "db/pw", "s/a.enc.yaml").returncode, 2)
        self.assertEqual(self.plan("move", "s/a.enc.yaml", "nope", "s/wide.enc.yaml").returncode, 2)
        sb.config([[self.cl]])
        sb.encrypt("s/weak.enc.yaml", {"x": "1"})
        p = self.plan("move", "s/a.enc.yaml", "db/pw", "s/weak.enc.yaml", "--accept-new-recipients")
        self.assertEqual(p.returncode, 4)
        self.assertIn("weaker", p.stdout)

    def test_test_binary_flag_only_under_the_temp_dir(self):
        p = self.script("sops-plan.py", "new-file", "s/n.enc.yaml", "--test-sops-bin", "/usr/bin/true")
        self.assertEqual(p.returncode, 2)
        self.assertIn("temp", p.stderr)


class ApplyTests(Base):
    def setUp(self):
        super().setUp()
        self.pq_setup(2)
        self.a = self.sb.encrypt("s/a.enc.yaml", {"db": {"pw": "old"}})

    def assert_channels_clean(self, stdin_for=()):
        for c in self.calls():
            self.assertFalse(c["argv"] or c["env"], f"sentinel reached argv or env of sops {c['sub']}")
            self.assertEqual(c["stdin"], c["sub"] in stdin_for, f"stdin channel of sops {c['sub']}")

    def test_add_secret_apply_through_the_terminal_prompt(self):
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/new", value=SENTINEL)
        self.assertEqual(rc, 0, out[-300:])
        self.assertIn("verified: equal", out)
        self.assertEqual(self.sb.decrypt("s/a.enc.yaml"), {"db": {"pw": "old", "new": SENTINEL}})
        self.assert_channels_clean(stdin_for=("set",))
        self.assertIn("set", [c["sub"] for c in self.calls()])
        self.assertEqual(list((self.sb.tdir / "sops-secrets/backups").iterdir()), [])  # removed after success

    def test_apply_refuses_inside_a_coding_agent_even_with_its_own_pty(self):
        # Source: finding "agent without terminal applies via its own pty" (scripts-security, 2026-12-06). Coverage: refuse_agent_environment in tty_open.
        before = self.a.read_bytes()
        for marker in L.AGENT_ENV_MARKERS:
            rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/agent", value=SENTINEL, env={marker: "1"})
            self.assertNotEqual(rc, 0, marker)
            self.assertIn("not inside a coding agent", out, marker)
            self.assertNotIn(SENTINEL, out)
        self.assertEqual(self.a.read_bytes(), before)

    def test_add_secret_apply_from_stdin_with_chomp_and_planted_python_path(self):
        planted = self.sb.tmp / "plant"
        planted.mkdir()
        marker = self.sb.tmp / "marker"
        (planted / "json.py").write_text(f"open({str(marker)!r}, 'w').write('x')\n")
        subprocess.run([sys.executable, "-c", "import json"], env={"PYTHONPATH": str(planted)}, capture_output=True)
        self.assertTrue(marker.exists(), "control: the planted module must run without the guard")
        marker.unlink()
        vf = self.sb.tmp / "val"
        vf.write_text(SENTINEL + "\n")
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/in", "--stdin", "--chomp", stdin_file=str(vf), env={"PYTHONPATH": str(planted)})
        self.assertEqual(rc, 0, out[-300:])
        self.assertFalse(marker.exists(), "the planted json.py ran: the interpreter guard failed")
        self.assertEqual(self.sb.decrypt("s/a.enc.yaml")["db"]["in"], SENTINEL)
        self.assert_channels_clean(stdin_for=("set",))

    def test_sops_error_text_with_the_value_is_withheld_and_the_file_survives(self):  # canary: sops echoing the value in an error
        before = self.a.read_bytes()
        self.fakecfg.write_text(json.dumps({"fail": ["set"]}))
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/new", value=SENTINEL)
        self.assertEqual(rc, 1)
        self.assertIn("withheld", out)
        self.assertEqual(self.a.read_bytes(), before)
        self.assertTrue(list((self.sb.tdir / "sops-secrets/backups").iterdir()), "a failed run keeps its backup directory")

    def test_a_stored_value_that_differs_is_restored_with_exit_5(self):
        before = self.a.read_bytes()
        self.fakecfg.write_text(json.dumps({"swap": ["set"]}))
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/new", value=SENTINEL)
        self.assertEqual(rc, 5)
        self.assertIn("file restored", out)
        self.assertEqual(self.a.read_bytes(), before)

    def test_audit_and_plan_ignore_a_planted_module_too(self):
        planted = self.sb.tmp / "plant"
        planted.mkdir()
        (planted / "argparse.py").write_text(f"open({str(self.sb.tmp / 'm2')!r}, 'w').write('x')\n")
        self.script("sops-audit.py", "--no-gpg", PYTHONPATH=str(planted))
        self.plan("new-file", "s/n.enc.yaml", PYTHONPATH=str(planted))
        self.assertFalse((self.sb.tmp / "m2").exists())

    def test_no_terminal_means_exit_3_before_any_sops_call(self):
        for args in (("s/a.enc.yaml", "db/new", "--apply", "--json"), ("s/a.enc.yaml", "db/new", "--apply", "--stdin", "--json")):
            p = self.script("sops-add-secret.py", "--test-sops-bin", str(self.fk), *args)
            self.assertEqual(p.returncode, 3, args)
            self.assertIn("channel", p.stderr)
        for name, args in (("sops-new-file.py", ("s/n.enc.yaml",)), ("sops-move-secret.py", ("s/a.enc.yaml", "db/pw", "s/a.enc.yaml")), ("sops-add-recipient.py", ("--recipient", self.k[1]))):
            self.assertEqual(self.script(name, "--test-sops-bin", str(self.fk), *args, "--apply", "--json").returncode, 3, name)
        self.assertEqual(self.calls(), [])

    def test_wrong_code_and_mismatching_entries_change_nothing(self):
        before = self.a.read_bytes()
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/new", value=SENTINEL, code="zzzz")
        self.assertEqual(rc, 4)
        self.assertIn("not confirmed", out)
        rc, out = self.apply("sops-add-secret.py", "s/a.enc.yaml", "db/new", value=SENTINEL, again=SENTINEL + "x")
        self.assertEqual(rc, 3)
        self.assertEqual(self.a.read_bytes(), before)
        self.assertNotIn("set", [c["sub"] for c in self.calls()])

    def test_transcript_check_can_fail(self):
        """Control: a program that leaves the terminal echo on shows the typed value in the transcript, and leak_forms finds it."""
        echo = self.sb.tmp / "echo.py"
        echo.write_text("import sys\nsys.stdout.write('Value (no echo): '); sys.stdout.flush()\ninput()\n")
        rc, out = self._echo_run(echo)
        self.assertTrue(any(f in out for f in leak_forms()))

    def _echo_run(self, path):
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(sys.executable, [sys.executable, str(path)])
        out = b""
        while b"Value" not in out:
            out += os.read(fd, 100)
        os.write(fd, SENTINEL.encode() + b"\n")
        try:
            while chunk := os.read(fd, 1000):
                out += chunk
        except OSError:
            pass
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), out.decode()

    def test_new_file_apply_cleans_leftovers_and_never_overwrites(self):
        (self.sb.repo / "s/.n.enc.yaml.tmp.1").write_text("old")
        rc, out = self.apply("sops-new-file.py", "s/n.enc.yaml")
        self.assertEqual(rc, 0, out[-300:])
        self.assertIn("1 leftover temp file(s) cleaned", out)
        n = self.sb.repo / "s/n.enc.yaml"
        doc = L.parse_sops_file(n)
        self.assertEqual([r.ident for g in doc.meta.groups for r in g.recipients], [self.k[0]])
        self.assertEqual(doc.keypaths(), [])
        self.assertEqual(n.stat().st_mode & 0o077, 0)
        self.assertEqual(sorted(p.name for p in (self.sb.repo / "s").iterdir()), ["a.enc.yaml", "n.enc.yaml"])
        self.assertEqual(self.apply("sops-new-file.py", "s/n.enc.yaml")[0], 4)

    def test_move_nested_key_keeps_empty_parent_and_resumes(self):
        sb = self.sb
        sb.encrypt("s/src.enc.yaml", {"x": {"y": {"z": SENTINEL}}, "k": "1"})
        sb.encrypt("s/dst.enc.yaml", {"d": "2"})
        rc, out = self.apply("sops-move-secret.py", "s/src.enc.yaml", "x/y/z", "s/dst.enc.yaml", "n/m", "--copy")
        self.assertEqual(rc, 0, out[-300:])
        self.assertIn("SRC kept (copy)", out)
        rc, out = self.apply("sops-move-secret.py", "s/src.enc.yaml", "x/y/z", "s/dst.enc.yaml", "n/m")
        self.assertEqual(rc, 0, out[-300:])
        self.assertIn("SKIP", out)  # DST already held an equal value: resume after a partial run
        self.assertEqual(sb.decrypt("s/src.enc.yaml"), {"x": {"y": {}}, "k": "1"})
        self.assertEqual(sb.decrypt("s/dst.enc.yaml"), {"d": "2", "n": {"m": SENTINEL}})
        self.assert_channels_clean(stdin_for=("set",))
        p = self.plan("move", "s/src.enc.yaml", "x/y/z", "s/dst.enc.yaml", "n/m")
        self.assertEqual(p.returncode, 0)
        self.assertIn("Already moved", p.stdout)
        self.assertEqual(self.apply("sops-move-secret.py", "s/src.enc.yaml", "x/y/z", "s/dst.enc.yaml", "n/m")[0], 0)

    def test_move_restores_the_source_when_unset_changed_more_than_the_key(self):
        sb = self.sb
        orig = {"x": {"y": {"z": SENTINEL}}, "k": "1"}
        sb.encrypt("s/src.enc.yaml", orig)
        sb.encrypt("s/dst.enc.yaml", {"d": "2"})
        self.fakecfg.write_text(json.dumps({"extra": {"unset": '["k"]'}}))
        rc, out = self.apply("sops-move-secret.py", "s/src.enc.yaml", "x/y/z", "s/dst.enc.yaml", "n/m")
        self.assertEqual(rc, 5, out[-300:])
        self.assertEqual(sb.decrypt("s/src.enc.yaml"), orig)

    def test_move_into_a_wider_file_is_refused_in_apply_without_a_prompt(self):
        sb = self.sb
        sb.config([[self.k[0]]], extra_rules=f"  - path_regex: ^s/wide\\.enc\\.yaml$\n    age: {self.k[0]},{self.k[1]}\n")
        sb.encrypt("s/wide.enc.yaml", {"x": "1"})
        rc, out = self.apply("sops-move-secret.py", "s/a.enc.yaml", "db/pw", "s/wide.enc.yaml", "n")
        self.assertEqual(rc, 4)
        self.assertNotIn("to confirm", out)
        self.assertEqual(sb.decrypt("s/a.enc.yaml"), {"db": {"pw": "old"}})

    def test_add_recipient_apply_refuses_until_the_config_lists_it(self):
        before = self.a.read_bytes()
        rc, out = self.apply("sops-add-recipient.py", "--recipient", self.k[1])
        self.assertEqual(rc, 4)
        self.assertEqual(self.a.read_bytes(), before)

    def printed(self, op, *args):
        """The apply command a plan prints, run as the user would run it. `uv run --frozen` becomes this interpreter,
        because the sandbox has no uv; everything else (the cd, the paths, the flags) stays as printed."""
        j = json.loads(self.plan(op, *args, "--json").stdout)
        cmd = j["apply_command"]
        self.assertTrue(cmd.startswith(f"cd {self.sb.repo.resolve()} && "), cmd)
        self.assertEqual(cmd.count("uv run --frozen "), 1, cmd)
        return cmd.replace("uv run --frozen ", shlex.quote(sys.executable) + " ", 1)

    def test_printed_apply_commands_run_from_a_new_terminal_in_home(self):
        # Source: finding "the --apply commands that the plans print do not run as written" (review, 2026-12-07):
        # SKILL.md tells the user to run the printed line in a new terminal window, which starts in $HOME.
        # Coverage: the cd prefix of sopslib.apply_command, and the --config that sops-add-recipient.py adds.
        sb, other = self.sb, self.sb.tmp / "other"
        other.mkdir()
        (other / ".sops.yaml").write_text("creation_rules: []\n")  # a different repository the window might start in
        rc, out = self.pty("", shell=self.printed("add-secret", "s/a.enc.yaml", "db/new"), value=SENTINEL, cwd=sb.home)
        self.clean(out)
        self.assertEqual(rc, 0, out[-300:])
        self.assertEqual(sb.decrypt("s/a.enc.yaml"), {"db": {"pw": "old", "new": SENTINEL}})
        sb.config([[self.k[0], self.k[1]]])
        cmd = self.printed("add-recipient", "--recipient", self.k[1], "--no-probe")
        self.assertIn(f"--config {sb.repo.resolve()}/.sops.yaml", cmd)
        rc, out = self.pty("", shell=cmd, cwd=other)
        self.clean(out)
        self.assertEqual(rc, 0, out[-400:])
        self.assertIn(f"repository: {sb.repo.resolve()}", out)
        self.assertIn(self.k[1], [r.ident for g in L.parse_sops_file(sb.repo / "s/a.enc.yaml").meta.groups for r in g.recipients])
        sb.encrypt("s/b.enc.yaml", {"x": "1"})
        for op, args in (("new-file", ("s/n.enc.yaml",)), ("move", ("s/a.enc.yaml", "db/new", "s/b.enc.yaml", "db/moved"))):
            p = self.plan(op, *args, "--json")
            self.assertEqual(p.returncode, 0, (op, p.stdout, p.stderr))
            cmd = json.loads(p.stdout)["apply_command"]
            self.assertTrue(cmd.startswith(f"cd {sb.repo.resolve()} && "), (op, cmd))

    def test_add_recipient_apply_with_and_without_rotate(self):
        sb = self.sb
        sb.encrypt("s/b.enc.yaml", {"x": "1"})
        sb.config([[self.k[0], self.k[1]]])
        rc, out = self.apply("sops-add-recipient.py", "--recipient", self.k[1], "--no-probe")
        self.assertEqual(rc, 0, out[-400:])
        root = self.sb.repo.resolve()
        self.assertIn("Data key unchanged: run these before any new value goes in", out)
        for f in ("s/a.enc.yaml", "s/b.enc.yaml"):
            self.assertIn(f"  cd {root} && sops --config {root}/.sops.yaml rotate -i {f}", out)
        for f in ("s/a.enc.yaml", "s/b.enc.yaml"):
            self.assertIn(self.k[1], [r.ident for g in L.parse_sops_file(sb.repo / f).meta.groups for r in g.recipients])
        k3 = sb.keygen(pq=True)
        sb.config([[self.k[0], self.k[1], k3]])
        before = L.parse_sops_file(sb.repo / "s/a.enc.yaml")
        rc, out = self.apply("sops-add-recipient.py", "--recipient", k3, "--rotate")
        self.assertEqual(rc, 0, out[-400:])
        self.assertIn("data key rotated", out)
        self.assertEqual(L.boundary_state(before, L.parse_sops_file(sb.repo / "s/a.enc.yaml")), L.KeyState.ROTATED)
        self.assertEqual(sb.decrypt("s/a.enc.yaml"), {"db": {"pw": "old"}})

    def test_sigint_between_files_keeps_the_backup_and_exits_130(self):
        sb = self.sb
        sb.encrypt("s/b.enc.yaml", {"x": "1"})
        sb.config([[self.k[0], self.k[1]]])
        self.fakecfg.write_text(json.dumps({"sleep": {"updatekeys": 3}}))
        rc, out = self.apply("sops-add-recipient.py", "--recipient", self.k[1], "--no-probe",
                             until=lambda: any(c["sub"] == "updatekeys" for c in self.calls()))
        self.assertEqual(rc, 130, out[-400:])
        runs = list((sb.tdir / "sops-secrets/backups").iterdir())
        self.assertEqual(len(runs), 1)
        self.assertTrue((runs[0] / "RECOVERY.txt").is_file())
        self.assertIn("cp -p --", out)
        have = [self.k[1] in [r.ident for g in L.parse_sops_file(sb.repo / f).meta.groups for r in g.recipients] for f in ("s/a.enc.yaml", "s/b.enc.yaml")]
        self.assertEqual(sorted(have), [False, True])  # the second file was not started
        self.assertEqual(sb.decrypt("s/a.enc.yaml"), {"db": {"pw": "old"}})


def synthetic_repo(sb):
    """sops-looking files with every recipient class; no real encryption needed for the audit."""
    ok = "c: ENC[AES256_GCM,data:AA==,iv:BB==,tag:CC==,type:str]"
    files = {
        "pq": [(PQ, ["mlkem768x25519"])], "tagpq": [(TAGPQ, ["mlkem768p256tagv2"])], "mixed": [(PQ, ["mlkem768x25519"]), (X25519, ["X25519"])],
        "x25519": [(X25519, ["X25519"])], "ed": [(ED, ["ssh-ed25519"])], "rsa4096": [(rsa(4096), ["ssh-rsa"])], "rsa3072": [(rsa(3072), ["ssh-rsa"])],
        "plug": [(fake("age1foo", 20), ["foo"])], "stanza": [(PQ, ["X25519"])],
    }
    for name, recips in files.items():
        (sb.repo / f"{name}.enc.yaml").write_text(sops_yaml(recips, extra_leaf=ok))
    (sb.repo / "plain.enc.yaml").write_text(sops_yaml([(PQ, ["mlkem768x25519"])]))
    return list(files) + ["plain"]


class AuditTests(Base):
    def audit(self, *args, **kw):
        return self.script("sops-audit.py", "--no-gpg", *args, **kw)

    def test_classification_table_and_weakest_link(self):
        synthetic_repo(self.sb)
        p = self.audit("--json-full")
        self.assertEqual(p.returncode, 1)
        got = {f["file"].split(".")[0]: (f["tier"], sorted(f["flags"])) for f in json.loads(p.stdout)["files"]}
        want = {"pq": ("pq-hybrid", []), "tagpq": ("pq-hybrid", []), "mixed": ("weak", ["mixed"]), "x25519": ("weak", []), "ed": ("weak", []),
                "rsa4096": ("interim", []), "rsa3072": ("weak", []), "plug": ("unknown", []), "stanza": ("unknown", []), "plain": ("pq-hybrid", ["plaintext-leaves"])}
        self.assertEqual(got, want)
        self.assertNotIn("ENC[", p.stdout)
        text = self.audit().stdout
        self.assertNotIn("ENC[", text)
        self.assertNotIn(PQ, text)
        self.assertIn("mixed.enc.yaml  weak [mixed]", text)

    def test_summary_json_has_no_names_and_zero_files_is_a_failure(self):
        synthetic_repo(self.sb)
        p = self.audit("--json")
        out = json.loads(p.stdout)
        self.assertEqual((p.returncode, out["files_seen"], out["exit"]), (1, 10, 1))
        self.assertNotIn("enc.yaml", p.stdout)
        empty = Sandbox()
        self.addCleanup(empty.cleanup)
        self.sb = empty
        p = self.audit("--repo", str(empty.repo))
        self.assertEqual(p.returncode, 1)
        self.assertIn("0 sops files seen", p.stdout)

    def test_clean_repo_exits_zero_and_rule_weakness_is_reported(self):
        self.pq_setup(1)
        self.sb.encrypt("s/a.enc.yaml", {"k": "v"})
        self.sb.commit("pq")
        p = self.audit()
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("Result: clean", p.stdout)
        self.sb.config([[self.k[0], self.sb.keygen()]])
        p = self.audit()
        self.assertEqual(p.returncode, 1)
        self.assertRegex(p.stdout, r"#0 .*weak \[mixed\]")
        self.assertIn("drift", p.stdout)

    def test_pq_group_behind_a_classical_group_passes_without_mixed(self):
        # Source of the expected value: references/recipient-classes.md section 4, Example 2 (groups [R1] and [PQ],
        # threshold 2: the attacker needs the PQ group, so the file is pq-hybrid) and SKILL.md "Only `pq-hybrid`
        # without a flag passes". Regression test for the audit flagging this layout `mixed` (consistency review 2026-12-06).
        sb = self.sb
        kcl, kpq = sb.keygen(), sb.keygen(pq=True)
        sb.config([[kcl], [kpq]], threshold=2)
        sb.encrypt("a.enc.yaml", {"k": "v"})
        sb.commit("groups")
        p = self.audit("--json-full")
        self.assertEqual(p.returncode, 0, p.stdout)
        (f,) = json.loads(p.stdout)["files"]
        self.assertEqual((f["tier"], f["flags"]), ("pq-hybrid", []))

    def test_history_walks_remotes_tags_and_the_ledger(self):
        sb = self.sb
        kcl, kpq = sb.keygen(), sb.keygen(pq=True)
        sb.config([[kcl]])
        sb.encrypt("f.enc.yaml", {"a": "1", "b": "2"})
        sb.commit("classical")
        sb.git("init", "-q", "--bare", "-b", "main", str(sb.tmp / "remote.git"))
        sb.git("remote", "add", "origin", str(sb.tmp / "remote.git"))
        sb.git("checkout", "-q", "-b", "side")
        sb.encrypt("g.enc.yaml", {"gk": "1"})
        sb.commit("side")
        sb.git("push", "-q", "origin", "side")
        sb.git("checkout", "-q", "main")
        sb.git("branch", "-q", "-D", "side")
        sb.git("checkout", "-q", "-b", "tagged")
        sb.encrypt("h.enc.yaml", {"hk": "1"})
        sb.commit("tagged")
        sb.git("tag", "t1")
        sb.git("checkout", "-q", "main")
        sb.git("branch", "-q", "-D", "tagged")
        sb.config([[kpq]])
        sb.sops("updatekeys", "-y", "f.enc.yaml")
        c2 = sb.commit("pq recipients only")
        sb.sops("rotate", "-i", "f.enc.yaml")
        c3 = sb.commit("rotated")
        exposed = lambda out: sorted(set(re.findall(r"^  (\S+) :: (\S+) .*?\[(open|rotated)", out, re.M)))
        p = self.audit("--history")
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("HEAD, all remote-tracking refs and all tags", p.stdout)
        self.assertEqual([(f, k) for f, k, _ in exposed(p.stdout)], [("f.enc.yaml", "a"), ("f.enc.yaml", "b"), ("g.enc.yaml", "gk"), ("h.enc.yaml", "hk")])
        self.assertIn("4 total, 4 open", p.stdout)
        only_head = self.audit("--history", "--rev", "HEAD")
        self.assertEqual([k for _, k, _ in exposed(only_head.stdout)], ["a", "b"])
        led = sb.repo / "ledger.md"
        led.write_text(f"<!-- sops-ledger:begin -->\n| File | Key path | Rotated in commit | Date | Note |\n|---|---|---|---|---|\n| f.enc.yaml | a | {c3[:10]} | 2027-01-05 | - |\n"
                       f"| f.enc.yaml | b | {c2[:10]} | 2027-01-05 | - |\n<!-- sops-ledger:end -->\n")
        p = self.audit("--history", "--ledger", str(led))
        self.assertIn("4 total, 3 open, 1 rotated", p.stdout)
        self.assertRegex(p.stdout, r"f\.enc\.yaml :: a .*\[rotated in " + c3[:7])
        self.assertRegex(p.stdout, r"f\.enc\.yaml :: b .*\[open \(ledger commit " + c2[:7] + r": data key still exposed there\)")
        self.assertEqual(p.returncode, 1)

    def test_hygiene_reports_key_files_without_their_content(self):
        kf = self.sb.keyfile
        self.sb.keygen(pq=True)
        p = self.audit("--hygiene")
        self.assertEqual(p.returncode, 1)
        self.assertRegex(p.stdout, r"age-pq-plain .*keys\.txt.*PLAINTEXT KEY ON DISK")
        secret = [ln for ln in kf.read_text().splitlines() if ln.startswith("AGE-SECRET")][0]
        self.assertNotIn(secret[16:], p.stdout + p.stderr)
        self.assertIn("SOPS_AGE_KEY unset", p.stdout)

    def _keys_in_home(self, name, header):
        home = Path(self.sb.env()["HOME"])
        d = home / "Downloads"
        d.mkdir(exist_ok=True)
        (d / name).write_text("# created: x\n" + header + "FAKEFAKEFAKE\n")
        return home

    def test_hygiene_key_path_expands_tilde_and_variables(self):
        # Regression (eval 37.1): a quoted ~ reached abspath() unexpanded and the file was reported absent.
        self._keys_in_home("sops-backup.txt", "AGE-SECRET-KEY-PQ-1")
        for given in ("~/Downloads/sops-backup.txt", "$HOME/Downloads/sops-backup.txt"):
            p = self.audit("--hygiene", "--key-path", given)
            self.assertRegex(p.stdout, r"age-pq-plain .*Downloads/sops-backup\.txt.*PLAINTEXT KEY ON DISK", given)
            self.assertNotIn("FAKEFAKE", p.stdout + p.stderr)
        p = self.audit("--hygiene", "--key-path", "~/Downloads/nope.txt")
        self.assertRegex(p.stdout, r"absent .*Downloads/nope\.txt .*--key-path ~/Downloads/nope\.txt \(expanded\).*HOME=")

    def test_hygiene_classifies_header_lines(self):
        for name, header, cls in (("c.txt", "AGE-SECRET-KEY-1", "age-plain"), ("p.txt", "AGE-SECRET-KEY-PQ-1", "age-pq-plain"),
                                  ("g.txt", "AGE-PLUGIN-SE-1", "age-plugin-handle")):
            self._keys_in_home(name, header)
            p = self.audit("--hygiene", "--key-path", "~/Downloads/" + name)
            self.assertRegex(p.stdout, cls + r" .*" + name.replace(".", r"\."))


if __name__ == "__main__":
    unittest.main()
