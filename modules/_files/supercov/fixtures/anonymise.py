#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
#
# [tool.uv]
# exclude-newer = "2026-11-28T00:00:00Z"
# ///
"""Anonymise a capture of Supercov snapshots into the fixtures of test_supercov.py.

usage: anonymise.py <capture-dir> <fixture-dir>

Provenance of the fixtures (template: the `testing` skill, references/test-data-provenance.md)

- Source system and version: Supercov 4.28.0 (the pin in modules/supercov.nix), model
  `typesafe/jev-1.13` through OpenRouter.
- Capture date: 2026-11-28. Captured by: the repository owner's agent, on public code of a test
  project that the owner allowed to be scanned.
- Commands, one call per lane (`<path>` and `<run id>` stand for names kept outside this
  repository):
      +supercov online --approved quality <path>          (a file; once more, all files cached)
      +supercov online --approved quality <directory>     (8 files)
      +supercov online --approved security <directory>    (19 files)
      +supercov online --approved runs <run id> assertions assess
  The capture keeps `.supercov/{quality,security}/snapshots/<id>/manifest.json` and `files.json`,
  and `.supercov/runs/<run id>/assertion-coverage.json`. From `assertion-sources.json.gz` it
  keeps the keys only, as a JSON object whose values are "<removed>". Source text is removed
  everywhere, and the manifests have their catalog removed. The script that trimmed the capture
  is not in the repository (origin unknown).
- Capture layout (the layout of the fixtures too; the first level names the case):
      quality-sent/q_*/{manifest,files}.json        one file, sent (usage_this_run > 0)
      quality-cached/q_*/{manifest,files}.json      the same file again, every file cached
      quality-dir/q_*/{manifest,files}.json         a directory argument: 8 files, one path in `paths`
      security/q_*/{manifest,files}.json            19 files, schema_version 4
      assess/run_*/assertion-coverage.json and assertion-sources.keys.json
      assess-reused/run_*/assertion-coverage.json and assertion-sources.keys.json   (see below)
- `assess-reused` (added 2026-11-29, not produced by this script): the same `runs <run id> assertions
  assess` call repeated on a run whose answers were all assessed before. Supercov reported
  `summary.requests` 0 and `summary.answersReused` 330, so nothing left the machine. The fixture is
  the anonymised `assess` fixture with its `summary` replaced by the numbers of that second call
  (`requests` 0, `answersReused` 330, `inputTokens` 0, `costUsd` 0.0; the other fields are the same
  as in the first call). Statements, names and keys are those of `assess` (placeholders, text
  "<removed>"), so nothing of the second capture but those nine numbers is in the repository.
- Selection: five calls, one per case in the list above. They cover the three lanes, a call that
  sent, a call that sent nothing, and the difference between `paths` (the arguments) and `files`.
- Replaced: every file, directory and test name (placeholders `dirNN`, `fileNN.ext`, `moduleNN`,
  `ClassNN`, `test_caseNN`; the layout words `src`, `main`, `java`, `test` and `scripts` stay);
  the sha256 of every file (the sha256 of its placeholder path); the fingerprint of each snapshot.
  A field that is not in this list is as captured.
- Deliberately kept: sizes, token counts, ids, timestamps, `cached` flags, the nesting of every
  document, the optional fields that are present (`present`, `checks`, `warning`) and the ones
  that are null (`health` of a security snapshot, `limitation`).
- Re-capture for a new Supercov version: (1) repeat the commands above on a project the owner has
  cleared for scanning; (2) trim the result to the layout above; (3) run this script; (4) run
  test_supercov.py; a changed `schema_version` shows up as the "schema 5" test failing for the
  wrong reason, so read tests/`SNAPSHOT_SCHEMA` first.
- Anonymisation check: the script scans its output for every original name it replaced and for
  the shapes of emails, ticket numbers and host names, and prints how many files and lines it
  read. Run on 2026-11-28: 10 files, 1,430 lines, 43 original names, 0 hits. A planted name, email
  and ticket number made the same scan report hits (negative control).

How the replacement works: the same original gives the same placeholder in every file of one
run, so the two snapshots of one file still agree. The mapping lives in memory only and is never
written: a table that leads back to the original names would make this pseudonymisation, not
anonymisation.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

GENERIC = {"src", "main", "java", "test", "scripts"}  # the layout, not a name
SNAPSHOT_FILES = ("manifest.json", "files.json")
SHAPES = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "ticket": re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b"),
    "host": re.compile(r"\b[a-z0-9-]+(\.[a-z0-9-]+)*\.(com|org|net|io|de|local|internal)\b"),
}


class Names:
    """Consistent placeholders for the names of one run."""

    def __init__(self):
        self.seen = {}  # original -> placeholder, kept in memory only

    def pick(self, kind, original, pattern):
        key = (kind, original)
        if key not in self.seen:
            self.seen[key] = pattern.format(sum(1 for k in self.seen if k[0] == kind) + 1)
        return self.seen[key]

    def segment(self, segment):
        if segment in GENERIC:
            return segment
        if "." in segment:
            return self.pick("file", segment, "file{:02d}") + "." + segment.rpartition(".")[2]
        return self.pick("dir", segment, "dir{:02d}")

    def path(self, path):
        return "/".join(self.segment(part) for part in path.split("/"))

    def test_name(self, name):
        """module.Class.method, as in `test_ingest.PairFiles.test_x`."""
        parts = name.split(".")
        kinds = ("module{:02d}", "Class{:02d}") + ("test_case{:02d}",) * max(0, len(parts) - 2)
        return ".".join(self.pick(f"t{index}", part, kinds[min(index, len(kinds) - 1)])
                        for index, part in enumerate(parts))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def anonymise_snapshot(manifest, listing, names):
    scope = manifest["scope"]
    scope["roots"] = [names.path(root) for root in scope["roots"]]
    manifest["paths"] = [names.path(path) for path in manifest["paths"]]
    for entry in listing["files"]:
        entry["path"] = names.path(entry["path"])
        entry["sha256"] = sha(entry["path"])
    for entry in listing["directories"]:
        entry["path"] = names.path(entry["path"])
    for key in ("paths", "paths_not_asked"):
        listing[key] = [names.path(path) for path in listing[key]]
    manifest["assessed_files_fingerprint"] = sha("fingerprint:" + ",".join(sorted(e["path"] for e in listing["files"])))


def anonymise_assessment(coverage, sources, names):
    for statement in coverage["statements"]:
        statement["file"] = names.path(statement["file"])
        if statement.get("test"):
            statement["test"]["file"] = names.path(statement["test"]["file"])
            statement["test"]["name"] = names.test_name(statement["test"]["name"])
        for answer in statement.get("answers", []):
            answer["file"] = names.path(answer["file"])
            answer["name"] = names.test_name(answer["name"])
    return {names.path(path): text for path, text in sources.items()}


def dump(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n")


def scan(out, names):
    originals = {original for (_kind, original) in names.seen}
    files = lines = 0
    hits = []
    for path in sorted(out.rglob("*.json")):
        files += 1
        for number, line in enumerate(path.read_text().splitlines(), 1):
            lines += 1
            for original in originals:
                if original in line:
                    hits.append(f"{path}:{number}: an original name survived")
            for label, shape in SHAPES.items():
                if shape.search(line):
                    hits.append(f"{path}:{number}: looks like a {label}: {line.strip()[:80]}")
    print(f"scan read {files} files, {lines} lines, {len(originals)} original names, {len(hits)} hits")
    for hit in hits:
        print(hit, file=sys.stderr)
    return not hits and files > 0 and lines > 0


def main(capture, fixtures):
    capture, fixtures = Path(capture), Path(fixtures)
    names = Names()
    for source in sorted(capture.glob("*/*/manifest.json")):
        directory = source.parent
        target = fixtures / directory.relative_to(capture)
        manifest = json.loads(source.read_text())
        listing = json.loads((directory / "files.json").read_text())
        anonymise_snapshot(manifest, listing, names)
        dump(target / "manifest.json", manifest)
        dump(target / "files.json", listing)
    for run in sorted(capture.glob("assess/run_*")):
        coverage = json.loads((run / "assertion-coverage.json").read_text())
        sources = json.loads((run / "assertion-sources.json.keys-only.json").read_text())
        sources = anonymise_assessment(coverage, sources, names)
        dump(fixtures / "assess" / run.name / "assertion-coverage.json", coverage)
        dump(fixtures / "assess" / run.name / "assertion-sources.keys.json", sources)
    return 0 if scan(fixtures, names) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__.split("\n\n")[1])
    sys.exit(main(*sys.argv[1:]))
