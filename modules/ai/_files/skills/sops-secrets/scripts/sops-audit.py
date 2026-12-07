#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""sops-audit.py: classify sops recipients, walk git history, check key hygiene. Never decrypts.

Usage:
  sops-audit.py [--repo DIR] [--config PATH] [--history] [--rev REV]... [--all] [--ledger FILE]
                [--records FILE] [--hygiene] [--key-path PATH]... [--no-gpg] [--json | --json-full] [FILE...]

What it reads: the plaintext sops metadata of the files (recipients, age headers, ENC strings, key
names), git history, and, with --hygiene, the first bytes of key files (see below). It starts no sops
process and no decryption. Output holds file names, key names, short recipient forms and verdicts,
never a value, a hash or a length of a value.

Verdict per file: pq-hybrid | interim | weak | unknown | symmetric, plus flags auth-dependent, mixed,
plaintext-leaves, drift (file differs from its creation rule), no-rule, data-key-exposed. The file is
as strong as its weakest recipient (key groups: element threshold-1 of the ascending group tiers). A
pq-hybrid file whose data key is still readable from an older public revision counts as weak.
Data-key state is taken from the working tree (equals HEAD on a clean tree).

--history scans refs (default: --remotes, --tags and HEAD; --all adds local refs; --rev replaces the
set) and lists every key that sat in a revision whose data key was readable with non-PQ recipients,
with the ledger status (marker <!-- sops-ledger:begin --> in a tracked Markdown file, or --ledger).
--hygiene reports where private keys of this machine live and whether they are plaintext. It reads
byte by byte only as far as the first bytes decide a known prefix and never stores the rest.

Exit: 0 every file and rule is pq-hybrid with no flag, data key not exposed, no plaintext leaf, no
drift (and with --hygiene no plaintext key); 1 findings, also zero files seen or an unparsed file;
2 usage; 6 git or sops missing where needed. --json prints a summary object, --json-full everything.
"""
import os
import sys

if not sys.flags.isolated:  # isolation guard (design 0.11): re-exec without PYTHON* variables
	os.execve(sys.executable, [sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]],
	          {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import argparse
import base64
import datetime
import stat
import subprocess
import time
from pathlib import Path

import sopslib as L

MAX_SOPS_BYTES = 5 * 1024 * 1024
LEDGER_MARK, RECORDS_MARK = "sops-ledger", "sops-plain-keys"


def label(v: L.Verdict, exposed: bool) -> str:
	if v.tier is None:
		return "symmetric"
	if v.is_pq() and exposed:
		return "weak"  # pq recipients, data key exposed: weak for every gate
	return v.tier.label()


def tracked_candidates(repo: Path) -> list[str]:
	if L.git_available(repo):
		out = L._git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard", check=False).decode("utf-8", "replace")
		return sorted({p for p in out.split("\0") if p and L.detect_format(p)})
	found = []
	for root, dirs, names in os.walk(repo):
		dirs[:] = [d for d in dirs if d not in (".git", "node_modules")]
		found += [os.path.relpath(os.path.join(root, n), repo) for n in names if L.detect_format(n)]
	return sorted(found)


def audit_file(repo: Path, rel: str, rules, cfgdir: Path, keyring) -> dict | None:
	"""None when the file is not a sops file; otherwise a result dict (never values)."""
	p = repo / rel
	try:
		if p.stat().st_size > MAX_SOPS_BYTES:
			return None
		text = p.read_bytes().decode("utf-8")
	except (OSError, UnicodeDecodeError):
		return None
	fmt = L.detect_format(rel)
	if not L.looks_like_sops(text, fmt):
		return None
	r: dict = {"file": rel, "flags": [], "notes": []}
	try:
		doc = L.parse_sops_text(text, fmt, keyring)
	except L.UnsupportedInput as e:
		r.update(tier="unparsed", ok=False, notes=[f"unparsed: {e.reason}"])
		r["flags"].append("unparsed")
		return r
	v = L.verdict(doc.meta.groups, doc.meta.threshold)
	state, exposed = L.file_key_state(repo, rel, "WORKTREE", keyring)
	r.update(tier=label(v, exposed), data_key=state.value, data_key_exposed=exposed, leaves=len(doc.leaves), version=doc.meta.version,
	         recipients=[{"short": x.short(), "kind": x.kind, "tier": x.tier.label() if x.tier is not None else None, "detail": x.detail}
	                     for g in doc.meta.groups for x in g.recipients],
	         weakest=[x.short() for x in v.weakest], notes=list(v.notes), key_paths=doc.keypaths(), threshold=doc.meta.threshold,
	         groups=len(doc.meta.groups))
	r["file_tier"] = "symmetric" if v.tier is None else v.tier.label()
	if v.auth_dependent:
		r["flags"].append("auth-dependent")
	if v.mixed:
		r["flags"].append("mixed")
	if doc.plaintext_paths():
		r["flags"].append("plaintext-leaves")
		r["plaintext_leaves"] = len(doc.plaintext_paths())
	if doc.meta.selective:
		r["notes"].append("selective encryption in use: plaintext leaves not judged")
	if exposed:
		r["flags"].append("data-key-exposed")
	if state == L.KeyState.NO_HISTORY:
		r["notes"].append("no git history for this file: gated on recipients only")
	if rules is not None:
		try:
			rule = L.match_rule(rules, os.path.relpath(p, cfgdir).replace(os.sep, "/"))
		except L.UnsupportedInput as e:
			rule = None
			r["notes"].append(f"rules unusable: {e.reason}")
		if rule is None:
			r["flags"].append("no-rule")
		else:
			add, rem = L.diff_recipients(rule.groups, doc.meta.groups)
			if add or rem:
				r["flags"].append("drift")
				r["drift"] = {"missing_in_file": [x.short() for x in add], "extra_in_file": [x.short() for x in rem]}
	r["ok"] = v.is_pq() and not exposed and not r["flags"]
	return r


# ---------------------------------------------------------------- history
def default_revs(ns) -> tuple[list[str], str]:
	if ns.rev:
		return list(ns.rev), "revisions given with --rev: " + ", ".join(ns.rev)
	if ns.all:
		return ["--all"], "all refs (--all)"
	return ["--remotes", "--tags", "HEAD"], "HEAD, all remote-tracking refs and all tags"


def ref_names(repo: Path, revs: list[str]) -> list[str]:
	pats = []
	if "--all" in revs:
		pats = ["refs/"]
	else:
		pats = (["refs/remotes"] if "--remotes" in revs else []) + (["refs/tags"] if "--tags" in revs else [])
	out = L._git(repo, "for-each-ref", "--format=%(refname:short)", *pats, check=False).decode().split() if pats else []
	return out


def commit_dates(repo: Path, shas: list[str]) -> dict[str, str]:
	out: dict[str, str] = {}
	for i in range(0, len(shas), 200):
		raw = L._git(repo, "show", "-s", "--format=%H %cs", *shas[i : i + 200], check=False).decode()
		out.update(dict(ln.split(" ", 1) for ln in raw.splitlines() if " " in ln))
	return out


def history_paths(repo: Path, revs: list[str], current: list[str]) -> list[str]:
	raw = L._git(repo, "log", "-z", "--format=", "--name-only", "-E", r'-G^[[:space:]]*"?sops"?[[:space:]]*:', *revs, "--", check=False)
	names = {p for p in raw.decode("utf-8", "replace").split("\0") if p.strip() and L.detect_format(p)}
	return sorted(names | set(current))


def resolve_commit(repo: Path, c: str) -> str | None:
	out = L._git(repo, "rev-parse", "-q", "--verify", f"{c}^{{commit}}", check=False).decode().strip()
	return out or None


def run_history(ns, repo: Path, current: list[str], keyring, ledger_rows, rep: L.Reporter) -> dict:
	revs, scope = default_revs(ns)
	names = ref_names(repo, revs)
	rep.line(f"History scope: {scope} ({len(names)} named refs{': ' + ', '.join(names[:8]) + (' ...' if len(names) > 8 else '') if names else ''})")
	paths, cache, last = history_paths(repo, revs, current), {}, time.monotonic()
	exposed_keys: dict[tuple[str, str], dict] = {}
	per_path, skipped = [], 0
	for i, rel in enumerate(paths, 1):
		if time.monotonic() - last >= 1:
			last = time.monotonic()
			print(f"history: {i}/{len(paths)} paths", file=sys.stderr)
		chain = L.history_for(repo, rel, revs, keyring, cache)
		if chain and all(c.doc is None and c.note.startswith("unparsed: no sops metadata") for c in chain if not c.absent):
			skipped += 1
			continue
		info = {"file": rel, "revisions": len([c for c in chain if not c.absent]), "non_pq": 0, "exposed": 0, "unparsed": 0}
		tip = next((c for c in reversed(chain) if not c.absent), None)
		head_keys = {L.format_keypath(lf.path) for lf in tip.doc.leaves if lf.encrypted} if tip and tip.doc else set()
		for c in chain:
			if c.absent:
				continue
			if c.doc is None:
				info["unparsed"] += 1
				continue
			if c.verdict and not c.verdict.is_pq():
				info["non_pq"] += 1
			if not c.exposed:
				continue
			info["exposed"] += 1
			for lf in c.doc.leaves:
				if lf.encrypted:
					k = L.format_keypath(lf.path)
					e = exposed_keys.setdefault((rel, k), {"file": rel, "key": k, "first": c.sha, "last": c.sha, "in_head": k in head_keys})
					e["last"] = c.sha
		per_path.append(info)
	dates = commit_dates(repo, sorted({e[w] for e in exposed_keys.values() for w in ("first", "last")}))
	rows_by = {(r.file, r.key_path): r for r in ledger_rows}
	rotated = open_ = 0
	memo: dict = {}
	for (rel, k), e in sorted(exposed_keys.items()):
		e["first"], e["last"] = f"{e['first'][:7]} {dates.get(e['first'], '?')}", f"{e['last'][:7]} {dates.get(e['last'], '?')}"
		row = rows_by.get((rel, k))
		e["ledger"] = "open"
		if row:
			sha = resolve_commit(repo, row.commit)
			if not sha:
				e["ledger"] = f"open (ledger commit {row.commit[:12]} not found)"
			else:
				if (rel, sha) not in memo:
					ch = L.history_for(repo, rel, [sha], keyring, cache)
					memo[(rel, sha)] = bool(ch) and not ch[-1].absent and not ch[-1].exposed
				e["ledger"] = f"rotated in {sha[:7]}" if memo[(rel, sha)] else f"open (ledger commit {sha[:7]}: data key still exposed there)"
		if e["ledger"].startswith("rotated"):
			rotated += 1
		else:
			open_ += 1
	rep.line(f"History: {len(per_path)} sops paths ever committed ({skipped} other yaml/json skipped); "
	         f"{sum(1 for p in per_path if p['exposed'])} with exposed revisions")
	for p in per_path:
		rep.line(f"  {p['file']}: {p['revisions']} revisions, {p['non_pq']} with non-PQ recipients, {p['exposed']} with exposed data key"
		         + (f", {p['unparsed']} unparsed" if p["unparsed"] else ""))
	if not ledger_rows:
		rep.line("  no ledger rows found: every exposed key counts as open")
	rep.line(f"Exposed keys: {len(exposed_keys)} total, {open_} open, {rotated} rotated per ledger")
	for e in list(sorted(exposed_keys.values(), key=lambda x: (x["file"], x["key"])))[:200]:
		rep.line(f"  {e['file']} :: {e['key']}  first {e['first']}  last {e['last']}  in HEAD: {'yes' if e['in_head'] else 'no'}  [{e['ledger']}]")
	if len(exposed_keys) > 200:
		rep.line("  ... list cut at 200; use --json-full for all")
	return {"scope": scope, "refs": names, "paths": per_path, "exposed_total": len(exposed_keys), "exposed_open": open_,
	        "exposed_rotated": rotated, "exposed_keys": sorted(exposed_keys.values(), key=lambda x: (x["file"], x["key"]))}


# ---------------------------------------------------------------- hygiene
PREFIXES = {
	b"AGE-SECRET-KEY-1": "age-plain", b"AGE-SECRET-KEY-PQ-1": "age-pq-plain", b"AGE-PLUGIN-": "age-plugin-handle",
	b"age-encryption.org/v1": "age-passphrase-wrapped", b"-----BEGIN AGE ENCRYPTED FILE-----": "age-passphrase-wrapped",
	b"-----BEGIN OPENSSH PRIVATE KEY-----": "openssh", b"-----BEGIN PGP PRIVATE KEY BLOCK-----": "pgp-armored",
	b"-----BEGIN RSA PRIVATE KEY-----": "pem", b"-----BEGIN PRIVATE KEY-----": "pem", b"-----BEGIN EC PRIVATE KEY-----": "pem",
	b"-----BEGIN ENCRYPTED PRIVATE KEY-----": "pem",
}
PLAIN_CLASSES = {"age-plain", "age-pq-plain", "openssh-plain", "pem"}


def classify_key_file(path: str) -> str:
	"""Class of a key file from its first deciding bytes only; the rest is never stored (design L11)."""
	try:
		f = open(path, "rb", buffering=0)
	except OSError:
		return "unreadable"
	with f:
		try:
			cands, pos = list(PREFIXES), 0
			while True:
				b = f.read(1)
				if not b:
					return "unknown"
				if pos == 0 and b in (b"\n", b"\r"):
					continue
				if pos == 0 and b == b"#":  # comment line: consume to the newline, keep nothing
					while (c := f.read(1)) not in (b"\n", b""):
						pass
					continue
				cands = [c for c in cands if len(c) > pos and c[pos:pos + 1] == b]
				pos += 1
				if not cands:
					return "unknown"
				done = [c for c in cands if len(c) == pos]
				if done and len(cands) == 1:
					cls = PREFIXES[done[0]]
					return _openssh_class(f) if cls == "openssh" else cls
		except OSError:
			return "unreadable"


def _openssh_class(f) -> str:
	"""Read the base64 body up to 52 characters (magic, cipher name, kdf name): no key bytes."""
	while (c := f.read(1)) not in (b"\n", b""):
		pass
	chars = bytearray()
	while len(chars) < 52:
		c = f.read(1)
		if not c:
			return "unknown"
		if c not in (b"\n", b"\r"):
			chars += c
	try:
		raw = base64.b64decode(bytes(chars), validate=True)
	except ValueError:
		return "unknown"
	if not raw.startswith(b"openssh-key-v1\0") or len(raw) < 19:
		return "unknown"
	n = int.from_bytes(raw[15:19], "big")
	return "openssh-plain" if raw[19:19 + n] == b"none" else "openssh-encrypted" if len(raw) >= 19 + n else "unknown"


def expand_key_path(raw: str) -> str:
	"""Expand a leading "~" and $VAR / ${VAR} (a quoted or script-given path is not expanded by the shell), then make it absolute."""
	return os.path.abspath(os.path.expandvars(os.path.expanduser(os.path.expandvars(raw))))


def hygiene(ns, rep: L.Reporter) -> dict:
	home = Path.home()
	xdg = os.environ.get("XDG_CONFIG_HOME")
	cands = {str(home / ".ssh/id_ed25519"): "default (sops tries it)", str(home / ".ssh/id_rsa"): "default (sops tries it)",
	         str(Path(xdg) / "sops/age/keys.txt" if xdg else home / ".config/sops/age/keys.txt"): "default age key file",
	         str(home / "Library/Application Support/sops/age/keys.txt"): "default age key file (macOS)"}
	for env in ("SOPS_AGE_KEY_FILE", "SOPS_AGE_SSH_PRIVATE_KEY_FILE"):
		if os.environ.get(env):
			cands[expand_key_path(os.environ[env])] = f"${env}"
	for k in ns.key_path:
		cands[expand_key_path(k)] = f"--key-path {k}" + (" (expanded)" if expand_key_path(k) != os.path.abspath(k) else "")
	rep.line("Key hygiene (first bytes only; nothing stored, nothing printed from inside a key file):")
	entries, plain = [], 0
	for path, why in cands.items():
		try:
			st = os.lstat(path)
		except FileNotFoundError:
			entries.append({"path": path, "why": why, "exists": False})
			continue
		except OSError:
			entries.append({"path": path, "why": why, "exists": True, "class": "unreadable"})
			continue
		cls = "symlink-target-" + classify_key_file(path) if stat.S_ISLNK(st.st_mode) else classify_key_file(path)
		e = {"path": path, "why": why, "exists": True, "mode": oct(stat.S_IMODE(st.st_mode)), "owned_by_me": st.st_uid == os.getuid(), "class": cls}
		e["plaintext"] = cls.replace("symlink-target-", "") in PLAIN_CLASSES
		plain += e["plaintext"]
		entries.append(e)
	for e in entries:
		if not e["exists"]:
			rep.line(f"  absent       {e['path']}  ({e['why']}; checked as this exact path, HOME={Path.home()})")
		else:
			rep.line(f"  {e['class']:<22} {e.get('mode', '?')} {'' if e.get('owned_by_me', True) else '(not mine) '}{e['path']}  ({e['why']})"
			         + ("  <- PLAINTEXT KEY ON DISK" if e.get("plaintext") else ""))
	envs = {v: ("set" if os.environ.get(v) else "unset") for v in ("SOPS_AGE_KEY", "SOPS_AGE_KEY_CMD", "SOPS_AGE_SSH_PRIVATE_KEY_CMD")}
	rep.line("  environment: " + ", ".join(f"{k} {v}" for k, v in envs.items()))
	rep.line(f"  plaintext keys found: {plain} (pem files may be encrypted; check by hand)")
	return {"files": entries, "env": envs, "plaintext_keys": plain}


def build_parser() -> argparse.ArgumentParser:
	ap = argparse.ArgumentParser(prog="sops-audit.py", description="Audit sops recipients, history and key hygiene without decrypting.")
	ap.add_argument("files", nargs="*", metavar="FILE")
	ap.add_argument("--repo")
	ap.add_argument("--config")
	ap.add_argument("--history", action="store_true")
	ap.add_argument("--rev", action="append", default=[])
	ap.add_argument("--all", action="store_true")
	ap.add_argument("--ledger")
	ap.add_argument("--records")
	ap.add_argument("--hygiene", action="store_true")
	ap.add_argument("--key-path", action="append", default=[])
	ap.add_argument("--no-gpg", action="store_true")
	g = ap.add_mutually_exclusive_group()
	g.add_argument("--json", action="store_true")
	g.add_argument("--json-full", action="store_true")
	return ap


def main(argv: list[str] | None = None) -> int:
	ns = build_parser().parse_args(argv)
	rep = L.Reporter(ns.json or ns.json_full)
	repo = L.repo_root(ns.repo or os.getcwd())
	cfg = Path(ns.config).resolve() if ns.config else repo / ".sops.yaml"
	keyring = L.GpgKeyring(not ns.no_gpg)
	tools = L.tool_report()
	rep.line(f"Tools: sops {tools['sops']['version'] or 'missing'} (PQ recipients: {'yes' if tools['sops']['supports_pq'] else 'NO'}); "
	         f"age {tools['age']['version'] or ('found' if tools['age']['found'] else 'missing')}; tagpq plugin {'found' if tools['age-plugin-tagpq']['found'] else 'missing'}")
	for w in tools["warnings"]:
		rep.warn(w)
	findings = 0
	rules = None
	if cfg.exists():
		try:
			rules = L.load_sops_config(cfg, keyring)
		except L.UnsupportedInput as e:
			rep.line(f"Config {cfg.name}: unparsed ({e.reason}) - finding")
			findings += 1
	else:
		rep.line(f"Config {cfg.name}: not found; rule checks skipped")
	rule_out = []
	if rules:
		rep.line(f"Rules in {cfg.name}: {len(rules)}")
		for r in rules:
			v = L.verdict(r.groups, r.threshold)
			t = "symmetric" if v.tier is None else v.tier.label()
			flags = (["mixed"] if v.mixed else []) + (["auth-dependent"] if v.auth_dependent else [])
			ok = v.is_pq() and not flags
			findings += not ok
			rule_out.append({"index": r.index, "path_regex": r.path_regex, "tier": t, "flags": flags, "weakest": [x.short() for x in v.weakest]})
			rep.line(f"  #{r.index} {r.path_regex or '(any)'}  {t}{' [' + ','.join(flags) + ']' if flags else ''}"
			         + (f"  weakest: {', '.join(x.short() for x in v.weakest[:4])}" if not ok and v.weakest else ""))
	cands = [os.path.relpath(Path(f).resolve(), repo) for f in ns.files] if ns.files else tracked_candidates(repo)
	results, other = [], 0
	for rel in cands:
		r = audit_file(repo, rel, rules, cfg.parent, keyring)
		if r is None:
			other += 1
		else:
			results.append(r)
	rep.line(f"Files: {len(results)} sops files seen ({other} other yaml/json files skipped)")
	if not results:
		rep.line("0 sops files seen: this is a failure, not a clean result (check --repo and the working directory)")
		findings += 1
	counts: dict[str, int] = {}
	for r in results:
		counts[r["tier"]] = counts.get(r["tier"], 0) + 1
		findings += not r["ok"]
		fl = f" [{','.join(r['flags'])}]" if r["flags"] else ""
		rep.line(f"  {r['file']}  {r['tier']}{fl}" + (f"  data key {r.get('data_key')}" if "data_key" in r else ""))
		if not r["ok"]:
			for note in r["notes"][:3]:
				rep.line(f"      note: {note}")
			if r.get("weakest"):
				rep.line(f"      weakest: {', '.join(r['weakest'][:4])}")
			if r.get("drift"):
				rep.line(f"      drift: missing in file {r['drift']['missing_in_file']}, extra in file {r['drift']['extra_in_file']}")
	rep.line("Summary: " + ", ".join(f"{n} {t}" for t, n in sorted(counts.items())))
	data: dict = {"tools": tools, "rules": rule_out, "counts": counts, "files_seen": len(results)}
	if ns.history:
		if not L.git_available(repo):
			rep.line("--history needs a git repository and git")
			return rep.finish(L.EXIT_TOOL)
		lp = Path(ns.ledger) if ns.ledger else L.find_marker_file(repo, f"<!-- {LEDGER_MARK}:begin -->")
		ledger_rows = L.load_ledger(lp) if lp else []
		rec = Path(ns.records) if ns.records else L.find_marker_file(repo, f"<!-- {RECORDS_MARK}:begin -->")
		rep.line(f"Records: ledger {'found' if lp else 'none'}, plain-key record {'found' if rec else 'none'}")
		h = run_history(ns, repo, [r["file"] for r in results], keyring, ledger_rows, rep)
		data["history"] = h
		findings += h["exposed_open"] > 0
	if ns.hygiene:
		hy = hygiene(ns, rep)
		data["hygiene"] = hy
		findings += hy["plaintext_keys"] > 0
	code = L.EXIT_FINDINGS if findings else L.EXIT_OK
	rep.line("Result: " + ("clean" if not findings else f"{findings} finding(s); exit 1"))
	if ns.json_full:
		rep.set("files", results)
		for k, v in data.items():
			rep.set(k, v)
	elif ns.json:
		hist = data.get("history")
		rep.set("tools", tools)
		rep.set("counts", counts)
		rep.set("files_seen", len(results))
		rep.set("rules", len(rule_out))
		if hist:
			rep.set("exposed_total", hist["exposed_total"])
			rep.set("exposed_open", hist["exposed_open"])
		if "hygiene" in data:
			rep.set("plaintext_keys", data["hygiene"]["plaintext_keys"])
		rep.messages.clear()  # a summary object carries no file or key names
	return rep.finish(code)


if __name__ == "__main__":
	try:
		sys.exit(main())
	except L.Refused as e:
		print(f"refused: {e}", file=sys.stderr)
		sys.exit(e.code)
	except L.SopsError as e:
		print(type(e).__name__, file=sys.stderr)
		sys.exit(e.rc)
	except Exception as e:  # never print exception text: it could carry data
		print(type(e).__name__, file=sys.stderr)
		sys.exit(1)
