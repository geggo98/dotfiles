"""+iterm2: control iTerm2 through its Python API; save and restore the layout.

Commands (JSON on stdout, diagnostics on stderr):

  tree [--full]                      windows, tabs, split tree, sessions
  tab new [--window ID] [--profile P] [--cwd DIR] [--cmd C]
  split SESSION (--vertical | --horizontal) [--profile P] [--cwd DIR]
  browse URL [--window ID] [--split SESSION]
  send SESSION TEXT [--no-newline]
  read SESSION [--lines N]
  wait SESSION --pattern RE [--timeout S]
  focus ID | close ID [--force] | title SESSION TEXT
  snapshot save [FILE] | list | show FILE | restore FILE [--run-commands] [--dry-run]
  arrangement list | save NAME | restore NAME

Exit codes: 0 ok, 1 error (also: a restore left a pane in error), 2 wrong usage,
3 `wait` timed out, 69 the iTerm2 API is not reachable.

The snapshot format is documented in the skill, references/snapshot-format.md.
Pure logic (validate_snapshot, plan_restore, choose_url, ...) is kept apart from the
API calls so that the tests run without iTerm2.
"""

import argparse
import asyncio
import contextlib
import glob
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

SNAPSHOT_VERSION = 1
SHELLS = frozenset({"sh", "bash", "zsh", "fish", "dash", "ksh", "tcsh", "csh", "login", "nu"})
BROWSER_COMMAND = "Browser"  # value of a browser profile's "Custom Command"
WEB_PROFILE = "Web"
EX_USAGE, EX_UNAVAILABLE = 2, 69
EXIT_TIMEOUT = 3


class CliError(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


# --------------------------------------------------------------------------
# Pure logic
# --------------------------------------------------------------------------

def state_dir(env=os.environ):
    base = env.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "iterm2-control", "snapshots")


def snapshot_filename(now):
    return now.strftime("%Y%m%dT%H%M%SZ") + ".json"


def is_shell_job(job):
    return not job or os.path.basename(job).lstrip("-") in SHELLS


def choose_url(history_url, hostname):
    """Pick the URL of a browser pane.

    Returns (url, source). `history_url` is the newest browser-history row of the
    pane's profile GUID. It counts only when its host equals the live `hostname`
    of the pane; otherwise the history belongs to an earlier page (measured
    2026-12-05: the `Initial URL` of an arrangement is stale in the same way).
    """
    if history_url:
        host = urlsplit(history_url).hostname
        if host and hostname and host.lower() == hostname.lower():
            return history_url, "history"
    if hostname:
        return f"https://{hostname}/", "host-only"
    return None, "unknown"


def validate_snapshot(data):
    """Raise CliError unless `data` is a snapshot of version 1."""
    def fail(msg):
        raise CliError(f"invalid snapshot: {msg}", 1)

    if not isinstance(data, dict):
        fail("top level is not an object")
    if data.get("v") != SNAPSHOT_VERSION:
        fail(f"unsupported version {data.get('v')!r}, expected {SNAPSHOT_VERSION}")
    windows = data.get("windows")
    if not isinstance(windows, list):
        fail("`windows` is not a list")

    def check_node(node, where):
        if not isinstance(node, dict):
            fail(f"{where}: node is not an object")
        if node.get("type") == "split":
            kids = node.get("children")
            if not isinstance(node.get("vertical"), bool) or not isinstance(kids, list) or len(kids) < 2:
                fail(f"{where}: a split needs a boolean `vertical` and at least 2 children")
            for i, kid in enumerate(kids):
                check_node(kid, f"{where}.children[{i}]")
        elif node.get("type") == "pane":
            if node.get("kind") not in ("terminal", "browser"):
                fail(f"{where}: pane `kind` must be terminal or browser")
        else:
            fail(f"{where}: `type` must be split or pane")

    for wi, win in enumerate(windows):
        tabs = win.get("tabs") if isinstance(win, dict) else None
        if not isinstance(tabs, list) or not tabs:
            fail(f"windows[{wi}]: `tabs` must be a non-empty list")
        for ti, tab in enumerate(tabs):
            check_node(tab.get("layout") if isinstance(tab, dict) else None, f"windows[{wi}].tabs[{ti}].layout")


def first_leaf(node):
    while node["type"] == "split":
        node = node["children"][0]
    return node


def count_panes(node):
    if node["type"] == "pane":
        return 1
    return sum(count_panes(k) for k in node["children"])


def plan_restore(snapshot, run_commands=False):
    """Turn a snapshot into an ordered list of operations on symbolic references.

    Ops: window, tab, split, setup. A pane reference ("p1") is created by exactly
    one of window, tab or split, and configured by one setup op. Splitting the
    anchor pane of each child in turn, and only then descending into the children,
    rebuilds the tree: at that moment each anchor fills its child's whole region,
    so one split gives a flat sibling in the requested direction.
    """
    validate_snapshot(snapshot)
    ops, counter = [], {"p": 0, "w": 0}

    def ref(prefix):
        counter[prefix] += 1
        return f"{prefix}{counter[prefix]}"

    def creation_args(leaf):
        return {"profile": leaf.get("profile"), "cwd": leaf.get("cwd") if leaf["kind"] == "terminal" else None}

    def setup_op(pane_ref, leaf):
        url, note, command = None, None, None
        if leaf["kind"] == "browser":
            if leaf.get("url_source") == "history" and leaf.get("url"):
                url = leaf["url"]
            else:
                note = f"url not restorable ({leaf.get('url_source', 'unknown')}): pane left on its start page"
        elif run_commands and not is_shell_job(leaf.get("job")) and leaf.get("command_line"):
            command = leaf["command_line"]
        return {"op": "setup", "pane": pane_ref, "url": url, "url_note": note, "command": command}

    def build(node, anchor, setups):
        if node["type"] == "pane":
            setups.append(setup_op(anchor, node))
            return
        anchors = [anchor]
        for kid in node["children"][1:]:
            new = ref("p")
            ops.append({"op": "split", "pane": new, "from": anchors[-1],
                        "vertical": node["vertical"], **creation_args(first_leaf(kid))})
            anchors.append(new)
        for kid, kid_anchor in zip(node["children"], anchors):
            build(kid, kid_anchor, setups)

    for win in snapshot["windows"]:
        win_ref = ref("w")
        for index, tab in enumerate(win["tabs"]):
            pane = ref("p")
            args = creation_args(first_leaf(tab["layout"]))
            if index == 0:
                ops.append({"op": "window", "window": win_ref, "pane": pane, **args})
            else:
                ops.append({"op": "tab", "window": win_ref, "pane": pane, **args})
            setups = []
            build(tab["layout"], pane, setups)
            ops.extend(setups)
    return ops


def summarize(status):
    """`status` maps pane reference to ok, skip or error. Returns (line, exit code)."""
    ok = sum(1 for v in status.values() if v == "ok")
    skip = sum(1 for v in status.values() if v == "skip")
    err = sum(1 for v in status.values() if v == "error")
    return f"{ok} ok, {skip} skip, {err} error", (1 if err else 0)


def write_private(path, text):
    """Write atomically with mode 0600; the directory gets 0700 if it is new."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp.", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise


def resolve_snapshot(name, env=os.environ):
    """A path, a bare file name in the snapshot directory, or `latest`."""
    directory = state_dir(env)
    if name == "latest":
        files = sorted(glob.glob(os.path.join(directory, "*.json")))
        if not files:
            raise CliError(f"no snapshot in {directory}", 1)
        return files[-1]
    if os.path.sep not in name and not os.path.exists(name):
        candidate = os.path.join(directory, name)
        if os.path.exists(candidate):
            return candidate
    if not os.path.exists(name):
        raise CliError(f"snapshot not found: {name}", 1)
    return name


def load_snapshot(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise CliError(f"cannot read snapshot {path}: {exc}", 1)
    validate_snapshot(data)
    return data


# --------------------------------------------------------------------------
# iTerm2 API
# --------------------------------------------------------------------------

def _iterm2():
    try:
        import iterm2
    except ImportError as exc:  # pragma: no cover - the Nix wrapper always provides it
        raise CliError(f"python package iterm2 missing: {exc}", EX_UNAVAILABLE)
    return iterm2


async def connect():
    iterm2 = _iterm2()
    try:
        return await asyncio.wait_for(iterm2.Connection.async_create(), timeout=10)
    except Exception as exc:
        raise CliError(
            f"cannot reach the iTerm2 API ({type(exc).__name__}: {exc}). "
            "Start iTerm2 and enable Settings > General > Magic > Enable Python API.",
            EX_UNAVAILABLE)


def customizations(cwd=None, command=None):
    """A LocalWriteOnlyProfile for the working directory or a custom command, or None."""
    if not cwd and not command:
        return None
    iterm2 = _iterm2()
    prof = iterm2.LocalWriteOnlyProfile()
    if cwd:
        prof.set_initial_directory_mode(iterm2.profile.InitialWorkingDirectory.INITIAL_WORKING_DIRECTORY_CUSTOM)
        prof.set_custom_directory(cwd)
    if command:
        prof.set_use_custom_command(iterm2.profile.Profile.USE_CUSTOM_COMMAND_ENABLED)
        prof.set_command(command)
    return prof


async def first_session(iterm2, conn, win):
    """The first session of a freshly created window.

    `Window.async_create` can return before the window knows its tab: `current_tab`
    was None in a restore on 2026-12-05 (and not in a bare probe). So the window is
    fetched from the app again until a session shows up.
    """
    app = await iterm2.async_get_app(conn)
    for _ in range(40):
        current = app.get_window_by_id(win.window_id)
        if current is not None and current.current_tab is not None and current.current_tab.current_session:
            return current.current_tab.current_session
        await asyncio.sleep(0.1)
    raise CliError(f"window {win.window_id} has no session after 4 s", 1)


def history_db():
    found = sorted(glob.glob(os.path.expanduser("~/Library/Application Support/iTerm2/browserdb-*.sqlite")))
    return found[0] if found else None


def newest_history_url(profile_guid):
    path = history_db()
    if not path or not profile_guid:
        return None
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=1)
        try:
            row = con.execute(
                "select url from BrowserHistory where sessionGuid=? order by visitDate desc limit 1",
                (profile_guid,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return None
    return row[0] if row else None


async def describe_pane(session, full):
    profile = await session.async_get_profile()
    # Measured 2026-12-05: `Profile.custom_command` is None for every profile; the
    # key sits in `all_properties` (browser profiles: "Browser", terminals: "Custom Shell").
    is_browser = profile.all_properties.get("Custom Command") == BROWSER_COMMAND
    pane = {
        "type": "pane",
        "kind": "browser" if is_browser else "terminal",
        "session_id": session.session_id,
        "profile": profile.name,
        "name": await session.async_get_variable("name"),
    }
    if is_browser:
        hostname = await session.async_get_variable("hostname")
        url, source = choose_url(newest_history_url(profile.guid), hostname)
        pane.update(url=url, url_source=source)
    else:
        pane.update(cwd=await session.async_get_variable("path"),
                    job=await session.async_get_variable("jobName"))
        if full:
            pane["command_line"] = await session.async_get_variable("commandLine")
    return pane


async def describe_node(node, full):
    iterm2 = _iterm2()
    if isinstance(node, iterm2.Splitter):
        kids = [await describe_node(k, full) for k in node.children]
        # A tab with one pane arrives as a splitter with one child (measured 2026-12-05).
        if len(kids) == 1:
            return kids[0]
        return {"type": "split", "vertical": node.vertical, "children": kids}
    return await describe_pane(node, full)


def strip_ids(node):
    """Session ids mean nothing after a restart; the snapshot leaves them out."""
    node.pop("session_id", None)
    for kid in node.get("children", []):
        strip_ids(kid)


async def describe_app(app, full):
    windows = []
    for win in app.windows:
        tabs = []
        for tab in win.tabs:
            tabs.append({"tab_id": tab.tab_id, "layout": await describe_node(tab.root, full)})
        windows.append({"window_id": win.window_id, "tabs": tabs})
    return windows


def emit(obj):
    json.dump(obj, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def find_session(app, session_id):
    session = app.get_session_by_id(session_id)
    if session is None:
        raise CliError(f"no session with id {session_id}", 1)
    return session


async def cmd_tree(args):
    app = await _iterm2().async_get_app(await connect())
    emit({"windows": await describe_app(app, args.full)})


async def cmd_tab_new(args):
    iterm2 = _iterm2()
    conn = await connect()
    app = await iterm2.async_get_app(conn)
    prof = customizations(args.cwd, args.cmd)
    if args.window:
        win = app.get_window_by_id(args.window)
        if win is None:
            raise CliError(f"no window with id {args.window}", 1)
        tab = await win.async_create_tab(profile=args.profile, profile_customizations=prof)
    else:
        win = await iterm2.Window.async_create(conn, profile=args.profile, profile_customizations=prof)
        tab = win.current_tab if win else None
    if tab is None:
        raise CliError("iTerm2 created no tab (the session ended at once)", 1)
    emit({"window_id": win.window_id, "tab_id": tab.tab_id, "session_id": tab.current_session.session_id})


async def cmd_split(args):
    app = await _iterm2().async_get_app(await connect())
    source = find_session(app, args.session)
    new = await source.async_split_pane(vertical=args.vertical, profile=args.profile,
                                        profile_customizations=customizations(args.cwd))
    emit({"session_id": new.session_id})


async def load_url(session, url):
    """`async_load_url` waits for the user the first time a domain is loaded."""
    try:
        await session.async_load_url(url)
    except Exception as exc:
        if type(exc).__name__ == "RPCException" and "Timeout" in str(exc):
            host = urlsplit(url).hostname
            raise CliError(f"iTerm2 did not answer; it may be waiting for you to answer the dialog "
                           f"\"Allow loading URLs from {host}?\" (tick \"Remember my choice\", press OK)", 1)
        raise


async def cmd_browse(args):
    iterm2 = _iterm2()
    conn = await connect()
    app = await iterm2.async_get_app(conn)
    if args.split:
        session = await find_session(app, args.split).async_split_pane(vertical=True, profile=WEB_PROFILE)
    elif args.window:
        win = app.get_window_by_id(args.window)
        if win is None:
            raise CliError(f"no window with id {args.window}", 1)
        session = (await win.async_create_tab(profile=WEB_PROFILE)).current_session
    else:
        win = await iterm2.Window.async_create(conn, profile=WEB_PROFILE)
        session = win.current_tab.current_session
    await load_url(session, args.url)
    emit({"session_id": session.session_id, "url": args.url})


async def cmd_send(args):
    app = await _iterm2().async_get_app(await connect())
    await find_session(app, args.session).async_send_text(args.text + ("" if args.no_newline else "\r"))
    emit({"sent": True})


async def read_lines(session, count):
    contents = await session.async_get_screen_contents()
    lines = [contents.line(i).string for i in range(contents.number_of_lines)]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines[-count:] if count else lines


async def cmd_read(args):
    app = await _iterm2().async_get_app(await connect())
    sys.stdout.write("\n".join(await read_lines(find_session(app, args.session), args.lines)) + "\n")


async def cmd_wait(args):
    app = await _iterm2().async_get_app(await connect())
    session = find_session(app, args.session)
    pattern = re.compile(args.pattern, re.MULTILINE)
    deadline = time.monotonic() + args.timeout
    while True:
        text = "\n".join(await read_lines(session, 0))
        match = pattern.search(text)
        if match:
            emit({"matched": match.group(0)})
            return
        if time.monotonic() >= deadline:
            raise CliError(f"timeout after {args.timeout} s waiting for /{args.pattern}/", EXIT_TIMEOUT)
        await asyncio.sleep(0.5)


async def cmd_focus(args):
    app = await _iterm2().async_get_app(await connect())
    target = (app.get_session_by_id(args.id) or app.get_window_by_id(args.id)
              or next((t for w in app.windows for t in w.tabs if t.tab_id == args.id), None))
    if target is None:
        raise CliError(f"no session, window or tab with id {args.id}", 1)
    await target.async_activate()
    emit({"focused": args.id})


async def cmd_close(args):
    app = await _iterm2().async_get_app(await connect())
    await find_session(app, args.session).async_close(force=args.force)
    emit({"closed": args.session})


async def cmd_title(args):
    app = await _iterm2().async_get_app(await connect())
    await find_session(app, args.session).async_set_name(args.text)
    emit({"session_id": args.session, "name": args.text})


async def cmd_snapshot_save(args):
    app = await _iterm2().async_get_app(await connect())
    now = datetime.now(timezone.utc)
    snapshot = {"v": SNAPSHOT_VERSION, "created": now.isoformat(timespec="seconds"),
                "windows": await describe_app(app, full=True)}
    for win in snapshot["windows"]:
        win.pop("window_id", None)
        for tab in win["tabs"]:
            tab.pop("tab_id", None)
            strip_ids(tab["layout"])
    path = args.file or os.path.join(state_dir(), snapshot_filename(now))
    write_private(path, json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n")
    panes = sum(count_panes(t["layout"]) for w in snapshot["windows"] for t in w["tabs"])
    emit({"file": path, "windows": len(snapshot["windows"]), "panes": panes})


def snapshot_files():
    directory = state_dir()
    return sorted(glob.glob(os.path.join(directory, "*.json")), reverse=True)


async def cmd_snapshot_list(args):
    rows = []
    for path in snapshot_files():
        try:
            data = load_snapshot(path)
            panes = sum(count_panes(t["layout"]) for w in data["windows"] for t in w["tabs"])
            rows.append({"file": path, "created": data.get("created"), "windows": len(data["windows"]), "panes": panes})
        except CliError as exc:
            rows.append({"file": path, "error": str(exc)})
    emit(rows)


async def cmd_snapshot_show(args):
    emit(load_snapshot(resolve_snapshot(args.file)))


async def cmd_snapshot_restore(args):
    snapshot = load_snapshot(resolve_snapshot(args.file))
    ops = plan_restore(snapshot, run_commands=args.run_commands)
    if args.dry_run:
        emit({"dry_run": True, "ops": ops})
        return
    iterm2 = _iterm2()
    conn = await connect()
    status, notes = await run_ops(iterm2, conn, ops)
    line, code = summarize(status)
    print(line, file=sys.stderr)
    for pane, note in sorted(notes.items()):
        print(f"  {pane}: {note}", file=sys.stderr)
    emit({"summary": line, "status": status, "notes": notes})
    if code:
        raise CliError("restore finished with errors", code)


async def run_ops(iterm2, conn, ops):
    """Execute the plan. One failed op marks its pane as error; the rest goes on."""
    windows, panes, status, notes = {}, {}, {}, {}
    for op in ops:
        pane = op["pane"]
        try:
            if op["op"] == "window":
                win = await iterm2.Window.async_create(conn, profile=op["profile"],
                                                       profile_customizations=customizations(op["cwd"]))
                if win is None:
                    raise CliError("iTerm2 created no window (the session ended at once)", 1)
                windows[op["window"]] = win
                panes[pane] = await first_session(iterm2, conn, win)
            elif op["op"] == "tab":
                tab = await windows[op["window"]].async_create_tab(
                    profile=op["profile"], profile_customizations=customizations(op["cwd"]))
                panes[pane] = tab.current_session
            elif op["op"] == "split":
                panes[pane] = await panes[op["from"]].async_split_pane(
                    vertical=op["vertical"], profile=op["profile"],
                    profile_customizations=customizations(op["cwd"]))
            else:
                session = panes[pane]
                if op["url"]:
                    await load_url(session, op["url"])
                if op["command"]:
                    await session.async_send_text(op["command"] + "\r")
                if op["url_note"]:
                    status[pane] = "skip"
                    notes[pane] = op["url_note"]
                else:
                    status.setdefault(pane, "ok")
        except KeyError as exc:
            fail(status, notes, pane, f"depends on {exc.args[0]}, which was not created")
        except Exception as exc:
            fail(status, notes, pane, f"{type(exc).__name__}: {exc}")
    return status, notes


def fail(status, notes, pane, message):
    """Mark a pane as error. The first message stays: later ops only repeat its effect."""
    if status.get(pane) != "error":
        status[pane] = "error"
        notes[pane] = message


async def cmd_arrangement(args):
    iterm2 = _iterm2()
    conn = await connect()
    if args.action == "list":
        emit(await iterm2.Arrangement.async_list(conn))
        return
    if not args.name:
        raise CliError("arrangement save|restore needs a NAME", EX_USAGE)
    if args.action == "save":
        await iterm2.Arrangement.async_save(conn, args.name)
    else:
        await iterm2.Arrangement.async_restore(conn, args.name)
    emit({args.action: args.name})


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise CliError(message, EX_USAGE)


def build_parser():
    p = Parser(prog="+iterm2", description="Control iTerm2 and save or restore its layout.")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    t = sub.add_parser("tree", help="show windows, tabs, split tree and sessions")
    t.add_argument("--full", action="store_true", help="include command lines (may contain secrets)")
    t.set_defaults(fn=cmd_tree)

    tab = sub.add_parser("tab", help="tab commands").add_subparsers(dest="action", required=True, parser_class=Parser)
    n = tab.add_parser("new", help="open a tab, or a window without --window")
    n.add_argument("--window")
    n.add_argument("--profile")
    n.add_argument("--cwd")
    n.add_argument("--cmd")
    n.set_defaults(fn=cmd_tab_new)

    s = sub.add_parser("split", help="split a pane")
    s.add_argument("session")
    d = s.add_mutually_exclusive_group(required=True)
    d.add_argument("--vertical", action="store_true", help="new pane beside the old one")
    d.add_argument("--horizontal", action="store_true", help="new pane below the old one")
    s.add_argument("--profile")
    s.add_argument("--cwd")
    s.set_defaults(fn=cmd_split)

    b = sub.add_parser("browse", help="open a URL in the built-in browser")
    b.add_argument("url")
    b.add_argument("--window")
    b.add_argument("--split", metavar="SESSION")
    b.set_defaults(fn=cmd_browse)

    se = sub.add_parser("send", help="type text into a session")
    se.add_argument("session")
    se.add_argument("text")
    se.add_argument("--no-newline", action="store_true")
    se.set_defaults(fn=cmd_send)

    r = sub.add_parser("read", help="print the visible screen of a session")
    r.add_argument("session")
    r.add_argument("--lines", type=int, default=0)
    r.set_defaults(fn=cmd_read)

    w = sub.add_parser("wait", help="wait until the screen matches a regex")
    w.add_argument("session")
    w.add_argument("--pattern", required=True)
    w.add_argument("--timeout", type=float, default=15)
    w.set_defaults(fn=cmd_wait)

    f = sub.add_parser("focus", help="activate a session, window or tab")
    f.add_argument("id")
    f.set_defaults(fn=cmd_focus)

    c = sub.add_parser("close", help="close a session")
    c.add_argument("session")
    c.add_argument("--force", action="store_true")
    c.set_defaults(fn=cmd_close)

    ti = sub.add_parser("title", help="set a session's name")
    ti.add_argument("session")
    ti.add_argument("text")
    ti.set_defaults(fn=cmd_title)

    snap = sub.add_parser("snapshot", help="save and restore the layout").add_subparsers(
        dest="action", required=True, parser_class=Parser)
    sv = snap.add_parser("save")
    sv.add_argument("file", nargs="?")
    sv.set_defaults(fn=cmd_snapshot_save)
    snap.add_parser("list").set_defaults(fn=cmd_snapshot_list)
    sh = snap.add_parser("show")
    sh.add_argument("file", help="path, file name in the snapshot directory, or `latest`")
    sh.set_defaults(fn=cmd_snapshot_show)
    rs = snap.add_parser("restore")
    rs.add_argument("file", help="path, file name in the snapshot directory, or `latest`")
    rs.add_argument("--run-commands", action="store_true", help="re-run non-shell foreground commands")
    rs.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    rs.set_defaults(fn=cmd_snapshot_restore)

    a = sub.add_parser("arrangement", help="iTerm2's saved window arrangements")
    a.add_argument("action", choices=["list", "save", "restore"])
    a.add_argument("name", nargs="?")
    a.set_defaults(fn=cmd_arrangement)
    return p


def cli_spec():
    """Source of the man page, the fish completion and the help text (plus_cli.py).
    Called at build time only; plus_cli.py sits beside this file then."""
    import plus_cli
    return plus_cli.spec_from_argparse(build_parser(), {
        "summary": "control iTerm2 and save or restore its layout",
        "description": [
            "Controls the running iTerm2 through its Python API: open tabs and windows, split "
            "panes, open pages in the built-in browser, send text, read the screen, and save or "
            "restore the whole layout as a JSON snapshot. Results go to stdout as JSON, "
            "diagnostics to stderr.",
            "Needs iTerm2 with Settings > General > Magic > Enable Python API switched on. "
            "A snapshot holds working directories and command lines: keep it private and never commit it. "
            "Restore never touches existing windows and runs no commands unless --run-commands is given.",
        ],
        "exit_codes": [
            {"code": 0, "desc": "Done."},
            {"code": 1, "desc": "Error; also a restore that left a pane in error."},
            {"code": 2, "desc": "Wrong usage."},
            {"code": 3, "desc": "`wait` timed out."},
            {"code": 69, "desc": "The iTerm2 API is not reachable."},
        ],
        "examples": [
            {"cmd": "+iterm2 tree", "desc": "List windows, tabs, splits and sessions."},
            {"cmd": "+iterm2 snapshot save", "desc": "Save the layout under the snapshot directory."},
            {"cmd": "+iterm2 snapshot restore latest --dry-run", "desc": "Print what a restore would do."},
        ],
    })


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
        asyncio.run(args.fn(args))
        return 0
    except CliError as exc:
        print(f"+iterm2: {exc}", file=sys.stderr)
        return exc.code
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
