#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""Mechanical pre-checks for a Markdown or AsciiDoc text, run before a model reads it.

usage: prose-precheck.py [--lang en|de|auto] [--root DIR] FILE...
       prose-precheck.py [--lang en|de|auto] --compare OLD NEW

Check mode prints one JSON object per finding on standard output, in file and line order:
  {"file": "doc.md", "line": 12, "rule": "relative-time", "severity": "low",
   "message": "...", "quote": "currently"}
`file` is the name as given on the command line. `quote` is the text that matched.

Rules (severity in brackets):
  relative-time [low]            currently, recently, soon, as of now; aktuell, derzeit, bald, ...
                                 Whole words only: "aktuelle" does not match "aktuell".
  back-reference [high]          as discussed, see above, the above; wie besprochen, siehe oben, ...
  unexpanded-abbreviation [low]  2 to 6 capital letters that the file never expands as
                                 "Words Words (ABC)" or "ABC (Words Words)". A short list of
                                 well known tokens (API, URL, HTTP, ...) is allowed. Each token is
                                 reported once, at its first use. "TL;DR" is one token and ignored.
  missing-path [high]            inline code that looks like a repository path (a slash, no space,
                                 no wildcard, brace or angle bracket, no URL, not starting with / or
                                 ~) and does not exist under --root. A trailing :12 or #L10 is cut
                                 off first. MIME types such as `text/plain` and host names such as
                                 `github.com/x/y` are not paths.
  unlinked-ticket [low]          ABC-123, #123 or "PR 123" on a line without an http(s) link or a
                                 Markdown link. Prefixes such as UTF, SHA and ISO (UTF-8) are not
                                 tickets.
  long-sentence [low]            more than 25 words in a sentence, more than 20 in a sentence of a
                                 numbered list item. Link targets and inline code are not counted.

Text rules skip fenced code blocks, inline code (missing-path reads exactly that), tables,
headings and HTML comments. A paragraph or list item is read as a whole, so a phrase or a
sentence that wraps over two lines is found, and the line number is the line where it starts.
YAML front matter is read line by line. AsciiDoc: `= ` headings, `----` and `....` blocks and
`//` comments are skipped like their Markdown counterparts.

Language: --lang auto (the default) picks German when at least two German stop words occur, and
more of them than English ones, in the first 40 lines of the file; otherwise English. Each language
uses only its own word lists.

--compare OLD NEW reads two files and prints what OLD has and NEW has not, or has less often:
  {"kind": "number", "status": "missing", "item": "12ms", "old_count": 1, "new_count": 0}
`kind` is number (with an optional unit: 12 ms and 12ms are one item), hedge (about, may,
usually, etwa, kann, ...) or quote ("...", „...“, inline code). Fenced code blocks and comments
are ignored; headings, tables and list items are read, without their numbering. The language
follows --lang, or OLD when it is auto.

Exit codes: 0 no findings, 1 findings, 2 usage or read error. On exit 2 nothing is printed on
standard output; the reason goes to standard error. Every file is read before anything is printed.

What it cannot find, and does not try to: meaning, missing steps, whether a reader knows a term,
whether a quote or a number is still true. German passive voice is left to LanguageTool
(`languagetool-commandline -l de-DE -e PASSIVE_SENTENCE_DE`, optional). Limits of the reading:
indented code blocks and setext headings are not recognised; a definition table or glossary
does not count as an expansion; the sentence splitter keeps "z. B." and a single letter before a
full stop (such as "Plan B.") inside the sentence.

Origin: the skill `technical-writing` (cold review) runs this script before a fresh agent reads a
text, so that a model does not spend its attention on defects a regular expression finds.
Measured 2026-11-29: a regular expression for German passive voice found 2 of 9 passive
sentences and marked all 4 future-tense sentences as passive; LanguageTool found 4 of 9. Passive
voice is therefore not a rule here.
"""
import argparse
import json
import os
import re
import sys
from bisect import bisect_right
from collections import Counter
from typing import NamedTuple

SENT = ""  # stands in for inline code, link targets and URLs; keeps offsets, breaks phrases

SEVERITY = {
    "relative-time": "low",
    "back-reference": "high",
    "unexpanded-abbreviation": "low",
    "missing-path": "high",
    "unlinked-ticket": "low",
    "long-sentence": "low",
}
RULE_ORDER = list(SEVERITY)

# ---------------------------------------------------------------------------------------------
# Word lists, one set per language. Nothing from one list is used for the other language.
# ---------------------------------------------------------------------------------------------


def split(csv):
    return [item.strip() for item in csv.split(",") if item.strip()]


def phrase_regex(phrases):
    """Whole-word, case-insensitive regex; the longest phrase wins; blanks match any whitespace."""
    ordered = sorted(phrases, key=len, reverse=True)
    body = "|".join(r"\s+".join(map(re.escape, p.split())) for p in ordered)
    return re.compile(r"(?<!\w)(?:" + body + r")(?!\w)", re.IGNORECASE)


class Words:
    def __init__(self, relative, back, hedge, stop, connectors, abbreviations):
        self.relative = phrase_regex(split(relative))
        self.back = phrase_regex(split(back))
        self.hedge = phrase_regex(split(hedge))
        self.stop = frozenset(split(stop))  # words that give the language away
        self.connectors = frozenset(split(connectors))  # small words an expansion may skip
        self.abbreviations = frozenset(split(abbreviations))  # a full stop after these ends no sentence


LANGUAGES = {
    "en": Words(
        relative="currently, recently, lately, at the moment, soon, nowadays, last week, next week, as of now",
        back="as discussed, as mentioned above, see above, the above, as agreed, earlier finding",
        hedge="about, approximately, around, roughly, may, might, can, could, usually, often, likely, "
        "probably, measured, inferred, unknown",
        stop="the, and, is, of, to, that, for, with, this, are, be, it, not, as, by, or, from",
        connectors="of, and, the, for, a, an, in, on, to, by, with",
        abbreviations="e.g, i.e, vs, cf, approx, dr, mr, mrs, ms, prof, fig, inc, ltd, al, resp, incl, esp, ca",
    ),
    "de": Words(
        relative="aktuell, derzeit, momentan, zurzeit, kürzlich, neuerdings, bald, letzte Woche, "
        "nächste Woche, heutzutage",
        back="wie besprochen, siehe oben, oben genannt, wie oben, wie vereinbart, der obige",
        hedge="etwa, ca., rund, ungefähr, kann, könnte, meist, oft, vermutlich, wahrscheinlich, "
        "gemessen, abgeleitet, unbekannt",
        stop="der, die, das, und, ist, nicht, mit, für, von, zu, den, dem, ein, eine, einen, einer, "
        "einem, auf, wird, werden, auch, sich, oder, wenn, dass, nach, bei, über, aus, als",
        connectors="der, die, das, des, und, für, von, vom, zur, zum, in, im, an, am, auf, bei, mit",
        abbreviations="z.b, d.h, u.a, o.ä, bzw, ca, ggf, ggfs, evtl, inkl, vgl, nr, sog, bspw, max, min, "
        "ff, u.ä, s.o, s.u, i.d.r, z.t, u.u, o.g, abs, tel, bsp",
    ),
}

ALLOWED_ABBREVIATIONS = frozenset(
    "API URL HTTP HTTPS JSON CLI ID OK CSV SQL TLS SSH CPU RAM PR UI UTF YAML XML HTML CSS TTL UUID PDF".split()
)
# Prefixes that look like a ticket key (UTF-8, SHA-256) but are not one.
NOT_TICKET_PREFIXES = frozenset(
    "UTF SHA SHA3 AES ISO RFC DIN IEC MD CRC TLS SSL RSA HTTP IPV GPT COVID WCAG EN".split()
)
MIME_TYPES = frozenset("application text image audio video multipart font message model".split())

# ---------------------------------------------------------------------------------------------
# Reading the document: lines, then blocks (a paragraph or one list item).
# ---------------------------------------------------------------------------------------------

BLOCKQUOTE = re.compile(r"^(?:\s{0,3}>\s?)+")
CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
HEADING = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
ADOC_HEADING = re.compile(r"^=+\s")
ADOC_DELIMITER = re.compile(r"^(?:-{4,}|\.{4,}|\+{4,}|/{4,})\s*$")
ADOC_LINE_COMMENT = re.compile(r"^//(?!/)")
FENCE_OPEN = re.compile(r"^\s*(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
TABLE = re.compile(r"^\s*\|")
RULE = re.compile(r"^\s{0,3}(?:([-*_])(?:\s*\1){2,}|=+)\s*$")
REFDEF = re.compile(r"^\s{0,3}\[(?P<label>[^\]]+)\]:\s*\S")
LIST_MARKER = re.compile(r"^\s*(?P<mark>(?:[-*+]|(?P<num>\d{1,9}[.)]))\s+(?:\[[ xX]\]\s+)?)")
ADOC_LIST_MARKER = re.compile(r"^\s*(?P<mark>(?:\*{1,5}|-|(?P<num>\.{1,5}|\d{1,9}[.)]))\s+)")


class Line(NamedTuple):
    no: int
    kind: str  # prose heading table code comment blank rule refdef
    text: str  # the line with a blockquote prefix blanked and HTML comments blanked
    hard: bool = False  # front matter: every line is a block of its own


def strip_comments(s, in_comment):
    """Blank the HTML comments of one line. Returns (line, still inside a comment, had a comment)."""
    probe = CODE.sub(lambda m: "x" * len(m.group()), s)  # `<!--` inside inline code starts nothing
    out, i, changed = [], 0, in_comment
    while i < len(s):
        if in_comment:
            j = s.find("-->", i)
            end = len(s) if j < 0 else j + 3
            out.append(" " * (end - i))
            in_comment = j < 0
            i = end
        else:
            j = probe.find("<!--", i)
            if j < 0:
                out.append(s[i:])
                break
            out.append(s[i:j] + "    ")
            changed, in_comment, i = True, True, j + 4
    return "".join(out), in_comment, changed


def closes_fence(fence, body):
    if fence[0] == "md":
        s = body.strip()
        return len(s) >= fence[2] and set(s) == {fence[1]}
    return body.strip() == fence[1]


def scan(text, adoc=False):
    raw = text.split("\n")
    front_end = 0
    if not adoc and raw and raw[0].strip() == "---":
        front_end = next((i for i in range(1, len(raw)) if raw[i].strip() == "---"), 0)
    lines, fence, in_comment = [], None, False
    for index, line in enumerate(raw):
        no = index + 1
        quote = BLOCKQUOTE.match(line)
        body = " " * quote.end() + line[quote.end():] if quote else line
        if front_end and index <= front_end:
            kind = "rule" if index in (0, front_end) else "prose" if line.strip() else "blank"
            lines.append(Line(no, kind, line, kind == "prose"))
            continue
        if fence:
            lines.append(Line(no, "comment" if fence[2] == "comment" else "code", body))
            if closes_fence(fence, body):
                fence = None
            continue
        body, in_comment, had_comment = strip_comments(body, in_comment)
        if adoc and ADOC_DELIMITER.match(body):
            kind = "comment" if body.startswith("/") else "code"
            fence = ("adoc", body.strip(), kind)
            lines.append(Line(no, kind, body))
            continue
        if adoc and ADOC_LINE_COMMENT.match(body):
            lines.append(Line(no, "comment", body))
            continue
        opened = FENCE_OPEN.match(body) if not adoc else None
        if opened and not (opened["fence"][0] == "`" and "`" in opened["info"]):
            fence = ("md", opened["fence"][0], len(opened["fence"]))
            lines.append(Line(no, "code", body))
            continue
        if not body.strip():
            lines.append(Line(no, "comment" if had_comment else "blank", body))
        elif HEADING.match(body) or (adoc and ADOC_HEADING.match(body)):
            lines.append(Line(no, "heading", body))
        elif TABLE.match(body):
            lines.append(Line(no, "table", body))
        elif RULE.match(body):
            lines.append(Line(no, "rule", body))
        elif REFDEF.match(body):
            lines.append(Line(no, "refdef", body))
        else:
            lines.append(Line(no, "prose", body))
    return lines


class Block(NamedTuple):
    kind: str  # para list numbered
    text: str  # the lines joined by \n; list markers blanked
    starts: tuple  # offset of each line inside text
    nos: tuple  # line number of each line

    def line_at(self, offset):
        return self.nos[bisect_right(self.starts, offset) - 1]


def list_marker(text, adoc):
    m = (ADOC_LIST_MARKER if adoc else LIST_MARKER).match(text)
    return (m.end("mark"), bool(m["num"])) if m else None


def build_blocks(lines, adoc):
    groups, current = [], None
    for line in lines:
        if line.kind != "prose":
            current = None
            continue
        marker = list_marker(line.text, adoc)
        text = line.text if not marker else " " * marker[0] + line.text[marker[0]:]
        if current is None or marker or line.hard:
            kind = "para" if not marker else "numbered" if marker[1] else "list"
            current = (kind, [])
            groups.append(current)
        current[1].append((line.no, text))
        if line.hard:
            current = None
    blocks = []
    for kind, parts in groups:
        starts, offset = [], 0
        for _, text in parts:
            starts.append(offset)
            offset += len(text) + 1
        blocks.append(Block(kind, "\n".join(t for _, t in parts), tuple(starts), tuple(n for n, _ in parts)))
    return blocks


# ---------------------------------------------------------------------------------------------
# Masking: the same text with the parts that are not prose blanked out. Offsets stay the same.
# ---------------------------------------------------------------------------------------------

IMAGE = re.compile(r"!\[[^\]\n]*\]\((?:[^()\n]|\([^()\n]*\))*\)")
FOOTNOTE = re.compile(r"\[\^[^\]\n]+\]")
LINK_TARGET = re.compile(r"\]\((?:[^()\n]|\([^()\n]*\))*\)|\]\[[^\]\n]*\]")
AUTOLINK = re.compile(r"<(?:https?|mailto):[^>\s]+>")
URL = re.compile(r"https?://[^\s<>)\]]+")
HTML_TAG = re.compile(r"</?[A-Za-z][^<>\n]*>")
EMPHASIS = re.compile(r"\*+|~~|(?<!\w)_+|_+(?!\w)")
BRACKET = re.compile(r"[\[\]]")


def fill(char):
    return lambda m: char * (m.end() - m.start())


def mask_markup(text):
    """Blank everything that is not prose except inline code, which the caller has handled."""
    for pattern, char in (
        (IMAGE, SENT), (FOOTNOTE, " "), (LINK_TARGET, SENT), (AUTOLINK, SENT), (URL, SENT),
        (HTML_TAG, " "), (EMPHASIS, " "), (BRACKET, " "),
    ):
        text = pattern.sub(fill(char), text)
    return text


def mask(text):
    return mask_markup(CODE.sub(fill(SENT), text))


def count_words(masked):
    return sum(1 for token in masked.replace(SENT, " ").split() if re.search(r"\w", token))


STOP_WORD = re.compile(r"[^\W\d_]+")


def detect_lang(lines):
    counts = {"en": 0, "de": 0}
    for line in lines[:40]:
        if line.kind in ("prose", "heading", "table"):
            for word in STOP_WORD.findall(mask(line.text).lower()):
                for lang in counts:
                    counts[lang] += word in LANGUAGES[lang].stop
    return "de" if counts["de"] >= 2 and counts["de"] > counts["en"] else "en"


# ---------------------------------------------------------------------------------------------
# The rules. Each returns (line, rule, message, quote).
# ---------------------------------------------------------------------------------------------


def phrases(block, masked, regex, rule, template):
    for m in regex.finditer(masked):
        quote = " ".join(m.group().split())
        yield block.line_at(m.start()), rule, template.format(quote=quote), quote


TOKEN = re.compile(r"(?<!\w)[A-ZÄÖÜ]{2,6}(?!\w|-\d)")
WORD = re.compile(r"[^\W\d_]+")
EXPANSION_BEFORE = re.compile(r"\(\s*(?P<token>[A-ZÄÖÜ]{2,6})\s*[),;]")
EXPANSION_AFTER = re.compile(r"(?<!\w)(?P<token>[A-ZÄÖÜ]{2,6})\s*\((?P<words>[^()]{3,120})\)")
TL_DR = re.compile(r"\bTL;DR\b", re.IGNORECASE)


def spells_backward(words, token, connectors):
    """Do the last words before "(ABC)" start with A, B, C? Small connecting words may be skipped."""
    i = len(token) - 1
    for word in reversed(words):
        if i < 0:
            break
        if word[0].upper() == token[i]:
            i -= 1
        elif word.lower() not in connectors:
            return False
    return i < 0


def spells_forward(words, token, connectors):
    """Do the words inside "ABC (...)" start with A, B, C? Further words after that do not matter."""
    i = 0
    for word in words:
        if i == len(token):
            break
        if word[0].upper() == token[i]:
            i += 1
        elif word.lower() not in connectors:
            return False
    return i == len(token)


def expansions(lines, words):
    """The tokens the file expands, searched over every line that is not code or a comment."""
    text = "\n".join(mask(line.text) for line in lines if line.kind in ("prose", "heading", "table"))
    found = set()
    for m in EXPANSION_BEFORE.finditer(text):
        token = m["token"]
        before = WORD.findall(text[max(0, m.start() - 160):m.start()])[-(len(token) + 4):]
        if spells_backward(before, token, words.connectors):
            found.add(token)
    for m in EXPANSION_AFTER.finditer(text):
        if spells_forward(WORD.findall(m["words"]), m["token"], words.connectors):
            found.add(m["token"])
    return found


def abbreviations(blocks, words, expanded, seen):
    for block in blocks:
        masked = TL_DR.sub(fill(" "), mask(block.text))
        for m in TOKEN.finditer(masked):
            token = m.group()
            if token in ALLOWED_ABBREVIATIONS or token in expanded or token in seen:
                continue
            seen.add(token)
            yield (block.line_at(m.start()), "unexpanded-abbreviation",
                   f'abbreviation "{token}" is never expanded in this file; write it out once', token)


HOST_NAME = re.compile(r"^[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|org|net|io|dev|de|eu|app|ai|sh|me|co|uk|info|cloud)(?:/|$)")
PATH_SHAPE = re.compile(r"^[\w.@+-]+(?:/[\w.@+-]*)+$")


def path_candidate(code):
    s = code.strip()
    if not s or "/" not in s or s[0] in "/~":
        return None
    s = re.sub(r"#[\w.-]*$", "", s)  # docs/x.md#section, src/x.py#L10
    s = re.sub(r":\d+(?::\d+)?$", "", s)  # src/x.py:12:3
    if not PATH_SHAPE.match(s) or HOST_NAME.match(s):
        return None
    if s.split("/")[0] in MIME_TYPES and s.count("/") == 1:
        return None
    return s


def missing_paths(block, root):
    for m in CODE.finditer(block.text):
        path = path_candidate(m.group(2))
        if path and not os.path.exists(os.path.join(root, path)):
            yield (block.line_at(m.start(2)), "missing-path",
                   f"path not found under the root: {path}", m.group(2).strip())


LINKED = re.compile(r"https?://|\]\(|\]\[")
TICKET = re.compile(
    r"""
    (?<![\w-]) PRs? \s+ \#? \d{1,6} (?!\w)             # PR 123, PR #123
    | (?<![\w-]) (?P<key>[A-Z][A-Z0-9]+) - \d{1,6} (?!\w)   # ABC-123
    | (?<![\w&/\#]) \# \d{1,6} (?!\w)                   # #123
    """,
    re.VERBOSE,
)


def tickets(block, masked, refdefs):
    for i, start in enumerate(block.starts):
        end = block.starts[i + 1] - 1 if i + 1 < len(block.starts) else len(block.text)
        raw = block.text[start:end]
        if LINKED.search(raw) or any(f"[{label}]" in raw.lower() for label in refdefs):
            continue
        for m in TICKET.finditer(masked[start:end]):
            if m["key"] in NOT_TICKET_PREFIXES:
                continue
            yield (block.line_at(start), "unlinked-ticket",
                   f'reference "{m.group()}" has no link on this line', m.group())


BOUNDARY = re.compile(r"[.!?]+[\"'”’»)\]]*(?=\s)")
INITIALS = re.compile(r"(?:[^\W\d_]\.)*[^\W\d_]")


def sentence_spans(masked, abbreviations):
    spans, begin = [], 0
    for m in BOUNDARY.finditer(masked):
        if m.group()[0] == ".":
            last = masked[begin:m.end()].split()[-1].rstrip(".!?\"'”’»)]")
            if last.lower() in abbreviations or INITIALS.fullmatch(last):
                continue
        following = masked[m.end():].lstrip()
        if following[:1].islower():
            continue
        spans.append((begin, m.end()))
        begin = m.end()
    spans.append((begin, len(masked)))
    return spans


def long_sentences(block, masked, words):
    limit = 20 if block.kind == "numbered" else 25
    for begin, end in sentence_spans(masked, words.abbreviations):
        n = count_words(masked[begin:end])
        if n > limit:
            first = begin + len(masked[begin:end]) - len(masked[begin:end].lstrip())
            quote = " ".join(block.text[first:end].split())
            where = " in a numbered list item" if block.kind == "numbered" else ""
            yield (block.line_at(first), "long-sentence",
                   f"sentence has {n} words; the limit is {limit}{where}",
                   quote if len(quote) <= 100 else quote[:99] + "…")


def check_file(name, text, lang, root):
    adoc = name.lower().endswith((".adoc", ".asciidoc"))
    lines = scan(text, adoc)
    words = LANGUAGES[detect_lang(lines) if lang == "auto" else lang]
    refdefs = {m["label"].lower() for line in lines if line.kind == "refdef" for m in [REFDEF.match(line.text)]}
    expanded, seen = expansions(lines, words), set()
    found = []
    blocks = build_blocks(lines, adoc)
    found.extend(abbreviations(blocks, words, expanded, seen))
    for block in blocks:
        masked = mask(block.text)
        found.extend(phrases(block, masked, words.relative, "relative-time",
                             'relative time "{quote}": name the date, the version or the condition'))
        found.extend(phrases(block, masked, words.back, "back-reference",
                             'back-reference "{quote}": say what is meant, or link to it'))
        found.extend(missing_paths(block, root))
        found.extend(tickets(block, masked, refdefs))
        found.extend(long_sentences(block, masked, words))
    found.sort(key=lambda f: (f[0], RULE_ORDER.index(f[1])))
    return [
        {"file": name, "line": line, "rule": rule, "severity": SEVERITY[rule], "message": message, "quote": quote}
        for line, rule, message, quote in found
    ]


# ---------------------------------------------------------------------------------------------
# --compare: what did the rewrite lose?
# ---------------------------------------------------------------------------------------------

UNITS = split(
    "ms, µs, us, ns, sec, secs, min, mins, hrs, KB, kB, MB, GB, TB, KiB, MiB, GiB, TiB, Hz, kHz, MHz, GHz, "
    "px, pt, rem, em, cm, mm, km, kg, mg, ml, USD, EUR, GBP, second, seconds, minute, minutes, hour, hours, "
    "day, days, week, weeks, month, months, year, years, byte, bytes, Byte, Bytes, Sekunde, Sekunden, "
    "Minute, Minuten, Stunde, Stunden, Tag, Tage, Tagen, Woche, Wochen, Monat, Monate, Monaten, Jahr, Jahre, "
    "Jahren, s, h, d, B, k, K, M, G, m, g, l, w, x"
)
NUMBER = re.compile(
    r"(?<![\w.,])(?P<num>[-+−]?v?\d+(?:[.,'’]\d+)*)"
    r"(?:(?P<space>[   ]?)(?P<unit>%|‰|°[CF]?|[€$]|"
    + "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
    + r"))?(?!\w)"
)
SPACED_UNITS = frozenset({"s", "h"})  # "12 s" is a unit; "5 d" or "3 m" with a blank is not
QUOTES = (
    re.compile(r'"([^"\n]+)"'),
    re.compile(r"„([^“”\"\n]+)[“”\"]"),
    re.compile(r"“([^“”\n]+)”"),
    re.compile(r"»([^«»\n]+)«"),
)
STRUCTURE = re.compile(r"^\s*(?:#{1,6}\s+(?:\d+(?:\.\d+)*\.?\s+)?|(?:[-*+]|\d{1,9}[.)])\s+)")


def norm(s):
    return " ".join(s.split())


def collect(text, words, adoc):
    items = {"number": Counter(), "hedge": Counter(), "quote": Counter()}
    for line in scan(text, adoc):
        if line.kind not in ("prose", "heading", "table"):
            continue
        s = STRUCTURE.sub("", line.text, count=1)
        for m in CODE.finditer(s):
            if norm(m.group(2)):
                items["quote"][norm(m.group(2))] += 1
        plain = CODE.sub(fill(SENT), s)
        quoted = plain
        for pattern in QUOTES:
            for m in pattern.finditer(quoted):
                if norm(m.group(1)):
                    items["quote"][norm(m.group(1))] += 1
            quoted = pattern.sub(fill(SENT), quoted)
        plain = mask_markup(plain)
        for m in NUMBER.finditer(plain):
            unit = m["unit"] or ""
            if unit and m["space"] and len(unit) == 1 and unit not in SPACED_UNITS and unit.isalpha():
                unit = ""
            items["number"][m["num"].replace("−", "-") + unit] += 1
        for m in words.hedge.finditer(plain):
            items["hedge"][norm(m.group()).lower()] += 1
    return items


def compare(old_text, new_text, lang, old_name, new_name):
    adoc = lambda name: name.lower().endswith((".adoc", ".asciidoc"))  # noqa: E731
    words = LANGUAGES[detect_lang(scan(old_text, adoc(old_name))) if lang == "auto" else lang]
    old, new = collect(old_text, words, adoc(old_name)), collect(new_text, words, adoc(new_name))
    return [
        {"kind": kind, "status": "missing", "item": item, "old_count": count, "new_count": new[kind][item]}
        for kind in ("number", "hedge", "quote")
        for item, count in old[kind].items()
        if count > new[kind][item]
    ]


# ---------------------------------------------------------------------------------------------


def read_all(names):
    texts, failed = [], False
    for name in names:
        try:
            with open(name, encoding="utf-8-sig") as handle:
                texts.append(handle.read())
        except UnicodeDecodeError:
            print(f"prose-precheck: cannot read {name}: not valid UTF-8", file=sys.stderr)
            failed = True
        except OSError as exc:
            print(f"prose-precheck: cannot read {name}: {exc.strerror}", file=sys.stderr)
            failed = True
    return None if failed else texts


def main(argv):
    parser = argparse.ArgumentParser(
        prog="prose-precheck.py", description="Mechanical pre-checks for a Markdown or AsciiDoc text; prints JSON lines."
    )
    parser.add_argument("--lang", choices=("en", "de", "auto"), default="auto", help="word lists to use (default: auto)")
    parser.add_argument("--root", default=".", metavar="DIR", help="directory that inline-code paths are checked against (default: .)")
    parser.add_argument("--compare", nargs=2, metavar=("OLD", "NEW"), help="report numbers, hedges and quotes of OLD that NEW lost")
    parser.add_argument("files", nargs="*", metavar="FILE")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    if bool(args.compare) == bool(args.files):
        print("prose-precheck: give FILE... or --compare OLD NEW, not both and not neither", file=sys.stderr)
        return 2
    if not args.compare and not os.path.isdir(args.root):
        print(f"prose-precheck: --root is not a directory: {args.root}", file=sys.stderr)
        return 2
    names = list(args.compare or args.files)
    texts = read_all(names)
    if texts is None:
        return 2
    if args.compare:
        results = compare(texts[0], texts[1], args.lang, names[0], names[1])
    else:
        results = []
        for name, text in zip(names, texts):
            results.extend(check_file(name, text, args.lang, args.root))
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        for result in results:
            sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    except BrokenPipeError:
        pass
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
