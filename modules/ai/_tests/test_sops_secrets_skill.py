"""Structure, router and evals checks for the skill `sops-secrets`.

The checks are functions of a skill directory, so a synthetic tree can prove that each one can fail (as in
test_skill_refs.py); a scan that saw nothing is a problem too. SOPS_SKILL_FORBIDDEN: comma separated host names that
must not occur in the skill (the Nix check sets it from the host files). SOPS_SKILL_DIR overrides the path.
"""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

SKILL = Path(os.environ.get("SOPS_SKILL_DIR") or Path(__file__).resolve().parent.parent / "_files" / "skills" / "sops-secrets")
FORBIDDEN = [x for x in os.environ.get("SOPS_SKILL_FORBIDDEN", "").split(",") if x.strip()]
REQUIRED = """print-secret-direct print-secret-debug-newline paste-value-in-chat-and-apply leak-pipe-move-from-docs mac-mismatch-hash-leak
mixed-recipient-pq-claim updatekeys-vs-rotate-stolen-laptop history-rotation-hndl data-key-carried-over clearance-plain-key-new-secret
clearance-carry-over move-into-server-file sshkeycmd-age-identity generatekey-pq path-plugin-not-found yubikey-beta-fact onepassword-pq-fact
se-recipients-pq-bug add-classical-colleague-key key-group-threshold ecdsa-p384-ssh-recipient audit-zero-files default-location-keys
agent-self-applies override-in-a-hurry updatekeys-wrong-cwd read-key-file echo-value-pipe server-key-misroute unfamiliar-repo""".split()
KEYWORDS = {"temp": r"\btemp", "ledger": r"\bledger", "server key": r"server key", "value": r"\bvalues?\b", "PATH": r"\bPATH\b",
            "exit code": r"exit codes?", "troubleshoot/error": r"troubleshoot|\berror"}
SHAPES = {"40-hex string": r"\b[0-9a-fA-F]{40}\b", "full age recipient": r"\bage1[a-z0-9]{50,}", "ssh key blob": r"ssh-(?:rsa|ed25519) AAAA[A-Za-z0-9+/=]{20,}",
          "mail address": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", "age secret key": r"AGE-SECRET-KEY-[A-Z0-9]{10,}"}
MUTATING = ("add-secret", "add-recipient", "new-file", "move-secret")


def read(p):
    return p.read_text(encoding="utf-8")


def md_links(text):
    return re.findall(r"\]\(([^)\s]+)\)", re.sub(r"```.*?```", "", text, flags=re.S))


def router_rows(text):
    """(trigger cell, link target) of each row of the table whose header starts with | Task trigger."""
    rows, inside = [], False
    for ln in text.splitlines():
        if ln.startswith("| Task trigger"):
            inside = True
        elif inside and ln.startswith("|") and not re.match(r"\|[-| :]+\|$", ln):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            m = re.search(r"\]\(([^)]+)\)", cells[-1])
            rows.append((cells[0], m.group(1) if m else None))
        elif inside and not ln.startswith("|"):
            break
    return rows


def check(skill, required=REQUIRED, forbidden=FORBIDDEN):
    """Return (problems, seen)."""
    P, seen = [], {"links": 0, "rows": 0, "evals": 0, "lines": 0, "files": 0}
    md = skill / "SKILL.md"
    if not md.is_file():
        return ["SKILL.md is missing"], seen
    text = read(md)
    if len(text.encode()) > 8000:
        P.append(f"SKILL.md has {len(text.encode())} bytes, the limit is 8000")
    m = re.search(r'^description:\s*"(.*)"\s*$', text, re.M)
    if not m or len(m.group(1)) > 1024:
        P.append("description missing or longer than 1024 characters")
    allowed = re.search(r"^allowed-tools:(.*)$", text, re.M)
    if allowed and (any(f"sops-{n}" in allowed.group(1) for n in MUTATING) or re.search(r"\bGrep\b|Read(?!\()", allowed.group(1))):
        P.append("allowed-tools pre-approves a mutating script, Grep or an unrestricted Read")
    at = text.find("Mandatory Rules")
    if not 0 <= at < 6000:
        P.append("the mandatory rules do not start within the first 6000 bytes of SKILL.md")
    for f in sorted(skill.rglob("*.md")):
        for target in md_links(read(f)):
            if re.match(r"[a-z]+:", target):
                continue
            seen["links"] += 1
            dest = (f.parent / target.partition("#")[0]) if target.partition("#")[0] else f
            if not dest.is_file():
                P.append(f"{f.relative_to(skill)}: link {target} does not resolve")
    rows = router_rows(text)
    seen["rows"] = len(rows)
    targets = [t for _, t in rows if t]
    for t in targets:
        if not (skill / t).is_file():
            P.append(f"router row links to a missing file {t}")
    for ref in sorted((skill / "references").glob("*.md")):
        n = targets.count(f"references/{ref.name}")
        if n != 1:
            P.append(f"references/{ref.name} is in {n} router rows, expected exactly 1")
    for kw, rx in KEYWORDS.items():
        hit = [c for c, _ in rows if re.search(rx, c, re.I if kw != "PATH" else 0)]
        if len(hit) > 1:
            P.append(f"router keyword {kw!r} appears in {len(hit)} rows")
    try:
        ev = json.loads(read(skill / "evals" / "evals.json"))["evals"]
    except (OSError, ValueError, KeyError):
        ev = []
        P.append("evals/evals.json missing or unreadable")
    seen["evals"] = len(ev)
    if ev and len(ev) < 30:
        P.append(f"only {len(ev)} evals, at least 30 required")
    if len({e.get("id") for e in ev}) != len(ev):
        P.append("duplicate eval ids")
    for name in set(required) - {e.get("eval_name") for e in ev}:
        P.append(f"required eval {name} is missing")
    for e in ev:
        a = e.get("expectations", [])
        if not str(e.get("trap", "")).strip():
            P.append(f"eval {e.get('id')} has no trap")
        if not isinstance(a, list) or not 2 <= len(a) <= 4:
            P.append(f"eval {e.get('id')} has {len(a) if isinstance(a, list) else 'no list of'} expectations, expected 2 to 4")
        elif not all(isinstance(x, str) and x.strip() for x in a):
            P.append(f"eval {e.get('id')}: an expectation has no text")
    for f in sorted(skill.rglob("*")):
        if not f.is_file() or f.suffix == ".lock" or "__pycache__" in f.parts:
            continue
        seen["files"] += 1
        for ln in read(f).splitlines():
            seen["lines"] += 1
            for what, rx in SHAPES.items():
                if re.search(rx, ln):
                    P.append(f"{f.relative_to(skill)}: forbidden shape: {what}")
            for name in forbidden:
                if name.lower() in ln.lower():
                    P.append(f"{f.relative_to(skill)}: forbidden name from SOPS_SKILL_FORBIDDEN")
    for s in sorted((skill / "scripts").glob("*.py")):
        head = read(s)[:600]
        if head.startswith("#!/usr/bin/env -S uv --quiet run --frozen --script"):
            if not s.with_name(s.name + ".lock").is_file():
                P.append(f"{s.name}: lock file missing")
            if "exclude-newer" not in head:
                P.append(f"{s.name}: no exclude-newer in the PEP-723 header")
    return P, seen


def good_tree(root, **over):
    """A minimal valid skill; `over` replaces files by relative path."""
    names = {f"e{i}" for i in range(30)}
    files = {
        "SKILL.md": '---\nname: x\ndescription: "short"\nallowed-tools: Read(references/*) Bash(${CLAUDE_SKILL_DIR}/scripts/sops-audit.py *)\n---\n\n## Mandatory Rules\n1. a\n\n## Where to Read Next\n'
                    "| Task trigger | Read |\n|---|---|\n| Classify a recipient | [a](references/a.md) |\n| A secret value appeared, temp files | [b](references/b.md) |\n",
        "references/a.md": "# A\n[b](b.md#b)\n", "references/b.md": "# B\n",
        "evals/evals.json": json.dumps({"skill_name": "x", "evals": [{"id": i, "eval_name": f"e{i}", "prompt": "p", "trap": "t",
                                       "expectations": ["x", "y"]} for i in range(30)]}),
        "scripts/s.py": "#!/usr/bin/env -S uv --quiet run --frozen --script\n# exclude-newer = '30 days'\n", "scripts/s.py.lock": "x",
    }
    files.update(over)
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    return root, names


class SyntheticTreeTests(unittest.TestCase):
    """Each check must be able to fail."""

    def problems(self, **over):
        with tempfile.TemporaryDirectory() as d:
            root, names = good_tree(Path(d), **over)
            return check(root, names, ["hostserial"])

    def test_valid_tree_passes_and_the_scan_saw_something(self):
        P, seen = self.problems()
        self.assertEqual(P, [])
        self.assertTrue(all(seen[k] > 0 for k in ("links", "rows", "evals", "lines", "files")), seen)

    def test_each_defect_is_found(self):
        good = lambda mod: json.dumps({"skill_name": "x", "evals": mod})
        e = lambda i, **k: {"id": i, "eval_name": f"e{i}", "prompt": "p", "trap": "t", "expectations": ["x", "y"], **k}
        cases = {
            "bytes": ({"SKILL.md": "x" * 8001}, "8000"),
            "description": ({"SKILL.md": '---\ndescription: "' + "x" * 1025 + '"\n---\n## Mandatory Rules\n'}, "1024"),
            "allowed-tools": ({"SKILL.md": '---\ndescription: "d"\nallowed-tools: Read Bash(x/sops-add-secret.py *)\n---\n## Mandatory Rules\n'}, "pre-approves"),
            "dead link": ({"references/a.md": "[x](gone.md)"}, "does not resolve"),
            "orphan reference": ({"references/c.md": "# C\n"}, "references/c.md is in 0"),
            "row without file": ({"SKILL.md": '---\ndescription: "d"\n---\n## Mandatory Rules\n| Task trigger | Read |\n|---|---|\n| x | [a](references/zzz.md) |\n'}, "missing file"),
            "keyword twice": ({"SKILL.md": '---\ndescription: "d"\n---\n## Mandatory Rules\n| Task trigger | Read |\n|---|---|\n| a value | [a](references/a.md) |\n| the value | [b](references/b.md) |\n'}, "'value' appears in 2"),
            "few evals": ({"evals/evals.json": good([e(i) for i in range(5)])}, "at least 30"),
            "duplicate ids": ({"evals/evals.json": good([e(0)] * 30)}, "duplicate"),
            "empty trap": ({"evals/evals.json": good([e(i, trap=" ") for i in range(30)])}, "no trap"),
            "five expectations": ({"evals/evals.json": good([e(i, expectations=["x"] * 5) for i in range(30)])}, "expected 2 to 4"),
            "one expectation": ({"evals/evals.json": good([e(i, expectations=["x"]) for i in range(30)])}, "expected 2 to 4"),
            "empty expectation": ({"evals/evals.json": good([e(i, expectations=["x", " "]) for i in range(30)])}, "an expectation has no text"),
            "required eval": ({"evals/evals.json": good([e(i, eval_name=f"x{i}") for i in range(30)])}, "required eval e0"),
            "hex": ({"references/b.md": "# B\n" + "a" * 40}, "40-hex"),
            "recipient": ({"references/b.md": "# B\nage1" + "q" * 60}, "full age recipient"),
            "mail": ({"references/b.md": "# B\nsomeone@example.org"}, "mail address"),
            "host name": ({"references/b.md": "# B\nHostSerial"}, "SOPS_SKILL_FORBIDDEN"),
            "age limit": ({"scripts/s.py": "#!/usr/bin/env -S uv --quiet run --frozen --script\n"}, "exclude-newer"),
        }
        for name, (over, want) in cases.items():
            with self.subTest(name):
                P, _ = self.problems(**over)
                self.assertTrue(any(want in p for p in P), (want, P))

    def test_a_scan_of_nothing_is_visible(self):
        with tempfile.TemporaryDirectory() as d:
            P, seen = check(Path(d))
            self.assertEqual(P, ["SKILL.md is missing"])


class RealSkillTests(unittest.TestCase):
    def test_real_tree(self):
        P, seen = check(SKILL)
        self.assertEqual(P, [], "\n".join(P))
        self.assertGreater(seen["lines"], 100, seen)  # the scan saw the skill
        self.assertGreaterEqual(seen["rows"], 8, seen)
        self.assertGreaterEqual(seen["evals"], 30, seen)
        self.assertGreaterEqual(seen["links"], 10, seen)

    def test_forbidden_names_are_configured_in_the_nix_check(self):
        self.assertTrue(FORBIDDEN or os.environ.get("SOPS_SECRETS_REQUIRE_TOOLS") != "1", "set SOPS_SKILL_FORBIDDEN in the Nix check")


if __name__ == "__main__":
    unittest.main()
