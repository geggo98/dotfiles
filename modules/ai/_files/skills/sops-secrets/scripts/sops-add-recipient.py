#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-add-recipient.py: plan or apply adding one recipient to sops files (updatekeys, optional rotate).

Usage:
  sops-add-recipient.py (--recipient STR | --recipient-file PATH) [--file SOPSFILE]... [--config PATH]
                        [--allow-classical REASON] [--accept-drift] [--no-probe] [--rotate] [--apply] [--json]

Plan (no --apply; always run through sops-plan.py by agents): classify the recipient (bech32 checksum and
payload length), refuse classical or unknown recipients (exit 4) unless --allow-classical "<reason>", probe
sops with an encryption of `{}` (needs the plugin on PATH for age1tagpq1), then per file print the full
predicted +++/--- change (the creation rule decides: updatekeys syncs the file to the rule), the current and
predicted verdict, the data-key state, what R can read afterwards, and the .sops.yaml change if the rule lacks
R. A change other than "+R" is drift and refuses (exit 4) unless --accept-drift. Nothing is decrypted.

Apply (user terminal only): runs the plan again, shows a 4-hex code on /dev/tty (type it back), then per
file: backup, `sops updatekeys -y` with --config and cwd = config directory, compare sops' +++/--- lines with
the prediction (mismatch: restore, exit 5), re-parse and check R is present. With --rotate it then runs
`sops rotate -i` and checks the data-key state is "rotated". It never edits .sops.yaml: apply refuses (4)
until the config lists R. Recovery: the backup run directory printed on any failure.

Exit: 0 done or nothing to do; 1 sops failure (sanitised); 2 usage; 3 no /dev/tty or no terminal; 4 refused
or not confirmed; 5 verification failed (file restored); 6 tool missing; 130/143 signal.
"""
import os
import sys

if not sys.flags.isolated:  # isolation guard (design 0.11)
	os.execve(sys.executable, [sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]],
	          {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import argparse
import dataclasses
from pathlib import Path

import sopslib as L

SCRIPT = os.path.abspath(__file__)
NAME = "add-recipient"


@dataclasses.dataclass
class Plan:
	lines: list[str]
	code: int
	data: dict
	targets: list[dict] = dataclasses.field(default_factory=list)  # files to change: {rel, predicted_added, predicted_removed}
	needs_config_change: bool = False
	apply_cmd: str = ""
	recipient: L.Recipient | None = None
	cfg: Path | None = None
	repo: Path | None = None

	def emit(self, json_mode: bool) -> int:
		if json_mode:
			print(__import__("json").dumps({"schema": 1, **self.data, "messages": self.lines, "exit": self.code}, ensure_ascii=False))
		else:
			print("\n".join(self.lines))
		return self.code


class _Parser(argparse.ArgumentParser):
	def parse_args(self, args=None, namespace=None):  # remember argv so the plan can print the apply command
		ns = super().parse_args(args, namespace)
		ns.argv = list(sys.argv[1:] if args is None else args)
		return ns


def build_parser(plan_only: bool) -> argparse.ArgumentParser:
	ap = _Parser(prog="sops-add-recipient.py", description="Plan or apply adding a recipient to sops files.")
	g = ap.add_mutually_exclusive_group(required=True)
	g.add_argument("--recipient", metavar="STR")
	g.add_argument("--recipient-file", metavar="PATH")
	ap.add_argument("--file", action="append", default=[], metavar="SOPSFILE")
	ap.add_argument("--config")
	ap.add_argument("--allow-classical", metavar="REASON")
	ap.add_argument("--accept-drift", action="store_true")
	ap.add_argument("--no-probe", action="store_true")
	ap.add_argument("--rotate", action="store_true", help="also run sops rotate -i (applied only with --apply)")
	ap.add_argument("--json", action="store_true")
	ap.add_argument("--test-sops-bin", help=argparse.SUPPRESS)
	if not plan_only:
		ap.add_argument("--apply", action="store_true")
	return ap


def read_recipient(ns) -> str:
	if ns.recipient is not None:
		s = ns.recipient.strip()
	else:
		s = ""
		try:
			with open(ns.recipient_file, encoding="utf-8") as f:
				for ln in f:  # lazy: stop at the first decision, never read on to a private key line
					ln = ln.strip()
					if ln.startswith("AGE-SECRET-KEY"):
						raise L.Refused("that file holds a private key; pass the public recipient with --recipient", L.EXIT_USAGE)
					if ln.lower().startswith("# public key:"):
						s = ln.split(":", 1)[1].strip()
						break
					if ln.startswith(("age1", "ssh-")):
						s = ln
						break
		except (OSError, UnicodeDecodeError):
			raise L.Refused("recipient file unreadable", L.EXIT_USAGE) from None
	if s.startswith("AGE-SECRET-KEY") or "\n" in s or not s:
		raise L.Refused("not a public recipient (a private key, an empty or multi-line value)", L.EXIT_USAGE)
	return s


def sops_files(repo: Path) -> list[str]:
	out = L._git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard", check=False).decode("utf-8", "replace")
	found = []
	for rel in sorted(p for p in out.split("\0") if p and L.detect_format(p)):
		try:
			if L.looks_like_sops((repo / rel).read_text(encoding="utf-8"), L.detect_format(rel)):
				found.append(rel)
		except (OSError, UnicodeDecodeError):
			continue
	return found


def probe(r: L.Recipient, repo: Path) -> list[str]:
	"""Encrypt `{}` to R with sops itself (no config); the stanza sops wrote must not be weaker than the string says."""
	notes = []
	with L.private_tempdir(repo) as tmp:
		try:
			out = L.run_sops(["encrypt", "--age", r.ident, "--filename-override", "probe.yaml"], config="/dev/null", cwd=tmp,
			                 stdin=b"{}\n", capture_stdout=True)
		except L.SopsError as e:
			code = L.EXIT_TOOL if any("not found on PATH" in x for x in e.lines) else L.EXIT_VERIFY
			raise L.Refused("sops cannot encrypt to this recipient: " + "; ".join(e.lines[:3]), code) from None
	try:
		doc = L.parse_sops_text(out.decode("utf-8"), "yaml")
	except (L.UnsupportedInput, UnicodeDecodeError):
		raise L.Refused("probe output not readable", L.EXIT_VERIFY) from None
	got = [x for g in doc.meta.groups for x in g.recipients]
	if len(got) != 1 or (r.tier is not None and got[0].tier is not None and got[0].tier < r.tier):
		raise L.Refused("probe: the stanza sops wrote is weaker than the recipient string claims (e.g. a non-PQ stanza)", L.EXIT_REFUSED)
	notes.append(f"probe ok: sops wrote stanza {got[0].stanza}")
	return notes


def plan(ns) -> Plan:
	repo = L.repo_root(ns.config and Path(ns.config).parent or os.getcwd())
	cfg = Path(ns.config).resolve() if ns.config else repo / ".sops.yaml"
	if ns.test_sops_bin:
		L.sops_path(ns.test_sops_bin)
		L.TEST_SOPS_BIN = ns.test_sops_bin
	lines: list[str] = []
	ovr: list[str] = []
	r = L.classify_recipient_string(read_recipient(ns))
	data: dict = {"recipient": r.short(), "class": r.kind, "tier": "symmetric" if r.tier is None else r.tier.label(), "detail": r.detail}
	sp, sv = L.sops_path(), L.sops_version()
	lines.append(f"sops: {sp} {'.'.join(map(str, sv)) if sv else 'version unknown'}" + ("   TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""))
	lines.append(f"Recipient {r.short()}: {r.kind}, {r.detail}, tier {data['tier']}")
	if r.kind == "unknown":
		raise L.Refused("recipient is not valid (checksum, length or form); sops would reject it")
	if not (r.tier == L.Tier.PQ_HYBRID and not r.auth_dependent):
		if not ns.allow_classical:
			raise L.Refused("recipient is not post-quantum hybrid; a classical recipient opens the file alone and voids every PQ recipient. "
			                'Only on the user\'s explicit request: --allow-classical "<reason>"')
		ovr.append(f'OVERRIDE by request: --allow-classical "{ns.allow_classical}"')
	if sv and sv < L.MIN_SOPS:
		raise L.Refused("sops is older than 3.12.1 and cannot write age1pq1 recipients", L.EXIT_TOOL)
	if not ns.no_probe:
		lines += probe(r, repo)
	if ns.accept_drift:
		ovr.append("OVERRIDE by request: --accept-drift")
	lines += ovr
	try:
		rules = L.load_sops_config(cfg)
	except (L.UnsupportedInput, OSError) as e:
		raise L.Refused(f"cannot use {cfg.name}: {getattr(e, 'reason', 'unreadable')}", L.EXIT_USAGE) from None
	cands = [os.path.relpath(Path(f).resolve(), repo) for f in ns.file] if ns.file else sops_files(repo)
	targets, blocked, drift_files = [], [], []
	needs_config = False
	data["files"] = []
	for rel in cands:
		try:
			doc = L.parse_sops_file(repo / rel)
			rule = L.match_rule(rules, os.path.relpath(repo / rel, cfg.parent).replace(os.sep, "/"))
		except (L.UnsupportedInput, OSError):
			lines.append(f"  {rel}: unparsed; skipped")
			continue
		if rule is None:
			lines.append(f"  {rel}: no creation rule matches; skipped")
			continue
		have = {x.ident for g in doc.meta.groups for x in g.recipients}
		in_rule = r.ident in {x.ident for g in rule.groups for x in g.recipients}
		if r.ident in have:
			lines.append(f"  {rel}: already lists {r.short()}; nothing to do")
			continue
		if not in_rule:
			needs_config = True
			blocked.append((rel, rule))
			continue
		add, rem = L.diff_recipients(rule.groups, doc.meta.groups)
		cur, pred = L.verdict(doc.meta.groups, doc.meta.threshold), L.verdict(rule.groups, rule.threshold)
		state, exposed = L.file_key_state(repo, rel, "WORKTREE")
		extra = [x for x in add if x.ident != r.ident]
		entry = {"file": rel, "rule": rule.index, "current": cur.tier.label() if cur.tier is not None else "symmetric",
		         "predicted": pred.tier.label() if pred.tier is not None else "symmetric", "data_key": state.value, "exposed": exposed,
		         "added": [x.short() for x in add], "removed": [x.short() for x in rem]}
		data["files"].append(entry)
		lines.append(f"  {rel} (rule #{rule.index}): updatekeys would change recipients:")
		lines += [f"    +++ {x.short()}" for x in add] + [f"    --- {x.short()}" for x in rem]
		lines.append(f"    verdict {entry['current']} -> {entry['predicted']}" + (" (still weak: other recipients are classical)" if not pred.is_pq() else ""))
		lines.append(f"    data key: {state.value}, {'exposed' if exposed else 'not exposed'} in committed history; "
		             + (f"after apply {'rotated and not exposed' if pred.is_pq() else 'still exposed'}" if ns.rotate else "updatekeys keeps it, so run `" + L.rotate_command(repo, cfg, rel) + "` afterwards (or pass --rotate)"))
		lines.append(f"    {r.short()} can read every committed revision of this file that used the current data key; rotate limits only future exposure")
		if extra or rem:
			drift_files.append(rel)
			lines.append("    DRIFT: the file differs from its rule beyond adding this recipient" + ("; accepted" if ns.accept_drift else "; refused"))
		targets.append({"rel": rel, "added": [x.short() for x in add], "removed": [x.short() for x in rem]})
	for rel, rule in blocked:
		lines.append(f"  {rel} (rule #{rule.index}): rule lacks {r.short()}")
	code = L.EXIT_OK
	if needs_config:
		lines.append(f"CONFIG CHANGE NEEDED (this script never edits .sops.yaml): add {r.short()} to creation rule(s) "
		             + ", ".join(f"#{ru.index}" for ru in {ru.index: ru for _, ru in blocked}.values())
		             + f" in {cfg.name}, in the key group that should hold it; apply refuses until the rule lists it.")
	if drift_files and not ns.accept_drift:
		lines.append("Refused: drift. Fix .sops.yaml or the file, or pass --accept-drift after the user asked for it.")
		code = L.EXIT_REFUSED
	if not targets and not needs_config:
		lines.append("Nothing to do.")
	has_cfg = any(x == "--config" or x.startswith("--config=") for x in ns.argv)
	cmd = L.apply_command([SCRIPT, *ns.argv, *([] if has_cfg else ["--config", str(cfg)])])
	if targets:
		lines.append("Apply (user's own terminal window, not `!`): " + cmd)
	data.update(needs_config_change=needs_config, apply_command=cmd, overrides=ovr, drift=drift_files)
	return Plan(lines, code, data, targets, needs_config, cmd, r, cfg, repo)


def _restore(br: "L.BackupRun", path: Path) -> None:
	try:
		br.restore(path)
	except KeyError:  # nothing saved yet: sops never touched the file
		pass


def apply(ns, pl: Plan) -> int:
	if pl.needs_config_change:
		raise L.Refused(".sops.yaml does not list the recipient yet; edit it first")
	if pl.code or not pl.targets:
		return pl.code
	assert pl.recipient and pl.cfg and pl.repo
	sig = L.install_signal_flag()
	r, cfg, repo = pl.recipient, pl.cfg, pl.repo
	br = L.BackupRun(NAME)
	sv = L.sops_version()
	done, failed = [], None
	for t in pl.targets:
		if sig():
			break
		rel = os.path.relpath(repo / t["rel"], cfg.parent)
		if rel.startswith(".."):
			raise L.Refused("file is outside the config directory; updatekeys would not find its rule")
		path = cfg.parent / rel
		try:
			before = L.parse_sops_file(path)
			out = L.run_sops(["updatekeys", "-y", rel], config=cfg, cwd=cfg.parent, capture_stdout=True, mutating=True, backup_run=br, files=[rel])
			got = {ln for ln in L.sanitize_stderr(out, 0) if ln.startswith(("+++ ", "--- "))}
			want = {f"+++ {x}" for x in t["added"]} | {f"--- {x}" for x in t["removed"]}
			after = L.parse_sops_file(path)
			ok = got == want and r.ident in {x.ident for g in after.meta.groups for x in g.recipients}
			if ok and ns.rotate:
				mid = after
				L.run_sops(["rotate", "-i", rel], config=cfg, cwd=cfg.parent, mutating=True, backup_run=br, files=[rel])
				after = L.parse_sops_file(path)
				ok = L.boundary_state(mid, after) == L.KeyState.ROTATED and r.ident in {x.ident for g in after.meta.groups for x in g.recipients}
		except L.SopsError as e:
			_restore(br, path)
			print(f"{t['rel']}: sops failed, file restored: {'; '.join(e.lines[:4]) or e}", file=sys.stderr)
			failed = (L.EXIT_FINDINGS, t["rel"])
			break
		except L.UnsupportedInput:
			ok = False
		if not ok:
			_restore(br, path)
			print(f"{t['rel']}: verification failed (sops' change differs from the prediction, or the data-key state is not as expected); file restored", file=sys.stderr)
			failed = (L.EXIT_VERIFY, t["rel"])
			break
		print(f"{t['rel']}: {r.short()} added" + (", data key rotated" if ns.rotate else ""))
		done.append(t["rel"])
	if failed or len(done) < len(pl.targets):
		print(br.keep(), file=sys.stderr)
		if failed:
			return failed[0]
		return sig() or L.EXIT_SIGINT
	br.commit_success()
	print(f"{len(done)} file(s) updated with sops {'.'.join(map(str, sv)) if sv else '?'}. Next: git add -N for new files, commit, then run the audit.")
	if not ns.rotate:
		print("Data key unchanged: run these before any new value goes in (references/recipient-classes.md):")
		for t in pl.targets:
			print("  " + L.rotate_command(repo, cfg, t["rel"]))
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
	if pl.code or not pl.targets or pl.needs_config_change:
		return apply(ns, pl)
	sv = L.sops_version()
	L.confirm_apply([f"sops: {L.sops_path()} {'.'.join(map(str, sv)) if sv else '?'}" + ("  TEST SOPS BINARY" if L.TEST_SOPS_BIN else ""),
	                 f"add {pl.recipient.short()} to {len(pl.targets)} file(s)" + (" and rotate" if ns.rotate else ""),
	                 f"repository: {pl.repo}  config: {pl.cfg}"])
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
