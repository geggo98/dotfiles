#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-add-secret.py: plan or apply adding one secret value to a sops file, without the value reaching the context.

Usage:
  sops-add-secret.py FILE KEYPATH [--stdin] [--chomp] [--type string|json] [--replace] [--accept-weak-file]
                     [--config PATH] [--records FILE] [--apply] [--json]

KEYPATH is slash separated (`db/password`); list indices are not supported.

Plan (no --apply; agents run it only through sops-plan.py): checks that FILE is a sops file, KEYPATH is valid
and absent (or --replace), prints the file verdict with the data-key state and the plain-key gate. A file that
is not pq-hybrid, or whose data key is exposed in committed history, is refused (exit 4) unless
--accept-weak-file. A recipient listed as plain-on-disk needs a clearance row for (FILE, KEYPATH) dated today.
Nothing is decrypted. The plan prints the apply command: the tty form, and the stdin forms with placeholders.

Apply (the user's own terminal only): runs the plan again, shows a 4-hex code on /dev/tty (type it back), reads
the value from /dev/tty without echo (twice) or, with --stdin, from a pipe on stdin (--chomp removes exactly one
trailing newline). --type json parses the value in the process (fixed error text). Then: backup, `sops set
--value-stdin` (the value goes through a pipe, never argv), re-parse (leaf encrypted), decrypt in memory and
compare by hash: prints "verified: equal", or restores the file and exits 5. The backup run directory is removed
on success and kept (path printed) on any failure.

The value, its hash and its length never appear in any output. --replace, --accept-weak-file and --stdin are
policy or channel choices the user must ask for.

Exit: 0 done; 1 sops failure (sanitised); 2 usage; 3 no /dev/tty or no terminal; 4 refused or not confirmed;
5 verification failed (file restored); 6 tool missing; 130/143 signal.
"""
import os
import sys

if not sys.flags.isolated:  # isolation guard (design 0.11)
	os.execve(sys.executable, [sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]],
	          {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import argparse
import dataclasses
import datetime
import json
from pathlib import Path

import sopslib as L

SCRIPT = os.path.abspath(__file__)
NAME = "add-secret"
_PUBLIC = ("--stdin", "--chomp", "--json")


@dataclasses.dataclass
class Plan:
	lines: list[str]
	code: int
	data: dict
	rel: str = ""
	crel: str = ""
	kp: tuple = ()
	cfg: Path | None = None
	path: Path | None = None

	def emit(self, json_mode: bool) -> int:
		if json_mode:
			print(json.dumps({"schema": 1, **self.data, "messages": self.lines, "exit": self.code}, ensure_ascii=False))
		else:
			print("\n".join(self.lines))
		return self.code


class _Parser(argparse.ArgumentParser):
	def parse_args(self, args=None, namespace=None):  # remember argv so the plan can print the apply command
		ns = super().parse_args(args, namespace)
		ns.argv = list(sys.argv[1:] if args is None else args)
		return ns


def build_parser(plan_only: bool) -> argparse.ArgumentParser:
	ap = _Parser(prog="sops-add-secret.py", description="Plan or apply adding a secret to a sops file.")
	ap.add_argument("file", metavar="FILE")
	ap.add_argument("keypath", metavar="KEYPATH")
	ap.add_argument("--stdin", action="store_true")
	ap.add_argument("--chomp", action="store_true")
	ap.add_argument("--type", choices=("string", "json"), default="string")
	ap.add_argument("--replace", action="store_true")
	ap.add_argument("--accept-weak-file", action="store_true")
	ap.add_argument("--config")
	ap.add_argument("--records", metavar="FILE")
	ap.add_argument("--json", action="store_true")
	ap.add_argument("--test-sops-bin", help=argparse.SUPPRESS)
	if not plan_only:
		ap.add_argument("--apply", action="store_true")
	return ap


def plain_gate(repo: Path, records: str | None, rel: str, kp_str: str, recips: list, lines: list[str]) -> bool:
	"""True when refused: a recipient is plain-on-disk and no clearance row for (rel, key path) is dated today."""
	try:
		pk = Path(records) if records else L.find_marker_file(repo, "<!-- sops-plain-keys:begin -->")
		if pk is None:
			lines.append("warning: no plain-key record found; plain-key gate inactive")
			return False
		plain = L.load_plain_keys(pk)
		hits = [r.short() for r in recips if r.short() in plain]
		if not hits:
			return False
		cl = Path(records) if records else L.find_marker_file(repo, "<!-- sops-clearance:begin -->")
		today = datetime.date.today()
		cleared = bool(cl) and any(f == rel and k == kp_str and d == today for f, k, d in L.load_clearances(cl))
	except (OSError, UnicodeDecodeError):
		raise L.Refused("record file unreadable", L.EXIT_USAGE) from None
	lines.append(f"plain-key gate: recipient(s) on disk in plain form: {', '.join(hits)}")
	if cleared:
		lines.append(f"  clearance row for {rel} {kp_str} dated today: found")
		return False
	lines.append(f"  Refused: no clearance row for ({rel}, {kp_str}) dated {today}; ask the user per secret (references/clearance-protocol.md)")
	return True


def _collide(doc: L.SopsDoc, kp: tuple) -> bool:
	n = len(kp)
	return any(lf.path[:n] == kp and len(lf.path) > n or kp[: len(lf.path)] == lf.path and len(lf.path) < n for lf in doc.leaves)


def plan(ns) -> Plan:
	if ns.test_sops_bin:
		L.sops_path(ns.test_sops_bin)
		L.TEST_SOPS_BIN = ns.test_sops_bin
	path = Path(ns.file).resolve()
	if not path.is_file():
		raise L.Refused("sops file not found", L.EXIT_USAGE)
	repo = L.repo_root(Path(ns.config).resolve().parent if ns.config else path.parent)
	cfg = Path(ns.config).resolve() if ns.config else repo / ".sops.yaml"
	rel, crel = os.path.relpath(path, repo), os.path.relpath(path, cfg.parent)
	if crel.startswith(".."):
		raise L.Refused("file is outside the config directory", L.EXIT_USAGE)
	kp = L.parse_keypath(ns.keypath)
	kps = L.format_keypath(kp)
	try:
		doc = L.parse_sops_file(path)
	except L.UnsupportedInput as e:
		raise L.Refused(f"not a readable sops file: {e.reason}", L.EXIT_USAGE) from None
	sv = L.sops_version()
	lines = [f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else 'version unknown'}" + ("   TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	         f"File {rel}, key path {kps}"]
	if _collide(doc, kp):
		raise L.Refused("key path collides with an existing map or leaf", L.EXIT_USAGE)
	present = doc.has(kp)
	ovr, refuse = [], []
	if present and not ns.replace:
		refuse.append("key path exists; --replace only on the user's explicit request")
	elif present:
		ovr.append("OVERRIDE by request: --replace")
	lines.append(f"Key path {'exists (value will be replaced)' if present else 'is absent'}")
	v = L.verdict(doc.meta.groups, doc.meta.threshold)
	state, exposed = L.file_key_state(repo, rel, "WORKTREE")
	label = "symmetric (auth-dependent)" if v.tier is None else v.tier.label()
	if v.auth_dependent and v.tier is not None:
		label += " + auth-dependent"
	lines.append(f"Verdict: {label}; data key: {state.value}, {'exposed' if exposed else 'not exposed'}"
	             + ("; no git history, gated on recipients only" if state == L.KeyState.NO_HISTORY else ""))
	if v.is_pq() and exposed:
		lines.append("  label: pq-recipients, data key exposed (counts as weak)")
	lines += [f"  note: {n}" for n in v.notes] + [f"  weakest: {r.short()} ({r.detail})" for r in v.weakest if not v.is_pq()]
	if not (v.is_pq() and not exposed):
		if ns.accept_weak_file:
			ovr.append("OVERRIDE by request: --accept-weak-file")
		else:
			refuse.append("the file is not pq-hybrid with an unexposed data key; a value added now is readable by harvest-now-decrypt-later. "
			              "Fix the recipients, then run `" + L.rotate_command(repo, cfg, rel) + "` after the last updatekeys; override only on the user's explicit request")
	try:
		if plain_gate(repo, ns.records, rel, kps, [r for g in doc.meta.groups for r in g.recipients], lines):
			refuse.append("plain-key gate")
	except L.Refused as e:
		if e.code == L.EXIT_USAGE:
			raise
		refuse.append(str(e))
	lines += ovr + [f"Refused: {m}" for m in refuse]
	code = L.EXIT_REFUSED if refuse else L.EXIT_OK
	argv = [a for a in ns.argv if a not in _PUBLIC]
	tty_cmd = L.apply_command([SCRIPT, *argv])
	if not code:
		lines += ["Apply (user's own terminal window, never `!`; prompts for the value on /dev/tty without echo):", "  " + tty_cmd,
		          "From a pipe (placeholders; clear the clipboard afterwards; an op:// reference names vault and item):",
		          "  " + L.apply_command([SCRIPT, *argv, "--stdin"], pipe="pbpaste"),
		          "  " + L.apply_command([SCRIPT, *argv, "--stdin", "--chomp"], pipe="op read '<reference>'")]
	data = {"file": rel, "key_path": kps, "present": present, "verdict": label, "data_key": state.value, "exposed": exposed,
	        "overrides": ovr, "refused": refuse, "apply_command": "" if code else tty_cmd}
	return Plan(lines, code, data, rel, crel, kp, cfg, path)


def _has_under(doc: L.SopsDoc, kp: tuple) -> bool:
	hit = [lf for lf in doc.leaves if lf.path[: len(kp)] == kp]
	return bool(hit) and all(lf.encrypted for lf in hit)


def apply(ns, pl: Plan) -> int:
	if pl.code:
		return pl.code
	assert pl.cfg and pl.path
	sig = L.install_signal_flag()
	value = L.read_value(use_stdin=ns.stdin, chomp=ns.chomp, confirm=not ns.stdin)
	if ns.type == "json":
		try:
			expected = json.loads(value)
		except ValueError:
			raise L.Refused("value is not valid JSON", L.EXIT_USAGE) from None
		if expected is None or expected == {} or expected == []:
			raise L.Refused("a JSON value must be a scalar or a non-empty map or list", L.EXIT_USAGE)
	else:
		expected = value
	payload = json.dumps(expected, ensure_ascii=False).encode("utf-8")
	del value
	if sig():
		return sig()
	br = L.BackupRun(NAME)
	br.save(pl.path)
	rc, msg = L.EXIT_OK, ""
	try:
		L.run_sops(["set", "--value-stdin", pl.crel, L.sops_index(pl.kp)], config=pl.cfg, cwd=pl.cfg.parent, stdin=payload,
		           mutating=True, backup_run=br)
		if not _has_under(L.parse_sops_file(pl.path), pl.kp):
			rc, msg = L.EXIT_VERIFY, "the key path is missing or not encrypted after sops set"
		else:
			got = L.get_in(L.decrypt_tree(pl.crel, config=pl.cfg, cwd=pl.cfg.parent), pl.kp)
			if not L.same_value(got, expected):
				rc, msg = L.EXIT_VERIFY, "the stored value differs from the entered value"
	except L.SopsError as e:
		rc, msg = e.rc, "sops failed: " + ("; ".join(e.lines[:4]) or "no message")
	except (L.UnsupportedInput, KeyError):
		rc, msg = L.EXIT_VERIFY, "the file could not be read back"
	if rc:
		try:
			br.restore(pl.path)
			msg += "; file restored"
		except (KeyError, L.SopsError, OSError):
			msg += "; RESTORE FAILED"
		print(f"{pl.rel}: {msg}", file=sys.stderr)
		print(br.keep(), file=sys.stderr)
		return rc
	br.commit_success()
	print(f"{pl.rel} {L.format_keypath(pl.kp)}: verified: equal. Next: git add -N if new, commit, run the audit; ledger row if this replaces a rotated secret.")
	return L.EXIT_OK


def main(argv: list[str] | None = None) -> int:
	ns = build_parser(False).parse_args(argv)
	if ns.apply:  # channel checks come before any sops call
		L.Reporter(ns.json, apply=True)
		os.close(L.tty_open())
	pl = plan(ns)
	if not ns.apply:
		return pl.emit(ns.json)
	pl.emit(ns.json)
	if pl.code:
		return pl.code
	sv = L.sops_version()
	L.confirm_apply([f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else '?'}" + ("  TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	                 f"add a secret at {pl.rel} {L.format_keypath(pl.kp)}" + (" (replace)" if ns.replace else "")])
	return apply(ns, pl)


if __name__ == "__main__":
	try:
		sys.exit(main())
	except L.ChannelError as e:
		print(f"channel: {e}", file=sys.stderr)
		sys.exit(L.EXIT_CHANNEL)
	except L.Refused as e:
		print(f"refused: {e}", file=sys.stderr)
		sys.exit(e.code)
	except L.SopsError as e:
		print(f"sops: {e}", file=sys.stderr)
		sys.exit(e.rc)
	except Exception as e:  # never print exception text: it could carry data
		print(type(e).__name__, file=sys.stderr)
		sys.exit(1)
