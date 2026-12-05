#!/usr/bin/env python3
"""Tests for supercov.py, the offline-by-default wrapper around the Supercov binary.

The real binary is replaced by a fake that prints its argv, the provider variables and the
proxy variables as JSON. The wrapper is instantiated the way modules/supercov.nix does it: the
three `@name@` placeholders are substituted and the shebang points at this interpreter.

The fake is steered by variables in its environment: FAKE_EXIT (exit status), FAKE_KILL (signal
it sends itself), FAKE_MARKER (path prefix: it writes `.ready` with its pid, waits for a signal
and writes the number to `.signal`), FAKE_COUNT (path prefix: it writes `.ready` with its pid,
process group and session, counts every signal the kernel delivers to it, waits half a second
after the first INT, TERM, HUP or QUIT for a second one and writes the counts to `.counts`), FAKE_STDIN (path: it reads one line from its
standard input and writes it there) and FAKE_LOGFILE (it reports the log as it is when the
binary starts).

The usage record has its own variables. FAKE_COPY (JSON list of [source, destination] directories)
is what a real run leaves in `.supercov/`: the fake copies the fixtures there before it does
anything else. FAKE_USAGE_DB (path) makes it report the rows of the database as they are when the
binary starts. FAKE_GATE (path prefix) makes it write `.ready` and wait for a file `go` beside it.
FAKE_HOLD_LOCK (database) and FAKE_HOLD_RELEASE (file) make it start a process that holds the write
lock of the database until the file exists. FAKE_AFTER (JSON list of [operation, path, ...]) is what a
real run, or a hostile repository, leaves besides the copies: `fifo`, `symlink` (target), `sparse`
(size), `text` (content), `replace` (content, new inode), `remove`, `mkdir` and `utime` (nanoseconds).
FAKE_GATE writes its pid to `.ready`. Every report also holds `t`, the fake's start time.
Three more steer what the fake does with a signal. FAKE_SIGNALS (with FAKE_MARKER): `handle` (the
default: write the number to `.signal` and exit with FAKE_SIGNAL_EXIT, default 0), `ignore` (ignore
the four signals, wait FAKE_HOLD seconds and exit with FAKE_HOLD_EXIT) or `default` (the signal ends
it). FAKE_GROUP (path prefix) makes the fake fork a child in its own group: both write every signal
number they get to `.signals` and `.child.signals` and then end.
The fixtures (directory `fixtures/`, made by `fixtures/anonymise.py`, which names the capture and
what it replaced) are trimmed, anonymised snapshots of real Supercov 4.28.0 calls. The numbers in
the usage tests were read from those files by hand. The tests write only below temporary
directories and set XDG_STATE_HOME there, so that the real state directory is never touched.

The case lists of the `Offline` tests that name `runs` (queries, options, ids) and of the
`Online` tests that name the Jev commands are the contract of the allowlists in supercov.py.
Each entry has a reason to exist: removing the matching entry from the wrapper must fail one
of them. On a Supercov version bump, re-read the tables in supercov.py and here.

The `Terminal` tests use a pty, so that the terminal driver itself turns a key into a signal for
the foreground process group. They are skipped where no pty can be opened.
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import select
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

SOURCE = Path(__file__).with_name("supercov.py")
FIXTURES = Path(__file__).with_name("fixtures")
PROVIDER_VARS = ["TYPESAFE_API_KEY", "TYPESAFE_BASE_URL", "TYPESAFE_DEFAULT_MODEL", "OPENROUTER_API_KEY"]
PROXY_VARS = ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"]
NO_PROXY_VARS = ["NO_PROXY", "no_proxy"]
SECRET = "sk-or-test-secret-0123456789"
# The words that read a saved assessment, from `quality --help` and `security --help` of Supercov
# 4.28.0 (read 2026-11-28). `clean` is listed for `quality` only; the binary also knows an unlisted
# `security clean`, which the wrapper does not run (see UNLISTED_SECURITY). Not imported from
# supercov.py: the tests must not follow the tables they check.
READ_ONLY_QUALITY = ("clean", "diff", "file", "gaps", "scope", "show", "snapshots")
READ_ONLY_SECURITY = ("diff", "file", "gaps", "scope", "show", "snapshots")
# Known to the binary, missing from `security --help`; it removes the saved assessments (measured
# 2026-11-28 in a scratch copy: "Removed 22 saved security assessment(s)", no key needed).
UNLISTED_SECURITY = ("clean",)

# Takes the write lock of a database and holds it until a file appears (or for at most the given
# seconds, so that a failed test leaves nothing behind): argv = database, release file, seconds.
# Prints `locked` when it has the lock. A wait for the file, not a sleep: under load a fixed time
# decides nothing about whether the wrapper has reached the lock yet.
HOLDER = """
import os, sqlite3, sys, time
conn = sqlite3.connect(sys.argv[1], isolation_level=None)
conn.execute("BEGIN IMMEDIATE")
print("locked", flush=True)
deadline = time.monotonic() + float(sys.argv[3])
while not os.path.exists(sys.argv[2]) and time.monotonic() < deadline:
    time.sleep(0.02)
"""

# What a real run, or a hostile repository, leaves besides the files a fixture copy brings: one
# operation is [name, path, argument]. The fake runs them (FAKE_AFTER); a test can run them itself.
OPERATIONS = """
def apply_operations(operations):
    for operation, path, *argument in operations:
        if operation == "fifo":
            os.mkfifo(path)
        elif operation == "symlink":
            os.symlink(argument[0], path)
        elif operation == "sparse":
            with open(path, "wb") as stream:
                stream.truncate(argument[0])
        elif operation == "text":
            with open(path, "w") as stream:
                stream.write(argument[0])
        elif operation == "replace":  # a new file under the old name: another inode
            with open(path + ".new", "w") as stream:
                stream.write(argument[0])
            os.replace(path + ".new", path)
        elif operation == "remove":
            os.remove(path)
        elif operation == "mkdir":
            os.makedirs(path, exist_ok=True)
        elif operation == "utime":
            os.utime(path, ns=(argument[0], argument[0]), follow_symlinks=False)
        else:
            raise ValueError(operation)
"""
exec(OPERATIONS)

FAKE_REAL = f"""#!{sys.executable}
import json, os, select, signal, sys, time
def put(path, text):
    # Closed before the next line runs. `open(path, "w").write(text)` leaves the closing to the garbage collector,
    # and a signal that arrives just then makes a handler's sys.exit() raise inside __del__, where it is ignored:
    # the fake then slept on and exited 4 (seen with 14 suites at once, and the test waits for this file).
    with open(path, "w") as stream:
        stream.write(text)
def nap(seconds):
    # In short slices: a signal that comes just before one long sleep begins has run Python's C-level handler, but the
    # Python-level one then waits until the sleep is over (seen with 14 suites at once: the fake did not end on it).
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.02)
keys = {PROVIDER_VARS!r} + {PROXY_VARS!r} + {NO_PROXY_VARS!r} + ["SUPERCOV_JEV"]
seen = {{"argv": sys.argv[1:], "env": {{k: os.environ.get(k) for k in keys}}, "t": time.time()}}
logfile = os.environ.get("FAKE_LOGFILE")
if logfile:
    seen["log_at_start"] = open(logfile).read() if os.path.exists(logfile) else ""
usage_db = os.environ.get("FAKE_USAGE_DB")
if usage_db:
    import sqlite3
    conn = sqlite3.connect("file:" + usage_db + "?mode=ro", uri=True)
    seen["db_at_start"] = [list(row) for row in conn.execute(
        "SELECT status, finished_at, input_tokens, phase, subcommand, snapshot FROM call")]
    seen["files_at_start"] = conn.execute("SELECT count(*) FROM sent_file").fetchone()[0]
    conn.close()
# FAKE_COPY: [[source directory, destination directory], ...]: what a real run leaves in .supercov/.
for source, destination in json.loads(os.environ.get("FAKE_COPY", "[]")):
    for root, _dirs, names in os.walk(source):
        target = os.path.join(destination, os.path.relpath(root, source))
        os.makedirs(target, exist_ok=True)
        for name in names:
            with open(os.path.join(root, name), "rb") as stream:
                data = stream.read()
            with open(os.path.join(target, name), "wb") as stream:
                stream.write(data)
{OPERATIONS}
apply_operations(json.loads(os.environ.get("FAKE_AFTER", "[]")))
hold = os.environ.get("FAKE_HOLD_LOCK")  # a database to lock from now on, until the file FAKE_HOLD_RELEASE exists
if hold:
    import subprocess
    holder = subprocess.Popen([sys.executable, "-c", {HOLDER!r}, hold, os.environ["FAKE_HOLD_RELEASE"], "30"],
                              stdout=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    holder.stdout.readline()
print(json.dumps(seen), flush=True)
gate = os.environ.get("FAKE_GATE")  # path prefix: say `.ready`, then wait for a file `go` beside it
if gate:
    put(gate + ".ready", json.dumps({{"pid": os.getpid()}}))
    deadline = time.monotonic() + 30
    while not os.path.exists(os.path.join(os.path.dirname(gate), "go")) and time.monotonic() < deadline:
        time.sleep(0.01)
SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)
marker = os.environ.get("FAKE_MARKER")
if marker:
    def got(number, _frame):
        open(marker + ".signal", "w").write(str(int(number)))
        sys.exit(int(os.environ.get("FAKE_SIGNAL_EXIT", "0")))
    how = os.environ.get("FAKE_SIGNALS", "handle")
    for number in SIGNALS:
        signal.signal(number, signal.SIG_IGN if how == "ignore" else signal.SIG_DFL if how == "default" else got)
    put(marker + ".ready", json.dumps({{"pid": os.getpid()}}))
    nap(float(os.environ.get("FAKE_HOLD", "30")))
    sys.exit(int(os.environ.get("FAKE_HOLD_EXIT", "4")))
group = os.environ.get("FAKE_GROUP")  # path prefix: a binary with a child, both counting the signals they get
if group:
    child = os.fork()
    if child == 0:
        def child_got(number, _frame):
            with open(group + ".child.signals", "a") as stream:
                stream.write(str(int(number)) + "\\n")
            os._exit(0)
        for number in SIGNALS:
            signal.signal(number, child_got)
        put(group + ".child.ready", "x")
        nap(30)
        os._exit(7)
    def parent_got(number, _frame):
        with open(group + ".signals", "a") as stream:
            stream.write(str(int(number)) + "\\n")
    for number in SIGNALS:
        signal.signal(number, parent_got)
    deadline = time.monotonic() + 20
    while not os.path.exists(group + ".child.ready") and time.monotonic() < deadline:
        time.sleep(0.01)
    put(group + ".ready", json.dumps({{"pid": os.getpid(), "child": child}}))
    deadline = time.monotonic() + 10  # the child ends on its own signal; a signal that never reaches it is not waited for for ever
    while os.waitpid(child, os.WNOHANG) == (0, 0) and time.monotonic() < deadline:
        time.sleep(0.01)
    try:
        os.kill(child, signal.SIGKILL)
    except OSError:
        pass
    sys.exit(0)
count = os.environ.get("FAKE_COUNT")
if count:
    # One byte per signal the kernel delivers, written by Python's C-level handler. Counting in a
    # Python handler would merge two deliveries that arrive before it runs.
    reader, writer = os.pipe()
    os.set_blocking(reader, False)
    os.set_blocking(writer, False)
    signal.set_wakeup_fd(writer, warn_on_full_buffer=False)
    for number in SIGNALS + (signal.SIGWINCH, signal.SIGPIPE, signal.SIGCONT):
        signal.signal(number, lambda _number, _frame: None)
    where = {{"pid": os.getpid(), "pgid": os.getpgrp(), "sid": os.getsid(0)}}
    put(count + ".ready", json.dumps(where))
    got = b""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not any(number in got for number in SIGNALS):
        time.sleep(0.01)
        got += os.read(reader, 100) if select.select([reader], [], [], 0)[0] else b""
    time.sleep(0.5)  # a second signal from the same keystroke would arrive within this time
    got += os.read(reader, 100) if select.select([reader], [], [], 0)[0] else b""
    counts = {{}}
    for byte in got:
        counts[str(byte)] = counts.get(str(byte), 0) + 1
    open(count + ".counts", "w").write(json.dumps(counts))
    sys.exit(0)
stdin_file = os.environ.get("FAKE_STDIN")
if stdin_file:
    put(stdin_file + ".ready", json.dumps({{"pid": os.getpid()}}))
    open(stdin_file, "w").write(sys.stdin.readline())
    sys.exit(0)
if os.environ.get("FAKE_KILL"):
    os.kill(os.getpid(), int(os.environ["FAKE_KILL"]))
    time.sleep(5)
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
"""

# Stands in for /usr/bin/sandbox-exec, which cannot run inside the Nix build sandbox.
FAKE_SANDBOX = f"""#!{sys.executable}
import json, sys
print(json.dumps({{"sandbox_argv": sys.argv[1:]}}))
"""


def write_executable(path, text):
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        # The wrapper leaves its signal handlers installed until its process ends (L6), so a test that
        # runs it in this process must not leave them behind for the runner.
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
            self.addCleanup(signal.signal, number, signal.getsignal(number))
        self.dir = Path(self._tmp.name)
        self.config = self.dir / "config"
        self.state = self.dir / "state"
        self.work = self.dir / "work"  # the wrapper's working directory: its `.supercov/` is the fake's
        self.work.mkdir()
        (self.config / "sops-nix" / "secrets").mkdir(parents=True)
        self.fake_real = self.dir / "fake-supercov"
        write_executable(self.fake_real, FAKE_REAL)
        self.fake_sandbox = self.dir / "fake-sandbox-exec"
        write_executable(self.fake_sandbox, FAKE_SANDBOX)

    def wrapper(self, allow_online=True, sandbox_exec=None):
        body = SOURCE.read_text().split("\n", 1)[1]  # drop the source shebang
        for name, value in {
            "real": str(self.fake_real),
            "allowOnline": "1" if allow_online else "0",
            "sandboxExec": str(sandbox_exec or self.fake_sandbox),
        }.items():
            body = body.replace(f"@{name}@", value)
        self.assertEqual(re.findall(r"@[A-Za-z]+@", body), [], "unreplaced placeholder")
        path = self.dir / ("wrapper-online" if allow_online else "wrapper-offline")
        write_executable(path, f"#!{sys.executable}\n{body}")
        return path

    def secret(self, value=SECRET):
        (self.config / "sops-nix" / "secrets" / "openrouter_api_key").write_text(value + "\n")

    def environment(self, env_extra=None):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "XDG_CONFIG_HOME": str(self.config),
            "XDG_STATE_HOME": str(self.state),
            "HOME": str(self.dir / "home"),
        }
        env.update(env_extra or {})
        return env

    def run_wrapper(self, args, env_extra=None, allow_online=True, sandbox_exec=None, cwd=None, timeout=None):
        return subprocess.run(
            [str(self.wrapper(allow_online, sandbox_exec)), *args],
            env=self.environment(env_extra), capture_output=True, text=True, cwd=cwd or self.work,
            timeout=timeout,
        )

    @staticmethod
    def seen(result):
        return json.loads(result.stdout)

    def log_text(self):
        path = self.state / "supercov" / "online.log"
        return path.read_text() if path.exists() else ""

    def log_fields(self):
        """The online log as a list of dicts, one per line: {"cmd": ..., "status": ..., ...}."""
        pattern = re.compile(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ mode=(?P<mode>\S+) approved=(?P<approved>\d) "
            r"key=(?P<key>\S+) cmd=(?P<cmd>.+?) status=(?P<status>\S+)(?: sig=(?P<sig>[A-Z]+))?")
        fields = []
        for line in self.log_text().splitlines():
            match = pattern.fullmatch(line)
            self.assertIsNotNone(match, f"malformed log line: {line!r}")
            fields.append(match.groupdict())
        return fields

    def statuses(self):
        return [fields["status"] for fields in self.log_fields()]

    def wait_ready(self, process, prefix):
        deadline = time.monotonic() + 10
        ready = Path(f"{prefix}.ready")
        while True:
            if ready.exists():
                try:
                    return json.loads(ready.read_text())
                except ValueError:  # the fake made the file and has not written into it yet (seen with 14 runs at once)
                    pass
            self.assertIsNone(process.poll(), "the wrapper ended before the fake binary started")
            self.assertLess(time.monotonic(), deadline, "the fake binary did not start")
            time.sleep(0.02)

    def reap(self, process, prefix):
        """Cleanup: a failed test must not leave the wrapper or the fake binary (own session) behind."""
        process.kill()
        try:
            os.kill(json.loads(Path(f"{prefix}.ready").read_text())["pid"], signal.SIGKILL)
        except (OSError, ValueError, KeyError):
            pass

    def launch(self, args, extra, variable, **popen):
        """Start the wrapper with the fake in the mode `variable` names and wait until the fake runs.

        Returns (process, prefix): the fake writes `<prefix>.ready` and, depending on the mode,
        `<prefix>.signal` or `<prefix>.counts`. The wrapper's stderr goes to `wrapper-stderr`
        beside them. `popen` goes to subprocess.Popen.
        """
        prefix = Path(tempfile.mkdtemp(dir=self.dir)) / "fake"
        stderr = (prefix.parent / "wrapper-stderr").open("w")
        self.addCleanup(stderr.close)
        process = subprocess.Popen(
            [str(self.wrapper()), *args], env=self.environment({**extra, variable: str(prefix)}),
            stdout=subprocess.DEVNULL, stderr=stderr, cwd=self.work, **popen)
        self.addCleanup(self.reap, process, prefix)
        self.wait_ready(process, prefix)
        return process, prefix

    def load_wrapper(self):
        loader = importlib.machinery.SourceFileLoader("supercov_under_test", str(self.wrapper()))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
        return module

    FORWARDED = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)

    def sentinels(self):
        """Give each forwarded signal a distinct Python handler of its own for this test and put
        the old ones back afterwards. A wrapper that restores anything else is caught whatever
        ran before this test in the process."""
        handlers = {}
        for number in self.FORWARDED:
            handlers[number] = lambda _number, _frame: None
            self.addCleanup(signal.signal, number, signal.signal(number, handlers[number]))
        return handlers

    def assert_handlers_stay(self, module):
        """The wrapper's handlers are still installed: nothing is put back after the closing log line, so that
        a signal in the last moment of the process cannot end it with the signal's status (L6, review 2026-11-28:
        1 in 40 runs ended with -15 although the binary had exited 3 and the record was complete)."""
        for number in self.FORWARDED:
            owner = getattr(signal.getsignal(number), "__self__", None)
            self.assertIsInstance(owner, module.Signals, f"the handler of {number.name} must stay installed")


class Offline(Case):
    def test_coverage_run_reaches_the_binary_without_provider_variables(self):
        leaking = {"TYPESAFE_API_KEY": SECRET, "OPENROUTER_API_KEY": SECRET,
                   "TYPESAFE_DEFAULT_MODEL": "x"}
        result = self.run_wrapper(["--", "pytest", "-q"], leaking)
        self.assertEqual(result.returncode, 0, result.stderr)
        seen = self.seen(result)
        self.assertEqual(seen["argv"], ["--", "pytest", "-q"])
        self.assertIsNone(seen["env"]["TYPESAFE_API_KEY"])
        self.assertIsNone(seen["env"]["OPENROUTER_API_KEY"])
        self.assertIsNone(seen["env"]["TYPESAFE_DEFAULT_MODEL"])
        self.assertEqual(seen["env"]["TYPESAFE_BASE_URL"], "http://127.0.0.1:9")
        self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_exit_status_of_the_binary_is_kept(self):
        result = self.run_wrapper(["--", "false"], {"FAKE_EXIT": "3"})
        self.assertEqual(result.returncode, 3)

    def assert_allowed(self, cases):
        for args in cases:
            with self.subTest(args=args):
                result = self.run_wrapper(args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.seen(result)["argv"], args)

    def assert_refused(self, cases):
        for args in cases:
            with self.subTest(args=args):
                result = self.run_wrapper(args)
                self.assertEqual(result.returncode, 64)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertIn("+supercov", result.stderr)

    def test_read_only_commands_are_allowed(self):
        self.assert_allowed([
            ["diff", "a", "latest"],
            ["report"],
            ["merge"],
            ["import"],
            ["docs", "cli"],
            ["quality", "gaps"],
            ["quality", "file", "src/a.py"],
            *(["quality", reader] for reader in ("scope", "snapshots", "show", "diff", "clean")),
            ["--version"],
            ["-V"],
            ["--exact-attribution", "--", "pytest"],
        ])

    def test_every_reader_word_is_allowed_offline_for_its_command_and_nothing_else_is(self):
        # One case per word of each table, with and without a following argument.
        self.assert_allowed([[command, word] for command, words in
                             (("quality", READ_ONLY_QUALITY), ("security", READ_ONLY_SECURITY))
                             for word in words])
        self.assert_allowed([[command, word, "latest"] for command, words in
                             (("quality", READ_ONLY_QUALITY), ("security", READ_ONLY_SECURITY))
                             for word in words])
        everything = set(READ_ONLY_QUALITY) | set(READ_ONLY_SECURITY)
        # Words of the other command's table that are not in its own, and Jev words.
        self.assert_refused([["security", word] for word in sorted(everything - set(READ_ONLY_SECURITY))])
        self.assert_refused([[command, word] for command in ("quality", "security")
                             for word in ("patch", "assess", "run", "all", "refresh")])

    def test_readers_of_saved_security_assessments_are_allowed(self):
        # Measured 2026-11-28 on Supercov 4.28.0 (no key, `sandbox-exec` with `(deny network*)`,
        # scratch snapshot): each of these exits 0, so each needs no key and no network.
        # `security clean` is not among them: `security --help` does not list it.
        self.assert_allowed([
            ["security", "gaps"],
            ["security", "gaps", "q_1c8c60d67dd78947", "--limit", "0"],
            ["security", "file", "src/a.py"],
            ["security", "scope"],
            ["security", "snapshots", "--json"],
            ["security", "show"],
            ["security", "show", "latest", "--json"],
            ["security", "diff", "q_0f20e646476fd38a", "q_14b576d232c8b355"],
        ])

    def test_help_flags_are_allowed_for_every_command(self):
        # Measured 2026-11-28 on Supercov 4.28.0: the binary prints its help and does nothing else.
        self.assert_allowed([
            ["-h"],
            ["quality", "--help"],
            ["quality", "-h"],
            ["quality", "patch", "-h"],
            ["security", "-h"],
            ["security", "--help"],
            ["security", "gaps", "--help"],
            ["runs", "latest", "assertions", "assess", "--help"],
            ["runs", "latest", "assertions", "assess", "-h"],
        ])

    def test_commands_that_send_code_are_refused_without_running_the_binary(self):
        self.assert_refused([
            ["quality"],
            ["quality", "patch"],
            ["quality", "patch", "--base", "main"],
            ["quality", "src/"],
            ["security"],
            ["security", "patch"],
            ["security", "src/"],
            ["security", "--dry-run"],
            # `security --help` does not list `clean` (the binary knows it and removes the saved
            # assessments), so the wrapper does not run it, as for every word it does not know.
            ["security", "clean"],
            ["security", "clean", "--keep", "1"],
            # A reader counts only as the first word after the command.
            ["quality", "--json", "gaps"],
            ["security", "--json", "gaps"],
            ["security", "src/", "gaps"],
            ["runs", "latest", "assertions", "assess"],
            ["unknown-command"],
            [],
        ])

    def test_an_unlisted_word_is_refused_with_its_own_reason(self):
        for word in UNLISTED_SECURITY:
            with self.subTest(word=word):
                result = self.run_wrapper(["security", word])
                self.assertEqual(result.returncode, 64)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertIn(f"`security {word}` is missing from `security --help`", result.stderr)
                self.assertNotIn("sends source code to Jev", result.stderr, "it sends nothing")

    def test_a_refusal_names_the_command_and_the_online_form(self):
        result = self.run_wrapper(["security", "patch"])
        self.assertEqual(result.returncode, 64)
        self.assertIn("`security` sends source code to Jev", result.stderr)
        self.assertIn("+supercov online", result.stderr)
        # The whole line: reason, a full stop, the hint (no space before the stop, no more text).
        self.assertEqual(
            result.stderr,
            "+supercov: refused offline: `security` sends source code to Jev. "
            "Online use: `+supercov online ...` (see the coverage skill)\n")
        result = self.run_wrapper(["runs", "latest", "assertions", "assess"])
        self.assertEqual(
            result.stderr,
            "+supercov: refused offline: `assertions assess` sends source code to Jev. "
            "Online use: `+supercov online ...` (see the coverage skill)\n")
        result = self.run_wrapper(["security", "clean"])
        self.assertEqual(
            result.stderr,
            "+supercov: refused offline: `security clean` is missing from `security --help`; "
            "it removes saved assessments\n")

    def test_the_online_hint_is_given_where_online_takes_the_call_and_nowhere_else(self):
        # `+supercov online ...` would refuse a word like `security clean` or an unknown command as
        # well, so the hint "Online use" must not send the user there.
        hint = "Online use: `+supercov online ...` (see the coverage skill)"
        with_hint = [
            ["quality"], ["quality", "patch"], ["quality", "src/"], ["quality", "--json", "gaps"],
            ["security"], ["security", "patch"], ["security", "src/", "gaps"], ["security", "--dry-run"],
            ["runs", "latest", "assertions", "assess"], ["runs", "run_0123abcdef", "assertions", "assess", "--changed"],
        ]
        without_hint = [
            ["security", "clean"], ["security", "clean", "--keep", "1"], ["unknown-command"], ["mutants"],
            [], ["runs", "latest", "assess"], ["runs", "latest", "gaps", "assess"], ["runs", "bogus"],
            ["runs", "latest", "--bogus"], ["runs", "latest", "nonsense"], ["quality", "--", "x", "--help"],
            ["runs", "latest", "assertions", "assess", "--", "pytest"],
        ]
        for args in with_hint:
            with self.subTest(args=args, hint=True):
                result = self.run_wrapper(args)
                self.assertEqual(result.returncode, 64)
                self.assertTrue(result.stderr.startswith("+supercov: refused offline: "), result.stderr)
                self.assertTrue(result.stderr.endswith(f". {hint}\n"), result.stderr)
        for args in without_hint:
            with self.subTest(args=args, hint=False):
                result = self.run_wrapper(args)
                self.assertEqual(result.returncode, 64)
                self.assertTrue(result.stderr.startswith("+supercov: refused offline: "), result.stderr)
                self.assertNotIn("Online use", result.stderr)
                self.assertNotIn("+supercov online", result.stderr)
                self.assertEqual(result.stderr.count("\n"), 1, "one line")

    def test_every_runs_query_of_supercov_4_28_0_is_allowed(self):
        # From `runs <id> --help` and `docs cli`, 2026-11-28. One case per query.
        self.assert_allowed([
            ["runs", "latest", "files"],
            ["runs", "latest", "gaps"],
            ["runs", "latest", "file", "src/a.py"],
            ["runs", "latest", "line", "src/a.py:10", "src/b.py:3"],
            ["runs", "latest", "decision", "src/a.py:10"],
            ["runs", "latest", "test", "checkout retry"],
            ["runs", "latest", "kinds"],
            ["runs", "latest", "runners"],
            ["runs", "latest", "scope"],
            ["runs", "latest", "source", "src/a.py"],
            ["runs", "latest", "minimize"],
            ["runs", "latest", "tests"],
            ["runs", "latest", "assertions"],
            ["runs", "latest", "check"],
            ["runs", "latest", "patch", "--base", "main"],
            ["runs", "latest", "report", "--format", "lcov"],
        ])

    def test_runs_without_a_query_or_with_another_first_word_is_allowed(self):
        self.assert_allowed([
            ["runs"],
            ["runs", "--limit", "5"],
            ["runs", "--filter", "failed", "--offset", "1", "--json"],
            ["runs", "latest"],
            ["runs", "run_0123abcdef"],
            ["runs", "latest", "--filter", "passed"],
            ["runs", "clean"],
            ["runs", "clean", "--keep", "20", "--dry-run"],
            ["runs", "check", "--min-lines", "90"],
            ["runs", "patch", "--base", "main"],
            ["runs", "report", "--format", "html", "--output", "coverage/report"],
        ])

    def test_words_after_a_known_query_are_not_checked(self):
        # Pinned on purpose (see the docstring of supercov.py): a file path, a test name or a
        # location may follow most queries, so only `tests` is checked, and `assess` is refused
        # wherever it stands. The same holds for the three words that need no run id.
        self.assert_allowed([
            ["runs", "check", "extra-word"],
            ["runs", "patch", "extra-word"],
            ["runs", "report", "extra-word"],
            ["runs", "latest", "gaps", "extra-word"],
            ["runs", "latest", "check", "extra-word"],
            ["runs", "latest", "assertions", "extra-word"],
        ])

    def test_runs_sub_queries_of_tests_and_assertions_are_allowed(self):
        self.assert_allowed([
            ["runs", "latest", "tests", "affected", "--names", "--ran-changed"],
            ["runs", "latest", "tests", "affected", "--files", "--asserting"],
            ["runs", "latest", "tests", "without-evidence"],
            ["runs", "latest", "assertions", "src/a.py:10"],
            ["runs", "latest", "assertions", "--weak"],
            ["runs", "latest", "assertions", "--test", "closes the stream"],
            ["runs", "latest", "assertions", "--all", "--json"],
        ])

    def test_every_runs_option_is_known(self):
        # One case per entry of RUNS_VALUE_OPTIONS and RUNS_FLAG_OPTIONS; the value must not
        # be taken for a query, so the option stands before the query.
        value_options = [
            "--filter", "--offset", "--limit", "--kind", "--runner", "--tag", "--title",
            "--test-file", "--test", "--metric", "--group", "--depth", "--sort", "--format",
            "--output", "--base", "--min-lines", "--min-statements", "--min-functions",
            "--min-branches", "--min-mcdc", "--annotate", "--max-annotations", "--keep",
            "--from-file", "--target",
        ]
        flags = ["--json", "--files", "--names", "--ran-changed", "--asserting", "--all",
                 "--weak", "--dry-run", "--force", "--per-file"]
        self.assert_allowed([["runs", "latest", option, "x", "gaps"] for option in value_options])
        self.assert_allowed([["runs", "latest", flag, "gaps"] for flag in flags])

    def test_assess_is_refused_wherever_it_stands_in_a_runs_call(self):
        self.assert_refused([
            ["runs", "latest", "assertions", "assess", "--dry-run"],
            ["runs", "run_ab12", "assertions", "assess", "--refresh"],
            ["runs", "latest", "--kind", "e2e", "assertions", "assess"],
            ["runs", "assess"],
            ["runs", "latest", "assess"],
            ["runs", "latest", "gaps", "assess"],
            ["runs", "check", "assess"],
            # Refused although it is only an option value: a wrong option table must not let it by.
            ["runs", "latest", "assertions", "--test", "assess"],
        ])

    def test_unknown_runs_words_options_and_ids_are_refused(self):
        # Fail closed: a query that a later Supercov version adds (for example `mutants`)
        # exits 64 until the tables are re-checked.
        self.assert_refused([
            ["runs", "latest", "mutants"],
            ["runs", "latest", "newjevthing"],
            ["runs", "latest", "tests", "explain"],
            ["runs", "mutants"],
            ["runs", "gaps"],
            ["runs", "latest", "--bogus"],
            # A short option is as unknown as a long one.
            ["runs", "-x"],
            ["runs", "latest", "gaps", "-x"],
            ["runs", "latest", "gaps", "-"],
            ["runs", "--limit=5"],
            ["runs", "clean", "latest"],
            ["runs", "b2af4ee184b4e411"],
            ["runs", "latest~1"],
            ["runs", "latest-1"],
            ["runs", "latestx"],
            ["runs", "run_ab12zz"],
            ["runs", "run_"],
        ])

    def test_a_double_dash_is_no_runs_argument(self):
        self.assert_refused([
            ["runs", "latest", "--", "assess"],
            ["runs", "latest", "--", "--help"],
            ["runs", "latest", "gaps", "--"],
        ])

    def test_assess_after_a_double_dash_is_still_named_as_the_reason(self):
        # The `--` alone would refuse these as an unknown option; the better reason is the Jev call.
        for args in (["runs", "--", "assess"], ["runs", "latest", "--", "assess"]):
            with self.subTest(args=args):
                result = self.run_wrapper(args)
                self.assertEqual(result.returncode, 64)
                self.assertIn("`assertions assess` sends source code to Jev", result.stderr)

    def test_assess_inside_the_test_command_does_not_block_a_coverage_run(self):
        # `assess` after `--` belongs to the measured command, not to Supercov.
        result = self.run_wrapper(["--", "make", "assess"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_inside_the_test_command_is_not_taken_for_a_supercov_flag(self):
        # Only a help flag before the `--` is Supercov's. After it, the flag belongs to the test
        # command, and `quality`, `security` and `runs` stay refused.
        self.assert_refused([
            ["quality", "--", "x", "--help"],
            ["quality", "--", "x", "-h"],
            ["security", "--", "x", "--help"],
            ["security", "--", "x", "-h"],
            ["quality", "src/", "--", "x", "-h"],
        ])

    def test_a_help_flag_inside_the_test_command_of_a_coverage_run_is_passed_on(self):
        result = self.run_wrapper(["--", "pytest", "--help", "-h"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.seen(result)["argv"], ["--", "pytest", "--help", "-h"])

    def test_sandbox_wraps_the_binary_in_sandbox_exec(self):
        result = self.run_wrapper(["--sandbox", "--", "pytest"])
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = self.seen(result)["sandbox_argv"]
        self.assertEqual(argv[0], "-p")
        self.assertIn("(deny network*)", argv[1])
        self.assertEqual(argv[2:], [str(self.fake_real), "--", "pytest"])

    def test_sandbox_without_sandbox_exec_fails_with_78(self):
        result = self.run_wrapper(["--sandbox", "--", "pytest"], sandbox_exec=self.dir / "missing")
        self.assertEqual(result.returncode, 78)
        self.assertEqual(result.stdout, "")

    def test_sandbox_still_refuses_commands_that_send_code(self):
        result = self.run_wrapper(["--sandbox", "quality"])
        self.assertEqual(result.returncode, 64)

    def test_the_dead_url_bypasses_a_proxy_and_the_proxy_stays_for_the_test_command(self):
        # Measured 2026-11-28: ureq in Supercov 4.28.0 sends even 127.0.0.1 to the proxy unless
        # NO_PROXY names exactly `127.0.0.1`. The test command still needs its own proxy.
        proxies = {name: f"http://proxy.invalid:{3128 + number}" for number, name in enumerate(PROXY_VARS)}
        result = self.run_wrapper(["--", "pytest"], proxies)
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.seen(result)["env"]
        for name, value in proxies.items():
            self.assertEqual(env[name], value, f"{name} must stay for the measured command")
        self.assertEqual(env["NO_PROXY"], "127.0.0.1")
        self.assertEqual(env["no_proxy"], "127.0.0.1")
        self.assertEqual(env["TYPESAFE_BASE_URL"], "http://127.0.0.1:9")

    def test_existing_no_proxy_entries_are_kept_stripped_and_shared_by_both_spellings(self):
        # Measured 2026-11-28: ureq ignores `no_proxy` when `NO_PROXY` is set, and does not
        # strip a space before an entry. So both spellings get the same stripped list.
        extra = {"NO_PROXY": " example.com , ,10.0.0.0/8", "no_proxy": "other.test,127.0.0.1"}
        result = self.run_wrapper(["--", "pytest"], extra)
        env = self.seen(result)["env"]
        expected = "example.com,10.0.0.0/8,other.test,127.0.0.1"
        self.assertEqual(env["NO_PROXY"], expected)
        self.assertEqual(env["no_proxy"], expected)

    def test_a_loopback_entry_that_is_already_there_is_not_repeated(self):
        result = self.run_wrapper(["--", "pytest"], {"NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
        env = self.seen(result)["env"]
        self.assertEqual(env["NO_PROXY"], "127.0.0.1")
        self.assertEqual(env["no_proxy"], "127.0.0.1")


PROBE = f"""#!{sys.executable}
import json, os, socket, sys, tempfile, threading

def attempt(fn):
    try:
        fn()
        return "allowed"
    except OSError as exc:
        return f"blocked: {{exc.__class__.__name__}}"

srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
port = srv.getsockname()[1]
threading.Thread(target=srv.accept, daemon=True).start()
path = os.path.join(tempfile.mkdtemp(), "s")
uds = socket.socket(socket.AF_UNIX); uds.bind(path); uds.listen(1)

def serve_unix():
    conn, _ = uds.accept(); conn.sendall(b"ok"); conn.close()

threading.Thread(target=serve_unix, daemon=True).start()

def loopback():
    socket.create_connection(("127.0.0.1", port), timeout=3).close()

def unix():
    c = socket.socket(socket.AF_UNIX); c.settimeout(3); c.connect(path)
    if c.recv(2) != b"ok":
        raise OSError("the accepted connection gave no answer")
    c.close()

def external_tcp():
    socket.create_connection(("1.1.1.1", 443), timeout=3).close()

def external_udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b"x", ("8.8.8.8", 53)); s.close()

print(json.dumps({{
    "loopback": attempt(loopback), "unix": attempt(unix),
    "external_tcp": attempt(external_tcp), "external_udp": attempt(external_udp),
}}))
"""


def sandbox_exec_works():
    """True where /usr/bin/sandbox-exec can apply a network-denying profile.

    Measured 2026-11-27: inside the Nix build sandbox an empty profile is accepted but
    `(deny network*)` fails with "sandbox_apply: Operation not permitted", so the probe
    must use a network-denying profile.
    """
    try:
        return subprocess.run(
            ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", "/usr/bin/true"],
            capture_output=True, timeout=10,
        ).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


@unittest.skipUnless(sandbox_exec_works(), "sandbox-exec is not usable here (for example inside a Nix build)")
class RealSandbox(Case):
    """The only test of what the profile really blocks. Skipped in the Nix check, run by hand on a Mac."""

    def test_profile_blocks_external_traffic_and_keeps_local_sockets(self):
        write_executable(self.fake_real, PROBE)
        result = self.run_wrapper(["--sandbox", "--", "probe"], sandbox_exec="/usr/bin/sandbox-exec")
        self.assertEqual(result.returncode, 0, result.stderr)
        seen = json.loads(result.stdout)
        self.assertEqual(seen["loopback"], "allowed")
        self.assertEqual(seen["unix"], "allowed")
        self.assertTrue(seen["external_tcp"].startswith("blocked"), seen)
        self.assertTrue(seen["external_udp"].startswith("blocked"), seen)


class HelpSpec(Case):
    """The man page and the completion come from cli_spec(); it must name what the wrapper accepts."""

    def test_spec_names_every_command_the_wrapper_knows(self):
        module = self.load_wrapper()
        named = {sub["name"] for sub in module.cli_spec()["subcommands"]}
        known = ((set(module.OFFLINE_COMMANDS) - {"--", "--exact-attribution"})
                 | set(module.READERS) | {"runs", "usage", "online"})
        self.assertEqual(named, known)

    def test_help_still_goes_to_the_binary(self):
        # the spec documents the wrapper; `--help` must not be answered by the wrapper
        result = self.run_wrapper(["--help"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("+supercov —", result.stdout)


class Check(Case):
    """`online --check`: the probe an agent runs before it asks the user anything."""

    def test_possible_with_the_option_on_and_a_sops_key(self):
        self.secret()
        result = self.run_wrapper(["online", "--check"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "online possible (key: sops)")
        self.assertNotIn(SECRET, result.stdout + result.stderr)

    def test_possible_with_a_manual_environment_key(self):
        result = self.run_wrapper(["online", "--check"], {"TYPESAFE_API_KEY": "own-key"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "online possible (key: env)")

    def test_needs_no_agreement_variable(self):
        self.secret()
        result = self.run_wrapper(["online", "--check"], {"SUPERCOV_JEV": "never"})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_option_off_gives_77_even_with_a_key(self):
        self.secret()
        result = self.run_wrapper(["online", "--check"], allow_online=False)
        self.assertEqual(result.returncode, 77)
        self.assertEqual(result.stdout, "")

    def test_no_key_gives_78(self):
        result = self.run_wrapper(["online", "--check"])
        self.assertEqual(result.returncode, 78)
        self.assertEqual(result.stdout, "")

    def test_starts_no_binary_and_writes_no_log(self):
        self.secret()
        marker = self.dir / "started"
        write_executable(self.fake_real, f"#!{sys.executable}\nfrom pathlib import Path\nPath({str(marker)!r}).write_text('x')\n")
        result = self.run_wrapper(["online", "--check"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(marker.exists(), "the binary must not start")
        self.assertEqual(self.log_text(), "")

    def test_a_further_argument_is_a_usage_error_in_every_state(self):
        # `--check <more>` must not fall through to a send. Every host and key state answers 64.
        self.secret()
        for allow_online, jev in ((True, None), (True, "always"), (False, None), (False, "always")):
            with self.subTest(allow_online=allow_online, jev=jev):
                extra = {} if jev is None else {"SUPERCOV_JEV": jev}
                result = self.run_wrapper(["online", "--check", "extra"], extra, allow_online=allow_online)
                self.assertEqual(result.returncode, 64)
                self.assertIn("online --check", result.stderr, "the message names the usage error")
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertEqual(self.log_text(), "")

    def test_a_blank_environment_key_is_no_key(self):
        result = self.run_wrapper(["online", "--check"], {"TYPESAFE_API_KEY": "   "})
        self.assertEqual(result.returncode, 78)

    def test_a_blank_environment_key_leaves_the_sops_key_in_charge(self):
        self.secret()
        result = self.run_wrapper(["online", "--check"], {"TYPESAFE_API_KEY": "  \t "})
        self.assertEqual(result.stdout.strip(), "online possible (key: sops)")


class Online(Case):
    def test_refused_when_the_host_option_is_off(self):
        self.secret()
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always"}, allow_online=False)
        self.assertEqual(result.returncode, 77)
        self.assertEqual(result.stdout, "")
        self.assertIn("my.ai.supercov.online", result.stderr)

    def test_refused_when_the_user_did_not_agree(self):
        self.secret()
        for value in (None, "never", "", "yes"):
            with self.subTest(jev=value):
                extra = {} if value is None else {"SUPERCOV_JEV": value}
                result = self.run_wrapper(["online", "quality"], extra)
                self.assertEqual(result.returncode, 77)
                self.assertEqual(result.stdout, "")

    def test_refused_without_a_key_and_stays_offline(self):
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 78)
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.log_text(), "")

    def test_an_empty_secret_file_counts_as_no_key(self):
        self.secret("   ")
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 78)

    def test_always_sends_with_the_openrouter_settings_and_logs_without_the_key(self):
        self.secret()
        result = self.run_wrapper(["online", "quality", "patch"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 0, result.stderr)
        seen = self.seen(result)
        self.assertEqual(seen["argv"], ["quality", "patch"])
        self.assertEqual(seen["env"]["TYPESAFE_API_KEY"], SECRET)
        self.assertEqual(seen["env"]["TYPESAFE_BASE_URL"], "https://openrouter.ai/api")
        self.assertEqual(seen["env"]["TYPESAFE_DEFAULT_MODEL"], "typesafe/jev-1.13")
        self.assertNotIn(SECRET, self.log_text())
        # One line before the binary starts and one after it: the audit trail of a send.
        fields = self.log_fields()
        self.assertEqual([f["status"] for f in fields], ["started", "0"])
        for line in fields:
            self.assertEqual(
                (line["mode"], line["approved"], line["key"], line["cmd"]),
                ("always", "0", "sops", "quality patch"))
        mode = (self.state / "supercov" / "online.log").stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_the_started_line_exists_before_the_binary_starts(self):
        self.secret()
        logfile = self.state / "supercov" / "online.log"
        result = self.run_wrapper(
            ["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_LOGFILE": str(logfile)})
        at_start = self.seen(result)["log_at_start"]
        self.assertEqual(len(at_start.splitlines()), 1, at_start)
        self.assertIn("cmd=quality status=started", at_start)

    def test_a_send_leaves_the_proxy_settings_of_the_caller_alone(self):
        # Only the dead URL needs a proxy bypass. The real send may need the caller's proxy.
        self.secret()
        proxies = {"HTTPS_PROXY": "http://proxy.invalid:3128", "NO_PROXY": "corp.invalid"}
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always", **proxies})
        env = self.seen(result)["env"]
        self.assertEqual(env["HTTPS_PROXY"], "http://proxy.invalid:3128")
        self.assertEqual(env["NO_PROXY"], "corp.invalid")
        self.assertIsNone(env["no_proxy"])

    def test_ask_without_approval_shows_a_dry_run_and_does_not_send(self):
        self.secret()
        result = self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask"})
        # 75, not 77: 77 always means "refused", so a caller tells "dry run done, ask the user"
        # from a refusal by the exit code alone.
        self.assertEqual(result.returncode, 75, result.stderr)
        seen = self.seen(result)
        self.assertEqual(seen["argv"], ["security", "--dry-run"])
        self.assertEqual(seen["env"]["TYPESAFE_API_KEY"], "dry-run", "the real key must not reach a dry run")
        self.assertEqual(seen["env"]["TYPESAFE_BASE_URL"], "http://127.0.0.1:9")
        self.assertIn("online --approved", result.stderr)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        fields = self.log_fields()
        self.assertEqual([f["status"] for f in fields], ["started", "dry-run"])
        self.assertEqual({f["approved"] for f in fields}, {"0"})
        self.assertEqual({f["mode"] for f in fields}, {"ask"})
        self.assertEqual({f["key"] for f in fields}, {"sops"})
        self.assertEqual({f["cmd"] for f in fields}, {"security"})

    def test_a_refusal_never_exits_with_the_code_of_a_finished_dry_run(self):
        # A finished dry run is 75. Every refusal of `online` that is no usage error is 77.
        self.secret()
        refusals = (
            (["online", "security"], {"SUPERCOV_JEV": "always"}, False),  # host option off
            (["online", "security"], {"SUPERCOV_JEV": "never"}, True),
            (["online", "security"], {}, True),
            (["online", "--check"], {}, False),
        )
        for args, extra, allow_online in refusals:
            with self.subTest(args=args, extra=extra, allow_online=allow_online):
                result = self.run_wrapper(args, extra, allow_online=allow_online)
                self.assertEqual(result.returncode, 77, result.stderr)
        dry_run = self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask"})
        self.assertEqual(dry_run.returncode, 75, dry_run.stderr)

    def test_a_dry_run_bypasses_a_proxy_for_the_dead_url(self):
        self.secret()
        proxies = {"HTTPS_PROXY": "http://proxy.invalid:3128", "ALL_PROXY": "socks5://proxy.invalid:1080"}
        result = self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask", **proxies})
        env = self.seen(result)["env"]
        self.assertEqual(env["HTTPS_PROXY"], "http://proxy.invalid:3128")
        self.assertEqual(env["NO_PROXY"], "127.0.0.1")
        self.assertEqual(env["no_proxy"], "127.0.0.1")

    def test_ask_keeps_an_existing_dry_run_flag_once(self):
        self.secret()
        result = self.run_wrapper(["online", "security", "--dry-run"], {"SUPERCOV_JEV": "ask"})
        self.assertEqual(self.seen(result)["argv"], ["security", "--dry-run"])

    def test_ask_with_approval_sends(self):
        self.secret()
        result = self.run_wrapper(["online", "--approved", "security"], {"SUPERCOV_JEV": "ask"})
        self.assertEqual(result.returncode, 0, result.stderr)
        seen = self.seen(result)
        self.assertEqual(seen["argv"], ["security"])
        self.assertEqual(seen["env"]["TYPESAFE_API_KEY"], SECRET)
        fields = self.log_fields()
        self.assertEqual([f["status"] for f in fields], ["started", "0"])
        self.assertEqual({f["approved"] for f in fields}, {"1"})
        self.assertEqual({f["mode"] for f in fields}, {"ask"})

    def test_approved_is_logged_in_always_mode_too(self):
        self.secret()
        result = self.run_wrapper(["online", "--approved", "quality"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.seen(result)["argv"], ["quality"], "`--approved` is the wrapper's, not the binary's")
        self.assertEqual({f["approved"] for f in self.log_fields()}, {"1"})

    def test_approved_must_come_first(self):
        self.secret()
        for jev in ("ask", "always"):
            for args in (
                ["online", "security", "--approved"],
                ["online", "quality", "patch", "--approved"],
                ["online", "--approved", "security", "--approved"],
                ["online", "--approved", "--approved", "security"],
                ["online", "runs", "latest", "assertions", "assess", "--approved"],
            ):
                with self.subTest(args=args, jev=jev):
                    result = self.run_wrapper(args, {"SUPERCOV_JEV": jev})
                    self.assertEqual(result.returncode, 64)
                    self.assertIn("`--approved` goes first", result.stderr)
                    self.assertEqual(result.stdout, "", "the binary must not run")
                    self.assertEqual(self.log_text(), "")

    def test_a_failing_dry_run_reports_its_own_status(self):
        self.secret()
        result = self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask", "FAKE_EXIT": "2"})
        self.assertEqual(result.returncode, 2)
        # The word `dry-run` stands for a dry run that finished with status 0 (exit 75) only: a failed
        # one logs its status, so that the log and the usage record say the same.
        self.assertEqual(self.statuses(), ["started", "2"])

    def test_the_log_line_of_a_dry_run_agrees_with_the_exit_status_and_the_usage_record(self):
        self.secret()
        for fake_exit, expected_exit, logged in (("0", 75, "dry-run"), ("3", 3, "3"), ("1", 1, "1"), ("127", 127, "127")):
            with self.subTest(fake_exit=fake_exit):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask", "FAKE_EXIT": fake_exit})
                self.assertEqual(result.returncode, expected_exit, result.stderr)
                self.assertEqual(self.statuses(), ["started", logged])
                with contextlib.closing(sqlite3.connect(self.state / "supercov" / "usage.db")) as conn:
                    self.assertEqual(conn.execute("SELECT status FROM call").fetchall(), [(int(fake_exit),)])

    def test_exit_status_of_the_binary_is_kept_and_logged(self):
        self.secret()
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_EXIT": "5"})
        self.assertEqual(result.returncode, 5)
        self.assertEqual(self.statuses(), ["started", "5"])

    def test_a_binary_killed_by_a_signal_gives_128_plus_the_signal(self):
        self.secret()
        for number in (signal.SIGTERM, signal.SIGKILL):
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.run_wrapper(
                    ["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_KILL": str(int(number))})
                self.assertEqual(result.returncode, 128 + number)
                self.assertEqual(self.statuses(), ["started", str(128 + number)])

    def test_an_environment_key_is_a_manual_override_and_keeps_the_callers_provider(self):
        own = {"SUPERCOV_JEV": "always", "TYPESAFE_API_KEY": "own-key",
               "TYPESAFE_BASE_URL": "https://typesafe.example/v1"}
        result = self.run_wrapper(["online", "quality"], own)
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.seen(result)["env"]
        self.assertEqual(env["TYPESAFE_API_KEY"], "own-key")
        self.assertEqual(env["TYPESAFE_BASE_URL"], "https://typesafe.example/v1")
        self.assertIsNone(env["TYPESAFE_DEFAULT_MODEL"])
        self.assertIn("key=env", self.log_text())

    def test_a_blank_environment_key_is_no_key_for_a_send(self):
        for blank in ("", "   ", " \t\n "):
            with self.subTest(blank=blank):
                result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always", "TYPESAFE_API_KEY": blank})
                self.assertEqual(result.returncode, 78)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertEqual(self.log_text(), "")

    def test_a_blank_environment_key_leaves_the_sops_key_in_charge_for_a_send(self):
        self.secret()
        result = self.run_wrapper(["online", "quality"], {"SUPERCOV_JEV": "always", "TYPESAFE_API_KEY": "  \t "})
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.seen(result)["env"]
        self.assertEqual(env["TYPESAFE_API_KEY"], SECRET, "the blank value must not be sent as the key")
        self.assertEqual(env["TYPESAFE_BASE_URL"], "https://openrouter.ai/api")
        self.assertEqual({f["key"] for f in self.log_fields()}, {"sops"})

    def test_online_without_arguments_is_a_usage_error(self):
        self.secret()
        result = self.run_wrapper(["online"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 64)

    def test_the_jev_commands_run_and_are_logged_under_a_fixed_name(self):
        self.secret()
        cases = {
            ("quality",): "quality",
            ("quality", "patch"): "quality patch",
            ("quality", "patch", "--base", "main"): "quality patch",
            ("quality", "src/", "--json"): "quality",
            # `patch` names the command only as the first word after it.
            ("quality", "src/", "patch"): "quality",
            ("security",): "security",
            ("security", "patch"): "security patch",
            ("security", "patch", "src/"): "security patch",
            ("security", "--run", "latest"): "security",
            ("security", "src/", "patch"): "security",
            ("runs", "latest", "assertions", "assess"): "runs assertions assess",
            ("runs", "run_0123abcdef", "assertions", "assess", "--changed"): "runs assertions assess",
        }
        for args, name in cases.items():
            with self.subTest(args=args):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.run_wrapper(["online", *args], {"SUPERCOV_JEV": "always"})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.seen(result)["argv"], list(args))
                self.assertEqual({fields["cmd"] for fields in self.log_fields()}, {name})

    def test_anything_else_is_a_usage_error_and_never_starts_the_binary(self):
        # With the key set and the user agreed, the key still must not reach a test command or
        # any other Supercov command. Exit 64, no binary, no log line.
        self.secret()
        self.assert_online_refused([
            ["--", "pytest"],
            ["pytest"],
            ["--sandbox", "--", "pytest"],
            ["--exact-attribution", "--", "pytest"],
            ["diff", "a", "latest"],
            ["report"],
            ["merge"],
            ["docs", "cli"],
            ["unknown-command"],
            ["quality", "gaps"],
            ["quality", "file", "src/a.py"],
            ["quality", "clean"],
            ["security", "show"],
            ["security", "diff", "a", "b"],
            ["quality", "--help"],
            ["quality", "-h"],
            ["security", "patch", "-h"],
            ["security", "--help"],
            ["quality", "src/", "-h"],
            ["quality", "--", "pytest"],
            ["security", "--dry-run", "--", "pytest"],
            ["runs"],
            ["runs", "latest"],
            ["runs", "latest", "gaps"],
            ["runs", "latest", "assertions"],
            ["runs", "latest", "assertions", "--weak"],
            # `assess` must stand right after `assertions`, and `assertions` right after the id.
            ["runs", "latest", "gaps", "assess"],
            ["runs", "latest", "assess"],
            ["runs", "assess"],
            ["runs", "latest", "--json", "assertions", "assess"],
            ["runs", "latest", "assertions", "--json", "assess"],
            ["runs", "latestx", "assertions", "assess"],
            ["runs", "mutants", "assertions", "assess"],
            ["runs", "--json", "latest", "assertions", "assess"],
            ["runs", "latest", "assertions", "assess", "--", "pytest"],
        ])

    def test_every_reader_of_a_saved_assessment_is_refused_online_with_the_offline_form(self):
        # The reader needs no key and no network, so it must never run with the key. The message
        # says what to run instead; the offline form is allowed (see Offline).
        self.secret()
        readers = [("quality", word) for word in sorted(READ_ONLY_QUALITY)]
        readers += [("security", word) for word in sorted(READ_ONLY_SECURITY)]
        for command, word in readers:
            with self.subTest(command=command, word=word):
                result = self.run_wrapper(["online", command, word, "latest"], {"SUPERCOV_JEV": "always"})
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertEqual(self.log_text(), "")
                # `clean` deletes the saved assessments; the others only read them.
                what = "removes saved assessments" if word == "clean" else "reads a saved assessment"
                self.assertIn(f"`{command} {word}` {what} and needs no key or network", result.stderr)
                self.assertIn(f"run it offline: +supercov {command} {word}", result.stderr)

    def test_the_reason_for_a_reader_does_not_end_in_dots_and_clean_is_no_read(self):
        self.secret()
        result = self.run_wrapper(["online", "quality", "clean", "--keep", "1"], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 64)
        self.assertEqual(
            result.stderr,
            "+supercov: refused online: `quality clean` removes saved assessments and needs no key or "
            "network; run it offline: +supercov quality clean (same arguments). Online runs only `quality`, "
            "`security` (each with `patch`) and `runs <id> assertions assess`; other commands go through "
            "the offline form, if it allows them\n")
        self.assertNotIn("...", result.stderr)
        self.assertNotIn("reads a saved assessment", result.stderr)

    def test_an_unlisted_word_is_refused_online_too_and_is_never_logged_as_a_send(self):
        self.secret()
        for word in UNLISTED_SECURITY:
            with self.subTest(word=word):
                result = self.run_wrapper(["online", "security", word], {"SUPERCOV_JEV": "always"})
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertEqual(self.log_text(), "")
                self.assertIn(f"`security {word}` removes saved assessments and calls no Jev", result.stderr)
                self.assertNotIn("run it offline", result.stderr, "the offline form refuses it as well")

    def test_the_other_online_refusals_say_why(self):
        self.secret()
        cases = [
            (["--", "pytest"], "a `--` would start a test command with the key"),
            (["quality", "--", "pytest"], "a `--` would start a test command with the key"),
            (["-h"], "a help flag needs no key"),
            (["--help"], "a help flag needs no key"),
            (["quality", "--help"], "a help flag needs no key"),
            (["runs", "latest", "assertions", "assess", "-h"], "a help flag needs no key"),
            (["diff", "a", "b"], "`diff` is no Jev command"),
        ]
        for args, reason in cases:
            with self.subTest(args=args):
                result = self.run_wrapper(["online", *args], {"SUPERCOV_JEV": "always"})
                self.assertEqual(result.returncode, 64)
                self.assertIn(reason, result.stderr)
                self.assertIn("other commands go through the offline form, if it allows them", result.stderr)

    def assert_online_refused(self, cases, extra=None):
        for args in cases:
            with self.subTest(args=args):
                result = self.run_wrapper(["online", *args], {"SUPERCOV_JEV": "always", **(extra or {})})
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertEqual(result.stdout, "", "the binary must not run")
                self.assertEqual(self.log_text(), "")

    def test_a_usage_error_does_not_depend_on_the_host_or_key_state(self):
        result = self.run_wrapper(["online", "--", "pytest"], allow_online=False)
        self.assertEqual(result.returncode, 64)
        result = self.run_wrapper(["online", "diff"], {"SUPERCOV_JEV": "never"})
        self.assertEqual(result.returncode, 64)
        result = self.run_wrapper(["online", "report"], {"SUPERCOV_JEV": "always"})  # no key
        self.assertEqual(result.returncode, 64)

    def test_an_argument_with_a_newline_cannot_forge_a_log_line(self):
        self.secret()
        forged = "x\n2026-01-01T00:00:00Z mode=always approved=1 key=sops cmd=fake status=0"
        result = self.run_wrapper(["online", "quality", forged], {"SUPERCOV_JEV": "always"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([(f["cmd"], f["status"]) for f in self.log_fields()], [("quality", "started"), ("quality", "0")])
        self.assertNotIn("fake", self.log_text())

    def test_a_signal_reaches_the_binary_and_the_wrapper_exits_with_the_binary_s_status(self):
        # Sent to the wrapper's pid alone (`kill <pid>`), so nothing but the wrapper can pass it on.
        # Owner's decision of 2026-11-28 (H2): before, the wrapper replaced the status with 128+N whenever it had
        # passed a signal on, also when the binary handled it and exited 0. Now the status is the binary's own, and
        # the log names the signal in a separate field (`sig=`), only on the closing line.
        self.secret()
        for number in self.FORWARDED:
            for args, jev, expected, logged in ((["online", "quality"], "always", 0, "0"),
                                                (["online", "security"], "ask", 75, "dry-run")):
                with self.subTest(signal=number.name, jev=jev):
                    shutil.rmtree(self.state, ignore_errors=True)
                    process, prefix = self.launch(args, {"SUPERCOV_JEV": jev}, "FAKE_MARKER")
                    process.send_signal(number)
                    self.assertEqual(process.wait(timeout=15), expected)
                    received = Path(f"{prefix}.signal")
                    self.assertEqual(received.read_text(), str(int(number)), "the binary got the signal")
                    fields = self.log_fields()
                    self.assertEqual([f["status"] for f in fields], ["started", logged])
                    self.assertEqual([f["sig"] for f in fields], [None, number.name[3:]])
                    stderr = (prefix.parent / "wrapper-stderr").read_text()
                    self.assertEqual("dry run only" in stderr, jev == "ask", "a dry run that finished with 0 is a dry run")

    def test_the_exit_status_of_a_signal_is_130_143_129_and_131(self):
        self.assertEqual([128 + number for number in self.FORWARDED], [130, 143, 129, 131])

    def test_a_signal_to_the_whole_process_group_reaches_the_binary_once(self):
        # A terminal sends Ctrl-C to every process of its foreground process group, the wrapper
        # and the binary together. The binary used to get it twice: once from the terminal and
        # once from the wrapper's forwarding (measured 2026-11-28, 2 of 2 runs). The binary now
        # has a session of its own, so only the forward reaches it. The wrapper stands at the
        # head of its group here, so `killpg` hits exactly what a terminal would.
        self.secret()
        cases = (
            (signal.SIGINT, "always", "quality"),
            (signal.SIGINT, "ask", "security"),
            (signal.SIGTERM, "always", "quality"),
            (signal.SIGHUP, "always", "quality"),
            (signal.SIGQUIT, "always", "quality"),
        )
        for number, jev, command in cases:
            with self.subTest(signal=number.name, jev=jev):
                shutil.rmtree(self.state, ignore_errors=True)
                process, prefix = self.launch(
                    ["online", command], {"SUPERCOV_JEV": jev}, "FAKE_COUNT", start_new_session=True)
                where = json.loads(Path(f"{prefix}.ready").read_text())
                self.assertEqual(os.getpgid(process.pid), process.pid, "the wrapper heads its group")
                os.killpg(process.pid, number)
                self.assertEqual(process.wait(timeout=15), 75 if jev == "ask" else 0, "the binary's own status (H2)")
                counts = json.loads(Path(f"{prefix}.counts").read_text())
                self.assertEqual(counts, {str(int(number)): 1}, "the binary must get the signal exactly once")
                self.assertEqual(self.statuses(), ["started", "dry-run" if jev == "ask" else "0"])
                self.assertEqual([f["sig"] for f in self.log_fields()], [None, number.name[3:]])
                # How: the binary is a session leader of its own, not just a group leader (that
                # would stop it at the first terminal read, see Terminal).
                self.assertNotEqual(where["sid"], process.pid, "the binary must not share the wrapper's session")
                self.assertEqual((where["sid"], where["pgid"]), (where["pid"], where["pid"]))

    def test_a_second_signal_from_the_user_is_passed_on_too(self):
        # Ctrl-C twice is the user's own "quit now": both must reach the binary.
        self.secret()
        process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_COUNT")
        process.send_signal(signal.SIGINT)
        time.sleep(0.15)  # two signals in quick succession can merge into one before Python sees them
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=15), 0, "the binary counted both and exited 0")
        counts = json.loads(Path(f"{prefix}.counts").read_text())
        self.assertEqual(sum(counts.values()), 2, counts)
        self.assertEqual(set(counts), {"2"})

    def test_the_first_signal_is_the_one_the_log_names(self):
        # H2: the exit status is the binary's (it exits 0 here); only the log field `sig` names the first signal.
        self.secret()
        process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_COUNT")
        process.send_signal(signal.SIGINT)
        time.sleep(0.15)
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=15), 0)
        self.assertEqual(json.loads(Path(f"{prefix}.counts").read_text()), {"2": 1, "15": 1})
        self.assertEqual(self.statuses(), ["started", "0"])
        self.assertEqual([f["sig"] for f in self.log_fields()], [None, "INT"])

    def test_only_the_four_terminal_and_kill_signals_are_passed_on(self):
        # A resize, a broken pipe or a continue reaches the wrapper only; the binary must not
        # see them, and the wrapper must go on running.
        self.secret()
        process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_COUNT")
        for number in (signal.SIGWINCH, signal.SIGPIPE, signal.SIGCONT):
            process.send_signal(number)
            time.sleep(0.1)
            self.assertIsNone(process.poll(), f"the wrapper ended on {number.name}")
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=15), 0, "the binary's own status")
        self.assertEqual(json.loads(Path(f"{prefix}.counts").read_text()), {"2": 1})

    class FakeChild:
        """Stands in for the binary: records every signal sent to its process group (the wrapper uses `killpg`,
        so that the children of the binary get it too, L8). `during_wait` runs inside wait()."""

        pid = 4242424  # never signalled for real: `killpg` is replaced by `Online.killpg_into`

        def __init__(self, during_wait=None):
            self.sent = []
            self.during_wait = during_wait

        def wait(self):
            if self.during_wait:
                self.during_wait()
            return 0

    @contextlib.contextmanager
    def killpg_into(self, child):
        """While active, `os.killpg(child.pid, n)` records n in `child.sent`; any other group is an error."""
        def killpg(pid, number):
            self.assertEqual(pid, child.pid, "a signal goes to the process group of the binary and to no other")
            child.sent.append(number)

        with unittest.mock.patch.object(os, "killpg", killpg):
            yield

    def run_child_with(self, child, before_start=None):
        module = self.load_wrapper()
        self.sentinels()

        def popen(*_args, **kwargs):
            self.assertTrue(kwargs.get("start_new_session"), "the binary needs a session of its own")
            if before_start:
                before_start()
            return child

        with unittest.mock.patch.object(subprocess, "Popen", popen), self.killpg_into(child):
            result = module.run_child(["unused"], {})
        self.assert_handlers_stay(module)
        return result

    def test_each_signal_is_passed_on_exactly_once(self):
        # In process, so that nothing can merge or hide a second delivery: the fake child
        # records every call. A signal that arrives while the wrapper waits is passed on once.
        # H2: the binary (the fake returns 0 from wait) ended on its own, so the status is 0 and finished.
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), number))
                result = self.run_child_with(child)
                self.assertEqual(child.sent, [number])
                self.assertEqual(result, (0, True))

    def test_every_signal_that_arrives_before_the_binary_exists_is_passed_on_once_in_order(self):
        def two_signals():
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGTERM)

        child = self.FakeChild()
        result = self.run_child_with(child, before_start=two_signals)
        self.assertEqual(child.sent, [signal.SIGINT, signal.SIGTERM])
        self.assertEqual(result, (0, True), "H2: the binary exists by now, so its own status counts")

    def test_a_signal_that_arrives_while_the_early_ones_are_passed_on_is_sent_once(self):
        # The handler sends it right away (the binary exists by then); the replay of the early
        # signals must not send it a second time.
        child = self.FakeChild()
        module = self.load_wrapper()
        self.sentinels()

        def killpg(pid, number):
            self.assertEqual(pid, child.pid)
            child.sent.append(number)
            if number == signal.SIGINT:
                os.kill(os.getpid(), signal.SIGHUP)

        def popen(*_args, **_kwargs):
            os.kill(os.getpid(), signal.SIGINT)
            return child

        with unittest.mock.patch.object(subprocess, "Popen", popen), unittest.mock.patch.object(os, "killpg", killpg):
            result = module.run_child(["unused"], {})
        self.assertEqual(child.sent, [signal.SIGINT, signal.SIGHUP])
        self.assertEqual(result, (0, True))

    def test_a_run_without_a_signal_passes_nothing_on_and_is_finished(self):
        child = self.FakeChild()
        self.assertEqual(self.run_child_with(child), (0, True))
        self.assertEqual(child.sent, [])

    def test_a_signal_before_the_start_stops_the_start(self):
        # The user said stop while the record was begun (a lock wait of up to two seconds). The binary
        # would send source code to Jev; it must not start at all. Status 128+N, nothing sent.
        module = self.load_wrapper()
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                self.sentinels()
                started = []

                def popen(*_args, **_kwargs):
                    started.append(True)
                    return self.FakeChild()

                with unittest.mock.patch.object(subprocess, "Popen", popen), module.Signals() as signals:
                    os.kill(os.getpid(), number)
                    result = module.run_child(["unused"], {}, signals)
                self.assertEqual((result, started, signals.received), ((128 + number, False), [], [number]))
                self.assertEqual(signals.forwarded, [], "nothing was started, so nothing was passed on")
                self.assert_handlers_stay(module)

    def test_a_signal_after_the_binary_has_ended_is_late_and_changes_nothing(self):
        module = self.load_wrapper()
        self.sentinels()
        child = self.FakeChild()
        with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                module.Signals() as signals, self.killpg_into(child):
            result = module.run_child(["unused"], {}, signals)
            # The handlers stay for the rest of the call: the record's end and the closing log line.
            for number in self.FORWARDED:
                self.assertEqual(signal.getsignal(number), signals.handle, number.name)
            os.kill(os.getpid(), signal.SIGINT)
            os.kill(os.getpid(), signal.SIGHUP)
        self.assertEqual(result, (0, True))
        self.assertEqual((signals.received, signals.late, child.sent), ([], [signal.SIGINT, signal.SIGHUP], []))
        self.assertEqual(signals.forwarded, [])
        self.assert_handlers_stay(module)

    def test_a_signal_during_the_run_is_passed_on_and_a_later_one_is_late(self):
        # H2: the binary ended on its own (the fake returns 0), so the status is its own, not 128+N.
        module = self.load_wrapper()
        self.sentinels()
        child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), signal.SIGINT))
        with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                module.Signals() as signals, self.killpg_into(child):
            result = module.run_child(["unused"], {}, signals)
            os.kill(os.getpid(), signal.SIGTERM)
        self.assertEqual(result, (0, True))
        self.assertEqual((signals.received, signals.late, child.sent), ([signal.SIGINT], [signal.SIGTERM], [signal.SIGINT]))
        self.assertEqual(signals.forwarded, [signal.SIGINT])
        self.assert_handlers_stay(module)

    def test_a_signal_that_ends_the_binary_still_gives_128_plus_the_signal_and_is_not_finished(self):
        # The binary leaves by the signal (wait() returns -N): its status is 128+N by the shell's rule, and the
        # call counts as interrupted, so a dry run is no finished dry run (the caller shows no "dry run only").
        module = self.load_wrapper()
        self.sentinels()
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), number))
                child.wait = lambda during=child.during_wait: (during(), -int(number))[1]
                with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                        module.Signals() as signals, self.killpg_into(child):
                    result = module.run_child(["unused"], {}, signals)
                self.assertEqual(result, (128 + number, False))
                self.assertEqual(signals.forwarded, [number])

    def test_a_binary_that_fails_after_a_signal_is_not_a_finished_dry_run_and_one_that_exits_0_is(self):
        # `finished` is False when a forwarded signal is followed by a non-zero status, and only then.
        module = self.load_wrapper()
        self.sentinels()
        for code, finished in ((0, True), (3, False), (130, False)):
            with self.subTest(code=code):
                child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), signal.SIGINT))
                child.wait = lambda during=child.during_wait, code=code: (during(), code)[1]
                with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                        module.Signals() as signals, self.killpg_into(child):
                    result = module.run_child(["unused"], {}, signals)
                self.assertEqual(result, (code, finished))
        child = self.FakeChild()  # no signal: any status is finished
        child.wait = lambda: 3
        with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                module.Signals() as signals, self.killpg_into(child):
            self.assertEqual(module.run_child(["unused"], {}, signals), (3, True))

    def test_a_signal_is_passed_on_to_the_process_group_of_the_binary(self):
        # L8: the binary leads its own session, so its group is its pid; `killpg` reaches its children too.
        module = self.load_wrapper()
        self.sentinels()
        child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), signal.SIGTERM))
        calls = []
        with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                unittest.mock.patch.object(os, "killpg", lambda pid, number: calls.append((pid, int(number)))), \
                module.Signals() as signals:
            module.run_child(["unused"], {}, signals)
        self.assertEqual(calls, [(child.pid, int(signal.SIGTERM))])

    def test_a_signal_for_a_group_that_is_gone_costs_nothing(self):
        # The binary and its children may have ended between the signal and its delivery.
        module = self.load_wrapper()
        self.sentinels()
        child = self.FakeChild(during_wait=lambda: os.kill(os.getpid(), signal.SIGINT))

        def gone(_pid, _number):
            raise ProcessLookupError(3, "No such process")

        with unittest.mock.patch.object(subprocess, "Popen", lambda *_args, **_kwargs: child), \
                unittest.mock.patch.object(os, "killpg", gone), module.Signals() as signals:
            self.assertEqual(module.run_child(["unused"], {}, signals), (0, True))

    def test_the_log_is_opened_for_appending(self):
        # Two calls at the same time must not overwrite each other's lines: without O_APPEND each
        # writer seeks to the end once, and the second line replaces the first.
        module = self.load_wrapper()
        flags = []
        real_open = os.open

        def spy(path, flag, *rest):
            flags.append(flag)
            return real_open(path, flag, *rest)

        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}), \
                unittest.mock.patch.object(os, "open", spy):
            module.log_online("always", False, "sops", "quality", "started")
        self.assertEqual(len(flags), 1)
        self.assertTrue(flags[0] & os.O_APPEND, "the log must be opened with O_APPEND")
        self.assertEqual(len(self.log_fields()), 1)

    def test_a_signal_that_arrives_before_the_binary_exists_is_passed_on(self):
        # The handlers are installed before the binary starts. A signal in between has no child
        # to go to yet, so the wrapper passes it on right after the start. Done in process,
        # because the window is a few microseconds wide.
        module = self.load_wrapper()
        real_popen = subprocess.Popen
        sleeper = [sys.executable, "-c",
                   "import signal, time\n"
                   "for n in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):\n"
                   "    signal.signal(n, signal.SIG_DFL)\n"
                   "time.sleep(5)"]
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                def popen_after_signal(*args, **kwargs):
                    os.kill(os.getpid(), number)
                    return real_popen(*args, stderr=subprocess.DEVNULL, **kwargs)

                self.sentinels()
                started = time.monotonic()
                with unittest.mock.patch.object(subprocess, "Popen", popen_after_signal):
                    result = module.run_child(sleeper, dict(os.environ))
                # The sleeper leaves by the signal: 128+N, and the call counts as interrupted.
                self.assertEqual(result, (128 + number, False))
                self.assertLess(time.monotonic() - started, 4, "the binary was not stopped")
                self.assert_handlers_stay(module)

    def test_a_log_that_cannot_be_written_never_hides_the_exit_status(self):
        self.secret()
        blocker = self.dir / "state-is-a-file"
        blocker.write_text("not a directory")
        cases = (
            ("always", ["online", "quality"], "3", 3),
            ("always", ["online", "quality"], "0", 0),
            ("ask", ["online", "security"], "0", 75),
            ("ask", ["online", "--approved", "security"], "5", 5),
        )
        for jev, args, fake_exit, expected in cases:
            with self.subTest(jev=jev, args=args, fake_exit=fake_exit):
                result = self.run_wrapper(
                    args, {"SUPERCOV_JEV": jev, "XDG_STATE_HOME": str(blocker), "FAKE_EXIT": fake_exit})
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertIn("cannot write the online log", result.stderr)
                self.assertEqual(self.seen(result)["argv"][0], args[-1], "the binary ran")

    def test_a_binary_that_cannot_start_gives_78_and_the_log_shows_it(self):
        self.secret()
        self.fake_real.unlink()
        for jev, args, last in (("always", ["online", "quality"], "78"), ("ask", ["online", "security"], "78")):
            with self.subTest(jev=jev):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.run_wrapper(args, {"SUPERCOV_JEV": jev})
                self.assertEqual(result.returncode, 78)
                self.assertIn("cannot start", result.stderr)
                self.assertEqual(self.statuses(), ["started", last])
                # No dry run was shown, so the user must not be told to ask and repeat with `--approved`.
                self.assertNotIn("dry run only", result.stderr)


class Terminal(Case):
    """The wrapper on a real terminal: a pty, whose driver turns a key into a signal for the
    foreground process group, exactly as a terminal window does. Skipped where no pty can be
    opened (for example in a build sandbox)."""

    def setUp(self):
        super().setUp()
        if not hasattr(os, "login_tty"):
            self.skipTest("os.login_tty needs Python 3.11")
        self.master = None
        self.written = ""

    def close_master(self):
        if self.master is not None:
            os.close(self.master)
            self.master = None

    def output(self):
        """Everything the wrapper and the binary wrote to the terminal so far (also what an earlier call read)."""
        while self.master is not None and select.select([self.master], [], [], 0)[0]:
            try:
                data = os.read(self.master, 4096)
            except OSError:
                break
            if not data:
                break
            self.written += data.decode(errors="replace")
        return self.written

    def finish(self, process, timeout=15):
        """Wait for the wrapper and read the terminal meanwhile: once the last process has gone,
        the pty may drop what the master has not read yet. Returns the wrapper's exit status."""
        deadline = time.monotonic() + timeout
        while process.poll() is None:
            self.output()
            if time.monotonic() > deadline:
                self.fail(f"the wrapper did not end; terminal output so far: {self.written!r}")
            time.sleep(0.02)
        self.output()
        return process.returncode

    def launch_on_terminal(self, variable):
        """Start `online quality` as the session leader of a new terminal; return (process, prefix)."""
        try:
            self.master, slave = os.openpty()
        except OSError as error:
            self.skipTest(f"no pty here: {error}")
        self.addCleanup(self.close_master)
        prefix = Path(tempfile.mkdtemp(dir=self.dir)) / "fake"
        try:
            process = subprocess.Popen(
                [str(self.wrapper()), "online", "quality"],
                env=self.environment({"SUPERCOV_JEV": "always", variable: str(prefix)}),
                cwd=self.work, preexec_fn=lambda: os.login_tty(slave))  # new session, the pty as controlling terminal
        except (OSError, subprocess.SubprocessError) as error:
            self.skipTest(f"cannot give the wrapper a controlling terminal: {error}")
        finally:
            os.close(slave)
        self.addCleanup(self.reap, process, prefix)
        self.wait_ready(process, prefix)
        return process, prefix

    def counts(self, prefix):
        return json.loads(Path(f"{prefix}.counts").read_text())

    def test_ctrl_c_reaches_the_binary_once(self):
        self.secret()
        process, prefix = self.launch_on_terminal("FAKE_COUNT")
        # H2: the counting fake handles the signal and exits 0, so the wrapper exits 0 and the log names the signal.
        os.write(self.master, b"\x03")  # ^C: the driver sends SIGINT to the foreground group
        self.assertEqual(self.finish(process), 0, self.written)
        self.assertEqual(self.counts(prefix), {"2": 1}, "SIGINT must reach the binary once, not twice")
        self.assertEqual(self.statuses(), ["started", "0"])
        self.assertEqual([f["sig"] for f in self.log_fields()], [None, "INT"])

    def test_ctrl_backslash_reaches_the_binary_once(self):
        self.secret()
        process, prefix = self.launch_on_terminal("FAKE_COUNT")
        os.write(self.master, b"\x1c")  # ^\: SIGQUIT to the foreground group
        self.assertEqual(self.finish(process), 0, self.written)
        self.assertEqual(self.counts(prefix), {"3": 1})
        self.assertEqual(self.statuses(), ["started", "0"])
        self.assertEqual([f["sig"] for f in self.log_fields()], [None, "QUIT"])

    def test_closing_the_terminal_reaches_the_binary_once(self):
        # Without the wrapper's forward, a binary in its own session outlives its terminal.
        self.secret()
        process, prefix = self.launch_on_terminal("FAKE_COUNT")
        self.close_master()  # the kernel sends SIGHUP to the foreground group
        self.assertEqual(process.wait(timeout=15), 0)
        self.assertEqual(self.counts(prefix), {"1": 1})
        self.assertEqual(self.statuses(), ["started", "0"])
        self.assertEqual([f["sig"] for f in self.log_fields()], [None, "HUP"])

    def test_a_terminal_resize_reaches_the_wrapper_only(self):
        # Measured 2026-11-28: a resize signals the terminal's foreground group (SIGWINCH). The binary has a
        # session of its own, so it does not see it. First a control: a probe in the wrapper's place does.
        import fcntl
        import struct
        import termios
        self.secret()
        probe_file = self.dir / "probe-winch"
        probe = ("import signal, time\n"
                 f"signal.signal(signal.SIGWINCH, lambda *_: open({str(probe_file)!r}, 'w').write('winch'))\n"
                 "time.sleep(5)\n")
        self.master, slave = os.openpty()
        self.addCleanup(self.close_master)
        probe_process = subprocess.Popen([sys.executable, "-c", probe], preexec_fn=lambda: os.login_tty(slave))
        os.close(slave)
        self.addCleanup(probe_process.kill)
        time.sleep(0.5)
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        deadline = time.monotonic() + 5
        while not probe_file.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(probe_file.exists(), "control: a resize signals the foreground group of the terminal")
        probe_process.kill()
        probe_process.wait()
        self.close_master()
        process, prefix = self.launch_on_terminal("FAKE_COUNT")
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
        time.sleep(0.5)
        self.assertIsNone(process.poll(), "the wrapper goes on after a resize")
        os.write(self.master, b"\x03")
        self.assertEqual(self.finish(process), 0, self.written)
        self.assertEqual(self.counts(prefix), {"2": 1}, "the binary saw the Ctrl-C and no SIGWINCH (28)")

    def test_the_binary_can_still_read_from_and_write_to_the_terminal(self):
        # Measured 2026-11-28: a child in a process group of its own (not a session of its own)
        # stops at its first read (SIGTTIN) or write (SIGTTOU with TOSTOP), and the wrapper waits
        # for ever. A session of its own has no such job control.
        self.secret()
        process, prefix = self.launch_on_terminal("FAKE_STDIN")
        os.write(self.master, b"typed at the terminal\n")
        status = self.finish(process, timeout=10)  # fails when the binary hangs on the terminal
        self.assertEqual(status, 0, self.written)
        self.assertEqual(prefix.read_text(), "typed at the terminal\n")
        self.assertIn('"argv"', self.written, "the binary's own output reaches the terminal")


# ---------------------------------------------------------------------------------------------
# The usage record. The cases are the fixtures: trimmed, anonymised snapshots of real Supercov
# 4.28.0 calls (fixtures/anonymise.py names the capture and what was replaced). The numbers below
# were read from those files by hand, not taken from the wrapper's output.
# ---------------------------------------------------------------------------------------------
SOURCE_MARKER = "SOURCE-TEXT-MARKER-5d1e"
MISSING = object()  # `assessment_dir(requests=MISSING)`: the summary has no `requests` at all
SNAPSHOT_ID = {"quality-sent": "q_1c1720ad0f9472c0", "quality-cached": "q_e2f25acde6a436cb",
               "quality-dir": "q_4609107d5cc1597c", "security": "q_1c398857acca7f1d"}
RUN_ID = "run_80299c0c4ac7e3f7"
# case: (lane directory, files, input tokens, output tokens, input tokens from cache)
CASES = {
    "quality-sent": ("quality", 1, 7570, 218, 0),
    "quality-cached": ("quality", 1, 0, 0, 7570),
    "quality-dir": ("quality", 8, 30337, 1744, 0),
    "security": ("security", 19, 81755, 4465, 0),
}
CALL_COLUMNS = ["id", "started_at", "phase", "mode", "approved", "approval_note", "subcommand", "repo",
                "snapshot", "supercov_version", "model", "input_tokens", "output_tokens",
                "cached_input_tokens", "est_usd", "status", "finished_at", "note"]
STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
USAGE_PREFIX = "+supercov: usage record not written:"


def utc(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


class UsageCase(Case):
    JEV = {"SUPERCOV_JEV": "always"}

    def setUp(self):
        super().setUp()
        self.secret()
        self.db_path = self.state / "supercov" / "usage.db"

    # --- what the fake binary leaves behind -------------------------------------------------
    def copy_of(self, case, snapshot_dir=None):
        """A FAKE_COPY entry: the fixture `case` lands in the lane's snapshots directory of the repository."""
        lane = CASES[case][0]
        source = snapshot_dir or FIXTURES / case / SNAPSHOT_ID[case]
        return [str(source), str(self.work / ".supercov" / lane / "snapshots" / SNAPSHOT_ID[case])]

    def assessment_dir(self, sources=None, coverage_text=SOURCE_MARKER, name=RUN_ID, case="assess", requests=...,
                       summary=None):
        """A run directory as the fake writes it: the fixture's coverage and gzipped sources, with the
        marker where Supercov puts source text. Returns the FAKE_COPY entry. `case` is the fixture
        (`assess`: the first call, 35 requests; `assess-reused`: the same call again, 0 requests and every
        answer reused). `requests` replaces `summary.requests` when given (MISSING removes it); `summary`
        is a dict of further summary keys to replace (MISSING removes the key)."""
        coverage = json.loads((FIXTURES / case / RUN_ID / "assertion-coverage.json").read_text())
        for statement in coverage["statements"]:
            statement["text"] = coverage_text
        changes = dict(summary or {})
        if requests is not ...:
            changes["requests"] = requests
        for key, value in changes.items():
            if value is MISSING:
                coverage["summary"].pop(key)
            else:
                coverage["summary"][key] = value
        keys = json.loads((FIXTURES / case / RUN_ID / "assertion-sources.keys.json").read_text())
        folder = Path(tempfile.mkdtemp(dir=self.dir)) / name
        folder.mkdir()
        (folder / "assertion-coverage.json").write_text(json.dumps(coverage))
        if sources is None:
            sources = {key: f"{SOURCE_MARKER} text of {key}" for key in keys}
        import gzip
        (folder / "assertion-sources.json.gz").write_bytes(gzip.compress(json.dumps(sources).encode()))
        return [str(folder), str(self.work / ".supercov" / "runs" / name)]

    def edited_snapshot(self, case, edit):
        """A copy of a fixture snapshot with `edit(manifest, listing)` applied; returns its FAKE_COPY entry."""
        folder = Path(tempfile.mkdtemp(dir=self.dir)) / SNAPSHOT_ID[case]
        folder.mkdir()
        manifest = json.loads((FIXTURES / case / SNAPSHOT_ID[case] / "manifest.json").read_text())
        listing = json.loads((FIXTURES / case / SNAPSHOT_ID[case] / "files.json").read_text())
        edit(manifest, listing)
        (folder / "manifest.json").write_text(json.dumps(manifest))
        (folder / "files.json").write_text(json.dumps(listing))
        return self.copy_of(case, folder)

    # --- running ---------------------------------------------------------------------------
    def online(self, args, copies=(), extra=None, cwd=None, jev="always", approved=None, timeout=None):
        """`+supercov online [--approved] <args>` with the fake leaving `copies` behind. `--approved`
        is given in `ask` mode unless `approved` says otherwise."""
        env = {"SUPERCOV_JEV": jev, "FAKE_COPY": json.dumps(list(copies)), **(extra or {})}
        approval = ["--approved"] if (jev == "ask" if approved is None else approved) else []
        return self.run_wrapper(["online", *approval, *args], env, cwd=cwd, timeout=timeout)

    def hold(self):
        """Take the write lock of usage.db in another process. Returns the file whose creation lets go."""
        release = self.dir / "release"
        release.unlink(missing_ok=True)
        process = subprocess.Popen([sys.executable, "-c", HOLDER, str(self.db_path), str(release), "30"],
                                   stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.kill)
        self.addCleanup(process.wait)
        self.addCleanup(release.touch)
        self.assertEqual(process.stdout.readline().strip(), "locked")
        return release

    def usage_lines(self, result):
        return [line for line in result.stderr.splitlines() if line.startswith(USAGE_PREFIX)]

    # --- reading the database the way a user of sqlite3 would ----------------------------------
    def connect(self):
        return sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)

    def calls(self):
        with contextlib.closing(self.connect()) as conn:
            cursor = conn.execute(f"SELECT {', '.join(CALL_COLUMNS)} FROM call ORDER BY id")
            return [dict(zip(CALL_COLUMNS, row)) for row in cursor]

    def files(self, call_id=None):
        with contextlib.closing(self.connect()) as conn:
            if call_id is None:
                return conn.execute("SELECT call_id, path, bytes, sha256, cached FROM sent_file ORDER BY rowid").fetchall()
            return conn.execute("SELECT path, bytes, sha256, cached FROM sent_file WHERE call_id = ? ORDER BY rowid",
                                (call_id,)).fetchall()

    @staticmethod
    def fixture_files(case):
        listing = json.loads((FIXTURES / case / SNAPSHOT_ID[case] / "files.json").read_text())
        return [(f["path"], f["bytes"], f["sha256"], int(f["cached"])) for f in listing["files"]]

    def only_call(self):
        calls = self.calls()
        self.assertEqual(len(calls), 1, calls)
        return calls[0]


class UsageRecordFields(UsageCase):
    """What one call leaves in usage.db, lane by lane."""

    def test_a_finished_quality_call_is_one_complete_row(self):
        before = time.time()
        result = self.online(["quality", "scripts/dir02/file01.py"], [self.copy_of("quality-sent")])
        self.assertEqual(result.returncode, 0, result.stderr)
        after = time.time()
        row = self.only_call()
        self.assertEqual(row["id"], 1)
        self.assertEqual((row["phase"], row["mode"], row["approved"], row["approval_note"]),
                         ("online", "always", 1, None))
        self.assertEqual(row["subcommand"], "quality")
        self.assertEqual(row["repo"], os.path.realpath(self.work))
        self.assertEqual((row["snapshot"], row["supercov_version"], row["model"]),
                         ("q_1c1720ad0f9472c0", "4.28.0", "typesafe/jev-1.13"))
        self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"]), (7570, 218, 0))
        self.assertAlmostEqual(row["est_usd"], 7570 * 42e-9, places=12)
        self.assertAlmostEqual(row["est_usd"], 0.00031794, places=10)
        self.assertEqual(row["status"], 0)
        self.assertRegex(row["started_at"], STAMP)
        self.assertRegex(row["finished_at"], STAMP)
        self.assertTrue(utc(before - 1) <= row["started_at"] <= row["finished_at"] <= utc(after + 1),
                        (row["started_at"], row["finished_at"], utc(before), utc(after)))
        self.assertIsNone(row["note"])
        self.assertEqual(self.files(1), [("scripts/dir02/file01.py", 20883, self.fixture_files("quality-sent")[0][2], 0)])

    def test_the_row_exists_before_the_binary_starts_and_is_filled_in_afterwards(self):
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_USAGE_DB": str(self.db_path)})
        # The fake looks at the database right after the wrapper started it. The database is created
        # by the wrapper, so the fake's first look would fail if the row came later.
        self.assertEqual(result.returncode, 0, result.stderr)
        seen = self.seen(result)
        self.assertEqual(seen["db_at_start"], [[None, None, None, "online", "quality", None]])
        self.assertEqual(seen["files_at_start"], 0)
        row = self.only_call()
        self.assertEqual((row["status"], row["input_tokens"]), (0, 7570))
        self.assertIsNotNone(row["finished_at"])

    def test_every_lane_of_the_fixtures_gives_its_files_and_tokens(self):
        for case, (lane, count, tokens_in, tokens_out, tokens_cached) in CASES.items():
            for subcommand in (lane, f"{lane} patch"):
                with self.subTest(case=case, subcommand=subcommand):
                    shutil.rmtree(self.state, ignore_errors=True)
                    shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                    result = self.online(subcommand.split(), [self.copy_of(case)])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    row = self.only_call()
                    self.assertEqual(row["subcommand"], subcommand)
                    self.assertEqual(row["snapshot"], SNAPSHOT_ID[case])
                    self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"]),
                                     (tokens_in, tokens_out, tokens_cached))
                    self.assertAlmostEqual(row["est_usd"], tokens_in * 42e-9, places=12)
                    files = self.files(1)
                    self.assertEqual(len(files), count)
                    self.assertEqual(files, self.fixture_files(case))
                    self.assertEqual(len({path for path, *_ in files}), count, "one row per file")

    def test_a_directory_argument_gives_the_files_not_the_arguments(self):
        # `manifest.paths` holds the one argument; `files.json` holds the 8 files that were sent.
        manifest = json.loads((FIXTURES / "quality-dir" / SNAPSHOT_ID["quality-dir"] / "manifest.json").read_text())
        self.assertEqual(len(manifest["paths"]), 1)
        self.online(["quality", "dir01/src/main/java"], [self.copy_of("quality-dir")])
        self.assertEqual(len(self.files(1)), 8)
        self.assertNotIn(manifest["paths"][0], [path for path, *_ in self.files(1)])

    def test_files_answered_from_the_cache_count_as_not_sent(self):
        self.online(["quality"], [self.copy_of("quality-cached")])
        row = self.only_call()
        self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"]), (0, 0, 7570))
        self.assertEqual(row["est_usd"], 0.0)
        self.assertEqual([cached for *_, cached in self.files(1)], [1])
        usage = json.loads(self.run_wrapper(["usage", "--json"]).stdout)
        self.assertEqual((usage["totals"]["files_sent"], usage["totals"]["files_cached"]), (0, 1))

    def test_only_snapshots_that_are_new_since_the_start_count(self):
        # An older snapshot of the same lane is in `.supercov/` when the call starts.
        self.work.joinpath(".supercov").mkdir()
        old_target = self.work / ".supercov" / "quality" / "snapshots" / SNAPSHOT_ID["quality-sent"]
        shutil.copytree(FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"], old_target)
        self.online(["quality"], [self.copy_of("quality-dir")])
        row = self.only_call()
        self.assertEqual(row["snapshot"], SNAPSHOT_ID["quality-dir"])
        self.assertEqual(row["input_tokens"], 30337)
        self.assertEqual(len(self.files(1)), 8)

    def test_a_snapshot_of_the_other_lane_is_not_this_calls(self):
        self.online(["security"], [self.copy_of("quality-sent")])
        row = self.only_call()
        self.assertEqual(row["note"], "no snapshot found")
        self.assertIsNone(row["snapshot"])
        self.assertEqual(self.files(1), [])

    def test_new_snapshots_are_added_up_in_the_order_of_their_ids(self):
        # Three ids: a set of strings has a different order in each process, so one run in which
        # the wrapper forgets to sort would pass by chance once in six; four runs, once in 1,296.
        copies = [self.copy_of("quality-sent"), self.copy_of("quality-cached"), self.copy_of("quality-dir")]
        for attempt in range(4):
            with self.subTest(attempt=attempt):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                self.online(["quality"], copies)
                row = self.only_call()
                self.assertEqual(row["snapshot"], "q_1c1720ad0f9472c0,q_4609107d5cc1597c,q_e2f25acde6a436cb")
                self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"]),
                                 (7570 + 30337, 218 + 1744, 7570))
                self.assertAlmostEqual(row["est_usd"], (7570 + 30337) * 42e-9, places=12)
                self.assertEqual([path for path, *_ in self.files(1)],
                                 [f[0] for case in ("quality-sent", "quality-dir", "quality-cached")  # by snapshot id
                                  for f in self.fixture_files(case)])
                self.assertEqual(row["supercov_version"], "4.28.0")

    def test_no_new_snapshot_keeps_the_row_with_a_note(self):
        result = self.online(["quality"], [], {"FAKE_EXIT": "3"})
        self.assertEqual(result.returncode, 3)
        row = self.only_call()
        self.assertEqual((row["status"], row["note"]), (3, "no snapshot found"))
        self.assertEqual((row["snapshot"], row["input_tokens"], row["est_usd"]), (None, None, None))
        self.assertIsNotNone(row["finished_at"])
        self.assertEqual(self.files(), [])

    def test_a_snapshot_of_another_schema_keeps_the_row_without_files(self):
        for schema in (5, 3, 100):  # a newer one and an older one: only 4 is read
            with self.subTest(schema=schema):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                entry = self.edited_snapshot("quality-sent", lambda manifest, listing: manifest.update(schema_version=schema))
                result = self.online(["quality"], [entry])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.usage_lines(result), [])
                row = self.only_call()
                self.assertEqual(row["note"], f"snapshot schema {schema} not understood")
                self.assertEqual((row["snapshot"], row["input_tokens"], row["status"]), (None, None, 0))
                self.assertEqual(self.files(), [])

    def test_a_snapshot_without_a_schema_version_is_not_understood_either(self):
        entry = self.edited_snapshot("quality-sent", lambda manifest, listing: manifest.pop("schema_version"))
        self.online(["quality"], [entry])
        self.assertEqual(self.only_call()["note"], "snapshot schema None not understood")

    def test_the_understood_snapshot_counts_when_another_one_is_not(self):
        other = self.edited_snapshot("quality-dir", lambda manifest, listing: manifest.update(schema_version=5))
        self.online(["quality"], [self.copy_of("quality-sent"), other])
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"]), (SNAPSHOT_ID["quality-sent"], 7570))
        self.assertEqual(row["note"], "snapshot schema 5 not understood")
        self.assertEqual(len(self.files(1)), 1)

    def test_a_missing_files_json_keeps_the_tokens(self):
        entry = self.copy_of("quality-sent")
        folder = Path(tempfile.mkdtemp(dir=self.dir)) / "q"
        shutil.copytree(FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"], folder)
        (folder / "files.json").unlink()
        entry[0] = str(folder)
        self.online(["quality"], [entry])
        row = self.only_call()
        self.assertEqual((row["input_tokens"], row["snapshot"]), (7570, SNAPSHOT_ID["quality-sent"]))
        self.assertIn(f"{SNAPSHOT_ID['quality-sent']} not read: No such file or directory", row["note"])
        self.assertIn("files.json", row["note"])
        self.assertEqual(self.files(), [])

    def test_an_unreadable_manifest_keeps_the_row(self):
        for text in ("{not json", "[]", '"text"', "", "null"):
            with self.subTest(manifest=text):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                folder = Path(tempfile.mkdtemp(dir=self.dir)) / "q"
                shutil.copytree(FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"], folder)
                (folder / "manifest.json").write_text(text)
                entry = self.copy_of("quality-sent")
                entry[0] = str(folder)
                result = self.online(["quality"], [entry])
                self.assertEqual(result.returncode, 0, result.stderr)
                row = self.only_call()
                self.assertTrue(row["note"].startswith(f"{SNAPSHOT_ID['quality-sent']} not read: "), row["note"])
                self.assertEqual((row["input_tokens"], row["snapshot"], row["status"]), (None, None, 0))
                self.assertEqual(self.files(), [])
                self.assertNotIn("\n", row["note"])

    def test_entries_and_counts_of_the_wrong_type_are_left_out(self):
        def damage(manifest, listing):
            manifest["usage_this_run"] = {"input_tokens": "7570", "output_tokens": True}
            manifest["usage_from_cache"] = [1]
            manifest["model"] = 4
            good = listing["files"][0]
            listing["files"] = [good, 7, {"bytes": 1}, {"path": 5},
                                {**good, "path": "second.py", "bytes": "big", "sha256": 3, "cached": "yes"}]
        self.online(["quality"], [self.edited_snapshot("quality-sent", damage)])
        row = self.only_call()
        self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"]), (None, None, None))
        self.assertIsNone(row["est_usd"])
        self.assertIsNone(row["model"])
        self.assertEqual(row["note"], "3 file entries not understood")
        files = self.files(1)
        self.assertEqual([path for path, *_ in files], ["scripts/dir02/file01.py", "second.py"])
        self.assertEqual(files[1][1:], (None, None, None))

    def test_a_file_at_the_size_limit_is_read_and_one_byte_more_is_not(self):
        limit = 8 * 1024 * 1024
        for extra, understood in ((0, True), (1, False)):
            for name in ("manifest.json", "files.json"):
                with self.subTest(name=name, extra=extra):
                    shutil.rmtree(self.state, ignore_errors=True)
                    shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                    folder = Path(tempfile.mkdtemp(dir=self.dir)) / "q"
                    shutil.copytree(FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"], folder)
                    text = (folder / name).read_bytes().rstrip()
                    (folder / name).write_bytes(text + b" " * (limit + extra - len(text)))
                    self.assertEqual((folder / name).stat().st_size, limit + extra)
                    entry = self.copy_of("quality-sent")
                    entry[0] = str(folder)
                    result = self.online(["quality"], [entry])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    row = self.only_call()
                    if understood:
                        self.assertEqual((row["input_tokens"], len(self.files(1)), row["note"]), (7570, 1, None))
                    else:
                        self.assertIn(f"{name} is larger than {limit} bytes", row["note"])
                        # The manifest is read first: when it is too large nothing of it is used.
                        self.assertEqual(row["input_tokens"], None if name == "manifest.json" else 7570)

    def test_a_binary_that_cannot_start_leaves_a_finished_row_with_status_78(self):
        self.fake_real.unlink()
        result = self.online(["quality"], [])
        self.assertEqual(result.returncode, 78)
        row = self.only_call()
        self.assertEqual((row["status"], row["note"]), (78, "no snapshot found"))
        self.assertIsNotNone(row["finished_at"])

    def test_the_exit_status_of_the_binary_is_in_the_row(self):
        self.online(["security"], [self.copy_of("security")], {"FAKE_EXIT": "5"})
        row = self.only_call()
        self.assertEqual((row["status"], row["input_tokens"]), (5, 81755))

    def test_a_refused_call_leaves_no_record_and_no_database(self):
        cases = (
            (["online", "quality"], {}, True),  # SUPERCOV_JEV unset
            (["online", "--check"], {}, True),
            (["online", "quality"], self.JEV, False),  # host option off
            (["online", "quality", "gaps"], self.JEV, True),
            (["quality"], {}, True),  # offline refusal
        )
        for args, extra, allow_online in cases:
            with self.subTest(args=args, allow_online=allow_online):
                self.run_wrapper(args, extra, allow_online=allow_online)
                self.assertFalse(self.db_path.exists())
        self.online(["quality"], [])
        self.assertTrue(self.db_path.exists(), "control: a call that starts the binary does create it")

    def test_a_coverage_run_and_other_offline_commands_leave_no_record(self):
        self.run_wrapper(["--", "pytest"])
        self.run_wrapper(["quality", "gaps"])
        self.assertFalse(self.db_path.exists())

    def test_the_online_log_is_written_as_before(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        self.assertEqual(self.statuses(), ["started", "0"])

    def test_the_log_directory_and_the_database_share_one_private_directory(self):
        self.online(["quality"], [])
        self.assertEqual(sorted(path.name for path in (self.state / "supercov").iterdir() if not path.name.startswith("usage.db-")),
                         ["online.log", "usage.db"])


class UsageRecordModes(UsageCase):
    def test_the_directory_is_private_and_the_database_is_a_wal_database_of_version_1(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        directory = self.state / "supercov"
        self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.db_path.stat().st_mode), 0o600)
        with contextlib.closing(self.connect()) as conn:
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_the_wal_and_shm_files_are_private_too(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        holder = sqlite3.connect(self.db_path)  # keeps the -wal and -shm files in place after the next call
        self.addCleanup(holder.close)
        holder.execute("SELECT count(*) FROM call").fetchone()
        self.online(["quality"], [])
        found = [path for path in self.db_path.parent.iterdir() if path.name.startswith("usage.db-")]
        self.assertEqual(sorted(path.name for path in found), ["usage.db-shm", "usage.db-wal"])
        for path in found:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, path.name)

    def test_the_modes_do_not_depend_on_the_umask(self):
        old = os.umask(0)
        self.addCleanup(os.umask, old)
        self.online(["quality"], [])
        self.assertEqual(stat.S_IMODE((self.state / "supercov").stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.db_path.stat().st_mode), 0o600)

    def test_a_directory_made_earlier_with_looser_rights_is_tightened(self):
        # online.log is written first and used to create the directory with the umask's mode.
        directory = self.state / "supercov"
        directory.mkdir(parents=True)
        directory.chmod(0o755)
        self.online(["quality"], [])
        self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)

    def test_a_directory_with_any_group_or_other_bit_is_tightened(self):
        # Review 2026-11-28: only 0755 was tested, so a check on the "other" bits alone passed.
        directory = self.state / "supercov"
        for mode in (0o750, 0o770, 0o710, 0o740, 0o705, 0o701, 0o707, 0o777, 0o755):
            with self.subTest(mode=oct(mode)):
                shutil.rmtree(self.state, ignore_errors=True)
                directory.mkdir(parents=True)
                directory.chmod(mode)
                result = self.online(["quality"], [])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.usage_lines(result), [])
                self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)

    def test_a_database_with_group_or_other_bits_is_tightened_to_0600(self):
        # The directory was tightened and the file was not: a database made by another tool, or by an
        # older version, kept its mode. The mode is set on the open descriptor, before SQLite opens it.
        self.online(["quality"], [])
        for mode in (0o644, 0o660, 0o640, 0o604, 0o666, 0o620, 0o602, 0o755):
            with self.subTest(mode=oct(mode)):
                self.db_path.chmod(mode)
                calls = len(self.calls())
                result = self.online(["quality"], [])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.usage_lines(result), [])
                self.assertEqual(stat.S_IMODE(self.db_path.stat().st_mode), 0o600)
                self.assertEqual(len(self.calls()), calls + 1, "the tightened database is used")
                for path in self.db_path.parent.iterdir():
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0, path.name)

    def test_a_database_without_group_or_other_bits_keeps_its_mode(self):
        # Only a looser mode is tightened: nothing else about the owner's choice is changed.
        self.online(["quality"], [])
        self.db_path.chmod(0o700)
        self.online(["quality"], [])
        self.assertEqual(stat.S_IMODE(self.db_path.stat().st_mode), 0o700)

    def test_opening_the_database_leaves_no_descriptor_behind(self):
        if not os.path.isdir("/dev/fd"):
            self.skipTest("no /dev/fd to count descriptors in")
        module = self.load_wrapper()
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            module.open_usage_db(create=True).close()  # the first call makes the file and its -wal and -shm files
            before = len(os.listdir("/dev/fd"))
            for _ in range(5):
                module.open_usage_db(create=True).close()
            self.assertEqual(len(os.listdir("/dev/fd")), before)

    def test_the_tables_columns_and_indexes_are_the_specified_ones(self):
        self.online(["quality"], [])
        with contextlib.closing(self.connect()) as conn:
            columns = {table: [(row[1], row[2], row[3], row[5]) for row in conn.execute(f"PRAGMA table_info({table})")]
                       for table in ("call", "sent_file")}
            indexes = sorted(conn.execute("SELECT name, tbl_name FROM sqlite_master WHERE type = 'index' "
                                          "AND name NOT LIKE 'sqlite_%'"))
            foreign = [(row[2], row[3], row[4]) for row in conn.execute("PRAGMA foreign_key_list(sent_file)")]
        self.assertEqual(columns["call"], [
            ("id", "INTEGER", 0, 1), ("started_at", "TEXT", 1, 0), ("phase", "TEXT", 1, 0), ("mode", "TEXT", 1, 0),
            ("approved", "INTEGER", 1, 0), ("approval_note", "TEXT", 0, 0), ("subcommand", "TEXT", 1, 0),
            ("repo", "TEXT", 1, 0), ("snapshot", "TEXT", 0, 0), ("supercov_version", "TEXT", 0, 0),
            ("model", "TEXT", 0, 0), ("input_tokens", "INTEGER", 0, 0), ("output_tokens", "INTEGER", 0, 0),
            ("cached_input_tokens", "INTEGER", 0, 0), ("est_usd", "REAL", 0, 0), ("status", "INTEGER", 0, 0),
            ("finished_at", "TEXT", 0, 0), ("note", "TEXT", 0, 0)])
        self.assertEqual(columns["sent_file"], [
            ("call_id", "INTEGER", 1, 0), ("path", "TEXT", 1, 0), ("bytes", "INTEGER", 0, 0),
            ("sha256", "TEXT", 0, 0), ("cached", "INTEGER", 0, 0)])
        self.assertEqual(indexes, [("call_started", "call"), ("sent_file_call", "sent_file")])
        self.assertEqual(foreign, [("call", "call_id", "id")])

    def test_the_connection_is_set_up_as_specified(self):
        # synchronous is a setting of the connection, not of the file: only the connection shows it.
        # SQLite's busy timeout is off on purpose: the wait is the wrapper's own loop (see `Retrying`).
        module = self.load_wrapper()
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            with contextlib.closing(module.open_usage_db(create=True)) as conn:
                self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 0)
                self.assertEqual(conn.execute("PRAGMA synchronous").fetchone()[0], 1)  # NORMAL
                self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                self.assertFalse(conn.in_transaction, "autocommit: the wrapper opens its transactions itself")
            with contextlib.closing(module.open_usage_db(create=False)) as conn:
                self.assertEqual(conn.execute("PRAGMA busy_timeout").fetchone()[0], 0)
                with self.assertRaises(sqlite3.OperationalError):
                    conn.execute("DELETE FROM call")  # a reader cannot write

    def test_the_reason_is_one_short_line(self):
        module = self.load_wrapper()
        self.assertEqual(module.reason(ValueError("a\n  b\t c")), "a b c")
        self.assertEqual(module.reason(KeyError()), "KeyError")
        self.assertEqual(module.reason(RuntimeError("x" * 1000)), "x" * 300)
        self.assertEqual(module.reason(OSError(2, "No such file or directory", "/p/f")), "No such file or directory: /p/f")
        self.assertEqual(module.reason(OSError(13, "Permission denied")), "Permission denied")
        self.assertEqual(module.reason(OSError("no errno")), "no errno")

    def test_a_second_call_adds_a_row_and_keeps_the_first(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        shutil.rmtree(self.work / ".supercov")
        self.online(["security"], [self.copy_of("security")])
        calls = self.calls()
        self.assertEqual([(c["id"], c["subcommand"], c["input_tokens"]) for c in calls],
                         [(1, "quality", 7570), (2, "security", 81755)])
        self.assertEqual([call_id for call_id, *_ in self.files()], [1] + [2] * 19)


class Retrying(Case):
    """The wait for a lock is a loop on the clock, so that it is two seconds of wall-clock time under any
    scheduling. Measured 2026-11-28: SQLite's own `timeout=2.0` took 2.19 s at normal priority and 7.4 s
    under `taskpolicy -b`. Here the clock is a fake one that the sleeps move."""

    def run_with_clock(self, operation, step=0.5):
        module = self.load_wrapper()
        clock = {"now": 100.0, "sleeps": []}

        def sleep(seconds):
            clock["sleeps"].append(seconds)
            clock["now"] += step

        with unittest.mock.patch.object(module.time, "monotonic", lambda: clock["now"]), \
                unittest.mock.patch.object(module.time, "sleep", sleep):
            try:
                result = module.retrying(operation)
            except sqlite3.OperationalError as error:
                result = error
        return result, clock

    @staticmethod
    def failing(times, message="database is locked"):
        calls = []

        def operation():
            calls.append(1)
            if len(calls) <= times:
                raise sqlite3.OperationalError(message)
            return "done"

        return operation, calls

    def test_a_lock_that_goes_away_gives_the_result(self):
        operation, calls = self.failing(3)
        result, clock = self.run_with_clock(operation)
        self.assertEqual((result, len(calls), len(clock["sleeps"])), ("done", 4, 3))
        self.assertEqual(set(clock["sleeps"]), {0.02})

    def test_a_lock_that_stays_is_given_up_at_two_seconds_on_the_clock(self):
        operation, calls = self.failing(10 ** 6)
        result, clock = self.run_with_clock(operation)
        self.assertIsInstance(result, sqlite3.OperationalError)
        self.assertEqual(str(result), "database is locked")
        # attempts at 0, 0.5, 1.0, 1.5 and 2.0 s: the fifth is at the deadline and is the last
        self.assertEqual((len(calls), len(clock["sleeps"]), clock["now"] - 100.0), (5, 4, 2.0))
        result, clock = self.run_with_clock(self.failing(10 ** 6)[0], step=0.3)
        self.assertLess(clock["now"] - 100.0, 2.0 + 0.3 + 1e-9, "never more than one sleep past the deadline")
        self.assertGreaterEqual(clock["now"] - 100.0, 2.0)

    def test_the_first_try_needs_no_sleep(self):
        result, clock = self.run_with_clock(lambda: 42)
        self.assertEqual((result, clock["sleeps"]), (42, []))

    def test_other_errors_are_not_waited_for(self):
        for error in (sqlite3.OperationalError("attempt to write a readonly database"),
                      sqlite3.DatabaseError("file is not a database"), OSError(13, "Permission denied"),
                      ValueError("database is locked")):
            with self.subTest(error=error):
                def operation(error=error):
                    raise error

                module = self.load_wrapper()
                slept = []
                with unittest.mock.patch.object(module.time, "sleep", slept.append):
                    with self.assertRaises(type(error)):
                        module.retrying(operation)
                self.assertEqual(slept, [])

    def test_a_table_lock_is_waited_for_too(self):
        operation, calls = self.failing(2, "database table is locked")
        self.assertEqual(self.run_with_clock(operation)[0], "done")


class UsageRecordApproval(UsageCase):
    def test_the_dry_run_gets_a_row_without_files_and_tokens(self):
        # The fake leaves a snapshot behind even in a dry run, which a real dry run does not:
        # the wrapper must not read it.
        result = self.online(["security"], [self.copy_of("security")], jev="ask", approved=False)
        self.assertEqual(result.returncode, 75, result.stderr)
        row = self.only_call()
        self.assertEqual((row["phase"], row["mode"], row["approved"], row["subcommand"]),
                         ("dry-run", "ask", 0, "security"))
        self.assertEqual((row["status"], row["snapshot"], row["input_tokens"], row["output_tokens"],
                          row["cached_input_tokens"], row["est_usd"], row["model"], row["supercov_version"],
                          row["note"]), (0, None, None, None, None, None, None, None, None))
        self.assertRegex(row["finished_at"], STAMP)
        self.assertEqual(self.files(), [])

    def test_a_failing_dry_run_records_its_own_exit_status(self):
        result = self.online(["security"], [], {"FAKE_EXIT": "2"}, jev="ask", approved=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.only_call()["status"], 2)

    def test_the_dry_run_row_exists_while_the_binary_runs(self):
        result = self.online(["security"], [], {"FAKE_USAGE_DB": str(self.db_path)}, jev="ask", approved=False)
        self.assertEqual(self.seen(result)["db_at_start"], [[None, None, None, "dry-run", "security", None]])

    def test_the_approved_flag_and_the_mode_decide_the_approved_column(self):
        cases = (
            ("ask", ["online", "--approved", "quality"], 1),
            ("always", ["online", "quality"], 1),
            ("always", ["online", "--approved", "quality"], 1),
            ("ask", ["online", "quality"], 0),
        )
        for jev, args, approved in cases:
            with self.subTest(jev=jev, args=args):
                shutil.rmtree(self.state, ignore_errors=True)
                self.run_wrapper(args, {"SUPERCOV_JEV": jev})
                row = self.only_call()
                self.assertEqual((row["mode"], row["approved"]), (jev, approved))
                self.assertEqual(row["phase"], "dry-run" if approved == 0 else "online")

    def test_the_approval_note_is_cut_to_200_characters(self):
        cases = {"": "", "short wording": "short wording", "a" * 199: "a" * 199, "b" * 200: "b" * 200,
                 "c" * 201: "c" * 200, "d" * 5000: "d" * 200, "ä" * 250: "ä" * 200}
        for note, stored in cases.items():
            with self.subTest(length=len(note), first=note[:1]):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.online(["quality"], [], {"SUPERCOV_APPROVAL_NOTE": note})
                self.assertEqual(self.usage_lines(result), [])
                self.assertEqual(self.only_call()["approval_note"], stored)

    def test_no_note_in_the_environment_is_no_note_in_the_row(self):
        self.online(["quality"], [])
        self.assertIsNone(self.only_call()["approval_note"])

    def test_a_byte_that_is_no_text_in_the_note_does_not_lose_the_record(self):
        env = self.environment({"SUPERCOV_JEV": "always", "FAKE_COPY": "[]", "SUPERCOV_APPROVAL_NOTE": "a\udcffb"})
        result = subprocess.run([str(self.wrapper()), "online", "quality"], env=env, capture_output=True, text=True,
                                cwd=self.work)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.usage_lines(result), [])
        self.assertEqual(self.only_call()["approval_note"], "a?b")


class UsageRecordAssess(UsageCase):
    ARGS = ["runs", RUN_ID, "assertions", "assess"]

    def test_the_summary_and_the_keys_of_the_sources_are_recorded(self):
        result = self.online(self.ARGS, [self.assessment_dir()])
        self.assertEqual(result.returncode, 0, result.stderr)
        row = self.only_call()
        self.assertEqual((row["subcommand"], row["phase"], row["snapshot"], row["model"]),
                         ("assess", "online", RUN_ID, "typesafe/jev-1.13"))
        self.assertEqual((row["input_tokens"], row["output_tokens"], row["cached_input_tokens"],
                          row["supercov_version"]), (89927, None, None, None))
        self.assertEqual(row["est_usd"], 0.0037769340000000005, "Supercov's own costUsd, not a product of ours")
        self.assertEqual(row["note"], "est_usd is costUsd from Supercov")
        self.assertEqual(self.files(1), [("scripts/dir02/file01.py", None, None, None),
                                         ("scripts/dir02/test/file29.py", None, None, None)])

    def test_latest_names_the_run_whose_result_changed_during_the_call(self):
        # Two older runs are in place before the call; the call writes a third.
        for name in ("run_00aa", "run_00bb"):
            older = self.assessment_dir(name=name, coverage_text="older")
            shutil.copytree(older[0], older[1])
        entry = self.assessment_dir()
        result = self.online(["runs", "latest", "assertions", "assess"], [entry])
        self.assertEqual(result.returncode, 0, result.stderr)
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"]), (RUN_ID, 89927))
        self.assertEqual(len(self.files(1)), 2)

    def test_latest_names_an_existing_run_that_the_call_rewrote(self):
        # Same run directory before and after; only its result file changed (here: grew).
        older = self.assessment_dir()
        shutil.copytree(older[0], older[1])
        coverage = Path(older[1]) / "assertion-coverage.json"
        coverage.write_text(json.dumps({"run": RUN_ID, "summary": {"inputTokens": 1, "costUsd": 0.5}}))
        self.online(["runs", "latest", "assertions", "assess"], [self.assessment_dir()])
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"]), (RUN_ID, 89927))

    COVERAGE_MTIME = 10 ** 18  # 2001-09-09: long before any test run

    def older_run(self, coverage_text=None):
        """A run that exists before the call, its result file dated far in the past. Returns that file."""
        older = self.assessment_dir()
        shutil.copytree(older[0], older[1])
        coverage = Path(older[1]) / "assertion-coverage.json"
        if coverage_text is not None:
            coverage.write_text(coverage_text)
        os.utime(coverage, ns=(self.COVERAGE_MTIME, self.COVERAGE_MTIME))
        return coverage

    def test_a_result_rewritten_in_place_with_the_same_size_is_this_calls(self):
        # Same inode, same size, only the modification time says that the call wrote it (review 2026-11-28:
        # a signature without the time missed this).
        coverage = self.older_run()
        before = coverage.stat()
        self.online(["runs", "latest", "assertions", "assess"], [self.assessment_dir()])
        after = coverage.stat()
        self.assertEqual((after.st_size, after.st_ino), (before.st_size, before.st_ino), "premise: only the time differs")
        self.assertNotEqual(after.st_mtime_ns, before.st_mtime_ns)
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"]), (RUN_ID, 89927))

    def test_a_result_rewritten_a_millisecond_later_is_this_calls(self):
        # The time is compared in nanoseconds: a call that rewrites the result within the same second is a change.
        coverage = self.older_run()
        before = coverage.stat()
        self.online(["runs", "latest", "assertions", "assess"], [self.assessment_dir()],
                    {"FAKE_AFTER": json.dumps([["utime", str(coverage), self.COVERAGE_MTIME + 1_000_000]])})
        after = coverage.stat()
        self.assertEqual((after.st_size, after.st_ino), (before.st_size, before.st_ino))
        self.assertEqual(after.st_mtime_ns - before.st_mtime_ns, 1_000_000)
        self.assertEqual(self.only_call()["snapshot"], RUN_ID)

    def test_a_result_of_another_size_with_the_same_time_is_this_calls(self):
        coverage = self.older_run()
        before = coverage.stat()
        self.online(["runs", "latest", "assertions", "assess"], [self.assessment_dir(coverage_text="a much longer text " * 20)],
                    {"FAKE_AFTER": json.dumps([["utime", str(coverage), self.COVERAGE_MTIME]])})
        after = coverage.stat()
        self.assertEqual((after.st_mtime_ns, after.st_ino), (before.st_mtime_ns, before.st_ino), "premise: only the size differs")
        self.assertNotEqual(after.st_size, before.st_size)
        self.assertEqual(self.only_call()["snapshot"], RUN_ID)

    def test_a_result_replaced_by_a_file_of_the_same_size_and_time_is_this_calls(self):
        text = '{"summary": {"inputTokens": 5}, "pad": "' + "x" * 100 + '"}'
        coverage = self.older_run(coverage_text=text)
        before = coverage.stat()
        self.online(["runs", "latest", "assertions", "assess"], [],
                    {"FAKE_AFTER": json.dumps([["replace", str(coverage), text.replace("x", "y")],
                                               ["utime", str(coverage), self.COVERAGE_MTIME]])})
        after = coverage.stat()
        self.assertEqual((after.st_size, after.st_mtime_ns), (before.st_size, before.st_mtime_ns), "premise: only the inode differs")
        self.assertNotEqual(after.st_ino, before.st_ino)
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"]), (RUN_ID, 5))

    def test_a_run_that_did_not_change_is_not_this_calls(self):
        older = self.assessment_dir()
        shutil.copytree(older[0], older[1])
        self.online(self.ARGS, [])  # the call fails before it writes anything
        row = self.only_call()
        self.assertEqual((row["note"], row["snapshot"], row["input_tokens"], row["est_usd"]),
                         ("no changed run found", None, None, None))
        self.assertEqual(self.files(), [])

    def test_a_named_run_is_not_replaced_by_another_one_that_changed(self):
        self.online(self.ARGS, [self.assessment_dir(name="run_00cc")])
        row = self.only_call()
        self.assertEqual((row["note"], row["snapshot"]), ("no changed run found", None))

    def test_two_runs_that_changed_are_not_guessed_between(self):
        self.online(["runs", "latest", "assertions", "assess"],
                    [self.assessment_dir(name="run_00aa"), self.assessment_dir(name="run_00bb")])
        row = self.only_call()
        self.assertEqual((row["note"], row["snapshot"], row["input_tokens"]), ("2 runs changed during the call, not one", None, None))
        self.assertEqual(self.files(), [])

    def test_missing_sources_keep_the_summary(self):
        entry = self.assessment_dir()
        (Path(entry[0]) / "assertion-sources.json.gz").unlink()
        self.online(self.ARGS, [entry])
        row = self.only_call()
        self.assertEqual((row["input_tokens"], row["snapshot"]), (89927, RUN_ID))
        self.assertIn("assertion-sources.json.gz not read: No such file or directory", row["note"])
        self.assertTrue(row["note"].startswith("est_usd is costUsd from Supercov; "), row["note"])
        self.assertEqual(self.files(), [])

    def test_sources_that_are_no_mapping_are_never_stored(self):
        # list() of a list would hand over the values, which are the source text.
        entry = self.assessment_dir(sources=[f"{SOURCE_MARKER} one", f"{SOURCE_MARKER} two"])
        self.online(self.ARGS, [entry])
        row = self.only_call()
        self.assertIn("assertion-sources.json.gz not read: not a mapping of path to text", row["note"])
        self.assertEqual(self.files(), [])
        self.assertNotIn(SOURCE_MARKER.encode(), self.db_path.read_bytes())

    def test_a_corrupt_or_truncated_sources_file_keeps_the_summary(self):
        import gzip
        good = gzip.compress(json.dumps({"a.py": "x" * 1000}).encode())
        for label, data in (("not gzip", b"plain text"), ("truncated", good[:-12]), ("not json", gzip.compress(b"{oops")),
                            ("empty", b"")):
            with self.subTest(label):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                entry = self.assessment_dir()
                (Path(entry[0]) / "assertion-sources.json.gz").write_bytes(data)
                result = self.online(self.ARGS, [entry])
                self.assertEqual(result.returncode, 0, result.stderr)
                row = self.only_call()
                self.assertEqual(row["input_tokens"], 89927)
                self.assertIn("assertion-sources.json.gz not read", row["note"])
                self.assertEqual(self.files(), [])

    def test_the_sources_limit_is_on_the_decompressed_size(self):
        import gzip
        limit = 64 * 1024 * 1024
        for extra, understood in ((0, True), (1, False)):
            with self.subTest(extra=extra):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                head = b'{"only/key.py": "'
                tail = b'"}'
                text = head + b"x" * (limit + extra - len(head) - len(tail)) + tail
                self.assertEqual(len(text), limit + extra)
                entry = self.assessment_dir()
                (Path(entry[0]) / "assertion-sources.json.gz").write_bytes(gzip.compress(text, compresslevel=1))
                self.online(self.ARGS, [entry])
                row = self.only_call()
                if understood:
                    self.assertEqual([path for path, *_ in self.files(1)], ["only/key.py"])
                else:
                    self.assertIn(f"assertion-sources.json.gz not read: assertion-sources.json.gz is larger than {limit} bytes",
                                  row["note"])
                    self.assertEqual(self.files(), [])

    def test_an_unreadable_summary_keeps_the_run_id(self):
        for text in ("{oops", "[]"):
            with self.subTest(text):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                entry = self.assessment_dir()
                (Path(entry[0]) / "assertion-coverage.json").write_text(text)
                result = self.online(self.ARGS, [entry])
                self.assertEqual(result.returncode, 0, result.stderr)
                row = self.only_call()
                self.assertEqual((row["snapshot"], row["input_tokens"], row["est_usd"], row["status"]), (RUN_ID, None, None, 0))
                self.assertTrue(row["note"].startswith("assertion-coverage.json not read: "), row["note"])
                self.assertEqual(self.files(), [])

    def test_a_summary_of_the_wrong_type_gives_no_numbers(self):
        entry = self.assessment_dir()
        coverage = Path(entry[0]) / "assertion-coverage.json"
        coverage.write_text(json.dumps({"model": 7, "summary": {"inputTokens": "89927", "costUsd": "0.003"}}))
        self.online(self.ARGS, [entry])
        row = self.only_call()
        self.assertEqual((row["input_tokens"], row["est_usd"], row["model"]), (None, None, None))
        # Infinity and NaN are no cost either.
        for number, text in enumerate(('{"summary": {"inputTokens": true, "costUsd": Infinity}}',
                                       '{"summary": {"inputTokens": 1, "costUsd": true}}',
                                       '{"summary": {"costUsd": NaN}}'), 2):
            coverage.write_text(text)
            shutil.rmtree(self.work / ".supercov", ignore_errors=True)
            self.online(self.ARGS, [entry])
            later = self.calls()[number - 1]
            self.assertEqual(later["est_usd"], None, text)
            self.assertEqual(later["input_tokens"], 1 if "inputTokens\": 1" in text else None, text)

    def test_an_integer_cost_is_stored_as_a_number(self):
        entry = self.assessment_dir()
        (Path(entry[0]) / "assertion-coverage.json").write_text(json.dumps({"summary": {"inputTokens": 5, "costUsd": 2}}))
        self.online(self.ARGS, [entry])
        self.assertEqual(self.only_call()["est_usd"], 2.0)


class UsageRecordFailures(UsageCase):
    """A record that cannot be written costs one stderr line and nothing else."""

    def assert_exit_unchanged_and_one_line(self, result, expected_exit, reason):
        self.assertEqual(result.returncode, expected_exit, result.stderr)
        self.assertEqual(self.seen(result)["argv"][0], "quality", "the binary ran")
        lines = self.usage_lines(result)
        self.assertEqual(len(lines), 1, result.stderr)
        self.assertIn(reason, lines[0])
        self.assertEqual(lines[0], lines[0].strip())
        self.assertEqual(result.stderr.count("usage record"), 1)

    def test_a_state_directory_that_is_a_file(self):
        blocker = self.dir / "state-is-a-file"
        blocker.write_text("not a directory")
        for code in ("0", "3"):
            with self.subTest(exit=code):
                result = self.online(["quality"], [], {"XDG_STATE_HOME": str(blocker), "FAKE_EXIT": code})
                self.assert_exit_unchanged_and_one_line(result, int(code), "Not a directory")

    @unittest.skipIf(os.geteuid() == 0, "root ignores file modes")
    def test_a_state_directory_that_cannot_be_written(self):
        self.state.mkdir()
        self.state.chmod(0o500)
        self.addCleanup(self.state.chmod, 0o700)
        result = self.online(["quality"], [], {"FAKE_EXIT": "4"})
        self.assert_exit_unchanged_and_one_line(result, 4, "Permission denied")

    def test_a_file_that_is_no_database(self):
        self.db_path.parent.mkdir(parents=True)
        garbage = b"this is not a database file, and the wrapper must leave it alone\n" * 100
        self.db_path.write_bytes(garbage)
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_EXIT": "6"})
        self.assert_exit_unchanged_and_one_line(result, 6, "file is not a database")
        self.assertEqual(self.db_path.read_bytes(), garbage)

    @unittest.skipIf(os.geteuid() == 0, "root ignores file modes")
    def test_a_read_only_database(self):
        self.online(["quality"], [])
        before = self.db_path.read_bytes()
        self.db_path.chmod(0o400)
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_EXIT": "7"})
        self.assert_exit_unchanged_and_one_line(result, 7, "Permission denied")
        self.assertEqual(len(self.calls()), 1, "nothing was added")
        self.assertEqual(self.db_path.read_bytes(), before)
        self.assertEqual(stat.S_IMODE(self.db_path.stat().st_mode), 0o400, "the mode of an existing file is the owner's")

    def test_a_database_of_a_newer_schema_is_left_alone(self):
        self.online(["quality"], [])
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute("PRAGMA user_version = 2")
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_EXIT": "8"})
        self.assert_exit_unchanged_and_one_line(result, 8, "schema version 2, this +supercov knows 1")
        self.assertEqual(len(self.calls()), 1)

    def test_a_locked_database_is_waited_for_two_seconds_and_then_given_up(self):
        self.online(["quality"], [])  # the database exists, in WAL mode, with the schema
        self.hold()
        launched = time.time()
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_EXIT": "9"})
        ended = time.time()
        self.assert_exit_unchanged_and_one_line(result, 9, "database is locked")
        waited = self.seen(result)["t"] - launched  # until the binary started: the wait, and the start-up of two processes
        self.assertGreater(waited, 1.9, "the wrapper waits for the lock")
        self.assertLess(waited, 4.0, "and for a bounded time")
        self.assertLess(ended - self.seen(result)["t"], 1.5,
                        "and once: no second wait for the update of a row that was never written")
        self.assertEqual(len(self.calls()), 1)

    def test_a_database_that_is_locked_when_it_is_created_is_given_up_in_time(self):
        self.db_path.parent.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("CREATE TABLE other (x)")  # not our schema, user_version 0, not yet WAL
        self.hold()
        launched = time.time()
        result = self.online(["quality"], [], {"FAKE_EXIT": "9"})
        self.assert_exit_unchanged_and_one_line(result, 9, "locked")
        self.assertLess(self.seen(result)["t"] - launched, 4.0)

    def test_a_lock_that_ends_within_the_wait_does_not_lose_the_record(self):
        self.online(["quality"], [])
        release = self.hold()
        env = self.environment({"SUPERCOV_JEV": "always", "FAKE_COPY": json.dumps([self.copy_of("quality-sent")])})
        process = subprocess.Popen([str(self.wrapper()), "online", "quality"], env=env, cwd=self.work,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 20
        while self.log_text().count("status=started") < 2:  # the second one: the wrapper is about to ask for the lock
            self.assertLess(time.monotonic(), deadline, "the wrapper did not start")
            time.sleep(0.02)
        time.sleep(0.5)  # it is waiting by now; let go well inside the two seconds
        release.touch()
        stderr = process.communicate(timeout=20)[1]
        self.assertEqual((process.returncode, stderr), (0, ""))
        self.assertEqual([(c["id"], c["input_tokens"]) for c in self.calls()], [(1, None), (2, 7570)])

    def test_a_lock_that_starts_during_the_call_loses_only_the_update(self):
        self.online(["quality"], [])  # the row of the first call is there, so the second can be told apart
        release = self.dir / "release"
        self.addCleanup(release.touch)
        result = self.online(["quality"], [self.copy_of("quality-sent")],
                             {"FAKE_HOLD_LOCK": str(self.db_path), "FAKE_HOLD_RELEASE": str(release), "FAKE_EXIT": "2"})
        ended = time.time()
        # The fake takes the lock after the wrapper wrote the row of the call; the update meets it.
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(len(self.usage_lines(result)), 1, result.stderr)
        self.assertIn("database is locked", result.stderr)
        waited = ended - self.seen(result)["t"]
        self.assertGreater(waited, 1.9)
        self.assertLess(waited, 4.0)
        second = self.calls()[1]
        self.assertEqual((second["status"], second["finished_at"], second["input_tokens"]), (None, None, None),
                         "the row stays as it was started: that is how an unfinished call looks")

    def test_a_snapshots_directory_that_is_a_file_means_no_snapshot(self):
        # `.supercov/quality/snapshots` is a file where a directory should be: listing finds nothing.
        (self.work / ".supercov" / "quality").mkdir(parents=True)
        (self.work / ".supercov" / "quality" / "snapshots").write_text("not a directory")
        result = self.online(["quality"], [], {"FAKE_EXIT": "1"})
        self.assertEqual(result.returncode, 1)
        row = self.only_call()
        self.assertEqual((row["status"], row["note"]), (1, "no snapshot found"))

    def test_an_unknown_command_has_no_reader_and_keeps_the_row(self):
        module = self.load_wrapper()
        found = module.collect("mutants", None, self.work / ".supercov", None)
        self.assertEqual(found.notes, ["no reader for mutants"])
        self.assertEqual((found.snapshot, found.files, found.input_tokens), (None, [], None))

    def test_an_unforeseen_error_in_either_step_costs_one_line_and_nothing_else(self):
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            record = module.UsageRecord("quality", "online", "always", True)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), unittest.mock.patch.object(
                    module, "lane_state", side_effect=RuntimeError("no luck")):
                record.begin()  # no exception reaches the caller
            self.assertEqual(stderr.getvalue(), "+supercov: usage record not written: no luck\n")
            self.assertIsNone(record.row)
            record = module.UsageRecord("quality", "online", "always", True)
            record.begin()
            self.assertEqual(record.row, 1)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), unittest.mock.patch.object(
                    module, "collect", side_effect=RuntimeError("no luck either")):
                record.finish(0)
            self.assertEqual(stderr.getvalue(), "+supercov: usage record not written: no luck either\n")
        self.assertEqual(self.only_call()["status"], None, "nothing of the failed update was written")

    def test_a_reader_that_fails_for_an_unforeseen_reason_gives_a_note(self):
        module = self.load_wrapper()

        def broken(*_args):
            raise RuntimeError("boom\nsecond line")

        module.read_snapshots = broken
        found = module.collect("quality", None, self.work / ".supercov", set())
        self.assertEqual(found.notes, ["result not read: boom second line"])


class UsageRecordSignals(UsageCase):
    def test_an_interrupted_call_keeps_what_the_binary_left_its_own_status_and_names_the_signal(self):
        # H2: the fake handles the signal and exits with FAKE_SIGNAL_EXIT; that status is the row's and the exit's.
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
            for exit_code in (0, 2):
                with self.subTest(signal=number.name, binary_exit=exit_code):
                    shutil.rmtree(self.state, ignore_errors=True)
                    shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                    process, prefix = self.launch(
                        ["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_SIGNAL_EXIT": str(exit_code),
                                                "FAKE_COPY": json.dumps([self.copy_of("quality-sent")])}, "FAKE_MARKER")
                    process.send_signal(number)
                    self.assertEqual(process.wait(timeout=15), exit_code)
                    row = self.only_call()
                    self.assertEqual(row["status"], exit_code)
                    self.assertIsNotNone(row["finished_at"])
                    self.assertEqual((row["snapshot"], row["input_tokens"]), (SNAPSHOT_ID["quality-sent"], 7570))
                    self.assertEqual(row["note"], f"signal {number.name[3:]} forwarded")
                    self.assertEqual(len(self.files(1)), 1)
                    self.assertEqual((prefix.parent / "wrapper-stderr").read_text(), "")

    def test_an_interrupted_dry_run_records_the_binary_s_status_and_the_signal(self):
        process, _prefix = self.launch(["online", "security"], {"SUPERCOV_JEV": "ask"}, "FAKE_MARKER")
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=15), 75, "the dry run finished with 0: ask the user")
        row = self.only_call()
        self.assertEqual((row["phase"], row["status"], row["snapshot"], row["note"]),
                         ("dry-run", 0, None, "signal INT forwarded"))

    def test_a_call_that_is_killed_leaves_the_started_row(self):
        process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_MARKER")
        process.kill()
        process.wait(timeout=15)
        row = self.only_call()
        self.assertEqual((row["status"], row["finished_at"], row["input_tokens"]), (None, None, None))
        self.assertRegex(row["started_at"], STAMP)

    def test_the_update_runs_in_a_finally(self):
        # run_child raises before it returns anything: the row is still finished, with no status.
        module = self.load_wrapper()
        env = {"XDG_STATE_HOME": str(self.state), "SUPERCOV_JEV": "always"}
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)

        def explode(*_args):
            raise RuntimeError("run_child failed")

        record = module.UsageRecord("quality", "online", "always", True)
        with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(module, "run_child", explode):
            with self.assertRaises(RuntimeError):
                module.run_recorded(["x"], {}, record)
        row = self.only_call()
        self.assertEqual(row["status"], None)
        self.assertIsNotNone(row["finished_at"])
        self.assertEqual(row["note"], "no snapshot found")


class UsageRecordConcurrency(UsageCase):
    def test_twenty_wrappers_at_once_lose_no_row_and_report_no_failure(self):
        count = 20
        wrapper = self.wrapper()
        gates = self.dir / "gates"
        gates.mkdir()
        processes = []
        plan = []
        for number in range(count):
            case = ["quality-sent", "quality-dir", "security", "quality-cached"][number % 4]
            repo = self.dir / f"repo{number:02d}"
            repo.mkdir()
            lane = CASES[case][0]
            copy = [str(FIXTURES / case / SNAPSHOT_ID[case]), str(repo / ".supercov" / lane / "snapshots" / SNAPSHOT_ID[case])]
            env = self.environment({"SUPERCOV_JEV": "always", "FAKE_COPY": json.dumps([copy]),
                                    "FAKE_GATE": str(gates / f"n{number:02d}")})
            process = subprocess.Popen([str(wrapper), "online", lane], env=env, cwd=repo,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            self.addCleanup(process.kill)
            processes.append(process)
            plan.append((os.path.realpath(repo), case))
        deadline = time.monotonic() + 30
        while len(list(gates.glob("*.ready"))) < count:
            self.assertLess(time.monotonic(), deadline, "not every fake binary started")
            time.sleep(0.02)
        # Every binary stands at the gate, so every started row has been written and no update has.
        self.assertEqual([c["status"] for c in self.calls()], [None] * count)
        (gates / "go").write_text("")
        outputs = [process.communicate(timeout=60)[1] for process in processes]
        self.assertEqual([process.returncode for process in processes], [0] * count)
        self.assertEqual(outputs, [""] * count)
        calls = self.calls()
        self.assertEqual(len(calls), count)
        self.assertEqual(sorted(call["id"] for call in calls), list(range(1, count + 1)))
        by_repo = {call["repo"]: call for call in calls}
        for repo, case in plan:
            call = by_repo[repo]
            _lane, files, tokens_in, tokens_out, tokens_cached = CASES[case]
            self.assertEqual((call["status"], call["snapshot"], call["input_tokens"], call["output_tokens"],
                              call["cached_input_tokens"]), (0, SNAPSHOT_ID[case], tokens_in, tokens_out, tokens_cached),
                             repo)
            self.assertEqual(self.files(call["id"]), self.fixture_files(case))
        self.assertEqual(len(self.files()), sum(CASES[case][1] for _repo, case in plan))


class UsageRecordSecrets(UsageCase):
    def test_neither_the_key_nor_source_text_is_in_any_byte_of_the_database_or_its_log(self):
        key = "sk-or-key-for-the-byte-scan-7c2f"
        self.secret(key)

        def with_marker(manifest, listing):
            manifest["limitation"] = SOURCE_MARKER
            manifest["skipped"] = [SOURCE_MARKER]
            for entry in listing["files"]:
                entry["warning"] = SOURCE_MARKER
                entry["present"][0]["lines"] = [SOURCE_MARKER]
        self.online(["quality"], [self.edited_snapshot("quality-sent", with_marker)],
                    {"SUPERCOV_APPROVAL_NOTE": "approved for the first look"})
        # A second connection keeps the -wal and -shm files in place while the next call writes to them.
        holder = sqlite3.connect(self.db_path)
        self.addCleanup(holder.close)
        holder.execute("SELECT count(*) FROM call").fetchone()
        shutil.rmtree(self.work / ".supercov")
        self.online(self.ARGS_ASSESS, [self.assessment_dir()], {"TYPESAFE_API_KEY": key})
        files = sorted(path for path in self.db_path.parent.iterdir() if path.name.startswith("usage.db"))
        self.assertEqual([path.name for path in files], ["usage.db", "usage.db-shm", "usage.db-wal"])
        everything = b"".join(path.read_bytes() for path in files)
        wal = (self.db_path.parent / "usage.db-wal").read_bytes()
        # Control: the scan reads what the wrapper wrote, in the database and in the log.
        self.assertIn(b"q_1c1720ad0f9472c0", self.db_path.read_bytes())
        self.assertIn(b"run_80299c0c4ac7e3f7", wal)
        self.assertGreater(len(everything), 8000)
        for secret in (key.encode(), SOURCE_MARKER.encode(), b"sops-nix"):
            self.assertNotIn(secret, everything)
        for path in self.state.rglob("*"):
            if path.is_file() and path not in files:
                self.assertNotIn(key.encode(), path.read_bytes(), path)
                self.assertNotIn(SOURCE_MARKER.encode(), path.read_bytes(), path)

    ARGS_ASSESS = ["runs", RUN_ID, "assertions", "assess"]


class UsageReading(UsageCase):
    """`+supercov usage`."""

    def populate(self):
        """Four calls through the wrapper, then fixed timestamps so that the text can be compared."""
        self.online(["quality"], [self.copy_of("quality-sent")])
        shutil.rmtree(self.work / ".supercov")
        self.online(["quality"], [self.copy_of("quality-cached")], {"SUPERCOV_APPROVAL_NOTE": "second look"})
        shutil.rmtree(self.work / ".supercov")
        self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask"})
        self.online(["runs", RUN_ID, "assertions", "assess"], [self.assessment_dir()])
        stamps = ["2026-11-26T10:00:00Z", "2026-11-27T10:00:00Z", "2026-11-27T11:00:00Z", "2026-11-28T09:00:00Z"]
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            for number, stamp in enumerate(stamps, 1):
                conn.execute("UPDATE call SET started_at = ? WHERE id = ?", (stamp, number))

    def usage(self, *args, ok=True):
        result = self.run_wrapper(["usage", *args])
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
        return result

    def test_without_a_database_it_says_so_and_creates_nothing(self):
        for args, expected in (([], "no usage recorded\n"), (["--last"], "no usage recorded\n"),
                               (["--files", "--since", "2026-01-01"], "no usage recorded\n")):
            with self.subTest(args=args):
                result = self.usage(*args)
                self.assertEqual(result.stdout, expected)
                self.assertFalse(self.state.exists(), "reading must not create the state directory")

    def test_without_a_database_json_is_empty_but_valid(self):
        result = self.usage("--json")
        self.assertEqual(json.loads(result.stdout), {"calls": [], "totals": {
            "calls": 0, "dry_runs": 0, "files_sent": 0, "files_cached": 0, "input_tokens": 0, "output_tokens": 0,
            "cached_input_tokens": 0, "est_usd": 0.0}})

    def test_an_empty_database_says_so(self):
        self.populate()
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("DELETE FROM sent_file")
            conn.execute("DELETE FROM call")
        self.assertEqual(self.usage().stdout, "no usage recorded\n")
        self.assertEqual(json.loads(self.usage("--json").stdout)["calls"], [])

    def test_totals_and_one_line_per_call_newest_first(self):
        self.populate()
        repo = os.path.realpath(self.work)
        self.assertEqual(self.usage().stdout, "\n".join([
            "calls: 3, dry runs: 1",
            "files sent: 3, files from cache: 1",
            "input tokens: 97497, output tokens: 218, from cache: 7570",
            "estimated cost: $0.0041 (input tokens at list price; the OpenRouter bill can differ)",
            "",
            f"2026-11-28T09:00:00Z  #4  online  assess  exit 0  sent 2  cached 0  in 89927  out -  $0.0038  {repo}",
            "    note: est_usd is costUsd from Supercov",
            f"2026-11-27T11:00:00Z  #3  dry-run  security  exit 0  sent 0  cached 0  in -  out -  -  {repo}",
            f"2026-11-27T10:00:00Z  #2  online  quality  exit 0  sent 0  cached 1  in 0  out 0  $0.0000  {repo}",
            "    approval: second look",
            f"2026-11-26T10:00:00Z  #1  online  quality  exit 0  sent 1  cached 0  in 7570  out 218  $0.0003  {repo}",
            ""]))

    def test_files_lists_every_file_of_every_listed_call(self):
        self.populate()
        out = self.usage("--files").stdout.splitlines()
        listed = [re.fullmatch(r"    (sent|cached) +(\S+)  (\S+)", line).groups()
                  for line in out if re.match(r"    (sent|cached) ", line)]
        self.assertEqual(listed, [("sent", "-", "scripts/dir02/file01.py"), ("sent", "-", "scripts/dir02/test/file29.py"),
                                  ("cached", "20883", "scripts/dir02/file01.py"), ("sent", "20883", "scripts/dir02/file01.py")])

    def test_last_shows_the_newest_online_call_with_its_files_and_totals_for_it_alone(self):
        self.populate()
        text = self.usage("--last").stdout
        self.assertIn("calls: 1, dry runs: 0", text)
        self.assertIn("#4  online  assess", text)
        self.assertNotIn("#3", text)
        self.assertRegex(text, r"(?m)^    sent +-  scripts/dir02/file01\.py$")
        # A newer dry run does not count as "the last call".
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET started_at = '2026-11-29T00:00:00Z' WHERE id = 3")
        self.assertIn("#4  online  assess", self.usage("--last").stdout)
        self.assertNotIn("#3", self.usage("--last").stdout)

    def test_since_keeps_the_calls_from_that_day_on(self):
        self.populate()
        text = self.usage("--since", "2026-11-27").stdout
        self.assertIn("calls: 2, dry runs: 1", text)
        self.assertNotIn("#1", text)
        text = self.usage("--since", "2026-11-28").stdout
        self.assertIn("calls: 1, dry runs: 0", text)
        self.assertEqual(self.usage("--since", "2026-11-29").stdout, "no usage recorded\n")
        self.assertIn("calls: 3, dry runs: 1", self.usage("--since", "2026-11-26").stdout)

    def test_repo_keeps_the_calls_of_that_directory(self):
        self.populate()
        other = self.dir / "other"
        other.mkdir()
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET repo = ? WHERE id IN (1, 3)", (os.path.realpath(other),))
        self.assertIn("calls: 1, dry runs: 1", self.usage("--repo", str(other)).stdout)
        text = self.usage("--repo", str(self.work)).stdout
        self.assertIn("calls: 2, dry runs: 0", text)
        self.assertNotIn("#3", text)
        # A path with a link or a trailing slash is the same directory.
        link = self.dir / "link"
        link.symlink_to(other)
        self.assertIn("calls: 1, dry runs: 1", self.usage("--repo", f"{link}/").stdout)
        self.assertEqual(self.usage("--repo", str(self.dir / "nowhere")).stdout, "no usage recorded\n")

    def test_the_options_combine(self):
        self.populate()
        text = self.usage("--since", "2026-11-27", "--repo", str(self.work), "--files").stdout
        self.assertIn("calls: 2, dry runs: 1", text)
        self.assertIn("    cached", text)

    def test_only_the_newest_twenty_calls_are_listed_and_all_are_counted(self):
        self.populate()
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            for number in range(26):
                conn.execute(
                    "INSERT INTO call (started_at, phase, mode, approved, subcommand, repo, input_tokens, status)"
                    " VALUES (?, 'online', 'always', 1, 'quality', '/r', 1000, 0)",
                    (f"2026-11-{number // 2 + 1:02d}T{number % 2:02d}:00:00Z",))
        text = self.usage().stdout
        lines = [line for line in text.splitlines() if line[:2] == "20"]
        self.assertEqual(len(lines), 20)
        self.assertIn("calls: 29, dry runs: 1", text)
        self.assertIn("input tokens: 123497", text)
        self.assertEqual(lines[0].split()[1], "#4")
        self.assertEqual(lines[0][:20], "2026-11-28T09:00:00Z")
        self.assertEqual([line[:20] for line in lines], sorted((line[:20] for line in lines), reverse=True))
        self.assertEqual(len(json.loads(self.usage("--json").stdout)["calls"]), 20)

    def test_json_has_the_columns_the_counts_and_the_totals(self):
        self.populate()
        data = json.loads(self.usage("--json").stdout)
        self.assertEqual(set(data), {"calls", "totals"})
        self.assertEqual(data["totals"], {
            "calls": 3, "dry_runs": 1, "files_sent": 3, "files_cached": 1, "input_tokens": 97497, "output_tokens": 218,
            "cached_input_tokens": 7570, "est_usd": data["totals"]["est_usd"]})
        self.assertAlmostEqual(data["totals"]["est_usd"], 7570 * 42e-9 + 89927 * 42e-9, places=10)
        self.assertEqual([c["id"] for c in data["calls"]], [4, 3, 2, 1])
        newest = data["calls"][0]
        self.assertEqual(set(newest), set(CALL_COLUMNS) | {"files_sent", "files_cached"})
        self.assertEqual((newest["subcommand"], newest["snapshot"], newest["input_tokens"], newest["files_sent"],
                          newest["files_cached"], newest["approval_note"]), ("assess", RUN_ID, 89927, 2, 0, None))
        self.assertEqual(data["calls"][1]["phase"], "dry-run")
        self.assertEqual(data["calls"][2]["approval_note"], "second look")
        self.assertNotIn("files", newest, "files only with --files or --last")

    def test_json_with_files_and_with_last(self):
        self.populate()
        everything = json.loads(self.usage("--json", "--files").stdout)["calls"]
        self.assertEqual([len(c["files"]) for c in everything], [2, 0, 1, 1])
        self.assertEqual(everything[2]["files"], [
            {"path": "scripts/dir02/file01.py", "bytes": 20883,
             "sha256": self.fixture_files("quality-cached")[0][2], "cached": True}])
        self.assertIs(everything[3]["files"][0]["cached"], False)
        self.assertEqual(everything[0]["files"][0], {"path": "scripts/dir02/file01.py", "bytes": None, "sha256": None, "cached": None})
        last = json.loads(self.usage("--json", "--last").stdout)
        self.assertEqual([c["id"] for c in last["calls"]], [4])
        self.assertEqual(len(last["calls"][0]["files"]), 2)
        self.assertEqual(last["totals"]["calls"], 1)

    def test_a_note_cannot_shape_the_output(self):
        self.populate()
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET approval_note = ?, note = ? WHERE id = 1",
                         ("fine\n2026-12-31T00:00:00Z  #99  online  fake\x1b[31m", "x\ry\x00z"))
            conn.execute("UPDATE sent_file SET path = 'a\nb' WHERE rowid = 1")
        text = self.usage("--files").stdout
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\r", text)
        self.assertNotIn("\x00", text)
        self.assertIn("    approval: fine 2026-12-31T00:00:00Z  #99  online  fake [31m", text)
        self.assertIn("    note: x y z", text)
        self.assertRegex(text, r"(?m)^    sent +20883  a b$")  # the path with a newline in it
        self.assertEqual(sum("#99" in line for line in text.splitlines()), 1)

    def test_a_delete_or_c1_control_character_cannot_shape_the_output_either(self):
        # Review 2026-11-28: DEL (0x7f) was not replaced. U+009B is the one-character form of an escape
        # sequence for some terminals.
        self.populate()
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET approval_note = ?, note = ?, repo = ? WHERE id = 1",
                         ("a\x7fb", "c\x7fd\x9be\x85f\x9fg\x80h", "/r\x7fepo"))
            conn.execute("UPDATE sent_file SET path = 'p\x7fq\x9br' WHERE rowid = 1")
        text = self.usage("--files").stdout
        for char in ("\x7f", "\x9b", "\x85", "\x9f", "\x80"):
            self.assertNotIn(char, text)
        self.assertIn("    approval: a b", text)
        self.assertIn("    note: c d e f g h", text)
        self.assertIn("/r epo", text)
        self.assertRegex(text, r"(?m)^    sent +20883  p q r$")
        # Neighbours of the range stay as they are: a space, a tilde, and U+00A0 (no-break space).
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET note = ? WHERE id = 1", ("~ \xa0 \u00e4",))
        self.assertIn("    note: ~ \xa0 \u00e4", self.usage().stdout)

    def test_it_starts_no_binary_needs_no_key_and_no_host_option(self):
        self.populate()
        started = self.dir / "started"
        write_executable(self.fake_real, f"#!{sys.executable}\nfrom pathlib import Path\nPath({str(started)!r}).write_text('x')\n")
        shutil.rmtree(self.config)  # no sops file, no key
        for allow_online in (True, False):
            result = self.run_wrapper(["usage", "--last"], {"HTTPS_PROXY": "http://proxy.invalid:1"}, allow_online=allow_online)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("#4", result.stdout)
        self.assertFalse(started.exists())

    def test_it_reads_while_a_writer_holds_the_lock(self):
        self.populate()
        release = self.dir / "release"
        process = subprocess.Popen([sys.executable, "-c", HOLDER, str(self.db_path), str(release), "30"],
                                   stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.kill)
        self.addCleanup(process.wait)
        self.addCleanup(release.touch)
        self.assertEqual(process.stdout.readline().strip(), "locked")
        self.assertIn("calls: 3, dry runs: 1", self.usage().stdout)

    @unittest.skipIf(os.geteuid() == 0, "root ignores file modes")
    def test_it_reads_a_database_it_cannot_write(self):
        self.populate()
        self.db_path.chmod(0o400)
        self.assertIn("calls: 3, dry runs: 1", self.usage().stdout)

    def test_it_waits_for_a_lock_when_it_reads(self):
        # A reader meets a lock only while a writer sets the database up, but then it must not give up at once.
        self.populate()
        module = self.load_wrapper()
        real = module.open_usage_db
        attempts = []

        def locked_twice(create):
            attempts.append(create)
            if len(attempts) <= 2:
                raise sqlite3.OperationalError("database is locked")
            return real(create)

        out = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}), \
                unittest.mock.patch.object(module, "open_usage_db", locked_twice), contextlib.redirect_stdout(out):
            status = module.run_usage([])
        self.assertEqual((status, attempts), (0, [False, False, False]))
        self.assertIn("calls: 3, dry runs: 1", out.getvalue())

    def test_it_changes_nothing_in_the_database(self):
        self.populate()
        before = (self.db_path.read_bytes(), self.calls(), self.files())
        self.usage("--files")
        self.usage("--json")
        self.assertEqual((self.db_path.read_bytes(), self.calls(), self.files()), before)

    def test_it_is_handled_before_the_offline_allowlist(self):
        # `usage` is no Supercov command, so the allowlist would refuse it as unknown.
        self.assertEqual(self.run_wrapper(["bogus-command"]).returncode, 64)
        self.assertEqual(self.run_wrapper(["usage"]).returncode, 0)
        self.assertEqual(self.run_wrapper(["usage"], allow_online=False).returncode, 0)

    def test_wrong_arguments_are_a_usage_error(self):
        cases = (["--bogus"], ["--since"], ["--repo"], ["--since", "2026-13-01"], ["--since", "2026-11-31"],
                 ["--since", "20261128"], ["--since", "2026-1-5"], ["--since", "yesterday"], ["extra"],
                 ["--json", "--last", "x"], ["--since", "2026-11-28x"], ["--since", " 2026-11-28"])
        for args in cases:
            with self.subTest(args=args):
                result = self.run_wrapper(["usage", *args])
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("usage: +supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]",
                              result.stderr)
                self.assertFalse(self.state.exists())

    def test_help_prints_the_usage_line(self):
        for flag in ("--help", "-h"):
            result = self.run_wrapper(["usage", flag])
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "usage: +supercov usage [--since YYYY-MM-DD] [--repo DIR] [--last] [--files] [--json]\n")

    def test_a_file_that_is_no_database_and_a_newer_schema_give_65(self):
        self.db_path.parent.mkdir(parents=True)
        self.db_path.write_bytes(b"not a database " * 100)
        result = self.run_wrapper(["usage"])
        self.assertEqual((result.returncode, result.stdout), (65, ""))
        self.assertIn("cannot read the usage record", result.stderr)
        self.assertIn("file is not a database", result.stderr)
        self.assertEqual(len(result.stderr.splitlines()), 1)
        self.db_path.unlink()
        self.online(["quality"], [])
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute("PRAGMA user_version = 3")
        result = self.run_wrapper(["usage", "--json"])
        self.assertEqual((result.returncode, result.stdout), (65, ""))
        self.assertIn("schema version 3", result.stderr)

    def test_the_dry_run_and_the_online_call_of_one_approval_show_up_as_two_rows(self):
        self.run_wrapper(["online", "security"], {"SUPERCOV_JEV": "ask"})
        self.run_wrapper(["online", "--approved", "security"],
                         {"SUPERCOV_JEV": "ask", "FAKE_COPY": json.dumps([self.copy_of("security")])})
        data = json.loads(self.usage("--json").stdout)
        self.assertEqual([(c["phase"], c["approved"], c["files_sent"]) for c in data["calls"]],
                         [("online", 1, 19), ("dry-run", 0, 0)])
        self.assertEqual((data["totals"]["calls"], data["totals"]["dry_runs"], data["totals"]["files_sent"]), (1, 1, 19))


# `latest` names no run: whichever run changed during the call is the call's (a named run would filter a stray one out).
LATEST_ASSESS = ["runs", "latest", "assertions", "assess"]


class Hostile(UsageCase):
    """What a call leaves behind, or a repository brings along, must never hang the wrapper and never lead it
    out of the tree (review 2026-11-28: a FIFO named manifest.json held the wrapper until its timeout, and the
    closing log line, the exit status and the finished row were lost). Each case runs the wrapper with a timeout
    and a fake binary that exits 3: the status stays 3, the closing line is written, the row is finished, a note
    says why nothing was read, and the wrapper ends within about three seconds of the binary."""

    LIMIT = 3.0
    ARGS_ASSESS = ["runs", RUN_ID, "assertions", "assess"]

    def targets(self):
        """Every file the wrapper reads: (args, copies, its place in the tree, the real file it is made from, expected)."""
        sent = SNAPSHOT_ID["quality-sent"]
        entry = self.copy_of("quality-sent")
        folder = Path(entry[1])
        assess = self.assessment_dir()
        run = Path(assess[1])
        return {
            "manifest.json": (["quality"], [entry], folder / "manifest.json", Path(entry[0]) / "manifest.json",
                              {"snapshot": None, "tokens": None, "note": f"{sent} not read: manifest.json "}),
            "files.json": (["quality"], [entry], folder / "files.json", Path(entry[0]) / "files.json",
                           {"snapshot": sent, "tokens": 7570, "note": f"{sent} not read: files.json "}),
            "assertion-coverage.json": (
                self.ARGS_ASSESS, [assess], run / "assertion-coverage.json", Path(assess[0]) / "assertion-coverage.json",
                {"snapshot": RUN_ID, "tokens": None,
                 "note": "assertion-coverage.json not read: assertion-coverage.json "}),
            "assertion-sources.json.gz": (
                self.ARGS_ASSESS, [assess], run / "assertion-sources.json.gz", Path(assess[0]) / "assertion-sources.json.gz",
                {"snapshot": RUN_ID, "tokens": 89927,
                 "note": "est_usd is costUsd from Supercov; assertion-sources.json.gz not read: assertion-sources.json.gz "}),
        }

    # kind: (operations that put it in the place of `path`; `real` is the valid file elsewhere), what the note says
    KINDS = {
        "a FIFO": (lambda path, real: [["remove", str(path)], ["fifo", str(path)]], "is not a regular file"),
        "a link to /dev/zero": (lambda path, real: [["remove", str(path)], ["symlink", str(path), "/dev/zero"]],
                                "is a symbolic link"),
        "a link to a file outside the tree": (lambda path, real: [["remove", str(path)], ["symlink", str(path), str(real)]],
                                              "is a symbolic link"),
        "a link to nowhere": (lambda path, real: [["remove", str(path)], ["symlink", str(path), "/nonexistent/file"]],
                              "is a symbolic link"),
        "a directory": (lambda path, real: [["remove", str(path)], ["mkdir", str(path)]], "is not a regular file"),
    }

    def check(self, row, expected, said):
        self.assertEqual((row["snapshot"], row["input_tokens"]), (expected["snapshot"], expected["tokens"]))
        self.assertTrue(row["note"].startswith(expected["note"]), row["note"])
        self.assertIn(said, row["note"])
        self.assertEqual(self.files(), [])

    def run_through_the_wrapper(self, args, copies, operations):
        result = self.online(args, copies, {"FAKE_AFTER": json.dumps(operations), "FAKE_EXIT": "3"}, timeout=20)
        ended = time.time()
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertLess(ended - self.seen(result)["t"], self.LIMIT, "the wrapper must not wait for what the file is")
        self.assertEqual(self.statuses(), ["started", "3"])
        self.assertEqual(self.usage_lines(result), [], "nothing is wrong with the database")
        row = self.only_call()
        self.assertEqual(row["status"], 3)
        self.assertIsNotNone(row["finished_at"])
        return row

    def test_a_file_that_is_a_fifo_or_a_link_to_a_device_never_blocks_the_wrapper(self):
        for name in ("manifest.json", "files.json", "assertion-coverage.json", "assertion-sources.json.gz"):
            for kind in ("a FIFO", "a link to /dev/zero"):
                with self.subTest(file=name, kind=kind):
                    shutil.rmtree(self.state, ignore_errors=True)
                    shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                    args, copies, path, real, expected = self.targets()[name]
                    make, said = self.KINDS[kind]
                    row = self.run_through_the_wrapper(args, copies, make(path, real))
                    self.check(row, expected, said)

    def test_a_link_to_a_file_outside_the_tree_is_not_read_even_when_the_file_is_valid(self):
        # The real file is a valid manifest, listing, result or list of sources: if the link were followed,
        # the tokens would show in the row.
        for name in ("manifest.json", "assertion-sources.json.gz"):
            with self.subTest(file=name):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                args, copies, path, real, expected = self.targets()[name]
                make, said = self.KINDS["a link to a file outside the tree"]
                self.assertTrue(real.is_file())
                row = self.run_through_the_wrapper(args, copies, make(path, real))
                self.check(row, expected, said)

    def test_a_directory_in_place_of_a_file_is_a_note(self):
        args, copies, path, real, expected = self.targets()["files.json"]
        make, said = self.KINDS["a directory"]
        self.check(self.run_through_the_wrapper(args, copies, make(path, real)), expected, said)

    def test_a_snapshot_file_larger_than_the_limit_is_a_note_and_costs_no_time(self):
        # Sparse: three limits of size without the disk space. Only the limit plus one byte is read.
        limit = 8 * 1024 * 1024
        for name in ("manifest.json", "files.json"):
            with self.subTest(file=name):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                args, copies, path, _real, expected = self.targets()[name]
                row = self.run_through_the_wrapper(args, copies, [["remove", str(path)], ["sparse", str(path), 3 * limit]])
                self.check(row, expected, f"{name} is larger than {limit} bytes")

    def in_process(self, args, copies, operations):
        """The reading alone, on a tree made here: (found, said). For the kinds that cannot block."""
        for source, destination in copies:
            shutil.copytree(source, destination, dirs_exist_ok=True)
        apply_operations(operations)
        module = self.load_wrapper()
        root = self.work / ".supercov"
        if args == self.ARGS_ASSESS:
            return module.read_assessment(root / "runs", RUN_ID, {})
        return module.read_snapshots(root / "quality" / "snapshots", set())

    def test_every_file_of_every_kind_that_cannot_block_gives_a_note_and_no_numbers(self):
        for name in ("manifest.json", "files.json", "assertion-coverage.json", "assertion-sources.json.gz"):
            for kind, (make, said) in self.KINDS.items():
                if kind == "a FIFO":
                    continue  # could hang a broken reader for ever: only through the wrapper, with a timeout
                with self.subTest(file=name, kind=kind):
                    shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                    args, copies, path, real, expected = self.targets()[name]
                    found = self.in_process(args, copies, make(path, real))
                    self.assertEqual((found.snapshot, found.input_tokens), (expected["snapshot"], expected["tokens"]))
                    note = "; ".join(found.notes)
                    self.assertTrue(note.startswith(expected["note"]), note)
                    self.assertIn(said, note)
                    self.assertEqual(found.files, [])

    class Endless:
        """What a file that never ends looks like to the reader. An unbounded read fails the test at once."""

        def __init__(self):
            self.asked = []

        def read(self, size=-1):
            self.asked.append(size)
            if size is None or size < 0:
                raise AssertionError("an unbounded read of a stream that never ends")
            return b" " * size

        def __enter__(self):
            return self

        def __exit__(self, *_exception):
            return False

    def test_the_read_never_asks_for_more_than_the_limit_plus_one_byte(self):
        module = self.load_wrapper()
        stream = self.Endless()
        with unittest.mock.patch.object(module, "open_regular", lambda _path: stream):
            with self.assertRaisesRegex(ValueError, "manifest.json is larger than 1000 bytes"):
                module.read_json("/x/manifest.json", limit=1000)
        self.assertEqual(stream.asked, [1001])

    def test_the_gzip_read_never_asks_for_more_than_the_limit_plus_one_byte_either(self):
        # The decompressed size is what is bounded (a small file can hold a very large text).
        module = self.load_wrapper()
        decompressed = self.Endless()
        with unittest.mock.patch.object(module, "open_regular", lambda _path: io.BytesIO(b"")), \
                unittest.mock.patch.object(module.gzip, "GzipFile", lambda fileobj: decompressed):
            with self.assertRaisesRegex(ValueError, "sources.json.gz is larger than 1000 bytes"):
                module.read_json("/x/sources.json.gz", limit=1000, compressed=True)
        self.assertEqual(decompressed.asked, [1001])

    def test_open_regular_gives_a_regular_file_and_refuses_what_is_none(self):
        module = self.load_wrapper()
        plain = self.dir / "plain.json"
        plain.write_text('{"a": 1}')
        with module.open_regular(plain) as stream:
            self.assertEqual(stream.read(), b'{"a": 1}')
        self.assertEqual(module.read_json(plain), {"a": 1})
        link = self.dir / "link.json"
        link.symlink_to(plain)
        directory = self.dir / "directory.json"
        directory.mkdir()
        for path, message in ((link, "link.json is a symbolic link, which is not followed"),
                              (directory, "directory.json is not a regular file")):
            with self.subTest(path=path.name):
                with self.assertRaisesRegex(ValueError, message):
                    module.open_regular(path)
        with self.assertRaises(FileNotFoundError):
            module.open_regular(self.dir / "missing.json")
        if os.path.isdir("/dev/fd"):
            before = len(os.listdir("/dev/fd"))
            for path in (link, directory, self.dir / "missing.json"):
                with contextlib.suppress(Exception):
                    module.open_regular(path)
            self.assertEqual(len(os.listdir("/dev/fd")), before, "a refused file must not leak its descriptor")

    def test_a_plain_file_a_link_or_a_fifo_among_the_snapshots_is_no_snapshot(self):
        sent = SNAPSHOT_ID["quality-sent"]
        entry = self.copy_of("quality-sent")
        snapshots = Path(entry[1]).parent
        elsewhere = str(FIXTURES / "quality-dir" / SNAPSHOT_ID["quality-dir"])  # a whole, valid snapshot
        cases = (
            ("a plain file", [["text", str(snapshots / "stray.txt"), "x"]]),
            ("a link to a snapshot elsewhere", [["symlink", str(snapshots / "q_linked"), elsewhere]]),
            ("a link to nowhere", [["symlink", str(snapshots / "q_dangling"), "/nonexistent/snapshot"]]),
            ("a FIFO", [["fifo", str(snapshots / "q_fifo")]]),
        )
        for label, operations in cases:
            with self.subTest(label, beside="a real snapshot"):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                row = self.run_through_the_wrapper(["quality"], [entry], operations)
                self.assertEqual((row["snapshot"], row["input_tokens"], row["note"]), (sent, 7570, None))
                self.assertEqual(len(self.files(1)), 1)
            with self.subTest(label, beside="nothing"):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                row = self.run_through_the_wrapper(["quality"], [], [["mkdir", str(snapshots)], *operations])
                self.assertEqual((row["snapshot"], row["input_tokens"], row["note"]), (None, None, "no snapshot found"))
                self.assertEqual(self.files(), [])

    def test_a_plain_file_or_a_link_among_the_runs_is_no_run(self):
        runs = self.work / ".supercov" / "runs"
        elsewhere = str(FIXTURES / "assess" / RUN_ID)  # holds a valid assertion-coverage.json
        cases = (
            ("a plain file", [["text", str(runs / "run_00ff"), "x"]]),
            ("a link to a run elsewhere", [["symlink", str(runs / "run_00aa"), elsewhere]]),
            ("a link to nowhere", [["symlink", str(runs / "run_00bb"), "/nonexistent/run"]]),
        )
        for label, operations in cases:
            with self.subTest(label, beside="a real run"):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                row = self.run_through_the_wrapper(LATEST_ASSESS, [self.assessment_dir()], operations)
                self.assertEqual((row["snapshot"], row["input_tokens"]), (RUN_ID, 89927))
                self.assertTrue(row["note"].startswith("est_usd is costUsd from Supercov"), row["note"])
                self.assertNotIn("changed during the call", row["note"])
            with self.subTest(label, beside="nothing"):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                row = self.run_through_the_wrapper(LATEST_ASSESS, [], [["mkdir", str(runs)], *operations])
                self.assertEqual((row["snapshot"], row["note"]), (None, "no changed run found"))


class RecordAndSignals(UsageCase):
    """A signal while the usage record is begun or finished (review 2026-11-28: the handlers were put back as
    soon as the binary had ended, so a Ctrl-C during the lock wait of the record's end killed the wrapper with
    the signal's status, lost the closing log line and left the row unfinished)."""

    def in_process(self):
        """The wrapper as a module, with this test's state directory and working directory."""
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        patcher = unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)})
        patcher.start()
        self.addCleanup(patcher.stop)
        return module

    @contextlib.contextmanager
    def signal_in_the_first_sleep(self, module, number, release=None):
        """While active, the first time.sleep of the wrapper (a lock wait: nothing else sleeps) sends `number`
        to this process and then lets go of the lock (`release`, a function). Yields the list that records the send."""
        sent = []
        real_sleep = time.sleep

        def sleep(seconds):
            if not sent:
                sent.append(number)
                os.kill(os.getpid(), number)
                if release:
                    release()
            real_sleep(seconds)

        with unittest.mock.patch.object(module.time, "sleep", sleep):
            yield sent

    EXIT_3 = [sys.executable, "-c", "import sys; sys.exit(3)"]

    def test_a_signal_in_the_lock_wait_at_the_end_changes_nothing(self):
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                self.online(["quality"], [])  # makes the database
                module = self.in_process()
                self.sentinels()
                record = module.UsageRecord("quality", "online", "always", True)
                begin, released = record.begin, []

                def begin_then_lock():
                    begin()
                    released.append(self.hold())  # the lock is taken after the row has been written

                record.begin = begin_then_lock
                with self.signal_in_the_first_sleep(module, number, lambda: released[0].touch()) as sent:
                    status, finished = module.run_logged(
                        self.EXIT_3, dict(os.environ), record, "always", True, "sops", "quality", False)
                self.assertEqual(sent, [number], "the signal came in the lock wait")
                self.assertEqual((status, finished), (3, True), "the binary's own status, not 128+N")
                self.assert_handlers_stay(module)
                self.assertEqual(self.statuses()[-2:], ["started", "3"])
                row = self.calls()[-1]
                self.assertEqual(row["status"], 3)
                self.assertIsNotNone(row["finished_at"], "the lock went away: the row is finished")

    def test_a_signal_in_the_lock_wait_at_the_start_stops_the_start(self):
        marker = self.dir / "binary-ran"
        command = [sys.executable, "-c", f"open({str(marker)!r}, 'w').write('x')"]
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                marker.unlink(missing_ok=True)
                self.online(["quality"], [])  # makes the database
                release = self.hold()
                module = self.in_process()
                self.sentinels()
                record = module.UsageRecord("quality", "online", "always", True)
                with self.signal_in_the_first_sleep(module, number, release.touch) as sent:
                    status, finished = module.run_logged(
                        command, dict(os.environ), record, "always", True, "sops", "quality", False)
                self.assertEqual(sent, [number])
                self.assertEqual((status, finished), (128 + number, False))
                self.assertFalse(marker.exists(), "nothing was started, so nothing can be sent")
                self.assert_handlers_stay(module)
                self.assertEqual(self.statuses()[-2:], ["started", str(128 + number)])
                self.assertEqual([f["sig"] for f in self.log_fields()][-2:], [None, None],
                                 "a signal that stops the start was passed on to no binary: no `sig` field")
                row = self.calls()[-1]
                self.assertEqual((row["status"], row["note"]), (128 + number, "no snapshot found"))

    def test_the_handlers_stay_for_the_record_the_run_and_both_log_lines(self):
        module = self.in_process()
        self.sentinels()
        record = module.UsageRecord("quality", "online", "always", True)
        steps = []

        def installed():
            return all(isinstance(getattr(signal.getsignal(number), "__self__", None), module.Signals)
                       for number in self.FORWARDED)

        def spy(name, original):
            def spied(*args, **kwargs):
                steps.append((name, installed()))
                return original(*args, **kwargs)
            return spied

        record.begin = spy("begin", record.begin)
        record.finish = spy("finish", record.finish)
        with unittest.mock.patch.object(module, "log_online", spy("log", module.log_online)):
            module.run_logged(self.EXIT_3, dict(os.environ), record, "always", True, "sops", "quality", False)
        self.assertEqual(steps, [("log", True), ("begin", True), ("finish", True), ("log", True)])
        self.assertEqual(self.statuses(), ["started", "3"])
        self.assert_handlers_stay(module)

    # --- through a real wrapper process --------------------------------------------------------
    def start_gated(self, args, jev="always", exit_code="3"):
        """Start the wrapper with a fake binary that takes the lock of the database as it starts, waits at
        its gate and then exits. Returns (process, prefix, release)."""
        self.online(["quality"], [])  # makes the database
        release = self.dir / "release"
        release.unlink(missing_ok=True)
        self.addCleanup(release.touch)
        process, prefix = self.launch(
            args, {"SUPERCOV_JEV": jev, "FAKE_EXIT": exit_code, "FAKE_HOLD_LOCK": str(self.db_path),
                   "FAKE_HOLD_RELEASE": str(release)}, "FAKE_GATE")
        return process, prefix, release

    def let_go_and_wait_in_the_lock(self, process, prefix):
        """Open the gate; return when the binary has ended and the wrapper is in the lock wait of the record's end."""
        pid = json.loads(Path(f"{prefix}.ready").read_text())["pid"]
        (prefix.parent / "go").write_text("")
        deadline = time.monotonic() + 10
        while True:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:  # the wrapper has collected the binary
                break
            self.assertLess(time.monotonic(), deadline, "the fake binary did not end")
            time.sleep(0.01)
        reaped = time.monotonic()
        time.sleep(0.25)  # the wait lasts two seconds
        self.assertIsNone(process.poll(), "the wrapper must still be waiting for the lock")
        return reaped

    def wrapper_stderr(self, prefix):
        return (prefix.parent / "wrapper-stderr").read_text()

    def test_each_signal_during_the_lock_wait_keeps_the_status_and_the_log(self):
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                process, prefix, release = self.start_gated(["online", "quality"])
                reaped = self.let_go_and_wait_in_the_lock(process, prefix)
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=15), 3, "the binary's status, not 128+N and not a traceback")
                self.assertLess(time.monotonic() - reaped, 4.5, "the wait for the lock stays bounded: two seconds")
                self.assertEqual(self.wrapper_stderr(prefix).splitlines(),
                                 ["+supercov: usage record not written: database is locked"])
                self.assertEqual(self.statuses()[-2:], ["started", "3"], "the closing line is written")
                row = self.calls()[-1]
                self.assertEqual((row["status"], row["finished_at"]), (None, None), "the lock stayed, so the row stays open")
                release.touch()

    def test_all_four_signals_in_a_row_during_the_lock_wait_change_nothing_either(self):
        process, prefix, release = self.start_gated(["online", "quality"])
        reaped = self.let_go_and_wait_in_the_lock(process, prefix)
        for number in (*self.FORWARDED, *self.FORWARDED):
            process.send_signal(number)
            time.sleep(0.05)
        self.assertEqual(process.wait(timeout=15), 3)
        self.assertLess(time.monotonic() - reaped, 4.5)
        self.assertEqual(self.statuses()[-2:], ["started", "3"])
        self.assertEqual(self.wrapper_stderr(prefix).splitlines(), ["+supercov: usage record not written: database is locked"])
        release.touch()

    def test_a_signal_during_the_lock_wait_does_not_stop_the_record_from_being_finished(self):
        process, prefix, release = self.start_gated(["online", "quality"], exit_code="4")
        self.let_go_and_wait_in_the_lock(process, prefix)
        process.send_signal(signal.SIGINT)
        time.sleep(0.2)
        release.touch()  # the lock goes away inside the two seconds
        self.assertEqual(process.wait(timeout=15), 4)
        self.assertEqual(self.wrapper_stderr(prefix), "")
        self.assertEqual(self.statuses()[-2:], ["started", "4"])
        row = self.calls()[-1]
        self.assertEqual(row["status"], 4)
        self.assertIsNotNone(row["finished_at"])

    def test_a_signal_during_the_lock_wait_of_a_dry_run_keeps_exit_75_and_the_dry_run_line(self):
        process, prefix, release = self.start_gated(["online", "security"], jev="ask", exit_code="0")
        self.let_go_and_wait_in_the_lock(process, prefix)
        process.send_signal(signal.SIGTERM)
        time.sleep(0.2)
        release.touch()
        self.assertEqual(process.wait(timeout=15), 75)
        self.assertEqual(self.statuses()[-2:], ["started", "dry-run"])
        row = self.calls()[-1]
        self.assertEqual((row["phase"], row["status"]), ("dry-run", 0))

    def start_and_wait_for_the_start_line(self, jev="always"):
        """Start the wrapper while the lock is held; return once its first log line is written (the lock wait begins)."""
        self.online(["quality"], [])  # makes the database
        release = self.hold()
        lines = len(self.log_fields())
        process = subprocess.Popen(
            [str(self.wrapper()), "online", "quality"], env=self.environment({"SUPERCOV_JEV": jev, "FAKE_EXIT": "3"}),
            cwd=self.work, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 20
        while len(self.log_fields()) <= lines:
            self.assertLess(time.monotonic(), deadline, "the wrapper did not start")
            time.sleep(0.02)
        time.sleep(0.3)  # it is in the lock wait of the record's start by now
        self.assertIsNone(process.poll())
        return process, release

    def test_each_signal_during_the_lock_wait_at_the_start_stops_the_start_and_is_logged(self):
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                process, release = self.start_and_wait_for_the_start_line()
                process.send_signal(number)
                time.sleep(0.2)
                release.touch()  # the lock goes away inside the two seconds: the record gets its row
                stdout, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 128 + number)
                self.assertEqual((stdout, stderr), ("", ""), "the fake binary never started, and nothing went wrong")
                self.assertEqual(self.statuses()[-2:], ["started", str(128 + number)])
                row = self.calls()[-1]
                self.assertEqual((row["status"], row["note"]), (128 + number, "no snapshot found"))

    def test_a_signal_during_a_lock_wait_at_the_start_that_never_ends_is_bounded_too(self):
        process, _release = self.start_and_wait_for_the_start_line()
        began = time.monotonic()
        process.send_signal(signal.SIGINT)
        stdout, stderr = process.communicate(timeout=15)
        self.assertLess(time.monotonic() - began, 4.0, "the wait ends two seconds after it began")
        self.assertEqual((process.returncode, stdout), (130, ""))
        self.assertEqual(stderr.splitlines(), ["+supercov: usage record not written: database is locked"])
        self.assertEqual(self.statuses()[-2:], ["started", "130"])
        self.assertEqual(len(self.calls()), 1, "no row for this call")


class HostileState(UsageCase):
    """What stands in the place of `online.log`, `usage.db` or the state directory itself (review 2026-11-28, pass 4,
    findings H1 and L5). A FIFO named `online.log` held the wrapper for good (the binary never started, and Ctrl-C
    could not end it, because the handlers were installed and PEP 475 retried the open); the same FIFO named `usage.db`
    held `+supercov usage`; a link in the place of the database or of the directory was followed, so that a foreign
    SQLite file got the tables of the record and a foreign directory got `online.log`, `usage.db` and mode 0700.

    Each case runs the real wrapper with a fake binary that exits 3 and must end within three seconds: the exit status
    stays 3, the binary runs, one stderr line per failed write says why, and nothing outside the state directory is
    touched. A link is never followed (O_NOFOLLOW), a file is opened without waiting (O_NONBLOCK) and without
    taking a terminal (O_NOCTTY), and the kind is checked on the open descriptor.
    """

    LIMIT = 3.0

    def bounded(self, args, extra=None):
        started = time.monotonic()
        try:
            result = self.run_wrapper(args, extra, timeout=10)
        except subprocess.TimeoutExpired:
            self.fail(f"{args} did not end within 10 seconds: it waits for ever")
        self.assertLess(time.monotonic() - started, self.LIMIT, f"{args} must end within {self.LIMIT} seconds")
        return result

    def pty_name(self):
        try:
            master, slave = os.openpty()
        except OSError as error:
            self.skipTest(f"no pty here: {error}")
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        return os.ttyname(slave)

    def foreign_database(self):
        """A valid usage record made by another state directory: following a link to it would add a row."""
        other = self.dir / "foreign-state"
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"XDG_STATE_HOME": str(other)})
        self.assertEqual(result.returncode, 0, result.stderr)
        path = other / "supercov" / "usage.db"
        path.chmod(0o644)
        return path

    # Each kind: (label, make(path) -> guard, the words the one stderr line holds). The guard is called after
    # the run and checks that nothing outside the place itself was touched.
    def fifo(self, path):
        os.mkfifo(path)
        return lambda: None

    def fifo_with_a_reader(self, path):
        os.mkfifo(path)
        reader = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, reader)
        return lambda: self.assertEqual(os.read(reader, 4096), b"", "nothing may be written into the FIFO")

    def link_to_a_text_file(self, path):
        target = self.dir / "foreign.txt"
        target.write_text("theirs\n")
        target.chmod(0o644)
        path.symlink_to(target)
        return lambda: self.assertEqual((target.read_text(), stat.S_IMODE(target.stat().st_mode)), ("theirs\n", 0o644))

    def link_to_a_database(self, path):
        target = self.foreign_database()
        before = (target.read_bytes(), stat.S_IMODE(target.stat().st_mode))
        path.symlink_to(target)
        return lambda: self.assertEqual((target.read_bytes(), stat.S_IMODE(target.stat().st_mode)), before,
                                        "the foreign database must stay as it was, byte for byte, with its mode")

    def link_to_a_pty(self, path):
        name = self.pty_name()
        before = stat.S_IMODE(os.stat(name).st_mode)
        path.symlink_to(name)
        return lambda: self.assertEqual(stat.S_IMODE(os.stat(name).st_mode), before, "the terminal's mode must not change")

    def directory(self, path):
        path.mkdir()
        return lambda: self.assertEqual(sorted(os.listdir(path)), [], "nothing may be written into the directory")

    def link_to_a_directory(self, path):
        target = self.dir / "foreign-directory"
        target.mkdir()
        target.chmod(0o755)
        (target / "theirs").write_text("x")
        path.symlink_to(target)
        return lambda: self.assertEqual((sorted(os.listdir(target)), stat.S_IMODE(target.stat().st_mode)),
                                        (["theirs"], 0o755), "a foreign directory must get no file and keep its mode")

    def link_to_a_directory_with_a_database(self, path):
        target = self.dir / "foreign-directory"
        target.mkdir()
        shutil.copy(self.foreign_database(), target / "usage.db")
        path.symlink_to(target)
        return lambda: self.assertEqual(sorted(os.listdir(target)), ["usage.db"])

    def prepare(self, make, place):
        """A fresh state directory with `place` (`online.log`, `usage.db` or `.` for the directory itself) made by `make`."""
        shutil.rmtree(self.state, ignore_errors=True)
        directory = self.state / "supercov"
        if place == ".":
            self.state.mkdir(parents=True)
            return make(directory)
        directory.mkdir(parents=True, mode=0o700)
        return make(directory / place)

    def run_online_call(self):
        result = self.bounded(["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_EXIT": "3"})
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertEqual(self.seen(result)["argv"], ["quality"], "the binary ran")
        return result

    LOG_KINDS = (
        ("a FIFO nobody reads", "fifo", "online.log is not a regular file"),
        ("a FIFO with a reader", "fifo_with_a_reader", "online.log is not a regular file"),
        ("a link to a text file", "link_to_a_text_file", "online.log is a symbolic link, which is not followed"),
        ("a link to a pty", "link_to_a_pty", "online.log is a symbolic link, which is not followed"),
        ("a directory", "directory", "online.log is not a regular file"),
    )

    def test_an_online_log_that_is_no_regular_file_never_holds_the_call(self):
        for label, make, said in self.LOG_KINDS:
            with self.subTest(label):
                guard = self.prepare(getattr(self, make), "online.log")
                result = self.run_online_call()
                lines = [line for line in result.stderr.splitlines() if "cannot write the online log" in line]
                self.assertEqual(len(lines), 2, f"one line per log event (started, closing): {result.stderr}")
                self.assertTrue(all(said in line and line.endswith("; the call goes on") for line in lines), lines)
                self.assertEqual(self.usage_lines(result), [], "the record is not the log")
                self.assertEqual(self.only_call()["status"], 3)
                guard()

    DATABASE_KINDS = (
        ("a FIFO nobody reads", "fifo", "usage.db is not a regular file"),
        ("a FIFO with a reader", "fifo_with_a_reader", "usage.db is not a regular file"),
        ("a link to a foreign database", "link_to_a_database", "usage.db is a symbolic link, which is not followed"),
        ("a link to a pty", "link_to_a_pty", "usage.db is a symbolic link, which is not followed"),
        ("a directory", "directory", "usage.db is not a regular file"),
    )

    def test_a_database_that_is_no_regular_file_costs_one_line_and_is_never_followed(self):
        for label, make, said in self.DATABASE_KINDS:
            with self.subTest(label):
                guard = self.prepare(getattr(self, make), "usage.db")
                result = self.run_online_call()
                lines = self.usage_lines(result)
                self.assertEqual(len(lines), 1, result.stderr)
                self.assertIn(said, lines[0])
                self.assertEqual(self.statuses(), ["started", "3"], "the log is a file of its own")
                self.assertEqual(result.stderr.count("cannot write the online log"), 0)
                guard()

    STATE_KINDS = (
        ("a FIFO", "fifo", "supercov is not a directory"),
        ("a link to a foreign directory", "link_to_a_directory", "supercov is a symbolic link, which is not followed"),
        ("a link to a pty", "link_to_a_pty", "supercov is a symbolic link, which is not followed"),
    )

    def test_a_state_directory_that_is_no_directory_is_never_followed_and_never_changed(self):
        for label, make, said in self.STATE_KINDS:
            with self.subTest(label):
                guard = self.prepare(getattr(self, make), ".")
                result = self.run_online_call()
                self.assertEqual(result.stderr.count("cannot write the online log"), 2, result.stderr)
                lines = self.usage_lines(result)
                self.assertEqual(len(lines), 1, result.stderr)
                self.assertTrue(all(said in line for line in result.stderr.splitlines()), result.stderr)
                guard()

    def test_a_link_above_the_state_directory_is_followed_as_before(self):
        # Only the last part of the name is refused: XDG_STATE_HOME itself may be a link (a state home on another disk).
        real = self.dir / "real-state-home"
        real.mkdir()
        link = self.dir / "linked-state-home"
        link.symlink_to(real)
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"XDG_STATE_HOME": str(link)})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(sorted(os.listdir(real / "supercov"))[:2], ["online.log", "usage.db"])
        self.assertEqual(stat.S_IMODE((real / "supercov").stat().st_mode), 0o700)

    SIDECAR_KINDS = (("a FIFO nobody reads", "fifo"), ("a FIFO with a reader", "fifo_with_a_reader"),
                     ("a link to a text file", "link_to_a_text_file"), ("a directory", "directory"))

    def test_a_journal_wal_or_shm_file_that_is_no_regular_file_never_holds_the_call_or_usage(self):
        # Found while fixing the same hang for online.log and usage.db: SQLite opens `usage.db-journal` for reading
        # before anything else, without O_NONBLOCK, so a FIFO of that name held `online` and `usage` for good (8 s
        # timeout, killed). The other two sidecars gave "disk I/O error" at best; all three are refused by name.
        for suffix in ("-journal", "-wal", "-shm"):
            for label, make in self.SIDECAR_KINDS:
                with self.subTest(label, sidecar=suffix):
                    shutil.rmtree(self.state, ignore_errors=True)
                    self.online(["quality"], [self.copy_of("quality-sent")])  # a valid database
                    side = Path(f"{self.db_path}{suffix}")
                    if side.is_dir() and not side.is_symlink():
                        shutil.rmtree(side)
                    else:
                        side.unlink(missing_ok=True)
                    guard = getattr(self, make)(side)
                    said = f"usage.db{suffix} is not a regular file"
                    before = self.db_path.read_bytes()
                    result = self.bounded(["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_EXIT": "3"})
                    self.assertEqual(result.returncode, 3, result.stderr)
                    self.assertEqual(self.seen(result)["argv"], ["quality"], "the binary ran")
                    lines = self.usage_lines(result)
                    self.assertEqual(len(lines), 1, result.stderr)
                    self.assertIn(said, lines[0])
                    self.usage_refused(said)
                    self.assertEqual(self.db_path.read_bytes(), before, "the database was not touched")
                    guard()

    def usage_refused(self, said, flag=None):
        args = ["usage", flag] if flag else ["usage"]
        result = self.bounded(args)
        self.assertEqual((result.returncode, result.stdout), (65, ""), result.stderr)
        lines = result.stderr.splitlines()
        self.assertEqual(len(lines), 1, result.stderr)
        self.assertTrue(lines[0].startswith("+supercov: cannot read the usage record "), lines[0])
        self.assertIn(said, lines[0])

    def test_usage_gives_65_and_never_waits_for_a_database_that_is_no_regular_file(self):
        # `+supercov usage` on a FIFO named usage.db waited for ever (SQLite's read-only open blocks) and only
        # SIGTERM ended it. It lstats first and opens without waiting: exit 65, one line.
        for label, make, said in self.DATABASE_KINDS:
            for flag in (None, "--json"):
                with self.subTest(label, flag=flag):
                    guard = self.prepare(getattr(self, make), "usage.db")
                    self.usage_refused(said, flag)
                    guard()

    def test_usage_gives_65_for_a_state_directory_that_is_no_directory(self):
        for label, make, said in (
                ("a FIFO", "fifo", "supercov is not a directory"),
                ("a link to a directory with a valid database", "link_to_a_directory_with_a_database",
                 "supercov is a symbolic link, which is not followed"),
                ("a link to a pty", "link_to_a_pty", "supercov is a symbolic link, which is not followed")):
            with self.subTest(label):
                guard = self.prepare(getattr(self, make), ".")
                self.usage_refused(said)
                guard()

    def test_usage_reads_a_database_that_is_a_regular_file_as_before(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        result = self.bounded(["usage"])
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("calls: 1, dry runs: 0", result.stdout)

    def test_every_open_of_a_state_file_is_non_blocking_without_links_and_without_a_terminal(self):
        module = self.load_wrapper()
        opened = []
        real = os.open

        def spy(path, flags, *rest):
            opened.append((os.path.basename(str(path)), flags))
            return real(path, flags, *rest)

        directory = self.state / "supercov"
        directory.mkdir(parents=True, mode=0o700)
        directory.chmod(0o755)  # too loose: the wrapper opens it to tighten it
        needed = os.O_NONBLOCK | os.O_NOFOLLOW | os.O_NOCTTY
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}), unittest.mock.patch.object(os, "open", spy):
            module.log_online("always", False, "sops", "quality", "started")
            module.open_usage_db(create=True).close()
            module.open_usage_db(create=False).close()
        by_name = {}
        for name, flags in opened:
            by_name.setdefault(name, []).append(flags)
        for name in ("online.log", "supercov", "usage.db"):
            self.assertIn(name, by_name)
            for flags in by_name[name]:
                self.assertEqual(flags & needed, needed, f"{name}: {flags:#x}")
        self.assertTrue(all(flags & os.O_DIRECTORY for flags in by_name["supercov"]), "the directory is opened as one")
        self.assertTrue(by_name["online.log"][0] & os.O_APPEND and by_name["online.log"][0] & os.O_CREAT)
        self.assertEqual(by_name["usage.db"][0] & (os.O_RDWR | os.O_CREAT), os.O_RDWR | os.O_CREAT)
        self.assertEqual(by_name["usage.db"][-1] & os.O_ACCMODE, os.O_RDONLY, "the reader opens it read-only")
        self.assertEqual(by_name["usage.db"][-1] & os.O_CREAT, 0, "the reader never creates it")

    def test_a_call_that_finds_the_directory_made_by_another_call_goes_on(self):
        # Two calls at the same time: both see no directory, one makes it, the other's mkdir says "exists".
        module = self.load_wrapper()
        real_mkdir = os.mkdir

        def lost_the_race(path, mode=0o777):
            real_mkdir(path, mode)  # the other call's directory
            raise FileExistsError(17, "File exists", str(path))

        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}), \
                unittest.mock.patch.object(os, "mkdir", lost_the_race):
            directory = module.state_directory(create=True)
        self.assertEqual((directory, stat.S_IMODE(directory.stat().st_mode)), (self.state / "supercov", 0o700))

    def test_a_stream_that_cannot_be_made_from_a_descriptor_leaves_no_descriptor_behind(self):
        if not os.path.isdir("/dev/fd"):
            self.skipTest("no /dev/fd to count descriptors in")
        module = self.load_wrapper()
        plain = self.dir / "plain.json"
        plain.write_text("{}")
        before = len(os.listdir("/dev/fd"))
        with unittest.mock.patch.object(os, "fdopen", side_effect=OSError(9, "Bad file descriptor")):
            with self.assertRaises(OSError):
                module.open_regular(plain)
        self.assertEqual(len(os.listdir("/dev/fd")), before)

    def test_only_what_the_wrapper_owns_is_tightened(self):
        # "Never chmod anything but a regular file or directory that this wrapper owns": with another owner's uid
        # (the process pretends to be someone else) neither the loose directory nor the loose database is touched.
        module = self.load_wrapper()
        directory = self.state / "supercov"
        directory.mkdir(parents=True)
        directory.chmod(0o755)
        self.db_path.touch()  # an empty file is an empty database: SQLite sets it up
        self.db_path.chmod(0o644)
        modes = lambda: (stat.S_IMODE(directory.stat().st_mode), stat.S_IMODE(self.db_path.stat().st_mode))
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            with unittest.mock.patch.object(os, "geteuid", lambda: os.getuid() + 1):
                module.open_usage_db(create=True).close()
                module.log_online("always", False, "sops", "quality", "started")
            self.assertEqual(modes(), (0o755, 0o644), "not ours: left alone")
            self.assertEqual(self.calls(), [], "and the record works all the same")
            module.open_usage_db(create=True).close()
        self.assertEqual(modes(), (0o700, 0o600), "ours: tightened")


class BrokenStderr(UsageCase):
    """A stderr that cannot be written (`+supercov online ... 2>&1 | head` after `head` has left; a closed descriptor 2)
    must change nothing (review 2026-11-28, pass 4, M3): `say` used to raise BrokenPipeError, so a finished dry run
    exited 120 instead of 75, and a failing record stopped the binary from starting."""

    HOWS = ("a pipe whose reader is gone", "a closed descriptor 2")

    def run_with(self, how, args, extra):
        env = self.environment(extra)
        command = [str(self.wrapper()), *args]
        if how == self.HOWS[0]:
            read, write = os.pipe()
            os.close(read)
            try:
                return subprocess.run(command, env=env, cwd=self.work, stdout=subprocess.PIPE, stderr=write, text=True,
                                      timeout=20)
            finally:
                os.close(write)
        return subprocess.run(command, env=env, cwd=self.work, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, timeout=20, preexec_fn=lambda: os.close(2))

    def test_a_finished_dry_run_still_exits_75(self):
        for how in self.HOWS:
            with self.subTest(how):
                shutil.rmtree(self.state, ignore_errors=True)
                result = self.run_with(how, ["online", "security"], {"SUPERCOV_JEV": "ask"})
                self.assertEqual(result.returncode, 75)
                self.assertEqual(self.seen(result)["argv"], ["security", "--dry-run"])
                self.assertNotIn("+supercov", result.stdout, "a message must never move to stdout")
                self.assertEqual(self.statuses(), ["started", "dry-run"])
                self.assertEqual((self.only_call()["phase"], self.only_call()["status"]), ("dry-run", 0))

    def test_a_record_that_fails_does_not_stop_the_binary(self):
        for how in self.HOWS:
            with self.subTest(how):
                shutil.rmtree(self.state, ignore_errors=True)
                self.db_path.mkdir(parents=True)  # a directory in the place of the database: the record fails
                result = self.run_with(how, ["online", "quality"], {"SUPERCOV_JEV": "always", "FAKE_EXIT": "3"})
                self.assertEqual(result.returncode, 3)
                self.assertEqual(self.seen(result)["argv"], ["quality"], "the binary ran")
                self.assertNotIn("+supercov", result.stdout)
                self.assertEqual(self.statuses(), ["started", "3"], "and the closing line is written")

    def test_a_refusal_keeps_its_exit_code(self):
        for how in self.HOWS:
            with self.subTest(how):
                self.assertEqual(self.run_with(how, ["online", "--", "pytest"], {"SUPERCOV_JEV": "always"}).returncode, 64)
                self.assertEqual(self.run_with(how, ["bogus"], {}).returncode, 64)
                self.assertEqual(self.run_with(how, ["online", "quality"], {}).returncode, 77)

    def test_say_never_raises(self):
        module = self.load_wrapper()

        class Broken:
            def __init__(self, error):
                self.error = error

            def write(self, _text):
                raise self.error

            def flush(self):
                raise self.error

        for error in (BrokenPipeError(32, "Broken pipe"), OSError(5, "Input/output error"),
                      ValueError("I/O operation on closed file")):
            with self.subTest(error=type(error).__name__):
                broken = Broken(error)
                with unittest.mock.patch.object(sys, "stderr", broken):
                    module.say("a message")
                    # What did not go out stays in the broken stream, and the flush at the end of the process
                    # would fail and make the exit status 120: a stream that takes everything replaces it.
                    self.assertIsNot(sys.stderr, broken)
                    module.say("and another one")  # costs nothing
        out = io.StringIO()
        with unittest.mock.patch.object(sys, "stderr", None), contextlib.redirect_stdout(out):
            module.say("no stderr at all")
        self.assertEqual(out.getvalue(), "", "with no stderr the message is dropped, not printed on stdout")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            module.say("fine")
        self.assertEqual(err.getvalue(), "+supercov: fine\n")


class ForwardedSignals(UsageCase):
    """The wrapper returns the binary's own exit status, and a signal it passed on is recorded beside it (owner's
    decision of 2026-11-28, H2; before, the status became 128+N whenever a signal was passed on, also when the binary
    handled it and exited 0, and a finished send was reported as interrupted: an agent might send again).
    The closing log line gets `sig=INT` (TERM, HUP, QUIT: the first passed-on signal) only when one was passed on,
    and the usage row's note says `signal INT forwarded`. A signal that stops the start passes nothing on and keeps
    the status 128+N, because there is no binary status."""

    def signalled(self, number, args, extra, jev="always"):
        process, prefix = self.launch(args, {"SUPERCOV_JEV": jev, **extra}, "FAKE_MARKER")
        process.send_signal(number)
        return process.wait(timeout=15), (prefix.parent / "wrapper-stderr").read_text()

    def test_a_binary_that_handles_the_signal_and_exits_with_its_own_status_keeps_it(self):
        for number in self.FORWARDED:
            for code in (0, 2, 9):
                with self.subTest(signal=number.name, code=code):
                    shutil.rmtree(self.state, ignore_errors=True)
                    status, _stderr = self.signalled(number, ["online", "quality"], {"FAKE_SIGNAL_EXIT": str(code)})
                    self.assertEqual(status, code)
                    fields = self.log_fields()
                    self.assertEqual([(f["status"], f["sig"]) for f in fields], [("started", None), (str(code), number.name[3:])])
                    row = self.only_call()
                    self.assertEqual((row["status"], row["note"]), (code, f"no snapshot found; signal {number.name[3:]} forwarded"))

    def test_a_binary_that_ignores_the_signal_and_finishes_keeps_its_status(self):
        # The case of the review: a binary that ignored SIGINT and exited 0 gave 130 after 3 s.
        for number in self.FORWARDED:
            for code in (0, 5):
                with self.subTest(signal=number.name, code=code):
                    shutil.rmtree(self.state, ignore_errors=True)
                    status, _stderr = self.signalled(
                        number, ["online", "quality"], {"FAKE_SIGNALS": "ignore", "FAKE_HOLD": "0.5", "FAKE_HOLD_EXIT": str(code)})
                    self.assertEqual(status, code)
                    self.assertEqual([f["status"] for f in self.log_fields()], ["started", str(code)])
                    self.assertEqual(self.log_fields()[-1]["sig"], number.name[3:])
                    self.assertEqual(self.only_call()["status"], code)

    def test_a_dry_run_that_finished_with_0_exits_75_even_when_a_signal_was_passed_on_and_ignored(self):
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                status, stderr = self.signalled(
                    number, ["online", "security"], {"FAKE_SIGNALS": "ignore", "FAKE_HOLD": "0.5", "FAKE_HOLD_EXIT": "0"}, jev="ask")
                self.assertEqual(status, 75)
                self.assertIn("dry run only", stderr)
                fields = self.log_fields()
                self.assertEqual([(f["status"], f["sig"]) for f in fields], [("started", None), ("dry-run", number.name[3:])])
                row = self.only_call()
                self.assertEqual((row["phase"], row["status"], row["note"]), ("dry-run", 0, f"signal {number.name[3:]} forwarded"))

    def test_a_dry_run_that_fails_after_a_signal_keeps_its_status_and_asks_nothing(self):
        for number in self.FORWARDED:
            for code in (1, 6):
                with self.subTest(signal=number.name, code=code):
                    shutil.rmtree(self.state, ignore_errors=True)
                    status, stderr = self.signalled(
                        number, ["online", "security"], {"FAKE_SIGNALS": "ignore", "FAKE_HOLD": "0.5", "FAKE_HOLD_EXIT": str(code)},
                        jev="ask")
                    self.assertEqual(status, code)
                    self.assertNotIn("dry run only", stderr, "an interrupted dry run is no finished dry run")
                    self.assertEqual(self.statuses(), ["started", str(code)])

    def test_the_log_and_the_row_both_name_the_first_signal_only(self):
        process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_COUNT")
        process.send_signal(signal.SIGINT)
        time.sleep(0.15)  # two signals in quick succession can merge into one before Python sees them
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=15), 0)
        self.assertEqual(json.loads(Path(f"{prefix}.counts").read_text()), {"2": 1, "15": 1}, "the binary got both")
        self.assertEqual(self.log_fields()[-1]["sig"], "INT")
        self.assertEqual(self.only_call()["note"], "no snapshot found; signal INT forwarded")

    def test_a_binary_that_the_signal_ends_gives_128_plus_the_signal_and_the_log_says_so_twice(self):
        for number in self.FORWARDED:
            for args, jev in ((["online", "quality"], "always"), (["online", "security"], "ask")):
                with self.subTest(signal=number.name, jev=jev):
                    shutil.rmtree(self.state, ignore_errors=True)
                    status, stderr = self.signalled(number, args, {"FAKE_SIGNALS": "default"}, jev=jev)
                    self.assertEqual(status, 128 + number)
                    self.assertNotIn("dry run only", stderr)
                    self.assertEqual([(f["status"], f["sig"]) for f in self.log_fields()],
                                     [("started", None), (str(128 + number), number.name[3:])])
                    row = self.only_call()
                    self.assertEqual(row["status"], 128 + number)
                    self.assertTrue(row["note"].endswith(f"signal {number.name[3:]} forwarded"), row["note"])

    def test_a_call_without_a_signal_has_no_sig_field_and_no_signal_note(self):
        result = self.online(["quality"], [self.copy_of("quality-sent")])
        self.assertEqual(result.returncode, 0)
        self.assertEqual([f["sig"] for f in self.log_fields()], [None, None])
        self.assertNotIn("sig=", self.log_text())
        self.assertIsNone(self.only_call()["note"])

    def test_a_signal_that_stops_the_start_is_not_a_forwarded_signal(self):
        # A signal in the lock wait of the record's start: no binary, status 128+N (an early signal has no binary
        # status to keep), and no `sig` field and no note about a signal that was passed on to nobody.
        self.online(["quality"], [])
        release = self.hold()
        process = subprocess.Popen([str(self.wrapper()), "online", "quality"], env=self.environment({"SUPERCOV_JEV": "always"}),
                                   cwd=self.work, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.kill)
        deadline = time.monotonic() + 20
        while self.log_text().count("status=started") < 2:
            self.assertLess(time.monotonic(), deadline, "the wrapper did not start")
            time.sleep(0.02)
        time.sleep(0.3)
        process.send_signal(signal.SIGINT)
        time.sleep(0.2)
        release.touch()
        process.communicate(timeout=15)
        self.assertEqual(process.returncode, 130)
        self.assertEqual([f["sig"] for f in self.log_fields()][-2:], [None, None])
        self.assertEqual(self.statuses()[-1], "130")
        self.assertEqual(self.calls()[-1]["note"], "no snapshot found")

    def test_a_signal_reaches_the_children_of_the_binary_once(self):
        # L8: a child of the binary used to outlive it (the wrapper returned after 0.10 s, the child finished 6 s
        # later), because the signal went to the binary's pid only. It goes to the binary's process group now; the
        # binary leads its own session, so that group holds the binary and its children and nothing else.
        for number in self.FORWARDED:
            with self.subTest(signal=number.name):
                shutil.rmtree(self.state, ignore_errors=True)
                process, prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_GROUP")
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=15), 0)
                parent = Path(f"{prefix}.signals")
                child = Path(f"{prefix}.child.signals")
                self.assertTrue(child.exists(), "the child of the binary got no signal")
                self.assertEqual(parent.read_text().split(), [str(int(number))], "the binary gets it once")
                self.assertEqual(child.read_text().split(), [str(int(number))], "and so does its child")
                self.assertEqual([f["sig"] for f in self.log_fields()], [None, number.name[3:]])


class LastMoment(UsageCase):
    """A signal in the last moment of the wrapper (review 2026-11-28, pass 4, L6). The handlers used to be put back after
    the closing log line, so a signal in the few milliseconds before the process ended killed it with the signal's
    status although the binary had exited 3 and the record was complete (1 of 40 runs: -15). The handlers now stay
    installed until the process ends. The driver runs the real `main` of the wrapper and sends the signal from the
    place after the closing line (`run_logged` has returned), so the window is hit every time, not by luck."""

    DRIVER = """
import importlib.machinery, importlib.util, os, sys, time
loader = importlib.machinery.SourceFileLoader("wrapper", sys.argv[1])
module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(module)
number = int(sys.argv[2])
real = module.run_logged
def run_logged(*args, **kwargs):
    result = real(*args, **kwargs)   # the closing line is written, the record is finished
    os.kill(os.getpid(), number)     # the last possible moment
    time.sleep(0.05)                 # long enough for a default action to end the process
    return result
module.run_logged = run_logged
sys.exit(module.main(sys.argv[3:]))
"""

    def test_a_signal_after_the_closing_line_changes_nothing_forty_times_in_a_row(self):
        driver = self.dir / "driver.py"
        driver.write_text(self.DRIVER)
        wrapper = self.wrapper()
        runs = 0
        for round_ in range(10):
            for number in self.FORWARDED:
                runs += 1
                with self.subTest(round=round_, signal=number.name):
                    shutil.rmtree(self.state, ignore_errors=True)
                    result = subprocess.run(
                        [sys.executable, "-I", str(driver), str(wrapper), str(int(number)), "online", "quality"],
                        env=self.environment({"SUPERCOV_JEV": "always", "FAKE_EXIT": "3"}), cwd=self.work,
                        capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 3, f"the binary's status, not -{int(number)}: {result.stderr}")
                    self.assertEqual(self.statuses(), ["started", "3"])
                    self.assertEqual(self.only_call()["status"], 3)
        self.assertEqual(runs, 40)


FILES_LIMIT = 20000
SNAPSHOTS_LIMIT = 20
PATH_LIMIT = 1024
PLACEHOLDER = "<path not stored: invalid>"
ID_PLACEHOLDER = "<id not stored: invalid>"
HEX64 = "0123456789abcdef" * 4


class Sanitising(UsageCase):
    """Values from the snapshot files go into the database or a note only after they were cleaned (review 2026-11-28,
    pass 4, M4 and L7). The files come from the binary or from the repository, so they may hold anything: a lone
    surrogate or an integer of 2**63 or more used to lose the whole record (the row stayed as it looks after a SIGKILL),
    4 MB of source-like text in a `path` was stored as it was, and a control sequence in a path went into the database.
    Rules, from the review: a count is an integer with 0 <= v < 2**63 (a bool and a float are none); `sha256` is 64
    lower-case hex digits; `model` and `supercov_version` are at most 128 characters of [A-Za-z0-9._/:+-]; a path
    is stored only if it has at most 1024 characters and no C0, DEL or C1 control character and no bidi override or
    isolate (U+202A..U+202E, U+2066..U+2069), otherwise a fixed placeholder takes its place and the note counts
    them; text is encoded with errors replaced; at most 20000 files and 20 snapshots are read per call; a note holds
    words of the wrapper's own, never a byte of a file."""

    MANIFEST = {"schema_version": 4, "usage_this_run": {"input_tokens": 100, "output_tokens": 5},
                "usage_from_cache": {"input_tokens": 7}, "supercov_version": "4.28.0", "model": "typesafe/jev-1.13"}

    def read(self, manifest=None, listing=None, raw_manifest=None, raw_files=None):
        """The reading alone, in this process: the Found of one snapshot with the given files."""
        module = self.load_wrapper()
        root = Path(tempfile.mkdtemp(dir=self.dir))
        folder = root / "q_one"
        folder.mkdir()
        manifest = json.loads(json.dumps(self.MANIFEST)) if manifest is None else manifest
        (folder / "manifest.json").write_bytes(raw_manifest if raw_manifest is not None else json.dumps(manifest).encode())
        (folder / "files.json").write_bytes(
            raw_files if raw_files is not None else json.dumps({"files": [] if listing is None else listing}).encode())
        return module.read_snapshots(root, set())

    def entry(self, path="a/b.py", **fields):
        return {"path": path, "bytes": 1, "sha256": HEX64, "cached": False, **fields}

    def raw_snapshot(self, manifest=None, files=None, case="quality-sent"):
        """A FAKE_COPY entry for a snapshot whose two files are the given bytes (the fixture's where None)."""
        folder = Path(tempfile.mkdtemp(dir=self.dir)) / SNAPSHOT_ID[case]
        folder.mkdir()
        source = FIXTURES / case / SNAPSHOT_ID[case]
        (folder / "manifest.json").write_bytes((source / "manifest.json").read_bytes() if manifest is None else manifest)
        (folder / "files.json").write_bytes((source / "files.json").read_bytes() if files is None else files)
        return self.copy_of(case, folder)

    def stored(self):
        """Every byte the wrapper keeps: the database and its -wal and -shm files, with the -wal kept in place."""
        return b"".join(path.read_bytes() for path in sorted(self.db_path.parent.iterdir()) if path.name.startswith("usage.db"))

    def keep_the_wal(self):
        self.online(["quality"], [])  # makes the database
        holder = sqlite3.connect(self.db_path)
        self.addCleanup(holder.close)
        holder.execute("SELECT count(*) FROM call").fetchone()  # a second connection: the next call's -wal stays

    # --- the values ----------------------------------------------------------------------------
    def test_a_count_is_an_integer_from_0_up_to_but_not_including_2_to_the_63rd(self):
        cases = ((0, 0), (1, 1), (2 ** 63 - 1, 2 ** 63 - 1), (2 ** 63, None), (2 ** 64, None), (10 ** 400, None),
                 (-1, None), (-2 ** 63, None), (1.0, None), (1.5, None), (True, None), (False, None), ("5", None),
                 (None, None), ([1], None))
        for value, expected in cases:
            with self.subTest(value=value if not isinstance(value, int) or abs(value) < 10 ** 30 else "huge"):
                manifest = json.loads(json.dumps(self.MANIFEST))
                manifest["usage_this_run"] = {"input_tokens": value, "output_tokens": value}
                manifest["usage_from_cache"] = {"input_tokens": value}
                found = self.read(manifest, [self.entry(bytes=value)])
                self.assertEqual((found.input_tokens, found.output_tokens, found.cached_input_tokens),
                                 (expected, expected, expected))
                self.assertEqual([size for _path, size, _sha, _cached in found.files], [expected])
                self.assertEqual(found.est_usd, None if expected is None else expected * 42e-9)

    def test_a_sum_of_counts_that_does_not_fit_is_none_and_no_wrong_total(self):
        # Two snapshots, each count 2**62 or 2**62-1: the sum of 2**62 is 2**63 and does not fit, 2**63-2 does.
        # Each of the three columns is the one that overflows in one of the two runs.
        module = self.load_wrapper()
        big, small = 2 ** 62, 2 ** 62 - 1
        for label, (tokens_in, tokens_out, tokens_cached), expected in (
                ("input", (big, small, small), (None, 2 ** 63 - 2, 2 ** 63 - 2)),
                ("output", (small, big, small), (2 ** 63 - 2, None, 2 ** 63 - 2)),
                ("cache", (small, small, big), (2 ** 63 - 2, 2 ** 63 - 2, None))):
            with self.subTest(label):
                root = Path(tempfile.mkdtemp(dir=self.dir))
                for name in ("q_a", "q_b"):
                    (root / name).mkdir()
                    manifest = json.loads(json.dumps(self.MANIFEST))
                    manifest["usage_this_run"] = {"input_tokens": tokens_in, "output_tokens": tokens_out}
                    manifest["usage_from_cache"] = {"input_tokens": tokens_cached}
                    (root / name / "manifest.json").write_text(json.dumps(manifest))
                    (root / name / "files.json").write_text('{"files": []}')
                found = module.read_snapshots(root, set())
                self.assertEqual((found.input_tokens, found.output_tokens, found.cached_input_tokens), expected)
                self.assertEqual(found.est_usd, None if expected[0] is None else expected[0] * 42e-9)

    def test_a_run_name_that_is_no_plain_word_is_shown_as_a_placeholder(self):
        module = self.load_wrapper()
        name = "run_x\x1b]0;pwn\x07\nforged"
        entry = self.assessment_dir(name=name)
        shutil.copytree(entry[0], entry[1])
        found = module.read_assessment(self.work / ".supercov" / "runs", "latest", {})
        self.assertEqual((found.snapshot, found.input_tokens), (ID_PLACEHOLDER, 89927))
        self.assertNotIn("pwn", repr(found))

    def test_a_sha256_is_64_lower_case_hex_digits_or_none(self):
        cases = ((HEX64, HEX64), (HEX64.upper(), None), (HEX64[:63], None), (HEX64 + "0", None), ("", None),
                 ("g" * 64, None), ("\x1b[31mred", None), (HEX64[:-1] + "\n", None), ("\ud800", None), (3, None), (None, None))
        found = self.read(listing=[self.entry(f"p{n}", sha256=value) for n, (value, _expected) in enumerate(cases)])
        self.assertEqual([sha for _path, _size, sha, _cached in found.files], [expected for _value, expected in cases])

    def test_model_and_version_are_short_plain_words_or_none(self):
        cases = (("typesafe/jev-1.13", "typesafe/jev-1.13"), ("4.28.0", "4.28.0"), ("A-Za-z0-9._/:+-", "A-Za-z0-9._/:+-"),
                 ("a" * 128, "a" * 128), ("a" * 129, None), ("", None), ("a b", None), ("a\nb", None), ("\x1b[31m", None),
                 ("\ud800", None), ("ä", None), ("a\u202eb", None), ("a;b", None), (4, None), (None, None))
        for value, expected in cases:
            with self.subTest(value=repr(value)[:30]):
                manifest = json.loads(json.dumps(self.MANIFEST))
                manifest["model"] = value
                manifest["supercov_version"] = value
                found = self.read(manifest)
                self.assertEqual((found.model, found.version), (expected, expected))

    def test_the_model_of_an_assessment_is_cleaned_the_same_way(self):
        for value, expected in (("typesafe/jev-1.13", "typesafe/jev-1.13"), ("x\u202ey", None), ("\ud800", None)):
            with self.subTest(value=value):
                entry = self.assessment_dir()
                coverage = Path(entry[0]) / "assertion-coverage.json"
                data = json.loads(coverage.read_text())
                data["model"] = value
                coverage.write_text(json.dumps(data))
                module = self.load_wrapper()
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                shutil.copytree(entry[0], entry[1])
                found = module.read_assessment(self.work / ".supercov" / "runs", RUN_ID, {})
                self.assertEqual(found.model, expected)

    # A path is kept as it is, or replaced by the placeholder. (text, stored): None means the placeholder.
    PATHS = [(f"p{n}/{char}/x", f"p{n}/{char}/x" if good else None) for n, (char, good) in enumerate((
        ("a", True), (" ", True), ("~", True), ("ä", True), ("\xa0", True), ("\u2029", True), ("\u202f", True),
        ("\u2065", True), ("\u206a", True), ("\U0001f600", True),
        ("\x00", False), ("\x01", False), ("\n", False), ("\r", False), ("\x1b", False), ("\x1f", False),
        ("\x7f", False), ("\x80", False), ("\x85", False), ("\x9b", False), ("\x9f", False),
        ("\u202a", False), ("\u202b", False), ("\u202c", False), ("\u202d", False), ("\u202e", False),
        ("\u2066", False), ("\u2067", False), ("\u2068", False), ("\u2069", False)))] + [
        ("a" * PATH_LIMIT, "a" * PATH_LIMIT), ("a" * (PATH_LIMIT + 1), None), ("ä" * PATH_LIMIT, "ä" * PATH_LIMIT),
        ("a\x1b]0;pwn\x07\x9b31m\u202etxt.py\x00z\nb", None), ("def secret():\n    return 'sk-or-v1-abc'\n", None),
        ("a\ud800b", "a?b"), ("\udfff", "?"), ("p/\U0001f600", "p/\U0001f600"),
    ]

    def test_a_path_is_stored_only_when_short_and_plain_and_a_surrogate_is_replaced(self):
        found = self.read(listing=[self.entry(path) for path, _stored in self.PATHS])
        self.assertEqual([path for path, *_ in found.files], [stored or PLACEHOLDER for _path, stored in self.PATHS])
        invalid = sum(stored is None for _path, stored in self.PATHS)
        self.assertEqual(found.notes, [f"{invalid} file paths not stored (invalid)"])

    def test_the_sources_of_an_assessment_are_cleaned_by_the_same_rule_and_only_their_keys_are_read(self):
        sources = {path: f"{SOURCE_MARKER} text" for path, _stored in self.PATHS}
        module = self.load_wrapper()
        entry = self.assessment_dir(sources=sources)
        shutil.copytree(entry[0], entry[1])
        found = module.read_assessment(self.work / ".supercov" / "runs", RUN_ID, {})
        self.assertEqual([path for path, *_ in found.files], [stored or PLACEHOLDER for _path, stored in self.PATHS])
        self.assertTrue(all(rest == [None, None, None] for _path, *rest in found.files))
        self.assertNotIn(SOURCE_MARKER, repr(found))
        invalid = sum(stored is None for _path, stored in self.PATHS)
        self.assertIn(f"{invalid} file paths not stored (invalid)", found.notes)

    def test_a_cached_flag_is_a_bool_and_nothing_else(self):
        cases = ((True, 1), (False, 0), (1, None), (0, None), (1.0, None), ("true", None), (None, None))
        found = self.read(listing=[self.entry(f"p{n}", cached=value) for n, (value, _expected) in enumerate(cases)])
        self.assertEqual([cached for *_rest, cached in found.files], [expected for _value, expected in cases])

    def test_the_schema_in_a_note_is_a_number_or_its_type_never_the_text_of_the_file(self):
        for schema, said in ((5, "5"), (100, "100"), (None, "None"), (0, "0"), (-1, "of type int"), (2 ** 63, "of type int"),
                             ("4", "of type str"), ("\x1b[31m" + "x" * 5000, "of type str"), (True, "of type bool"),
                             (4.5, "of type float"), ([4], "of type list"), ({"a": 1}, "of type dict")):
            with self.subTest(schema=repr(schema)[:20]):
                manifest = json.loads(json.dumps(self.MANIFEST))
                manifest["schema_version"] = schema
                if schema is None:
                    del manifest["schema_version"]
                found = self.read(manifest)
                self.assertEqual(found.notes, [f"snapshot schema {said} not understood"])
                self.assertEqual((found.snapshot, found.files), (None, []))

    def test_a_file_that_is_no_utf_8_gives_a_note_without_its_bytes(self):
        for name, damage in (("manifest", dict(raw_manifest=b'{"schema_version": 4, "model": "a\xff\xfeb"}')),
                             ("files", dict(raw_files=b'{"files": [{"path": "a\xff\xfeb", "bytes": 1}]}'))):
            with self.subTest(name):
                found = self.read(**damage)
                self.assertEqual(found.notes, ["q_one not read: not valid UTF-8"])
                self.assertEqual(found.files, [], "latin-1 would have read it: a path of another name")

    def test_a_snapshot_name_that_is_no_plain_word_is_stored_as_a_placeholder(self):
        module = self.load_wrapper()
        root = Path(tempfile.mkdtemp(dir=self.dir))
        names = ["q_good", "q_new\x1b]0;pwn\x07", "q\nforged", "q" * 129, "q_\u202egnp"]
        for name in names:
            (root / name).mkdir()
            (root / name / "manifest.json").write_text(json.dumps(self.MANIFEST))
            (root / name / "files.json").write_text(json.dumps({"files": [self.entry()]}))
        found = module.read_snapshots(root, set())
        self.assertEqual(sorted(found.snapshot.split(",")), sorted(["q_good", *[ID_PLACEHOLDER] * 4]))
        self.assertNotIn("pwn", repr(found))
        self.assertEqual(len(found.files), 5, "they are real snapshots: their files count")
        (root / "q_good" / "manifest.json").write_text("[]")
        (root / "q_x\x1bz").mkdir()
        (root / "q_x\x1bz" / "manifest.json").write_text("{oops")
        found = module.read_snapshots(root, set())
        self.assertEqual(found.notes.count(f"{ID_PLACEHOLDER} not read: not valid JSON"), 1)
        self.assertEqual(sum(note.startswith("q_good not read: ") for note in found.notes), 1, found.notes)
        self.assertNotIn("\x1b", repr(found.notes))

    # --- the limits ----------------------------------------------------------------------------
    def test_at_most_20000_files_are_stored_and_the_rest_is_counted(self):
        for count, dropped in ((FILES_LIMIT - 1, 0), (FILES_LIMIT, 0), (FILES_LIMIT + 1, 1), (FILES_LIMIT + 5, 5)):
            with self.subTest(count=count):
                found = self.read(listing=[self.entry(f"f{n}") for n in range(count)])
                self.assertEqual(len(found.files), min(count, FILES_LIMIT))
                self.assertEqual(found.files[-1][0], f"f{min(count, FILES_LIMIT) - 1}")
                self.assertEqual(found.notes, [f"{dropped} files over the limit of {FILES_LIMIT} not stored"] if dropped else [])

    def test_the_file_limit_counts_over_all_snapshots_of_a_call(self):
        module = self.load_wrapper()
        root = Path(tempfile.mkdtemp(dir=self.dir))
        for name, count in (("q_a", FILES_LIMIT - 1), ("q_b", 3)):
            (root / name).mkdir()
            (root / name / "manifest.json").write_text(json.dumps(self.MANIFEST))
            (root / name / "files.json").write_text(json.dumps({"files": [self.entry(f"{name}/{n}") for n in range(count)]}))
        found = module.read_snapshots(root, set())
        self.assertEqual((len(found.files), found.files[-1][0]), (FILES_LIMIT, "q_b/0"))
        self.assertEqual(found.notes, [f"2 files over the limit of {FILES_LIMIT} not stored"])

    def test_at_most_20_snapshots_are_read_and_the_rest_is_counted(self):
        module = self.load_wrapper()
        for count, dropped in ((SNAPSHOTS_LIMIT, 0), (SNAPSHOTS_LIMIT + 1, 1), (SNAPSHOTS_LIMIT + 4, 4)):
            with self.subTest(count=count):
                root = Path(tempfile.mkdtemp(dir=self.dir))
                for n in range(count):
                    (root / f"q_{n:03d}").mkdir()
                    (root / f"q_{n:03d}" / "manifest.json").write_text(json.dumps(self.MANIFEST))
                    (root / f"q_{n:03d}" / "files.json").write_text(json.dumps({"files": [self.entry(f"f{n}")]}))
                found = module.read_snapshots(root, set())
                self.assertEqual(found.snapshot.split(","), [f"q_{n:03d}" for n in range(min(count, SNAPSHOTS_LIMIT))])
                self.assertEqual(len(found.files), min(count, SNAPSHOTS_LIMIT))
                self.assertEqual(found.notes, [f"{dropped} snapshots over the limit of {SNAPSHOTS_LIMIT} not read"] if dropped else [])

    def test_at_most_20000_sources_are_stored_and_the_rest_is_counted(self):
        module = self.load_wrapper()
        for count, dropped in ((FILES_LIMIT, 0), (FILES_LIMIT + 3, 3)):
            with self.subTest(count=count):
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                entry = self.assessment_dir(sources={f"s{n}": "x" for n in range(count)})
                shutil.copytree(entry[0], entry[1])
                found = module.read_assessment(self.work / ".supercov" / "runs", RUN_ID, {})
                self.assertEqual(len(found.files), FILES_LIMIT)
                self.assertEqual(found.files[-1][0], f"s{FILES_LIMIT - 1}")
                notes = [note for note in found.notes if "limit" in note]
                self.assertEqual(notes, [f"{dropped} files over the limit of {FILES_LIMIT} not stored"] if dropped else [])

    def test_an_assessment_cost_that_does_not_fit_a_float_is_none_and_keeps_the_rest(self):
        module = self.load_wrapper()
        for cost in (10 ** 400, -10 ** 400, True, "0.5", float("nan"), float("inf")):
            with self.subTest(cost=repr(cost)[:12]):
                entry = self.assessment_dir()
                coverage = Path(entry[0]) / "assertion-coverage.json"
                data = json.loads(coverage.read_text())
                data["summary"]["costUsd"] = cost
                coverage.write_text(json.dumps(data))
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                shutil.copytree(entry[0], entry[1])
                found = module.read_assessment(self.work / ".supercov" / "runs", RUN_ID, {})
                self.assertEqual((found.est_usd, found.input_tokens, found.snapshot), (None, 89927, RUN_ID))
                self.assertEqual(len(found.files), 2, "the sources are read all the same")

    # --- the notes (L7) ------------------------------------------------------------------------
    def test_a_note_about_a_damaged_file_is_a_fixed_message_with_no_byte_of_the_file(self):
        good = gzip_compress(json.dumps({"a.py": "x"}).encode())
        cases = (
            ("garbage after a valid member", good + b"SECRETSOURCE", "not valid gzip data"),
            ("not gzip", b"SECRETSOURCE plain", "not valid gzip data"),
            ("truncated", good[:-12], "not valid gzip data"),
            ("a corrupt body", good[:12] + b"\xde\xad\xbe\xef" + good[16:], "not valid gzip data"),
            ("a header and then no deflate data (zlib.error)", good[:10] + b"\xff" * 24, "not valid gzip data"),
            ("not json", gzip_compress(b"{SECRETSOURCE"), "not valid JSON"),
            ("empty", b"", "not valid JSON"),
            ("not utf-8", gzip_compress(b'{"a": "SECRET\xff\xfe"}'), "not valid UTF-8"),
        )
        for label, data, said in cases:
            with self.subTest(label):
                shutil.rmtree(self.state, ignore_errors=True)
                shutil.rmtree(self.work / ".supercov", ignore_errors=True)
                entry = self.assessment_dir()
                (Path(entry[0]) / "assertion-sources.json.gz").write_bytes(data)
                result = self.online(["runs", RUN_ID, "assertions", "assess"], [entry])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.only_call()["note"], f"est_usd is costUsd from Supercov; assertion-sources.json.gz not read: {said}")
                self.assertNotIn(b"SECRET", self.stored())

    def test_a_note_never_quotes_the_file_for_any_kind_of_damage(self):
        for label, damage, said in (
                ("not json", dict(raw_manifest=b"{SECRETSOURCE"), "not valid JSON"),
                ("not utf-8", dict(raw_manifest=b'{"a": "SECRET\xff"}'), "not valid UTF-8"),
                ("a list", dict(raw_manifest=b'["SECRETSOURCE"]'), "'list' object has no attribute 'get'"),
                ("not json files", dict(raw_files=b"SECRETSOURCE"), "not valid JSON"),
                ("no files key", dict(raw_files=b'{"SECRETSOURCE": 1}'), "'files'")):
            with self.subTest(label):
                found = self.read(**damage)
                note = "; ".join(found.notes)
                self.assertIn(said, note)
                self.assertNotIn("SECRET", note)

    def test_a_missing_file_is_named_by_its_own_name_only(self):
        module = self.load_wrapper()
        root = Path(tempfile.mkdtemp(dir=self.dir))
        folder = root / "q_one"
        folder.mkdir()
        (folder / "manifest.json").write_text(json.dumps(self.MANIFEST))
        found = module.read_snapshots(root, set())
        self.assertEqual(found.notes, ["q_one not read: No such file or directory: files.json"])

    def test_the_whole_note_is_one_line_of_plain_text_and_short(self):
        # What a reader still returns is cleaned once more on the way in (a note from an unforeseen error holds
        # whatever the error said), and it has a length of its own.
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            for notes, expected in (
                    (["a\x1b[31m\u202eb\x00c\x9bd\x7fe"], "a [31m b c d e"),
                    (["x" * 5000], "x" * 1000),
                    (["a\ud800b"], "a?b"),
                    (["a", "b"], "a; b"),
                    ([], None)):
                with self.subTest(notes=repr(notes)[:20]):
                    record = module.UsageRecord("quality", "online", "always", True)
                    record.begin()
                    with unittest.mock.patch.object(module, "collect", lambda *_args, notes=notes: module.Found(notes=notes)):
                        record.finish(0)
                    self.assertEqual(self.calls()[-1]["note"], expected)

    def test_the_repository_name_is_stored_even_when_it_is_no_text(self):
        # os.getcwd() returns what the file system says, with surrogates for bytes that are no UTF-8.
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}), \
                unittest.mock.patch.object(os, "getcwd", lambda: "/repo/a\udcffb"):
            record = module.UsageRecord("quality", "online", "always", True)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                record.begin()
        self.assertEqual((record.row, stderr.getvalue()), (1, ""))
        self.assertEqual(self.only_call()["repo"], "/repo/a?b")

    # --- through the wrapper -----------------------------------------------------------------------
    def test_a_surrogate_or_a_huge_number_no_longer_loses_the_row(self):
        # Before: `usage record not written: 'utf-8' codec can't encode character '\ud800'` or `Python int too large
        # to convert to SQLite INTEGER`, and the row stayed as it looks after a SIGKILL (status, finished_at empty).
        def hostile(manifest, listing):
            manifest["model"] = "\ud800"
            manifest["usage_this_run"]["input_tokens"] = 10 ** 20
            manifest["usage_this_run"]["output_tokens"] = 2 ** 63
            listing["files"][0].update(path="a\ud800b", sha256="\ud800", bytes=10 ** 19)
        result = self.online(["quality"], [self.edited_snapshot("quality-sent", hostile)], {"FAKE_EXIT": "3"})
        self.assertEqual(result.returncode, 3)
        self.assertEqual(self.usage_lines(result), [], result.stderr)
        row = self.only_call()
        self.assertEqual((row["status"], row["model"], row["input_tokens"], row["output_tokens"], row["est_usd"], row["supercov_version"]),
                         (3, None, None, None, None, "4.28.0"))
        self.assertIsNotNone(row["finished_at"])
        self.assertEqual(self.files(1), [("a?b", None, None, 0)])

    def test_a_surrogate_in_the_sources_of_an_assessment_no_longer_loses_the_row(self):
        entry = self.assessment_dir(sources={"src/a.py": "x", "\ud800": "y"})
        result = self.online(["runs", RUN_ID, "assertions", "assess"], [entry])
        self.assertEqual((result.returncode, self.usage_lines(result)), (0, []))
        self.assertEqual(self.only_call()["status"], 0)
        self.assertEqual([path for path, *_ in self.files(1)], ["src/a.py", "?"])

    def test_nothing_of_the_hostile_text_is_in_any_byte_of_the_database_or_its_wal(self):
        self.keep_the_wal()
        hostile = ["a\nb\x1b]0;pwn\x07\x9b31m\u202etxt.py\x00z", "def secret():\n    return 'sk-or-v1-abc'\n" * 100000,
                   "x" * 1025, "bad\x7fname", "q\u2066r"]

        def edit(manifest, listing):
            manifest["model"] = "sk-or-v1-abc def secret"
            manifest["supercov_version"] = "pwn\x1b[31m"
            listing["files"] = [self.entry(path, sha256="\x1b[31mred") for path in hostile] + [self.entry("fine/plain.py")]
        self.online(["quality"], [self.edited_snapshot("quality-sent", edit)])
        row = self.calls()[-1]
        self.assertEqual(row["note"], "5 file paths not stored (invalid)")
        self.assertEqual([path for path, *_ in self.files(row["id"])], [PLACEHOLDER] * 5 + ["fine/plain.py"])
        everything = self.stored()
        self.assertIn(b"fine/plain.py", everything, "control: the scan reads what the wrapper wrote")
        self.assertTrue((self.db_path.parent / "usage.db-wal").exists(), "the -wal file is part of the scan")
        self.assertLess(len(everything), 400_000, "4 MB of text must not be in the database")
        for marker in (b"pwn", b"sk-or-v1", b"def secret", b"\xe2\x80\xae", b"\xe2\x81\xa6", b"\xc2\x9b", b"txt.py",
                       b"bad\x7fname", b"red\x1b", b"[31m"):
            self.assertNotIn(marker, everything, marker)

    def test_a_four_megabyte_path_costs_nothing_and_is_not_stored(self):
        path = "def secret():\n    return 'sk-or-v1-abc'\n" * 100000
        self.assertGreater(len(path), 3_900_000)
        started = time.monotonic()
        result = self.online(["quality"], [self.edited_snapshot("quality-sent", lambda m, listing: listing["files"][0].update(path=path))])
        self.assertEqual((result.returncode, self.usage_lines(result)), (0, []))
        self.assertLess(time.monotonic() - started, 20)
        self.assertEqual(self.files(1)[0][0], PLACEHOLDER)
        self.assertLess(self.db_path.stat().st_size, 200_000)

    def test_a_directory_name_with_a_control_sequence_does_not_get_into_the_row(self):
        name = "q_new\x1b]0;pwn\x07\nforged"
        result = self.online(["quality"], [], {"FAKE_EXIT": "3", "FAKE_AFTER": json.dumps([
            ["mkdir", str(self.work / ".supercov" / "quality" / "snapshots" / name)]])})
        self.assertEqual(result.returncode, 3)
        row = self.only_call()
        self.assertEqual(row["status"], 3)
        self.assertEqual(row["note"], f"{ID_PLACEHOLDER} not read: No such file or directory: manifest.json")
        self.assertNotIn(b"pwn", self.stored())

    def test_an_update_that_fails_still_finishes_the_row(self):
        # The full update (tokens, files, note) is one transaction. When it fails for any reason the row must not stay
        # as a killed run looks: a second, minimal update sets status and finished_at and says what is missing.
        self.online(["quality"], [])  # makes the database
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("CREATE TRIGGER no_files BEFORE INSERT ON sent_file BEGIN SELECT RAISE(ABORT, 'no files today'); END")
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"FAKE_EXIT": "4"})
        self.assertEqual(result.returncode, 4)
        self.assertEqual(self.usage_lines(result), ["+supercov: usage record not written: no files today"], result.stderr)
        row = self.calls()[-1]
        self.assertEqual((row["status"], row["input_tokens"], row["snapshot"], row["note"]), (4, None, None, "details not stored"))
        self.assertRegex(row["finished_at"], STAMP)
        self.assertEqual(self.files(), [])

    def test_a_minimal_update_does_not_wait_for_a_lock_a_second_time(self):
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            record = module.UsageRecord("quality", "online", "always", True)
            record.begin()
            release = self.hold()
            started = time.monotonic()
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                record.finish(0)
            waited = time.monotonic() - started
        self.assertEqual(stderr.getvalue(), "+supercov: usage record not written: database is locked\n")
        self.assertGreater(waited, 1.9)
        self.assertLess(waited, 3.5, "one wait of two seconds, not two")
        release.touch()

    def test_the_minimal_update_works_when_the_full_one_fails_in_process(self):
        module = self.load_wrapper()
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.work)
        found = module.Found(snapshot="q_x", model="\ud800", input_tokens=5, files=[("p", 1, None, None)])
        with unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(self.state)}):
            record = module.UsageRecord("quality", "online", "always", True)
            record.begin()
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), unittest.mock.patch.object(module, "collect", lambda *_args: found):
                record.finish(7)
        self.assertEqual(len(stderr.getvalue().splitlines()), 1, stderr.getvalue())
        self.assertTrue(stderr.getvalue().startswith("+supercov: usage record not written: "))
        row = self.only_call()
        self.assertEqual((row["status"], row["model"], row["input_tokens"], row["note"]), (7, None, None, "details not stored"))
        self.assertIsNotNone(row["finished_at"])
        self.assertEqual(self.files(), [], "the failed transaction left nothing behind")

    def test_the_output_of_usage_shows_a_bidi_override_as_a_space_too(self):
        self.online(["quality"], [])
        with contextlib.closing(sqlite3.connect(self.db_path, isolation_level=None)) as conn:
            conn.execute("UPDATE call SET note = ?, approval_note = ? WHERE id = 1", ("a\u202eb\u2066c\u2069d", "e\u202af"))
        out = self.run_wrapper(["usage"]).stdout
        self.assertIn("    note: a b c d", out)
        self.assertIn("    approval: e f", out)
        self.assertNotRegex(out, "[\u202a-\u202e\u2066-\u2069]")


def gzip_compress(data):
    import gzip
    return gzip.compress(data)


class ReviewGaps(UsageCase):
    """Behaviour that the review of 2026-11-28 (pass 4) showed to be unchecked: a mutant of the wrapper that changed it
    passed the whole suite (mutants_rr.py, m008 m009 m015 m022 m023 m024 m030 m031 m041 m053 m054 m058). The float and
    cached-flag cases are in `Sanitising`; the other cases are here."""

    def test_the_state_directory_defaults_to_the_home_directorys_local_state(self):
        module = self.load_wrapper()
        home = self.dir / "home"
        want = home / ".local" / "state" / "supercov"
        for env in ({}, {"XDG_STATE_HOME": ""}):
            with self.subTest(env=env), unittest.mock.patch.dict(os.environ, {"HOME": str(home), **env}, clear=True):
                self.assertEqual(module.state_dir(), want)
        with unittest.mock.patch.dict(os.environ, {"HOME": str(home), "XDG_STATE_HOME": str(self.dir / "x")}, clear=True):
            self.assertEqual(module.state_dir(), self.dir / "x" / "supercov")

    def test_an_empty_state_home_writes_below_the_home_directory_and_not_into_the_repository(self):
        result = self.online(["quality"], [self.copy_of("quality-sent")], {"XDG_STATE_HOME": ""})
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue((self.dir / "home" / ".local" / "state" / "supercov" / "usage.db").is_file())
        self.assertFalse((self.work / "supercov").exists(), "a relative state directory would land in the repository")

    def test_a_state_directory_without_a_database_means_no_record_too(self):
        # A call that was refused or that could not make the database leaves `online.log` and nothing else.
        (self.state / "supercov").mkdir(parents=True)
        (self.state / "supercov" / "online.log").write_text("")
        for args in ([], ["--json"]):
            with self.subTest(args=args):
                result = self.run_wrapper(["usage", *args])
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(result.stdout, "no usage recorded\n" if not args else json.dumps(
                    {"calls": [], "totals": {"calls": 0, "dry_runs": 0, "files_sent": 0, "files_cached": 0, "input_tokens": 0,
                                             "output_tokens": 0, "cached_input_tokens": 0, "est_usd": 0.0}}, indent=2) + "\n")
        self.assertFalse(self.db_path.exists(), "a reader creates nothing")

    def test_usage_changes_no_file_mode(self):
        # Only a write tightens a loose directory or database; a read leaves the owner's modes as they are.
        self.online(["quality"], [self.copy_of("quality-sent")])
        directory = self.state / "supercov"
        directory.chmod(0o755)
        self.db_path.chmod(0o644)
        for args in ([], ["--json"], ["--last"]):
            with self.subTest(args=args):
                result = self.run_wrapper(["usage", *args])
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual((stat.S_IMODE(directory.stat().st_mode), stat.S_IMODE(self.db_path.stat().st_mode)),
                                 (0o755, 0o644))

    def test_a_state_home_that_is_a_file_means_no_record_not_an_error_for_usage(self):
        # `usage` has always answered "no usage recorded" (exit 0) when there is no directory to look in, also
        # when the state home is a file (lstat says "not a directory", which is no database and no refusal).
        blocker = self.dir / "state-is-a-file"
        blocker.write_text("not a directory")
        for args, expected in (([], "no usage recorded\n"), (["--last"], "no usage recorded\n")):
            with self.subTest(args=args):
                result = self.run_wrapper(["usage", *args], {"XDG_STATE_HOME": str(blocker)})
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, ""))
        result = self.run_wrapper(["usage", "--json"], {"XDG_STATE_HOME": str(blocker)})
        self.assertEqual((result.returncode, json.loads(result.stdout)["calls"]), (0, []))

    def test_the_first_snapshot_by_id_gives_the_version_and_the_model(self):
        module = self.load_wrapper()
        root = Path(tempfile.mkdtemp(dir=self.dir))
        base = json.loads((FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"] / "manifest.json").read_text())
        for name, version, model in (("q_a", "1.0.0", "model/one"), ("q_b", "2.0.0", "model/two"), ("q_c", None, None),
                                     ("q_d", "4.0.0", "model/four")):
            (root / name).mkdir()
            manifest = dict(base, supercov_version=version, model=model)
            (root / name / "manifest.json").write_text(json.dumps(manifest))
            (root / name / "files.json").write_text('{"files": []}')
        found = module.read_snapshots(root, set())
        self.assertEqual((found.version, found.model), ("1.0.0", "model/one"))
        (root / "q_a" / "manifest.json").write_text(json.dumps(dict(base, supercov_version=None, model=None)))
        found = module.read_snapshots(root, set())
        self.assertEqual((found.version, found.model), ("2.0.0", "model/two"), "the first one that has a value")

    def test_a_schema_version_given_as_text_is_not_understood(self):
        entry = self.edited_snapshot("quality-sent", lambda manifest, listing: manifest.update(schema_version="4"))
        self.online(["quality"], [entry])
        row = self.only_call()
        self.assertEqual((row["snapshot"], row["input_tokens"], row["note"]),
                         (None, None, "snapshot schema of type str not understood"))
        self.assertEqual(self.files(), [])

    def test_a_cached_flag_given_as_a_number_is_unknown_not_true(self):
        def number(manifest, listing):
            listing["files"][0]["cached"] = 1
        self.online(["quality"], [self.edited_snapshot("quality-sent", number)])
        self.assertEqual([cached for *_rest, cached in self.files(1)], [None])

    def test_a_listing_that_is_no_utf_8_gives_no_files_and_a_note(self):
        files = b'{"files": [{"path": "caf\xe9.py", "bytes": 1}]}'
        folder = Path(tempfile.mkdtemp(dir=self.dir)) / SNAPSHOT_ID["quality-sent"]
        shutil.copytree(FIXTURES / "quality-sent" / SNAPSHOT_ID["quality-sent"], folder)
        (folder / "files.json").write_bytes(files)
        self.online(["quality"], [self.copy_of("quality-sent", folder)], {"FAKE_EXIT": "3"})
        row = self.only_call()
        self.assertEqual((row["status"], row["input_tokens"]), (3, 7570))
        self.assertEqual(row["note"], f"{SNAPSHOT_ID['quality-sent']} not read: not valid UTF-8")
        self.assertEqual(self.files(), [])

    def test_the_repository_is_the_working_directory_and_not_what_PWD_says(self):
        result = self.online(["quality"], [], {"PWD": "/not/the/working/directory"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.only_call()["repo"], os.path.realpath(self.work))

    def test_an_unfinished_row_is_shown_as_unfinished_and_never_as_exit_0(self):
        # A call whose wrapper was killed leaves status NULL: `exit -`, and in JSON null. A `0` here would say that
        # a call that may have sent files ended well.
        process, _prefix = self.launch(["online", "quality"], {"SUPERCOV_JEV": "always"}, "FAKE_MARKER")
        process.kill()
        process.wait(timeout=15)
        text = self.run_wrapper(["usage"]).stdout
        line = next(line for line in text.splitlines() if "#1" in line)
        self.assertRegex(line, r"  online  quality  exit -  sent 0  cached 0  in -  out -  -  ")
        self.assertNotIn("exit 0", text)
        data = json.loads(self.run_wrapper(["usage", "--json"]).stdout)
        self.assertEqual((data["calls"][0]["status"], data["calls"][0]["finished_at"]), (None, None))

    def test_an_unfinished_row_prints_as_unfinished_in_process(self):
        module = self.load_wrapper()
        call = {"id": 1, "started_at": "2026-11-28T10:00:00Z", "phase": "online", "subcommand": "quality", "status": None,
                "est_usd": None, "input_tokens": None, "output_tokens": None, "cached_input_tokens": None,
                "repo": "/r", "approval_note": None, "note": None, "files_sent": 0, "files_cached": 0}
        totals = module.usage_totals([call])
        text = module.format_usage(totals, [call], {1: []}, False)
        self.assertIn("  exit -  ", text)
        self.assertNotIn("exit 0", text)
        self.assertIn("  exit 0  ", module.format_usage(totals, [dict(call, status=0)], {1: []}, False))

    def test_the_file_list_has_a_size_column_of_nine_characters(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        self.online(["quality"], [self.copy_of("quality-cached")])  # the second call lists the same file as cached
        text = self.run_wrapper(["usage", "--files"]).stdout
        self.assertRegex(text, r"(?m)^    cached {6}20883  scripts/dir02/file01\.py$")
        self.assertRegex(text, r"(?m)^    sent {8}20883  scripts/dir02/file01\.py$")
        self.online(["runs", RUN_ID, "assertions", "assess"], [self.assessment_dir()])
        self.assertRegex(self.run_wrapper(["usage", "--files"]).stdout, r"(?m)^    sent {12}-  scripts/dir02/file01\.py$")

    def test_the_json_output_is_indented_by_two_spaces(self):
        self.online(["quality"], [self.copy_of("quality-sent")])
        out = self.run_wrapper(["usage", "--json", "--files"]).stdout
        self.assertEqual(out, json.dumps(json.loads(out), indent=2) + "\n")
        self.assertIn('\n  "calls": [\n    {\n      "id": 1,', out)
        shutil.rmtree(self.state)
        empty = self.run_wrapper(["usage", "--json"]).stdout
        self.assertEqual(empty, json.dumps(json.loads(empty), indent=2) + "\n")
        self.assertIn('\n  "calls": [],\n  "totals": {\n    "calls": 0,', empty)


class AssessCache(UsageCase):
    """A call of `runs <id> assertions assess` on a run whose answers were all assessed before sends nothing (found by a
    real end-to-end run on 2026-11-29: Supercov reported 0 requests and every answer reused, `summary.requests` 0 and
    `summary.answersReused` 330, and the record said `sent 2` and `usage` counted "files sent: 3"). So when `requests` is
    the integer 0, every listed file is `cached` 1 (answered from the cache, nothing sent) and the note says so. Above 0
    it stays NULL: the record cannot tell which file went into which request. When `requests` is missing or no count
    (a string, a float, a bool, a negative, null, a list), it stays NULL too, and the note says that the wrapper did not
    understand it. The fixture `assess-reused` is the first call's fixture with the summary of the repeated call."""

    ARGS = ["runs", RUN_ID, "assertions", "assess"]
    COST = "est_usd is costUsd from Supercov"
    REUSED = "assess: 0 requests, all answers reused"
    UNKNOWN = "assess: requests not understood, cached unknown"
    FILES = ["scripts/dir02/file01.py", "scripts/dir02/test/file29.py"]

    def found(self, **kwargs):
        """The reading alone, in this process, of the run that `assessment_dir(**kwargs)` makes."""
        module = self.load_wrapper()
        shutil.rmtree(self.work / ".supercov", ignore_errors=True)
        entry = self.assessment_dir(**kwargs)
        shutil.copytree(entry[0], entry[1])
        return module.read_assessment(self.work / ".supercov" / "runs", RUN_ID, {})

    def test_the_fixture_of_the_repeated_call_is_what_its_provenance_says(self):
        first = json.loads((FIXTURES / "assess" / RUN_ID / "assertion-coverage.json").read_text())["summary"]
        again = json.loads((FIXTURES / "assess-reused" / RUN_ID / "assertion-coverage.json").read_text())["summary"]
        self.assertEqual((first["requests"], first["answersReused"], first["inputTokens"]), (35, 0, 89927))
        self.assertEqual((again["requests"], again["answersReused"], again["inputTokens"], again["costUsd"]), (0, 330, 0, 0.0))
        keys = [json.loads((FIXTURES / case / RUN_ID / "assertion-sources.keys.json").read_text()) for case in ("assess", "assess-reused")]
        self.assertEqual(keys[0], keys[1])

    def test_a_call_that_sent_no_request_marks_every_file_as_answered_from_the_cache(self):
        result = self.online(self.ARGS, [self.assessment_dir(case="assess-reused")])
        self.assertEqual((result.returncode, self.usage_lines(result)), (0, []))
        row = self.only_call()
        self.assertEqual((row["status"], row["input_tokens"], row["est_usd"], row["snapshot"]), (0, 0, 0.0, RUN_ID))
        self.assertEqual(row["note"], f"{self.COST}; {self.REUSED}")
        self.assertEqual(self.files(1), [(path, None, None, 1) for path in self.FILES])

    def test_usage_counts_such_a_call_as_nothing_sent(self):
        # The first call sends 2 files in 35 requests; the repeated one sends nothing. Before: "files sent: 4".
        self.online(self.ARGS, [self.assessment_dir()])
        shutil.rmtree(self.work / ".supercov")
        self.online(self.ARGS, [self.assessment_dir(case="assess-reused")])
        text = self.run_wrapper(["usage"]).stdout
        self.assertIn("files sent: 2, files from cache: 2\n", text)
        lines = [line for line in text.splitlines() if "  assess  " in line]
        self.assertRegex(lines[0], r"  #2  online  assess  exit 0  sent 0  cached 2  in 0  out -  \$0\.0000  ")
        self.assertRegex(lines[1], r"  #1  online  assess  exit 0  sent 2  cached 0  in 89927  out -  \$0\.0038  ")
        self.assertIn(f"    note: {self.COST}; {self.REUSED}\n", text)
        data = json.loads(self.run_wrapper(["usage", "--json", "--files"]).stdout)
        self.assertEqual((data["totals"]["files_sent"], data["totals"]["files_cached"]), (2, 2))
        self.assertEqual([(c["files_sent"], c["files_cached"]) for c in data["calls"]], [(0, 2), (2, 0)])
        self.assertEqual([[f["cached"] for f in c["files"]] for c in data["calls"]], [[True, True], [None, None]])
        listed = self.run_wrapper(["usage", "--files"]).stdout
        self.assertEqual(len(re.findall(r"(?m)^    cached {10}-  scripts/dir02/", listed)), 2)
        self.assertEqual(len(re.findall(r"(?m)^    sent {12}-  scripts/dir02/", listed)), 2)

    def test_a_call_with_requests_keeps_cached_unknown_and_adds_no_note(self):
        # The count of requests is not the count of files: which file went into which request is not known.
        for requests in (35, 1, 2, 2 ** 63 - 1):
            with self.subTest(requests=requests):
                found = self.found(requests=requests)
                self.assertEqual(found.notes, [self.COST])
                self.assertEqual(found.files, [(path, None, None, None) for path in self.FILES])
        found = self.found(case="assess-reused", requests=1)  # the other answers were reused, one went out: still unknown
        self.assertEqual((found.notes, [cached for *_rest, cached in found.files]), ([self.COST], [None, None]))

    def test_requests_that_is_no_count_keeps_cached_unknown_and_says_so(self):
        for label, requests in (("missing", MISSING), ("null", None), ("a string 0", "0"), ("a string 35", "35"), ("a float 0.0", 0.0),
                                ("a float 1.5", 1.5), ("true", True), ("false", False), ("negative", -1), ("a list", [0]),
                                ("an object", {"n": 0}), ("2**63", 2 ** 63), ("2**63 as a float", 2.0 ** 63)):
            for case in ("assess", "assess-reused"):
                with self.subTest(label, case=case):
                    found = self.found(case=case, requests=requests)
                    self.assertEqual(found.notes, [self.COST, self.UNKNOWN])
                    self.assertEqual(found.files, [(path, None, None, None) for path in self.FILES])

    def test_no_request_is_enough_whatever_the_other_summary_numbers_say(self):
        # `requests` 0 means that nothing left the machine. The other numbers (answersReused, inputTokens, costUsd)
        # neither add to that nor take from it: a run with nothing to ask has `answersReused` 0 and sent nothing too.
        for label, summary in (("answersReused 0", {"answersReused": 0}), ("answersReused missing", {"answersReused": MISSING}),
                               ("answersReused a string", {"answersReused": "330"}), ("inputTokens missing", {"inputTokens": MISSING}),
                               ("costUsd missing", {"costUsd": MISSING}), ("everything else missing", {
                                   key: MISSING for key in ("statements", "asserted", "notAsserted", "percentage", "answersReused",
                                                            "inputTokens", "pairsOverLimit", "costUsd")})):
            with self.subTest(label):
                found = self.found(case="assess-reused", summary=summary)
                self.assertEqual(found.notes, [self.COST, self.REUSED])
                self.assertEqual(found.files, [(path, None, None, 1) for path in self.FILES])

    def test_such_a_row_counts_its_files_as_sent_as_before(self):
        result = self.online(self.ARGS, [self.assessment_dir(case="assess-reused", requests="0")])
        self.assertEqual((result.returncode, self.usage_lines(result)), (0, []))
        self.assertEqual(self.only_call()["note"], f"{self.COST}; {self.UNKNOWN}")
        self.assertEqual([cached for *_rest, cached in self.files(1)], [None, None])
        self.assertIn("files sent: 2, files from cache: 0\n", self.run_wrapper(["usage"]).stdout)

    def test_the_cached_flag_follows_the_cleaning_of_the_paths(self):
        # Paths that may not be stored are replaced as before, and they are cached too: nothing of them was sent.
        sources = {"scripts/dir02/ok.py": "x", "bad\x1bname.py": "y", "ä" * 2000: "z"}
        found = self.found(case="assess-reused", sources=sources)
        self.assertEqual(found.files, [("scripts/dir02/ok.py", None, None, 1), (PLACEHOLDER, None, None, 1), (PLACEHOLDER, None, None, 1)])
        self.assertEqual(found.notes, [self.COST, self.REUSED, "2 file paths not stored (invalid)"])

    def test_the_reuse_is_noted_before_a_failure_to_read_the_sources_and_no_file_is_made_up(self):
        entry = self.assessment_dir(case="assess-reused")
        (Path(entry[0]) / "assertion-sources.json.gz").write_bytes(b"not gzip")
        result = self.online(self.ARGS, [entry])
        self.assertEqual(result.returncode, 0, result.stderr)
        row = self.only_call()
        self.assertEqual(row["note"], f"{self.COST}; {self.REUSED}; assertion-sources.json.gz not read: not valid gzip data")
        self.assertEqual((row["input_tokens"], self.files()), (0, []))

    def test_a_summary_that_cannot_be_read_says_nothing_about_requests(self):
        entry = self.assessment_dir(case="assess-reused")
        (Path(entry[0]) / "assertion-coverage.json").write_text("{oops")
        self.online(self.ARGS, [entry])
        row = self.only_call()
        self.assertEqual(row["note"], "assertion-coverage.json not read: not valid JSON")
        self.assertEqual(self.files(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
