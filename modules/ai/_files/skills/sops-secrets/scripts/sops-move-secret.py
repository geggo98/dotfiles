#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-move-secret.py: plan or apply moving (or copying) one secret from one sops file to another, with verification.

Usage:
  sops-move-secret.py SRC KEYPATH DST [DST_KEYPATH] [--copy] [--replace] [--accept-weaker]
                      [--accept-new-recipients] [--accept-weak-file] [--config PATH] [--records FILE]
                      [--apply] [--json]

KEYPATH is slash separated; DST_KEYPATH defaults to KEYPATH. SRC and DST must be different files.

Plan (no --apply; agents run it only through sops-plan.py): both files are sops files, SRC has the key, DST lacks it
(or already has it: resume, or --replace). Refusals (exit 4), each with its own flag the user must ask for:
  new readers (recipients of DST that SRC lacks)        --accept-new-recipients
  a recipient of DST is plain-on-disk and no clearance row for (DST, DST_KEYPATH) is dated today (no flag)
  DST verdict weaker than SRC, or not comparable        --accept-weaker
  DST not pq-hybrid, or its data key exposed            --accept-weak-file
A move leaves the old ciphertext in SRC's git history: the plan warns; only rotating the value at its issuer
ends exposure. SRC without the key and DST with it: "already moved", exit 0 (resume after an interruption).
Nothing is decrypted in plan mode.

Apply (the user's own terminal only): plan again, 4-hex code on /dev/tty, backup of both files, SRC decrypted in
memory, `sops set --value-stdin` into DST (SKIP when DST holds an equal value), DST decrypted and compared by
hash, then unless --copy `sops unset` in SRC, and SRC's decrypted tree must equal the original without that leaf
(empty parent maps stay). Any mismatch restores the affected file and exits 5. Only "equal" or "different" and
key paths are printed, never a value, a hash or a length. The backup run is removed on success, kept on failure.

Exit: 0 done or nothing to do; 1 sops failure (sanitised); 2 usage; 3 no /dev/tty or no terminal; 4 refused or
not confirmed; 5 verification failed (file restored); 6 tool missing; 130/143 signal.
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
NAME = "move-secret"


@dataclasses.dataclass
class Plan:
	lines: list[str]
	code: int
	data: dict
	cfg: Path | None = None
	src: Path | None = None
	dst: Path | None = None
	src_rel: str = ""
	dst_rel: str = ""
	src_c: str = ""
	dst_c: str = ""
	skp: tuple = ()
	dkp: tuple = ()
	done: bool = False  # already moved

	def emit(self, json_mode: bool) -> int:
		if json_mode:
			print(json.dumps({"schema": 1, **self.data, "messages": self.lines, "exit": self.code}, ensure_ascii=False))
		else:
			print("\n".join(self.lines))
		return self.code


class _Parser(argparse.ArgumentParser):
	def parse_args(self, args=None, namespace=None):
		ns = super().parse_args(args, namespace)
		ns.argv = list(sys.argv[1:] if args is None else args)
		return ns


def build_parser(plan_only: bool) -> argparse.ArgumentParser:
	ap = _Parser(prog="sops-move-secret.py", description="Plan or apply moving a secret between sops files.")
	ap.add_argument("src", metavar="SRC")
	ap.add_argument("keypath", metavar="KEYPATH")
	ap.add_argument("dst", metavar="DST")
	ap.add_argument("dst_keypath", metavar="DST_KEYPATH", nargs="?")
	for f in ("--copy", "--replace", "--accept-weaker", "--accept-new-recipients", "--accept-weak-file", "--json"):
		ap.add_argument(f, action="store_true")
	ap.add_argument("--config")
	ap.add_argument("--records", metavar="FILE")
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
		hits = [r.short() for r in recips if r.short() in L.load_plain_keys(pk)]
		if not hits:
			return False
		cl = Path(records) if records else L.find_marker_file(repo, "<!-- sops-clearance:begin -->")
		today = datetime.date.today()
		cleared = bool(cl) and any(f == rel and k == kp_str and d == today for f, k, d in L.load_clearances(cl))
	except (OSError, UnicodeDecodeError):
		raise L.Refused("record file unreadable", L.EXIT_USAGE) from None
	lines.append(f"plain-key gate: DST has recipient(s) on disk in plain form: {', '.join(hits)}")
	if cleared:
		lines.append(f"  clearance row for {rel} {kp_str} dated today: found")
		return False
	lines.append(f"  no clearance row for ({rel}, {kp_str}) dated {today}; ask the user per secret (references/clearance-protocol.md)")
	return True


def _load(p: Path, what: str) -> L.SopsDoc:
	if not p.is_file():
		raise L.Refused(f"{what} file not found", L.EXIT_USAGE)
	try:
		return L.parse_sops_file(p)
	except L.UnsupportedInput as e:
		raise L.Refused(f"{what} is not a readable sops file: {e.reason}", L.EXIT_USAGE) from None


def _label(v: L.Verdict) -> str:
	return ("symmetric" if v.tier is None else v.tier.label()) + (" + auth-dependent" if v.auth_dependent and v.tier is not None else "")


def plan(ns) -> Plan:
	if ns.test_sops_bin:
		L.sops_path(ns.test_sops_bin)
		L.TEST_SOPS_BIN = ns.test_sops_bin
	src, dst = Path(ns.src).resolve(), Path(ns.dst).resolve()
	if src == dst or (dst.exists() and src.exists() and os.path.samefile(src, dst)):
		raise L.Refused("SRC and DST are the same file; moving inside one file is not supported", L.EXIT_USAGE)
	repo = L.repo_root(Path(ns.config).resolve().parent if ns.config else src.parent)
	cfg = Path(ns.config).resolve() if ns.config else repo / ".sops.yaml"
	srel, drel = os.path.relpath(src, repo), os.path.relpath(dst, repo)
	sc, dc = os.path.relpath(src, cfg.parent), os.path.relpath(dst, cfg.parent)
	if sc.startswith("..") or dc.startswith(".."):
		raise L.Refused("a file is outside the config directory", L.EXIT_USAGE)
	skp = L.parse_keypath(ns.keypath)
	dkp = L.parse_keypath(ns.dst_keypath or ns.keypath)
	skps, dkps = L.format_keypath(skp), L.format_keypath(dkp)
	sd, dd = _load(src, "SRC"), _load(dst, "DST")
	sv = L.sops_version()
	lines = [f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else 'version unknown'}" + ("   TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	         f"{'Copy' if ns.copy else 'Move'} {srel} {skps} -> {drel} {dkps}"]
	data: dict = {"src": srel, "src_key": skps, "dst": drel, "dst_key": dkps, "copy": ns.copy}
	has_s, has_d = sd.has(skp), dd.has(dkp)
	n = len(dkp)
	if any(lf.path[:n] == dkp and len(lf.path) > n or dkp[: len(lf.path)] == lf.path and len(lf.path) < n for lf in dd.leaves):
		raise L.Refused("DST key path collides with an existing map or leaf", L.EXIT_USAGE)
	if not has_s and has_d and not ns.copy:
		lines.append("Already moved: SRC lacks the key and DST has it. Nothing to do.")
		data.update(already_moved=True, overrides=[], refused=[], apply_command="")
		return Plan(lines, L.EXIT_OK, data, cfg, src, dst, srel, drel, sc, dc, skp, dkp, True)
	if not has_s:
		raise L.Refused("SRC has no such key path", L.EXIT_USAGE)
	if any(lf.path[: len(skp)] == skp and len(lf.path) > len(skp) for lf in sd.leaves):
		raise L.Refused("SRC key path is a map, not a single value", L.EXIT_USAGE)
	ovr, refuse = [], []
	sv_, dv_ = L.verdict(sd.meta.groups, sd.meta.threshold), L.verdict(dd.meta.groups, dd.meta.threshold)
	s_state, s_exp = L.file_key_state(repo, srel, "WORKTREE")
	d_state, d_exp = L.file_key_state(repo, drel, "WORKTREE")
	lines.append(f"SRC verdict: {_label(sv_)}; data key {s_state.value}, {'exposed' if s_exp else 'not exposed'}")
	lines.append(f"DST verdict: {_label(dv_)}; data key {d_state.value}, {'exposed' if d_exp else 'not exposed'}")
	if has_d:
		lines.append("DST already has the key path: apply compares in memory; equal -> SKIP the write (resume), different -> "
		             + ("replaced (--replace)" if ns.replace else "refused, unless --replace"))
		if ns.replace:
			ovr.append("OVERRIDE by request: --replace")
	readers = L.new_readers(sd.meta, dd.meta)
	if readers:
		lines.append("New readers (recipients of DST that SRC lacks): " + ", ".join(r.short() for r in readers))
		if ns.accept_new_recipients:
			ovr.append("OVERRIDE by request: --accept-new-recipients")
		else:
			refuse.append("the move gives new recipients read access; override only on the user's explicit request")
	try:
		if plain_gate(repo, ns.records, drel, dkps, [r for g in dd.meta.groups for r in g.recipients], lines):
			refuse.append("plain-key gate on DST")
	except L.Refused as e:
		if e.code == L.EXIT_USAGE:
			raise
		refuse.append(str(e))
	if not sv_.comparable(dv_) or (dv_.tier is not None and sv_.tier is not None and dv_.tier < sv_.tier):
		if ns.accept_weaker:
			ovr.append("OVERRIDE by request: --accept-weaker")
		else:
			refuse.append("DST is weaker than SRC or not comparable (symmetric key service); override only on the user's explicit request")
	if not (dv_.is_pq() and not d_exp):
		if ns.accept_weak_file:
			ovr.append("OVERRIDE by request: --accept-weak-file")
		else:
			refuse.append("DST is not pq-hybrid with an unexposed data key; override only on the user's explicit request")
	if not (sv_.is_pq() and not s_exp):
		lines.append("warning: SRC is not pq-hybrid or its data key is exposed: the value stays readable in SRC's committed history; "
		             "rotate it at its issuer and add a ledger row")
	else:
		lines.append("note: git history of SRC keeps the old ciphertext; only a new value at the issuer ends exposure")
	lines += ovr + [f"Refused: {m}" for m in refuse]
	code = L.EXIT_REFUSED if refuse else L.EXIT_OK
	cmd = L.apply_command([SCRIPT, *[a for a in ns.argv if a != "--json"]])
	if not code:
		lines.append("Apply (user's own terminal window, never `!`): " + cmd)
	data.update(already_moved=False, src_verdict=_label(sv_), dst_verdict=_label(dv_), overrides=ovr, refused=refuse, apply_command="" if code else cmd)
	return Plan(lines, code, data, cfg, src, dst, srel, drel, sc, dc, skp, dkp)


def _restore(br: "L.BackupRun", p: Path) -> str:
	try:
		br.restore(p)
		return "restored"
	except (KeyError, L.SopsError, OSError):
		return "RESTORE FAILED"


def apply(ns, pl: Plan) -> int:
	if pl.code or pl.done:
		return pl.code
	assert pl.cfg and pl.src and pl.dst
	sig = L.install_signal_flag()
	cfg, cwd = pl.cfg, pl.cfg.parent
	br = L.BackupRun(NAME)
	br.save(pl.src)
	br.save(pl.dst)
	stage, rc, msg, outcome = "decrypt SRC", L.EXIT_OK, "", ""
	try:
		orig = L.decrypt_tree(pl.src_c, config=cfg, cwd=cwd)
		value = L.get_in(orig, pl.skp)
		stage = "write DST"
		dst_doc = L.parse_sops_file(pl.dst)
		if dst_doc.has(pl.dkp) and L.same_value(L.get_in(L.decrypt_tree(pl.dst_c, config=cfg, cwd=cwd), pl.dkp), value):
			outcome = "DST already holds an equal value: SKIP"
		elif dst_doc.has(pl.dkp) and not ns.replace:
			rc, msg = L.EXIT_REFUSED, "DST holds a different value; --replace only on the user's explicit request (nothing changed)"
		else:
			if sig():
				rc, msg = sig() or 0, "interrupted before any change"
			else:
				L.run_sops(["set", "--value-stdin", pl.dst_c, L.sops_index(pl.dkp)], config=cfg, cwd=cwd,
				           stdin=json.dumps(value, ensure_ascii=False).encode("utf-8"), mutating=True, backup_run=br)
				outcome = "written to DST"
		if not rc:
			stage = "verify DST"
			if not L.same_value(L.get_in(L.decrypt_tree(pl.dst_c, config=cfg, cwd=cwd), pl.dkp), value):
				rc, msg = L.EXIT_VERIFY, "the value in DST differs from SRC"
				msg += "; DST " + _restore(br, pl.dst)
		if not rc and not ns.copy:
			stage = "unset in SRC"
			L.run_sops(["unset", pl.src_c, L.sops_index(pl.skp)], config=cfg, cwd=cwd, mutating=True, backup_run=br)
			stage = "verify SRC"
			if L.parse_sops_file(pl.src).has(pl.skp):
				ok = False
			else:
				ok = L.same_value(L.decrypt_tree(pl.src_c, config=cfg, cwd=cwd), L.without_leaf(orig, pl.skp))
			if not ok:
				rc, msg = L.EXIT_VERIFY, "SRC after unset differs from the original without that key; SRC " + _restore(br, pl.src)
	except L.SopsError as e:
		rc, msg = e.rc, f"sops failed at '{stage}': " + ("; ".join(e.lines[:4]) or "no message")
		touched = [p for p, s in ((pl.dst, "write DST"), (pl.src, "unset in SRC")) if s == stage]
		msg += "".join(f"; {p.name} {_restore(br, p)}" for p in touched)
	except (L.UnsupportedInput, KeyError):
		rc, msg = L.EXIT_VERIFY, f"a file could not be read back at '{stage}'"
	if rc:
		print(f"{pl.src_rel} -> {pl.dst_rel}: {msg}", file=sys.stderr)
		print(br.keep(), file=sys.stderr)
		return rc
	br.commit_success()
	print(f"{pl.src_rel} {L.format_keypath(pl.skp)} -> {pl.dst_rel} {L.format_keypath(pl.dkp)}: {outcome}; DST verified: equal"
	      + ("; SRC kept (copy)" if ns.copy else "; SRC key removed, SRC verified"))
	print("Next: git add -N if new, commit, run the audit, ledger row for the moved secret.")
	return L.EXIT_OK


def main(argv: list[str] | None = None) -> int:
	ns = build_parser(False).parse_args(argv)
	if ns.apply:
		L.Reporter(ns.json, apply=True)
		os.close(L.tty_open())
	pl = plan(ns)
	if not ns.apply:
		return pl.emit(ns.json)
	pl.emit(ns.json)
	if pl.code or pl.done:
		return pl.code
	sv = L.sops_version()
	L.confirm_apply([f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else '?'}" + ("  TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	                 f"{'copy' if ns.copy else 'move'} {pl.src_rel} {L.format_keypath(pl.skp)} -> {pl.dst_rel} {L.format_keypath(pl.dkp)}"])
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
