#!/usr/bin/env python3
"""Scan eval files for SHAPES of identifiers that must not reach a public repository.

usage: shape-scan.py SKILLS_DIR [--drafts] [--words a,b,c]
       shape-scan.py --selftest

Scans every SKILLS_DIR/<skill>/evals/evals.json and every file below
SKILLS_DIR/<skill>/evals/files/ (recursively). With --drafts the layout is
SKILLS_DIR/<skill>/evals.json plus SKILLS_DIR/<skill>/files/.

It looks for shapes, not keywords, because identifiers evade a keyword search (rule
third-party-data.md): ticket patterns, mail addresses, IPv4 addresses, host names,
long ids, UUIDs, home paths, PR numbers, repository URLs, project-id-like names.
--words (or EVAL_EXTRA_WORDS) adds words that must not appear, for example the names
of work projects; keep that list out of the repository.

The scan prints how many files and lines it saw. A scan that saw nothing has found
nothing, and that is no result (rule filter-validation.md): 0 lines is exit 2.
Findings are candidates, not verdicts: read each one. Placeholders such as PROJ-123,
example.com and all-zero ids are expected and are listed too, except where a pattern
excludes them on purpose.

Exit codes: 0 no findings; 1 findings; 2 nothing scanned or wrong usage.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

# Each example is a string the pattern must match; --selftest checks all of them.
PATTERNS: dict[str, tuple[re.Pattern[str], str]] = {
    # matches: ABC-1234 (not PROJ-123, HTTP-503, UTF-8 and similar well-known prefixes)
    "ticket": (re.compile(r"\b(?!PROJ-)(?!UTF-)(?!ISO-)(?!SHA-)(?!CVE-)(?!HTTP-)[A-Z][A-Z0-9]{1,9}-\d{1,6}\b"), "ABC-1234"),
    "mail": (re.compile(r"[\w.+-]+@(?!example\.(?:com|org|net)\b)[\w-]+(?:\.[\w-]+)+"), "bob@corp.example"),
    "ipv4": (re.compile(r"\b(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)\d{1,3}(?:\.\d{1,3}){3}\b"), "10.1.2.3"),
    "home-path": (re.compile(r"/(?:Users|home)/(?!user\b)[A-Za-z0-9._-]+"), "/Users/jdoe/x"),
    "long-id": (re.compile(r"\b(?:[0-9a-f]{12,}|(?=[A-Za-z+/]*\d)(?=[A-Za-z0-9+/]*[A-Za-z])[A-Za-z0-9+/]{32,}={0,2})\b"), "3f2a9c8e1b7d4a6f"),
    "uuid": (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "3f2a9c8e-1b7d-4a6f-9c8e-1b7d4a6f9c8e"),
    "host": (re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|de|cloud|dev|internal|local|corp|lan|app)\b", re.I), "api.internal-corp.de"),
    "pr-number": (re.compile(r"(?:pull-requests?|pulls?|merge_requests|PR\s*#)\s*/?\d{2,6}\b", re.I), "PR #4821"),
    "slug-url": (re.compile(r"(?:bitbucket\.org|github\.com|gitlab\.com)/[\w.-]+/[\w.-]+", re.I), "bitbucket.org/acme/repo"),
    "gcp-project": (re.compile(r"\b[a-z][a-z0-9-]{4,28}-(?:prod|production|stage|staging|dev|test|int)\b"), "my-svc-prod"),
}
# Public services that may appear as hosts. Everything else with a TLD above is a finding.
ALLOW_HOSTS = {
    "example.com", "example.org", "example.net", "github.com", "readthedocs.io", "mermaid.js.org",
    "plantuml.com", "nixos.org", "spring.io", "gradle.org", "postgresql.org", "python.org",
    "wikipedia.org", "claude.ai", "anthropic.com", "mozilla.org", "w3.org", "json.org",
    "atlassian.com", "bitbucket.org", "grafana.app", "java.io", "java.net", "java.nio",
}


def scan_text(text: str, extra_words: list[str]) -> list[tuple[str, str]]:
    found = []
    for name, (rx, _) in PATTERNS.items():
        for m in rx.finditer(text):
            value = m.group(0)
            if name == "host" and any(value.lower().endswith(h) for h in ALLOW_HOSTS):
                continue
            found.append((name, value))
    for word in extra_words:
        if re.search(re.escape(word), text, re.I):
            found.append(("project-word", word))
    return found


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from strings(x)
    elif isinstance(obj, dict):
        for x in obj.values():
            yield from strings(x)


def eval_files(root: str, skill: str, drafts: bool) -> tuple[str, str]:
    base = os.path.join(root, skill) if drafts else os.path.join(root, skill, "evals")
    return os.path.join(base, "evals.json"), os.path.join(base, "files")


def scan(root: str, drafts: bool, extra_words: list[str]):
    pattern = os.path.join(root, "*", "evals.json") if drafts else os.path.join(root, "*", "evals", "evals.json")
    findings: list[tuple[str, str, str]] = []
    files_seen = lines_seen = 0
    for path in sorted(glob.glob(pattern)):
        skill = path.split(os.sep)[-2 if drafts else -3]
        json_path, files_dir = eval_files(root, skill, drafts)
        with open(json_path, encoding="utf-8") as fh:
            doc = json.load(fh)
        for ev in doc["evals"]:
            ev.pop("eval_name", None)  # a kebab-case label, not data
        texts = [("\n".join(strings(doc)), json_path)]
        for fp in sorted(glob.glob(os.path.join(files_dir, "**", "*"), recursive=True)):
            if os.path.isfile(fp):
                with open(fp, encoding="utf-8", errors="replace") as fh:
                    texts.append((fh.read(), fp))
        for text, _ in texts:
            files_seen += 1
            lines_seen += text.count("\n") + 1
            for name, value in scan_text(text, extra_words):
                findings.append((skill, name, value))
    return files_seen, lines_seen, findings


def selftest() -> bool:
    ok = True
    for name, (rx, example) in PATTERNS.items():
        hit = rx.search(example) is not None
        print(f"  {'ok  ' if hit else 'FAIL'} {name}: {example!r}")
        ok = ok and hit
    clean = scan_text("PROJ-123 alice@example.com /home/user/project service.example.com HTTP-503 127.0.0.1", [])
    print(f"  {'ok  ' if not clean else 'FAIL'} placeholders stay silent: {clean}")
    word = scan_text("a Zebrafish b", ["zebrafish"]) == [("project-word", "zebrafish")]
    print(f"  {'ok  ' if word else 'FAIL'} --words finds a word")
    return ok and not clean and word


def main(argv: list[str]) -> int:
    if argv == ["--selftest"]:
        return 0 if selftest() else 1
    drafts = "--drafts" in argv
    words = os.environ.get("EVAL_EXTRA_WORDS", "")
    args = []
    it = iter(argv)
    for a in it:
        if a == "--drafts":
            continue
        if a == "--words":
            words = next(it, "")
        else:
            args.append(a)
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    extra = [w for w in words.split(",") if w]
    files_seen, lines_seen, findings = scan(args[0], drafts, extra)
    print(f"{files_seen} files, {lines_seen} lines seen, {len(extra)} extra words, {len(findings)} findings")
    for skill, name, value in findings:
        print(f"  [{skill}] {name}: {value}")
    if not lines_seen:
        print("the scan saw 0 lines: that is no result", file=sys.stderr)
        return 2
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
