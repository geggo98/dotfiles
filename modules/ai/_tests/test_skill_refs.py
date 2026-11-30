"""References to the skill technical-writing must point at something that exists.

Why: other skills and rules quote its sections by name ("Which Model Writes", "Writing Rules").
A renamed section leaves those quotes pointing at nothing, and nobody notices until an agent
looks for it. During the cleanup of 2026-11-29 this class of defect was found in every review round.

Checks, on the real tree and on a synthetic tree (the synthetic tree proves the checks can fail):
1. every quoted section name next to `technical-writing` is a heading of its SKILL.md;
2. the front matter `description` is at most 1024 characters;
3. every Markdown link inside the skill resolves to a file, and to a heading when it has an anchor;
4. the scan saw something: at least one quoted section name and one link were examined.

The root holds `skills/` and `rules/`. Default: `../_files` next to this file. Override with the
environment variable SKILL_REFS_ROOT (the Nix check copies the tree into a writable directory).
"""
import os
import re
import tempfile
import unittest
from pathlib import Path

SKILL = "technical-writing"
SPEC_SKILL = "specification"
SKILL_FILE = Path("skills") / SKILL / "SKILL.md"
ROOT = Path(os.environ.get("SKILL_REFS_ROOT", Path(__file__).parent.parent / "_files"))

OPEN, CLOSE = "[„\"“]", "[“\"”]"
# "Which Model Writes" in `technical-writing`   |   im Skill `technical-writing`
QUOTE_THEN_SKILL = re.compile(OPEN + r"([^„\"“”\n]{3,60})" + CLOSE + r"\s+(?:in|im)\s+(?:the\s+|dem\s+)?(?:skill\s+|Skill\s+)?`?" + SKILL + "`?")
# `technical-writing`, section "X"   |   Skill `technical-writing`, Abschnitt „X“   |   `technical-writing`, "X"
SKILL_THEN_QUOTE = re.compile("`?" + SKILL + r"`?[,;:]?\s*(?:section\s+|Abschnitt\s+)?" + OPEN + r"([^„\"“”\n]{3,60})" + CLOSE)
# Inside the skill: `SKILL.md`, section "X"   |   SKILL.md, Abschnitt „X“   |   section "X" of `SKILL.md`   |   Abschnitt „X“ in `SKILL.md`
SKILLMD_THEN_QUOTE = re.compile(r"`?SKILL\.md`?[,;:]?\s*(?:section\s+|Abschnitt\s+)" + OPEN + r"([^„\"“”\n]{3,60})" + CLOSE)
QUOTE_THEN_SKILLMD = re.compile(r"(?:section|Abschnitt)\s+" + OPEN + r"([^„\"“”\n]{3,60})" + CLOSE + r"\s+(?:of|in|von|im|in der)\s+(?:the\s+)?`?SKILL\.md`?")


def flatten(text):
    """Join wrapped lines and quote markers so that a reference split over two lines still matches."""
    return re.sub(r"\s*\n\s*(?:>\s*)?", " ", text)


def headings(md_text):
    out = []
    fenced = False
    for line in md_text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and (m := re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)):
            out.append(m.group(1).strip())
    return out


def slug(heading):
    s = heading.lower().replace("`", "")
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s+", "-", s.strip())


def quoted_references(text, inside_skill=False):
    flat = flatten(text)
    names = [m.group(1).strip() for m in QUOTE_THEN_SKILL.finditer(flat)]
    names += [m.group(1).strip() for m in SKILL_THEN_QUOTE.finditer(flat)]
    if inside_skill:  # files of the skill itself also name sections of their own SKILL.md
        names += [m.group(1).strip() for m in SKILLMD_THEN_QUOTE.finditer(flat)]
        names += [m.group(1).strip() for m in QUOTE_THEN_SKILLMD.finditer(flat)]
    return names


def description_length(skill_md):
    m = re.search(r'^description:\s*"(.*)"\s*$', skill_md, re.M)
    return len(m.group(1)) if m else None


def check(root):
    """Return (problems, seen) for a tree with skills/ and rules/ below root."""
    problems, seen = [], {"quotes": 0, "links": 0}
    skill_md = root / SKILL_FILE
    if not skill_md.is_file():
        return [f"{SKILL_FILE} is missing"], seen
    names = set(headings(skill_md.read_text()))

    skill_dir_for_refs = skill_md.parent
    for md in sorted(root.rglob("*.md")):
        if md == skill_md:
            continue
        for name in quoted_references(md.read_text(), inside_skill=skill_dir_for_refs in md.parents):
            seen["quotes"] += 1
            if name not in names:
                problems.append(f"{md.relative_to(root)}: quotes section \"{name}\" of {SKILL}, which is not a heading of {SKILL_FILE}")

    n = description_length(skill_md.read_text())
    if n is None:
        problems.append(f"{SKILL_FILE}: no one-line description in the front matter")
    elif n > 1024:
        problems.append(f"{SKILL_FILE}: description has {n} characters, the limit is 1024")

    problems += link_problems(root, skill_md.parent, seen)
    # Origin: owner request of 2026-11-30 (skill `specification`); same link rule, other skill.
    spec_dir = root / "skills" / SPEC_SKILL
    if spec_dir.is_dir():
        problems += link_problems(root, spec_dir, seen)
    return problems, seen


def link_problems(root, skill_dir, seen):
    """Every Markdown link inside skill_dir resolves to a file, and to a heading when it has an anchor."""
    problems = []
    for md in sorted(skill_dir.rglob("*.md")):
        text = re.sub(r"```.*?```", "", md.read_text(), flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"[a-z]+:", target) or target.startswith("mailto:"):
                continue
            seen["links"] += 1
            path, _, anchor = target.partition("#")
            dest = (md.parent / path) if path else md
            if not dest.is_file():
                problems.append(f"{md.relative_to(root)}: link to {target} does not resolve")
            elif anchor and dest.suffix == ".md" and anchor not in {slug(h) for h in headings(dest.read_text())}:
                problems.append(f"{md.relative_to(root)}: link to {target}: no such heading")
    return problems


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


class SyntheticTreeTests(unittest.TestCase):
    """The checks must be able to fail; otherwise a passing run proves nothing."""

    def tree(self, tmp, skill_body, other_text, desc="short"):
        root = Path(tmp)
        write(root, SKILL_FILE, f'---\nname: {SKILL}\ndescription: "{desc}"\n---\n{skill_body}')
        write(root, "skills/other/SKILL.md", other_text)
        return root

    def test_valid_reference_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.tree(tmp, "# Which Model Writes\n", 'see "Which Model Writes" in `technical-writing`.\n')
            problems, seen = check(root)
            self.assertEqual(problems, [])
            self.assertEqual(seen["quotes"], 1)

    def test_renamed_section_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.tree(tmp, "# Who Writes\n", 'see "Which Model Writes" in `technical-writing`.\n')
            problems, _ = check(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("Which Model Writes", problems[0])

    def test_reference_split_over_two_lines_and_german_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = '> (see "Which Model Writes" in\n> `technical-writing`)\nSkill `technical-writing`, Abschnitt „Writing Rules“.\nAbschnitt „Gone“ im Skill `technical-writing`.\n'
            root = self.tree(tmp, "# Which Model Writes\n# Writing Rules\n", other)
            problems, seen = check(root)
            self.assertEqual(seen["quotes"], 3)
            self.assertEqual(len(problems), 1)
            self.assertIn("Gone", problems[0])

    def test_references_inside_the_skill_naming_sections_of_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.tree(tmp, "# Which Model Writes\n# Scope\n", "text\n")
            write(root, f"skills/{SKILL}/references/a.md",
                  '# A\nSee `SKILL.md`, section "Scope" and section "Which Model Writes" of `SKILL.md`.\n'
                  'Also SKILL.md, section "Cold Review", and Abschnitt „Gone“ in `SKILL.md`.\n')
            problems, seen = check(root)
            self.assertEqual(seen["quotes"], 4)
            self.assertEqual(len(problems), 2, problems)
            self.assertTrue(any("Cold Review" in p for p in problems) and any("Gone" in p for p in problems), problems)

    def test_description_over_limit_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.tree(tmp, "# A\n", "text\n", desc="x" * 1025)
            problems, _ = check(root)
            self.assertTrue(any("1025" in p for p in problems), problems)

    def test_broken_links_are_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = "# A\n[ok](references/a.md#part-one) [gone](references/missing.md) [bad anchor](references/a.md#nope) [web](https://example.org)\n"
            root = self.tree(tmp, body, "text\n")
            write(root, f"skills/{SKILL}/references/a.md", "# Title\n## Part One\n")
            problems, seen = check(root)
            self.assertEqual(seen["links"], 3)
            self.assertEqual(len(problems), 2, problems)

    def test_links_in_code_fences_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.tree(tmp, "# A\n```\n[x](nowhere.md)\n```\n", "text\n")
            self.assertEqual(check(root)[0], [])


class RepositoryTests(unittest.TestCase):
    def test_real_tree(self):
        problems, seen = check(ROOT)
        self.assertEqual(problems, [], "\n".join(problems))
        # The scan must have looked at something (a filter that sees nothing finds nothing).
        self.assertGreaterEqual(seen["quotes"], 1, seen)
        self.assertGreaterEqual(seen["links"], 1, seen)


if __name__ == "__main__":
    unittest.main()
