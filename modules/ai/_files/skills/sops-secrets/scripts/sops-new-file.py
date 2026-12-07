#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-new-file.py: plan or apply creating a new, empty sops file from the matching creation rule.

Usage:
  sops-new-file.py PATH [--config PATH] [--format yaml|json] [--accept-weak-file] [--apply] [--json]

Plan (no --apply; agents run it only through sops-plan.py): PATH must be absent, end in .yaml, .yml or .json,
and match a creation rule of the config. The rule's verdict must be pq-hybrid, else exit 4 unless
--accept-weak-file (only on the user's explicit request). A probe encrypts `{}` with sops (no decryption, no
file written) so a missing plugin on PATH shows up now. Nothing is decrypted.

Apply (the user's own terminal only): runs the plan again, shows a 4-hex code on /dev/tty (type it back), removes
leftovers `.<NAME>.tmp.*` of this exact target (counted as CLEANUP), encrypts `{}` under umask 077 into a temp
file in the target directory, parses it, checks its recipients equal the rule's (else deletes the temp file,
exit 5), and publishes it with a no-clobber link (exit 4 if the target appeared meanwhile). The file is empty:
add secrets with sops-add-secret.py. Rerun after an interruption is safe.

Exit: 0 done; 1 sops failure (sanitised); 2 usage; 3 no /dev/tty or no terminal; 4 refused or not confirmed;
5 verification failed; 6 tool missing; 130/143 signal.
"""
import os
import sys

if not sys.flags.isolated:  # isolation guard (design 0.11)
	os.execve(sys.executable, [sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]],
	          {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import argparse
import dataclasses
import glob
import json
from pathlib import Path

import sopslib as L

SCRIPT = os.path.abspath(__file__)
NAME = "new-file"


@dataclasses.dataclass
class Plan:
	lines: list[str]
	code: int
	data: dict
	rel: str = ""
	crel: str = ""
	cfg: Path | None = None
	path: Path | None = None
	fmt: str = "yaml"
	rule: L.CreationRule | None = None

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
	ap = _Parser(prog="sops-new-file.py", description="Plan or apply creating a new empty sops file.")
	ap.add_argument("path", metavar="PATH")
	ap.add_argument("--config")
	ap.add_argument("--format", choices=("yaml", "json"))
	ap.add_argument("--accept-weak-file", action="store_true")
	ap.add_argument("--json", action="store_true")
	ap.add_argument("--test-sops-bin", help=argparse.SUPPRESS)
	if not plan_only:
		ap.add_argument("--apply", action="store_true")
	return ap


def _encrypt_empty(pl_cfg: Path, crel: str) -> str:
	"""`{}` encrypted by sops for the rule that matches crel; stdout only, nothing written by sops."""
	out = L.run_sops(["encrypt", "--filename-override", crel], config=pl_cfg, cwd=pl_cfg.parent, stdin=b"{}\n", capture_stdout=True)
	try:
		return out.decode("utf-8")
	except UnicodeDecodeError:
		raise L.SopsError("sops output is not UTF-8", L.EXIT_VERIFY) from None


def _groups(doc_or_rule_groups) -> list[list[str]]:
	return sorted(sorted(r.ident for r in g.recipients) for g in doc_or_rule_groups)


def plan(ns) -> Plan:
	if ns.test_sops_bin:
		L.sops_path(ns.test_sops_bin)
		L.TEST_SOPS_BIN = ns.test_sops_bin
	path = Path(os.path.abspath(ns.path))
	path = path.parent.resolve() / path.name
	if not path.parent.is_dir():
		raise L.Refused("target directory does not exist", L.EXIT_USAGE)
	if os.path.lexists(path):
		raise L.Refused("target already exists; this script never overwrites", L.EXIT_REFUSED)
	fmt = L.detect_format(path.name)
	if fmt is None:
		raise L.Refused("the name must end in .yaml, .yml or .json", L.EXIT_USAGE)
	if ns.format and ns.format != fmt:
		raise L.Refused("--format does not match the file extension", L.EXIT_USAGE)
	repo = L.repo_root(Path(ns.config).resolve().parent if ns.config else path.parent)
	cfg = Path(ns.config).resolve() if ns.config else repo / ".sops.yaml"
	rel, crel = os.path.relpath(path, repo), os.path.relpath(path, cfg.parent).replace(os.sep, "/")
	if crel.startswith(".."):
		raise L.Refused("target is outside the config directory", L.EXIT_USAGE)
	try:
		rule = L.match_rule(L.load_sops_config(cfg), crel)
	except (L.UnsupportedInput, OSError) as e:
		raise L.Refused(f"cannot use {cfg.name}: {getattr(e, 'reason', 'unreadable')}", L.EXIT_USAGE) from None
	if rule is None:
		raise L.Refused("no creation rule matches this path", L.EXIT_USAGE)
	sv = L.sops_version()
	lines = [f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else 'version unknown'}" + ("   TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	         f"New file {rel} ({fmt}), creation rule #{rule.index}"]
	v = L.verdict(rule.groups, rule.threshold)
	label = "symmetric (auth-dependent)" if v.tier is None else v.tier.label()
	lines.append(f"Rule verdict: {label}")
	lines += [f"  note: {n}" for n in v.notes] + [f"  weakest: {r.short()} ({r.detail})" for r in v.weakest if not v.is_pq()]
	lines += [f"  recipient {r.short()}: {r.detail}" for g in rule.groups for r in g.recipients]
	ovr, refuse = [], []
	if not v.is_pq():
		if ns.accept_weak_file:
			ovr.append("OVERRIDE by request: --accept-weak-file")
		else:
			refuse.append("the rule is not pq-hybrid; a new file would be readable by harvest-now-decrypt-later. "
			              "Fix the rule, or override only on the user's explicit request")
	if sv and sv < L.MIN_SOPS and any(r.kind == "age-pq" for g in rule.groups for r in g.recipients):
		refuse.append("sops is older than 3.12.1 and cannot write age1pq1 recipients")
	if not refuse:
		try:  # probe: proves the plugin is on PATH and sops accepts every recipient
			doc = L.parse_sops_text(_encrypt_empty(cfg, crel), fmt)
			if _groups(doc.meta.groups) != _groups(rule.groups):
				refuse.append("probe: the recipients sops wrote differ from the rule")
			else:
				lines.append("probe ok: sops encrypts an empty document for the rule's recipients")
		except L.SopsError as e:
			refuse.append("probe failed: " + ("; ".join(e.lines[:3]) or "no message"))
		except L.UnsupportedInput:
			refuse.append("probe output not readable")
	lines += ovr + [f"Refused: {m}" for m in refuse]
	code = L.EXIT_REFUSED if refuse else L.EXIT_OK
	cmd = L.apply_command([SCRIPT, *[a for a in ns.argv if a != "--json"]])
	if not code:
		lines.append("Apply (user's own terminal window, never `!`): " + cmd)
	data = {"file": rel, "rule": rule.index, "verdict": label, "overrides": ovr, "refused": refuse, "apply_command": "" if code else cmd}
	return Plan(lines, code, data, rel, crel, cfg, path, fmt, rule)


def apply(ns, pl: Plan) -> int:
	if pl.code:
		return pl.code
	assert pl.cfg and pl.path and pl.rule
	sig = L.install_signal_flag()
	old = os.umask(0o077)
	tmp = pl.path.with_name(f".{pl.path.name}.tmp.{os.getpid()}")
	try:
		cleaned = 0
		for f in glob.glob(os.path.join(glob.escape(str(pl.path.parent)), f".{glob.escape(pl.path.name)}.tmp.*")):
			if os.path.isfile(f) and not os.path.islink(f):
				os.unlink(f)
				cleaned += 1
		if sig():
			return sig()
		try:
			text = _encrypt_empty(pl.cfg, pl.crel)
			fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
			with os.fdopen(fd, "w", encoding="utf-8") as f:
				f.write(text)
				f.flush()
				os.fsync(f.fileno())
			doc = L.parse_sops_text(tmp.read_text(encoding="utf-8"), pl.fmt)
		except L.SopsError as e:
			print("sops failed: " + ("; ".join(e.lines[:4]) or "no message"), file=sys.stderr)
			return e.rc
		except (L.UnsupportedInput, OSError):
			print("the new file could not be written or read back", file=sys.stderr)
			return L.EXIT_VERIFY
		if _groups(doc.meta.groups) != _groups(pl.rule.groups) or doc.meta.threshold != pl.rule.threshold or not doc.meta.mac_enc:
			print("verification failed: recipients, threshold or MAC of the new file differ from the rule; temp file removed", file=sys.stderr)
			return L.EXIT_VERIFY
		try:
			os.link(tmp, pl.path)  # no clobber
		except FileExistsError:
			print("refused: the target appeared meanwhile; nothing overwritten", file=sys.stderr)
			return L.EXIT_REFUSED
		print(f"{pl.rel}: created, 0 secrets, recipients equal the rule ({cleaned} leftover temp file(s) cleaned). "
		      "Next: git add -N, then sops-add-secret.py for each value.")
		return L.EXIT_OK
	finally:
		os.umask(old)
		try:
			os.unlink(tmp)
		except OSError:
			pass


def main(argv: list[str] | None = None) -> int:
	ns = build_parser(False).parse_args(argv)
	if ns.apply:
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
	                 f"create the new empty sops file {pl.rel}"])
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
