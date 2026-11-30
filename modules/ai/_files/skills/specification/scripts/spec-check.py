#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""Mechanical consistency checks for a specification directory (Markdown files and mock HTML).

usage: spec-check.py [--strict] DIR

Output: one line per finding, 'path:line: CODE message' (path relative to DIR), then a line
'scan: ...' with the count per item kind and a line 'result: ...'.
Exit codes: 0 clean (warnings allowed unless --strict), 1 findings, 2 the scan saw nothing it was
told to expect (no .md files; a file declared kind reference, flows or glossary that yielded zero
rules, flows or entries; invalid front matter) or a wrong call. The reasons for 2 go to stderr.

Finding codes (W = warning, an error only with --strict):
  BR-NOEX    a business rule BR-<n> with no table row or gherkin fence that names it
  FLOW-REF   a reference F-<n>/<step><letter> to a flow or extension that does not exist
  FLOW-END   an extension without exactly one valid ending after an arrow
  FLOW-STEP  an extension whose step number is not a step of its flow
  FLOW-NOEXT W: a flow with steps and no extension
  GLO-TAG    a glossary entry whose origin or visibility is not a valid value
  GLO-DUP    a term defined twice (case-insensitive)
  LEAK       an internal term in an audience user file or in the visible text of a mock
  LINK       a relative Markdown link whose target file does not exist
  MOCK-NET   a mock HTML file that reaches for the network
  MOCK-DRAFT a mock HTML file without DRAFT or ENTWURF in its title or visible text
  IMPL       W: an implementation word in an audience user file outside code fences
  OPEN       only with --strict: every item under 'Open questions' / 'Offene Fragen'

What it cannot find: whether a rule is exemplified well, whether a flow is complete, or a
synonym of an internal term. It checks file links, not anchors. Case of DRAFT / ENTWURF is
ignored. The conventions it parses are in the specification skill.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

ALLOWED = {
    "audience": {"user", "admin", "operations", "integration", "internal"},
    "kind": {"manual", "reference", "flows", "glossary", "quality", "appendix", "other"},
    "lang": {"en", "de"},
}
ORIGINS = {"general", "coined"}
VISIBILITIES = {"user", "internal"}


class Line(NamedTuple):
    no: int
    text: str
    in_fence: bool
    lang: str  # info string of the surrounding fence, lower case, "" outside


class Finding(NamedTuple):
    path: str
    line: int
    code: str
    message: str
    warning: bool = False


class Doc(NamedTuple):
    rel: str
    path: Path
    kind: str
    audience: str
    lines: list
    is_html: bool = False


# matches:  ---   or   ```gherkin   or   ~~~~
FENCE = re.compile(r"^ {0,3}(?P<mark>`{3,}|~{3,})\s*(?P<lang>[\w+-]*)")
# matches:  audience: user
FRONT_KEY = re.compile(r"^(?P<key>[A-Za-z_]+)\s*:\s*(?P<val>.*?)\s*$")
# matches:  - **BR-12** Orders above 50.00 ship free.
BR_DEF = re.compile(r"^ \s* (?:[-*]\s+)? \*\*BR-(?P<n>\d+)\*\*", re.X)
BR_ID = re.compile(r"(?<![\w-])BR-(?P<n>\d+)(?!\d)")
# matches:  ## F-03 Place an order
HEADING = re.compile(r"^ {0,3}(?P<hashes>\#{1,6})\s+(?P<text>.*?)\s*\#*\s*$")
FLOW_ID = re.compile(r"(?<![\w/-])F-(?P<n>\d+)(?![\w/])")
MSS_WORDS = re.compile(r"main\s+success\s+scenario|hauptablauf", re.I)
EXT_WORDS = re.compile(r"extensions|erweiterungen", re.I)
# matches:  3. The customer pays.
STEP = re.compile(r"^ {0,3}(?P<n>\d+)\.\s+\S")
# matches:  - **4a** Payment declined: show the form again → rejoin 3
EXTENSION = re.compile(
    r"""^ \s* [-*] \s+ \*\*(?P<step>\d+)(?P<letter>[a-z])\*\* \s* (?P<rest>.*) $""", re.X)
# matches (the text after one arrow):  rejoin 3   or   weiter bei 3   or   failure
ENDING = re.compile(
    r"""^ \s* (?: (?:rejoin|weiter\ bei) \s+ \d+ | success | Erfolg | failure | Abbruch ) \b""",
    re.X | re.I)
# matches:  see F-03/4a for the declined case
FLOW_REF = re.compile(r"(?<![\w/-])F-(?P<n>\d+)/(?P<step>\d+)(?P<letter>[a-z])(?![\w])")
# matches:  ## Open questions   or   ### 7. Offene Fragen
OPEN_HEADING = re.compile(r"^[\d.\s]*(?:open\s+questions|offene\s+fragen)\W*$", re.I)
# matches:  - Does a gift voucher count as a discount? [owner: product]
LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+(?P<item>\S.*)$")
OWNER = re.compile(r"\[\s*(?:owner|verantwortlich|eigentümer)\s*:\s*[^\]\s][^\]]*\]", re.I)
# matches:  see [the manual](manual.md#orders "title")
MD_LINK = re.compile(r"""\[[^\]]*\]\( \s* <?(?P<target>[^)\s>]+)>? (?:\s+"[^"]*")? \s* \)""", re.X)
INLINE_CODE = re.compile(r"`+[^`]*`+")
SCHEME = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")
# matches:  databases   Class   microservices
IMPL_CI = re.compile(r"(?<![\w-])(?:databases?|class(?:es)?|microservices?|endpoints?)(?![\w-])", re.I)
# matches:  REST   SQL   Kafka   (exact case: "rest" is an ordinary word)
IMPL_CS = re.compile(r"(?<![\w-])(?:REST|SQL|Kafka)(?![\w-])")
NET_PATTERNS = [
    # matches:  <img src="https://cdn.example/a.png">   <link href='//cdn.example/x.css'>
    ("src or href with a network address", re.compile(
        r"""\b(?:src|href) \s*=\s* ["']? \s* (?:https?:)?//""", re.I | re.X)),
    # matches:  background: url(http://example.org/a.png)
    ("url() with a network address", re.compile(
        r"""\burl\( \s* ["']? \s* (?:https?:)?//""", re.I | re.X)),
    # matches:  @import "theme.css";
    ("@import", re.compile(r"@import\b", re.I)),
    # matches:  <script src="app.js"></script>
    ("script src", re.compile(r"<script\b[^>]*\bsrc\s*=", re.I)),
]
COLUMNS = {
    "term": "term", "begriff": "term",
    "definition": "definition",
    "origin": "origin", "herkunft": "origin",
    "visibility": "visibility", "sichtbarkeit": "visibility",
    "context": "context", "kontext": "context",
    "user wording": "wording", "anwender-wortlaut": "wording",
}


def load_md(path: Path, rel: str, problems: list) -> Doc:
    raw = path.read_text(encoding="utf-8-sig").splitlines()
    meta = {"audience": "internal", "kind": "other", "lang": "en"}
    start = 0
    if raw and raw[0].strip() == "---":
        end = next((i for i in range(1, len(raw)) if raw[i].strip() == "---"), None)
        if end is None:
            problems.append(f"{rel}: front matter opens with --- and never closes")
            start = len(raw)
        else:
            for text in raw[1:end]:
                m = FRONT_KEY.match(text)
                if not m or m["key"] not in ALLOWED:
                    continue
                value = m["val"].strip("\"'").lower()
                if value in ALLOWED[m["key"]]:
                    meta[m["key"]] = value
                else:
                    problems.append(f"{rel}: front matter {m['key']}: '{m['val']}' is not one of "
                                    + "|".join(sorted(ALLOWED[m["key"]])))
            start = end + 1
    lines, fence = [], None
    for i in range(start, len(raw)):
        text = raw[i]
        m = FENCE.match(text)
        if fence is None:
            if m:
                fence = (m["mark"][0], len(m["mark"]), m["lang"].lower())
                lines.append(Line(i + 1, text, True, fence[2]))
            else:
                lines.append(Line(i + 1, text, False, ""))
        else:
            lines.append(Line(i + 1, text, True, fence[2]))
            if m and m["mark"][0] == fence[0] and len(m["mark"]) >= fence[1] \
                    and text.strip().strip(fence[0]) == "":
                fence = None
    return Doc(rel, path, meta["kind"], meta["audience"], lines)


def visible_lines(html: str) -> list:
    """Visible text of an HTML file, one entry per source line (tags, comments, script, style removed)."""
    def blank(m):
        return " " + "\n" * m.group(0).count("\n")
    s = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1\s*>", blank, html, flags=re.S | re.I)
    s = re.sub(r"<[^>]*>", blank, s, flags=re.S)
    return s.split("\n")


def split_row(text: str) -> list:
    s = text.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") else s
    return [c.strip() for c in s.split("|")]


def is_separator(text: str) -> bool:
    return text.lstrip().startswith("|") and all(re.fullmatch(r":?-+:?", c) for c in split_row(text))


def plain(cell: str) -> str:
    return cell.strip("*_` ").strip()


class Checker:
    def __init__(self, root: Path):
        self.root = root
        self.findings: list[Finding] = []
        self.problems: list[str] = []
        self.docs: list[Doc] = []
        self.htmls: list[tuple[str, str]] = []
        self.counts = dict.fromkeys(
            ["rules", "flows", "steps", "extensions", "terms", "links", "open"], 0)
        self.rules: dict[int, tuple[str, int]] = {}
        self.flows: dict[int, dict] = {}
        self.glossary: list[tuple[Doc, dict]] = []
        self.seen_net: set = set()

    def add(self, path, line, code, message, warning=False):
        self.findings.append(Finding(path, line, code, message, warning))

    # ---- loading ----
    def load(self):
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.root).as_posix()
            try:
                if path.suffix == ".md":
                    self.docs.append(load_md(path, rel, self.problems))
                elif path.suffix == ".html":
                    self.htmls.append((rel, path.read_text(encoding="utf-8-sig")))
            except (OSError, UnicodeDecodeError) as e:
                self.problems.append(f"{rel}: cannot read: {e}")
        if not self.docs:
            self.problems.append("no .md files found: nothing to check")

    # ---- business rules ----
    def check_rules(self):
        defs = {}  # id -> (rel, line)
        for doc in self.docs:
            found = 0
            for ln in doc.lines:
                m = BR_DEF.match(ln.text)
                if doc.kind == "reference" and not ln.in_fence and m:
                    defs.setdefault(int(m["n"]), (doc.rel, ln.no))
                    found += 1
            if doc.kind == "reference" and not found:
                self.problems.append(f"{doc.rel}: declared kind reference, but it defines no BR-<n> rule")
        exemplified = set()
        for doc in self.docs:
            for ln in doc.lines:
                if BR_DEF.match(ln.text) and not ln.in_fence:
                    continue
                table = not ln.in_fence and ln.text.lstrip().startswith("|")
                gherkin = ln.in_fence and ln.lang == "gherkin"
                if table or gherkin:
                    exemplified.update(int(m["n"]) for m in BR_ID.finditer(ln.text))
        self.counts["rules"] = len(defs)
        for n, (rel, no) in defs.items():
            if n not in exemplified:
                self.add(rel, no, "BR-NOEX", f"BR-{n} has no example: no table row or gherkin block names it")

    # ---- flows ----
    def check_flows(self):
        for doc in self.docs:
            flow = None
            level = 0
            section = None
            opened = set()
            for ln in doc.lines:
                if ln.in_fence:
                    continue
                h = HEADING.match(ln.text)
                if h:
                    depth, text = len(h["hashes"]), h["text"]
                    sec = "mss" if MSS_WORDS.search(text) else "ext" if EXT_WORDS.search(text) else None
                    fm = FLOW_ID.search(text)
                    if fm:
                        flow, level, section = int(fm["n"]), depth, sec
                        opened.add(flow)
                        self.flows.setdefault(flow, {"steps": set(), "exts": {}, "at": (doc.rel, ln.no)})
                    elif sec and flow is not None:
                        section = sec
                    elif flow is not None:
                        if depth <= level:
                            flow = None
                        section = None
                    continue
                if flow is None:
                    continue
                data = self.flows[flow]
                if section == "mss":
                    m = STEP.match(ln.text)
                    if m:
                        data["steps"].add(int(m["n"]))
                elif section == "ext":
                    m = EXTENSION.match(ln.text)
                    if m:
                        self.add_extension(doc, ln, flow, m)
            if doc.kind == "flows" and not opened:
                self.problems.append(f"{doc.rel}: declared kind flows, but it opens no flow (heading with F-<n>)")
        self.counts["flows"] = len(self.flows)
        self.counts["steps"] = sum(len(f["steps"]) for f in self.flows.values())
        self.counts["extensions"] = sum(len(f["exts"]) for f in self.flows.values())
        for n, data in self.flows.items():
            for (step, letter), (rel, no) in data["exts"].items():  # after the join: steps may sit in another file
                if step not in data["steps"]:
                    self.add(rel, no, "FLOW-STEP", f"extension {step}{letter}: {step} is not a step of F-{n:02d}")
            rel, no = data["at"]
            if data["steps"] and not data["exts"]:
                self.add(rel, no, "FLOW-NOEXT", f"F-{n:02d} has steps but no extension", True)
        for doc in self.docs:
            for ln in doc.lines:
                for m in FLOW_REF.finditer(ln.text):
                    n, key = int(m["n"]), (int(m["step"]), m["letter"])
                    if n not in self.flows or key not in self.flows[n]["exts"]:
                        self.add(doc.rel, ln.no, "FLOW-REF", f"{m[0]} does not exist")

    def add_extension(self, doc, ln, flow, m):
        data = self.flows[flow]
        step, letter = int(m["step"]), m["letter"]
        data["exts"].setdefault((step, letter), (doc.rel, ln.no))
        endings = sum(1 for part in m["rest"].split("→")[1:] if ENDING.match(part))
        if endings != 1:
            self.add(doc.rel, ln.no, "FLOW-END",
                     f"extension {step}{letter} has {endings} endings, needs exactly one "
                     "(rejoin <n>, success, failure, weiter bei <n>, Erfolg, Abbruch) after an arrow")

    # ---- glossary ----
    def check_glossary(self):
        defined: dict[str, tuple[str, int]] = {}
        for doc in self.docs:
            if doc.kind != "glossary":
                continue
            entries = 0
            lines = [ln for ln in doc.lines if not ln.in_fence]
            i = 0
            while i < len(lines) - 1:
                head, nxt = lines[i], lines[i + 1]
                cols = [COLUMNS.get(c.lower()) for c in split_row(head.text)]
                if head.text.lstrip().startswith("|") and is_separator(nxt.text) \
                        and "term" in cols and "definition" in cols:
                    j = i + 2
                    while j < len(lines) and lines[j].text.lstrip().startswith("|") \
                            and lines[j].no == lines[j - 1].no + 1:
                        cells = split_row(lines[j].text)
                        row = {c: plain(cells[k]) if k < len(cells) else "" for k, c in enumerate(cols) if c}
                        if row.get("term"):
                            entries += 1
                            self.glossary.append((doc, {**row, "line": lines[j].no}))
                        j += 1
                    i = j
                else:
                    i += 1
            if not entries:
                self.problems.append(f"{doc.rel}: declared kind glossary, but it holds no table with Term and Definition columns")
        self.counts["terms"] = len(self.glossary)
        for doc, row in self.glossary:
            origin, vis, no = row.get("origin", "").lower(), row.get("visibility", "").lower(), row["line"]
            if origin not in ORIGINS:
                self.add(doc.rel, no, "GLO-TAG", f"'{row['term']}': origin '{origin}' is not general or coined")
            if vis not in VISIBILITIES:
                self.add(doc.rel, no, "GLO-TAG", f"'{row['term']}': visibility '{vis}' is not user or internal")
            key = row["term"].lower()
            if key in defined:
                rel0, no0 = defined[key]
                self.add(doc.rel, no, "GLO-DUP", f"'{row['term']}' is already defined at {rel0}:{no0}")
            else:
                defined[key] = (doc.rel, no)

    def check_leaks(self):
        internal = {r["term"].lower(): (r["term"], r.get("wording", ""))
                    for _, r in self.glossary if r.get("visibility", "").lower() == "internal"}
        patterns = {k: re.compile(r"(?<!\w)" + re.escape(k) + r"(?!\w)", re.I) for k in internal}

        def scan(rel, no, text):
            for key, pat in patterns.items():
                if pat.search(text):
                    term, wording = internal[key]
                    hint = f"; the user sees '{wording}'" if wording else ""
                    self.add(rel, no, "LEAK", f"internal term '{term}' in user-visible text{hint}")
        for doc in self.docs:
            if doc.audience == "user" and doc.kind != "glossary":
                for ln in doc.lines:
                    scan(doc.rel, ln.no, ln.text)
        for rel, html in self.htmls:
            for no, text in enumerate(visible_lines(html), 1):
                scan(rel, no, text)

    # ---- links, implementation words, open questions ----
    def check_prose(self):
        for doc in self.docs:
            for ln in doc.lines:
                if ln.in_fence:
                    continue
                text = INLINE_CODE.sub(" ", ln.text)
                for m in MD_LINK.finditer(text):
                    self.counts["links"] += 1
                    target = m["target"]
                    if SCHEME.match(target) or target.startswith("#"):
                        continue
                    file_part = unquote(re.split(r"[#?]", target)[0])
                    base = self.root if file_part.startswith("/") else doc.path.parent
                    if not (base / file_part.lstrip("/")).exists():
                        self.add(doc.rel, ln.no, "LINK", f"link target '{file_part}' does not exist")
                if doc.audience == "user":
                    for pat in (IMPL_CI, IMPL_CS):
                        for m in pat.finditer(text):
                            self.add(doc.rel, ln.no, "IMPL",
                                     f"implementation word '{m[0]}' in a user text; describe what the user sees", True)

    def check_open(self, strict):
        for doc in self.docs:
            active = False
            for ln in doc.lines:
                if ln.in_fence:
                    continue
                h = HEADING.match(ln.text)
                if h:
                    active = bool(OPEN_HEADING.match(h["text"]))
                    continue
                m = LIST_ITEM.match(ln.text) if active else None
                if m:
                    self.counts["open"] += 1
                    if strict:
                        owner = "" if OWNER.search(m["item"]) else " (no owner in brackets)"
                        self.add(doc.rel, ln.no, "OPEN", f"open question: {m['item'][:60]}{owner}")

    # ---- mock HTML ----
    def check_mocks(self):
        for rel, html in self.htmls:
            for what, pat in NET_PATTERNS:
                for m in pat.finditer(html):
                    no = html.count("\n", 0, m.start()) + 1
                    if (rel, no) not in self.seen_net:
                        self.seen_net.add((rel, no))
                        self.add(rel, no, "MOCK-NET", f"mock is not self-contained: {what}")
            title = re.search(r"<title\b[^>]*>(.*?)</title>", html, re.S | re.I)
            text = (title.group(1) if title else "") + "\n" + "\n".join(visible_lines(html))
            if not re.search(r"DRAFT|ENTWURF", text, re.I):
                self.add(rel, 1, "MOCK-DRAFT", "mock carries no DRAFT or ENTWURF marker in title or visible text")


def main() -> int:
    ap = argparse.ArgumentParser(prog="spec-check.py", description="Check a specification directory.")
    ap.add_argument("--strict", action="store_true", help="warnings and open questions count as findings")
    ap.add_argument("dir", metavar="DIR")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    root = Path(args.dir)
    if not root.is_dir():
        print(f"spec-check: {args.dir} is not a directory", file=sys.stderr)
        return 2
    c = Checker(root)
    c.load()
    c.check_rules()
    c.check_flows()
    c.check_glossary()
    c.check_leaks()
    c.check_prose()
    c.check_open(args.strict)
    c.check_mocks()
    findings = sorted(c.findings, key=lambda f: (f.path, f.line, f.code, f.message))
    for f in findings:
        print(f"{f.path}:{f.line}: {f.code} {f.message}")
    n = c.counts
    print(f"scan: {len(c.docs)} markdown files, {len(c.htmls)} mock html files, {n['rules']} business rules, "
          f"{n['flows']} flows, {n['steps']} steps, {n['extensions']} extensions, {n['terms']} glossary terms, "
          f"{n['links']} links, {n['open']} open questions")
    errors = [f for f in findings if args.strict or not f.warning]
    warnings = len(findings) - len(errors)
    print(f"result: {len(errors)} findings, {warnings} warnings")
    if c.problems:
        for p in c.problems:
            print(f"spec-check: {p}", file=sys.stderr)
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
