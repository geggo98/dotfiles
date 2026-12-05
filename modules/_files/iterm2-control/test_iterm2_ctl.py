"""Tests for iterm2_ctl.py. They need no running iTerm2.

Expected values come from the skill page references/snapshot-format.md
(modules/ai/_files/skills/iterm2/references/snapshot-format.md), not from the output of
the code. Each test names the passage after `Oracle:`.
Run: python3 test_iterm2_ctl.py
"""

import asyncio
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import iterm2_ctl as ctl  # noqa: E402

CLI = os.path.join(HERE, "iterm2_ctl.py")


def pane(kind="terminal", **kw):
    base = {"type": "pane", "kind": kind, "profile": "Default" if kind == "terminal" else "Web"}
    base.update(kw)
    return base


def split(vertical, *children):
    return {"type": "split", "vertical": vertical, "children": list(children)}


def snap(*windows):
    """windows: lists of layouts, one list per window, one layout per tab."""
    return {"v": 1, "created": "2026-12-05T00:00:00+00:00",
            "windows": [{"tabs": [{"layout": layout} for layout in tabs]} for tabs in windows]}


def creators(ops):
    return [(o["op"], o["pane"], o.get("from"), o.get("vertical")) for o in ops if o["op"] != "setup"]


def setups(ops):
    return [o for o in ops if o["op"] == "setup"]


class ChooseUrl(unittest.TestCase):
    # Oracle: snapshot-format.md, "Where a browser URL comes from", table row `history`.
    def test_history_with_same_host_wins_and_keeps_the_port_out_of_the_comparison(self):
        self.assertEqual(ctl.choose_url("http://localhost:8080/a/b", "localhost"),
                         ("http://localhost:8080/a/b", "history"))

    # Oracle: same table, row `host-only`; the history belongs to an earlier page.
    def test_history_of_another_host_is_ignored(self):
        self.assertEqual(ctl.choose_url("https://duckduckgo.com/?q=x", "github.com"),
                         ("https://github.com/", "host-only"))

    # Oracle: same table, row `host-only`: no matching history row.
    def test_no_history_gives_host_only(self):
        self.assertEqual(ctl.choose_url(None, "example.org"), ("https://example.org/", "host-only"))

    # Oracle: same table, row `unknown`: not even a host name, `url` is null.
    def test_nothing_known_gives_unknown(self):
        self.assertEqual(ctl.choose_url(None, None), (None, "unknown"))
        self.assertEqual(ctl.choose_url("https://example.org/", ""), (None, "unknown"))

    # Oracle: host names are case-insensitive (RFC 4343), so the comparison must be too.
    def test_host_comparison_ignores_case(self):
        # urlsplit() lower-cases the URL's host, so only an upper-case live host name can fail.
        self.assertEqual(ctl.choose_url("https://example.org/p", "Example.ORG")[1], "history")


class ShellJob(unittest.TestCase):
    # Oracle: snapshot-format.md, "Restore plan", item 5: the list of shell names; empty counts as shell.
    def test_shell_names(self):
        for job in ("sh", "bash", "zsh", "fish", "dash", "ksh", "tcsh", "csh", "login", "nu", "/bin/zsh", "-zsh", None, ""):
            self.assertTrue(ctl.is_shell_job(job), job)

    def test_other_jobs_are_not_shells(self):
        for job in ("sleep", ".claude-wrapped", "vim", "fishy", "ssh"):
            self.assertFalse(ctl.is_shell_job(job), job)


class Validate(unittest.TestCase):
    def test_valid_snapshot_passes(self):
        ctl.validate_snapshot(snap([split(True, pane(), pane())], [pane("browser")]))

    # Oracle: "Fields" table, `v`: a reader refuses any other value than 1.
    def test_other_version_is_refused(self):
        bad = snap([pane()])
        bad["v"] = 2
        with self.assertRaises(ctl.CliError):
            ctl.validate_snapshot(bad)

    # Oracle: "Fields" table, `split.children`: at least 2 nodes; a one-pane tab has a pane as layout.
    def test_split_needs_two_children(self):
        with self.assertRaises(ctl.CliError):
            ctl.validate_snapshot(snap([split(True, pane())]))

    # Oracle: "Fields" table, `split.vertical`: a boolean.
    def test_split_needs_boolean_vertical(self):
        node = split(True, pane(), pane())
        node["vertical"] = "yes"
        with self.assertRaises(ctl.CliError):
            ctl.validate_snapshot(snap([node]))

    # Oracle: "Fields" table, `pane.kind`: terminal or browser.
    def test_pane_kind_is_checked(self):
        with self.assertRaises(ctl.CliError):
            ctl.validate_snapshot(snap([pane("tmux")]))

    # Oracle: "Fields" table, `windows[].tabs[]`: a window has at least one tab.
    def test_window_without_tabs_is_refused(self):
        with self.assertRaises(ctl.CliError):
            ctl.validate_snapshot({"v": 1, "windows": [{"tabs": []}]})

    def test_garbage_is_refused(self):
        for bad in (None, [], "x", {"v": 1}, {"v": 1, "windows": [{"tabs": [{"layout": 3}]}]}):
            with self.assertRaises(ctl.CliError, msg=repr(bad)):
                ctl.validate_snapshot(bad)


class PlanRestore(unittest.TestCase):
    # Oracle: "Restore plan", items 1, 2 and 5: one window, one pane, one setup.
    def test_single_pane(self):
        ops = ctl.plan_restore(snap([pane(cwd="/a")]))
        self.assertEqual(creators(ops), [("window", "p1", None, None)])
        self.assertEqual(ops[0]["cwd"], "/a")
        self.assertEqual([s["pane"] for s in setups(ops)], ["p1"])

    # Oracle: item 3: the second child is created by splitting the anchor of the first, in the
    # direction of `split.vertical`; setups follow in creation order (item 5).
    def test_two_panes_side_by_side(self):
        ops = ctl.plan_restore(snap([split(True, pane(cwd="/a"), pane(cwd="/b"))]))
        self.assertEqual(creators(ops), [("window", "p1", None, None), ("split", "p2", "p1", True)])
        self.assertEqual(ops[1]["cwd"], "/b")
        self.assertEqual([s["pane"] for s in setups(ops)], ["p1", "p2"])

    def test_two_panes_stacked(self):
        ops = ctl.plan_restore(snap([split(False, pane(), pane())]))
        self.assertEqual(creators(ops)[1], ("split", "p2", "p1", False))

    # Oracle: item 3: each next anchor comes from the PREVIOUS anchor (p3 from p2), never from p1.
    def test_three_children_chain_from_the_previous_anchor(self):
        ops = ctl.plan_restore(snap([split(True, pane(), pane(), pane())]))
        self.assertEqual(creators(ops), [("window", "p1", None, None),
                                         ("split", "p2", "p1", True), ("split", "p3", "p2", True)])

    # Oracle: item 3: all anchors first, then the descent. Layout H[A, V[B, C]]:
    # p2 (anchor of the V split) is created before p3 (C, split from p2, vertical).
    def test_nested_layout(self):
        layout = split(False, pane(cwd="/A"), split(True, pane(cwd="/B"), pane(cwd="/C")))
        ops = ctl.plan_restore(snap([layout]))
        self.assertEqual(creators(ops), [("window", "p1", None, None),
                                         ("split", "p2", "p1", False), ("split", "p3", "p2", True)])
        self.assertEqual([o["cwd"] for o in ops if o["op"] != "setup"], ["/A", "/B", "/C"])
        self.assertEqual([s["pane"] for s in setups(ops)], ["p1", "p2", "p3"])

    # Oracle: item 3, deeper: V[H[A, B], C]. Anchors: p1 (A), p2 (C, split from p1 vertical);
    # then the first child H splits its anchor p1: p3 (B) from p1, horizontal.
    def test_split_inside_the_first_child(self):
        layout = split(True, split(False, pane(cwd="/A"), pane(cwd="/B")), pane(cwd="/C"))
        ops = ctl.plan_restore(snap([layout]))
        self.assertEqual(creators(ops), [("window", "p1", None, None),
                                         ("split", "p2", "p1", True), ("split", "p3", "p1", False)])
        self.assertEqual([o["cwd"] for o in ops if o["op"] != "setup"], ["/A", "/C", "/B"])
        self.assertEqual([s["pane"] for s in setups(ops)], ["p1", "p3", "p2"])

    # Oracle: item 2: first tab from `window`, each further tab from `tab`; item 1: each window is new.
    def test_tabs_and_windows(self):
        ops = ctl.plan_restore(snap([pane(), pane()], [pane()]))
        self.assertEqual([(o["op"], o["window"]) for o in ops if o["op"] in ("window", "tab")],
                         [("window", "w1"), ("tab", "w1"), ("window", "w2")])

    # Oracle: item 4: a browser pane has no cwd; item 5 and the url table: only `history` loads.
    def test_browser_with_history_url(self):
        ops = ctl.plan_restore(snap([pane("browser", url="https://example.org/x", url_source="history", cwd="/ignored")]))
        self.assertIsNone(ops[0]["cwd"])
        self.assertEqual(ops[0]["profile"], "Web")
        self.assertEqual(setups(ops)[0]["url"], "https://example.org/x")
        self.assertIsNone(setups(ops)[0]["url_note"])

    def test_browser_with_host_only_url_is_not_loaded(self):
        for source in ("host-only", "unknown", None):
            ops = ctl.plan_restore(snap([pane("browser", url="https://example.org/", url_source=source)]))
            self.assertIsNone(setups(ops)[0]["url"], source)
            self.assertIn("not restorable", setups(ops)[0]["url_note"], source)

    # Oracle: item 5: history source without a URL cannot be loaded either.
    def test_history_source_without_url_is_not_loaded(self):
        ops = ctl.plan_restore(snap([pane("browser", url=None, url_source="history")]))
        self.assertIsNone(setups(ops)[0]["url"])
        self.assertIsNotNone(setups(ops)[0]["url_note"])

    # Oracle: item 5: without the flag no command runs; with it only a non-shell, non-empty job.
    def test_commands_run_only_with_flag_and_for_non_shell_jobs(self):
        layout = split(True, pane(job="sleep", command_line="sleep 5"),
                       pane(job="fish", command_line="fish"),
                       pane(job="vim", command_line=""),
                       pane(job="vim"))
        off = ctl.plan_restore(snap([layout]), run_commands=False)
        self.assertEqual([s["command"] for s in setups(off)], [None, None, None, None])
        on = ctl.plan_restore(snap([layout]), run_commands=True)
        self.assertEqual([s["command"] for s in setups(on)], ["sleep 5", None, None, None])

    def test_invalid_snapshot_is_refused_before_planning(self):
        with self.assertRaises(ctl.CliError):
            ctl.plan_restore({"v": 3, "windows": []})


class Summary(unittest.TestCase):
    # Oracle: item 6: line `<n> ok, <n> skip, <n> error`; exit 1 if any pane is in error, a skip is not an error.
    def test_counts_and_exit_code(self):
        self.assertEqual(ctl.summarize({"p1": "ok", "p2": "skip", "p3": "ok"}), ("2 ok, 1 skip, 0 error", 0))
        self.assertEqual(ctl.summarize({"p1": "ok", "p2": "error"}), ("1 ok, 0 skip, 1 error", 1))
        self.assertEqual(ctl.summarize({}), ("0 ok, 0 skip, 0 error", 0))


class Files(unittest.TestCase):
    # Oracle: "File": directory 0700, file 0600, atomic (no temporary file left).
    def test_write_private_modes_and_no_leftover(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sub", "s.json")
            ctl.write_private(path, "{}\n")
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)
            self.assertEqual(os.listdir(os.path.dirname(path)), ["s.json"])
            ctl.write_private(path, '{"a": 1}\n')
            with open(path) as fh:
                self.assertEqual(fh.read(), '{"a": 1}\n')

    # Oracle: "File": default location `<state>/iterm2-control/snapshots/<UTC time>.json`.
    def test_default_location_and_name(self):
        self.assertEqual(ctl.state_dir({"XDG_STATE_HOME": "/x"}), "/x/iterm2-control/snapshots")
        self.assertEqual(ctl.state_dir({}), os.path.join(os.path.expanduser("~"), ".local", "state",
                                                          "iterm2-control", "snapshots"))
        self.assertEqual(ctl.snapshot_filename(datetime(2026, 12, 5, 16, 11, 28, tzinfo=timezone.utc)),
                         "20261205T161128Z.json")

    # Oracle: names sort by time, so `latest` is the lexicographically last file.
    def test_resolve_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_STATE_HOME": tmp}
            directory = ctl.state_dir(env)
            os.makedirs(directory)
            for name in ("20261201T000000Z.json", "20261205T000000Z.json"):
                with open(os.path.join(directory, name), "w") as fh:
                    fh.write("{}")
            self.assertTrue(ctl.resolve_snapshot("latest", env).endswith("20261205T000000Z.json"))
            self.assertTrue(ctl.resolve_snapshot("20261201T000000Z.json", env).endswith("20261201T000000Z.json"))
            with self.assertRaises(ctl.CliError):
                ctl.resolve_snapshot("missing.json", env)
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(ctl.CliError):
                ctl.resolve_snapshot("latest", {"XDG_STATE_HOME": empty})


class Cli(unittest.TestCase):
    def run_cli(self, *argv, home=None):
        env = dict(os.environ, HOME=home or tempfile.mkdtemp(), PYTHONDONTWRITEBYTECODE="1")
        env.pop("XDG_STATE_HOME", None)
        return subprocess.run([sys.executable, CLI, *argv], capture_output=True, text=True, env=env, timeout=60)

    # Oracle: module docstring, exit codes: 2 wrong usage.
    def test_usage_errors_exit_2(self):
        for argv in ([], ["bogus"], ["split", "S"], ["split", "S", "--vertical", "--horizontal"],
                     ["wait", "S"], ["tab"]):
            self.assertEqual(self.run_cli(*argv).returncode, 2, argv)

    # Oracle: docstring, exit code 69: the API is not reachable. HOME is empty, so no socket exists.
    def test_unreachable_api_exits_69(self):
        result = self.run_cli("tree")
        self.assertEqual(result.returncode, 69, result.stderr)
        self.assertIn("iTerm2", result.stderr)

    # Oracle: item 6 of "Restore plan": `--dry-run` prints the plan and changes nothing; it needs no API.
    def test_dry_run_needs_no_iterm2(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(snap([split(True, pane(cwd="/a"), pane(cwd="/b"))]), fh)
        try:
            result = self.run_cli("snapshot", "restore", fh.name, "--dry-run")
        finally:
            os.unlink(fh.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertTrue(plan["dry_run"])
        self.assertEqual([o["op"] for o in plan["ops"]], ["window", "split", "setup", "setup"])

    def test_invalid_snapshot_exits_1(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write('{"v": 9}')
        try:
            result = self.run_cli("snapshot", "show", fh.name)
        finally:
            os.unlink(fh.name)
        self.assertEqual(result.returncode, 1)
        self.assertIn("unsupported version", result.stderr)


# --- the executor, with a fake iterm2 module ---------------------------------

class FakeSession:
    def __init__(self, name, fail_load=False):
        self.name, self.fail_load, self.sent, self.loaded, self.splits = name, fail_load, [], [], []

    async def async_split_pane(self, vertical, profile=None, profile_customizations=None):
        if profile == "Broken":
            raise RuntimeError("no such profile")
        child = FakeSession(f"{self.name}+")
        self.splits.append((vertical, profile, child))
        return child

    async def async_load_url(self, url):
        if self.fail_load:
            raise RuntimeError("load failed")
        self.loaded.append(url)

    async def async_send_text(self, text):
        self.sent.append(text)


class FakeTab:
    def __init__(self, session):
        self.current_session = session


class FakeWindow:
    def __init__(self, window_id, session):
        self.window_id = window_id
        self.current_tab = FakeTab(session)
        self.tabs = []

    async def async_create_tab(self, profile=None, profile_customizations=None):
        return FakeTab(FakeSession("tab"))


class FakeApp:
    def __init__(self):
        self.windows = {}

    def get_window_by_id(self, window_id):
        return self.windows.get(window_id)


class FakeIterm2:
    def __init__(self):
        self.app, self.created = FakeApp(), 0

    @property
    def Window(self):
        outer = self

        class W:
            @staticmethod
            async def async_create(conn, profile=None, profile_customizations=None):
                if profile == "Broken":
                    raise RuntimeError("no such profile")
                outer.created += 1
                win = FakeWindow(f"win{outer.created}", FakeSession("root"))
                outer.app.windows[win.window_id] = win
                return win
        return W

    async def async_get_app(self, conn):
        return self.app


class RunOps(unittest.TestCase):
    def run_plan(self, snapshot, fake=None, **kw):
        fake = fake or FakeIterm2()
        ops = ctl.plan_restore(snapshot, **kw)
        status, notes = asyncio.run(ctl.run_ops(fake, None, ops))
        return status, notes, fake

    # Oracle: item 6: every pane ends as ok when nothing fails.
    def test_all_ok(self):
        status, notes, _ = self.run_plan(snap([split(True, pane(), pane())]))
        self.assertEqual(status, {"p1": "ok", "p2": "ok"})
        self.assertEqual(notes, {})

    # Oracle: item 6: a failed window makes every pane that depends on it fail, with the FIRST message.
    def test_first_error_is_kept_and_dependents_fail(self):
        broken = snap([split(True, pane(profile="Broken"), pane())])
        status, notes, _ = self.run_plan(broken)
        self.assertEqual(status, {"p1": "error", "p2": "error"})
        self.assertEqual(notes["p1"], "RuntimeError: no such profile")
        self.assertIn("p1", notes["p2"])

    # Oracle: item 6: one failed pane never stops the others (second window is fine).
    def test_failure_does_not_stop_other_windows(self):
        status, _, _ = self.run_plan(snap([pane(profile="Broken")], [pane()]))
        self.assertEqual(status, {"p1": "error", "p2": "ok"})

    # Oracle: item 6: a failed split is an error for its own pane; the sibling that exists stays ok.
    def test_failed_split_marks_only_that_pane(self):
        status, notes, _ = self.run_plan(snap([split(True, pane(), pane(profile="Broken"))]))
        self.assertEqual(status, {"p1": "ok", "p2": "error"})
        self.assertEqual(notes["p2"], "RuntimeError: no such profile")

    # Oracle: items 5 and 6: a host-only browser pane loads nothing and counts as skip, with a note.
    def test_browser_without_url_is_a_skip(self):
        status, notes, fake = self.run_plan(snap([pane("browser", url="https://x/", url_source="host-only")]))
        self.assertEqual(status, {"p1": "skip"})
        self.assertIn("not restorable", notes["p1"])
        self.assertEqual(fake.app.windows["win1"].current_tab.current_session.loaded, [])

    def test_browser_with_history_url_is_loaded(self):
        status, _, fake = self.run_plan(snap([pane("browser", url="https://x/p", url_source="history")]))
        self.assertEqual(status, {"p1": "ok"})
        self.assertEqual(fake.app.windows["win1"].current_tab.current_session.loaded, ["https://x/p"])

    # Oracle: item 5: the command is typed with Return (carriage return) only under --run-commands.
    def test_command_is_typed_with_return(self):
        layout = pane(job="sleep", command_line="sleep 5")
        _, _, fake = self.run_plan(snap([layout]), run_commands=True)
        self.assertEqual(fake.app.windows["win1"].current_tab.current_session.sent, ["sleep 5\r"])
        _, _, fake = self.run_plan(snap([layout]), run_commands=False)
        self.assertEqual(fake.app.windows["win1"].current_tab.current_session.sent, [])

    # Oracle: item 5: a failed URL load makes that pane an error, others unaffected.
    def test_failed_load_is_an_error_for_that_pane(self):
        fake = FakeIterm2()
        original = ctl.load_url

        async def failing(session, url):
            raise ctl.CliError("approval pending", 1)
        ctl.load_url = failing
        try:
            status, notes, _ = self.run_plan(snap([split(True, pane(), pane("browser", url="https://x/", url_source="history"))]), fake)
        finally:
            ctl.load_url = original
        self.assertEqual(status, {"p1": "ok", "p2": "error"})
        self.assertEqual(notes["p2"], "CliError: approval pending")


if __name__ == "__main__":
    unittest.main(verbosity=1)
