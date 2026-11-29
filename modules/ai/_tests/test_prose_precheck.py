"""prose-precheck.py: the JSON-lines contract of the technical-writing skill's mechanical pre-check.

Standard library only. The tests call the script as a subprocess with the running interpreter,
the way an agent would, and check standard output, exit code and standard error separately.
Each rule gets a bad text that must fire and a good text that must stay quiet, in English and in
German where the rule has word lists for both.
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "_files/skills/technical-writing/scripts/prose-precheck.py"

FINDING_KEYS = ["file", "line", "rule", "severity", "message", "quote"]
SEVERITY = {
    "relative-time": "low",
    "back-reference": "high",
    "unexpanded-abbreviation": "low",
    "missing-path": "high",
    "unlinked-ticket": "low",
    "long-sentence": "low",
}
BAD = "This is currently wrong."  # one relative-time finding wherever the text rule reads it


def sentence(n):
    """A sentence of exactly n words that no rule except long-sentence has anything to say about."""
    return " ".join(["Word"] + ["word"] * (n - 1)) + "."


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")
        return path

    def run_script(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8", cwd=cwd or self.dir, timeout=60,
        )

    def lines(self, result):
        """Parse standard output as JSON lines; every line must be one object."""
        self.assertEqual(result.stderr, "", result.stderr)
        self.assertTrue(result.stdout == "" or result.stdout.endswith("\n"))
        return [json.loads(line) for line in result.stdout.splitlines()]

    def found(self, text, *args, name="doc.md"):
        self.write(name, text)
        result = self.run_script(*args, name)
        findings = self.lines(result)
        self.assertEqual(result.returncode, 1 if findings else 0, result.stdout)
        return findings

    def hits(self, text, rule, *args, name="doc.md"):
        return [f for f in self.found(text, *args, name=name) if f["rule"] == rule]

    def assert_exit_2(self, result, fragment=None):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "", "nothing on standard output on exit 2")
        self.assertTrue(result.stderr.strip(), "the reason goes to standard error")
        if fragment:
            self.assertIn(fragment, result.stderr)


class Contract(Case):
    def test_clean_text_exits_0_and_prints_nothing(self):
        result = self.run_script(self.write("doc.md", "Since version 3.2 the tool starts in 2 s.\n"))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_a_finding_has_the_agreed_keys_in_order_and_types(self):
        self.write("docs/real.md", "")
        text = "\n\n".join([
            "This is currently wrong.",            # relative-time
            "As discussed, we go on.",              # back-reference
            "The ZQX is odd.",                      # unexpanded-abbreviation
            "See `docs/nope.md` here.",             # missing-path
            "Fixed in ABC-123 today.",              # unlinked-ticket
            sentence(26),                           # long-sentence
        ])
        findings = self.found(text)
        self.assertEqual({f["rule"] for f in findings}, set(SEVERITY))
        for finding in findings:
            with self.subTest(rule=finding["rule"]):
                self.assertEqual(list(finding), FINDING_KEYS)
                self.assertEqual(finding["file"], "doc.md")
                self.assertIsInstance(finding["line"], int)
                self.assertGreaterEqual(finding["line"], 1)
                self.assertEqual(finding["severity"], SEVERITY[finding["rule"]])
                self.assertTrue(finding["message"] and finding["quote"])

    def test_the_file_is_named_as_given_on_the_command_line(self):
        self.write("sub/doc.md", BAD)
        findings = self.lines(self.run_script("sub/doc.md"))
        self.assertEqual({f["file"] for f in findings}, {"sub/doc.md"})

    def test_several_files_are_checked_in_the_order_given(self):
        self.write("b.md", BAD)
        self.write("a.md", "As discussed, we go on.")
        result = self.run_script("b.md", "a.md")
        self.assertEqual(result.returncode, 1)
        self.assertEqual([(f["file"], f["rule"]) for f in self.lines(result)],
                         [("b.md", "relative-time"), ("a.md", "back-reference")])

    def test_findings_come_in_line_order(self):
        text = "As discussed, we go on.\n\nFine.\n\nThis is currently wrong.\n\nFixed in ABC-123 today."
        self.assertEqual([f["line"] for f in self.found(text)], [1, 5, 7])

    def test_a_finding_for_the_whole_file_does_not_jump_the_queue(self):
        # The abbreviation rule works over the whole file; its finding still sorts by line.
        findings = self.found("This is currently wrong.\n\nThe ZQX is odd.")
        self.assertEqual([(f["line"], f["rule"]) for f in findings],
                         [(1, "relative-time"), (3, "unexpanded-abbreviation")])

    def test_output_is_utf8_whatever_the_locale(self):
        self.write("doc.md", "Der Build ist kürzlich rot und das ist nicht gut.\n")
        env = {**os.environ, "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0", "LC_ALL": "C"}
        result = subprocess.run([sys.executable, str(SCRIPT), "--lang", "de", "doc.md"],
                                capture_output=True, cwd=self.dir, env=env, timeout=60)
        self.assertEqual((result.returncode, result.stderr), (1, b""))
        self.assertEqual(json.loads(result.stdout.decode("utf-8"))["quote"], "kürzlich")

    def test_a_byte_order_mark_is_not_part_of_the_first_line(self):
        self.write("doc.md", b"\xef\xbb\xbf# Plan for currently\n")
        self.assertEqual(self.lines(self.run_script("doc.md")), [])

    def test_windows_line_endings(self):
        self.write("doc.md", b"First line.\r\n\r\nThis is currently wrong.\r\n")
        findings = self.lines(self.run_script("doc.md"))
        self.assertEqual([(f["line"], f["quote"]) for f in findings], [(3, "currently")])


class Errors(Case):
    def test_no_arguments(self):
        self.assert_exit_2(self.run_script())

    def test_missing_file(self):
        self.assert_exit_2(self.run_script("absent.md"), "cannot read absent.md")

    def test_one_unreadable_file_silences_the_findings_of_the_others(self):
        self.write("a.md", BAD)
        self.assert_exit_2(self.run_script("a.md", "absent.md"), "absent.md")

    def test_a_directory_is_not_a_file(self):
        (self.dir / "sub").mkdir()
        self.assert_exit_2(self.run_script("sub"), "cannot read sub")

    def test_text_that_is_not_utf8(self):
        self.write("doc.md", b"caf\xe9 is currently closed\n")
        self.assert_exit_2(self.run_script("doc.md"), "not valid UTF-8")

    def test_unknown_language(self):
        self.write("doc.md", BAD)
        self.assert_exit_2(self.run_script("--lang", "fr", "doc.md"))

    def test_root_must_be_a_directory(self):
        self.write("doc.md", BAD)
        self.assert_exit_2(self.run_script("--root", self.dir / "absent", "doc.md"), "--root")

    def test_compare_needs_two_files(self):
        self.write("old.md", "x")
        self.assert_exit_2(self.run_script("--compare", "old.md"))

    def test_compare_and_files_do_not_mix(self):
        self.write("old.md", "x")
        self.write("new.md", "x")
        self.assert_exit_2(self.run_script("--compare", "old.md", "new.md", "other.md"))

    def test_compare_with_a_missing_file(self):
        self.write("old.md", "x")
        self.assert_exit_2(self.run_script("--compare", "old.md", "absent.md"), "absent.md")


class RelativeTime(Case):
    EN = ["currently", "recently", "lately", "at the moment", "soon", "nowadays", "last week", "next week", "as of now"]
    DE = ["aktuell", "derzeit", "momentan", "zurzeit", "kürzlich", "neuerdings", "bald", "letzte Woche",
          "nächste Woche", "heutzutage"]

    def test_every_english_phrase_fires(self):
        for phrase in self.EN:
            with self.subTest(phrase=phrase):
                hits = self.hits(f"The build is {phrase} slow.", "relative-time", "--lang", "en")
                self.assertEqual([h["quote"] for h in hits], [phrase])
                self.assertEqual(hits[0]["severity"], "low")

    def test_every_german_phrase_fires(self):
        for phrase in self.DE:
            with self.subTest(phrase=phrase):
                hits = self.hits(f"Der Build ist {phrase} langsam.", "relative-time", "--lang", "de")
                self.assertEqual([h["quote"] for h in hits], [phrase])

    def test_a_date_or_a_version_stays_quiet(self):
        self.assertEqual(self.found("Since 2026-11-01 the tool starts in 2 s; version 3.2 fixed it."), [])
        self.assertEqual(self.found("Seit Version 3.2 startet das Werkzeug in 2 s."), [])

    def test_whole_words_only_and_case_is_ignored(self):
        self.assertEqual(self.found("The soonest release shows a swoon in the monsoon.", "--lang", "en"), [])
        self.assertEqual(self.found("Balduin ist jederzeit da.", "--lang", "de"), [])
        hits = self.hits("Currently the build is red.", "relative-time", "--lang", "en")
        self.assertEqual(hits[0]["quote"], "Currently")

    def test_inflected_german_forms_are_not_matched(self):
        # A documented limit: the list holds "aktuell" only, and "aktuelle" is a different word.
        self.assertEqual(self.found("Die aktuelle Version ist rot.", "--lang", "de"), [])

    def test_each_language_uses_only_its_own_list(self):
        self.assertEqual(self.found("The build is aktuell red.", "--lang", "en"), [])
        self.assertEqual(self.found("Der Build ist currently rot.", "--lang", "de"), [])

    def test_a_phrase_that_wraps_over_two_lines_is_found_at_its_first_line(self):
        hits = self.hits("The pipeline is, as of\nnow, red.", "relative-time", "--lang", "en")
        self.assertEqual([(h["line"], h["quote"]) for h in hits], [(1, "as of now")])


class BackReference(Case):
    EN = ["as discussed", "as mentioned above", "see above", "the above", "as agreed", "earlier finding"]
    DE = ["wie besprochen", "siehe oben", "oben genannt", "wie oben", "wie vereinbart", "der obige"]

    def test_every_english_phrase_fires_with_high_severity(self):
        for phrase in self.EN:
            with self.subTest(phrase=phrase):
                hits = self.hits(f"Please read on, {phrase}, then continue.", "back-reference", "--lang", "en")
                self.assertEqual([h["quote"] for h in hits], [phrase])
                self.assertEqual(hits[0]["severity"], "high")

    def test_every_german_phrase_fires(self):
        for phrase in self.DE:
            with self.subTest(phrase=phrase):
                hits = self.hits(f"Bitte weiterlesen, {phrase}, dann fortfahren.", "back-reference", "--lang", "de")
                self.assertEqual([h["quote"] for h in hits], [phrase])

    def test_a_self_contained_text_stays_quiet(self):
        self.assertEqual(self.found("The retry limit is 3, set in `config.toml`."), [])
        self.assertEqual(self.found("Das Limit liegt bei 3 Versuchen, festgelegt in `config.toml`."), [])

    def test_overlapping_phrases_give_one_finding(self):
        hits = self.hits("Das ist wie oben genannt richtig.", "back-reference", "--lang", "de")
        self.assertEqual([h["quote"] for h in hits], ["wie oben"])
        hits = self.hits("It is as discussed above.", "back-reference", "--lang", "en")
        self.assertEqual([h["quote"] for h in hits], ["as discussed"])

    def test_each_language_uses_only_its_own_list(self):
        self.assertEqual(self.found("Das ist see above richtig.", "--lang", "de"), [])
        self.assertEqual(self.found("It is wie besprochen right.", "--lang", "en"), [])

    def test_a_phrase_that_wraps_over_two_lines(self):
        hits = self.hits("The details are, see\nabove, known.", "back-reference", "--lang", "en")
        self.assertEqual([(h["line"], h["quote"]) for h in hits], [(1, "see above")])


class Abbreviation(Case):
    def test_an_abbreviation_that_is_never_expanded_is_reported_once_at_its_first_use(self):
        text = "The ZQX is stored in git.\n\nAnother ZQX follows.\n\nThe ZQX again."
        hits = self.hits(text, "unexpanded-abbreviation")
        self.assertEqual([(h["line"], h["quote"], h["severity"]) for h in hits], [(1, "ZQX", "low")])

    def test_each_token_gets_its_own_finding(self):
        hits = self.hits("The ZQX and the WVU differ.", "unexpanded-abbreviation")
        self.assertEqual([h["quote"] for h in hits], ["ZQX", "WVU"])

    def test_an_expansion_before_the_token_counts(self):
        text = "We write an Architecture Decision Record (ADR) for each choice. The ADR is short."
        self.assertEqual(self.found(text), [])

    def test_an_expansion_after_the_token_counts(self):
        self.assertEqual(self.found("The ADR (Architecture Decision Record) is short."), [])

    def test_an_expansion_further_down_covers_an_earlier_use(self):
        text = "The ADR is short.\n\nAn Architecture Decision Record (ADR) is short."
        self.assertEqual(self.found(text), [])

    def test_an_expansion_in_a_heading_counts(self):
        self.assertEqual(self.found("# Architecture Decision Record (ADR)\n\nThe ADR is short."), [])

    def test_small_connecting_words_may_be_skipped(self):
        text = "The Institute of Electrical and Electronics Engineers (IEEE) sets standards. The IEEE exists."
        self.assertEqual(self.found(text, "--lang", "en"), [])
        text = "Das Bundesamt für Sicherheit in der Informationstechnik (BSI) prüft. Das BSI hilft."
        self.assertEqual(self.found(text, "--lang", "de"), [])

    def test_small_connecting_words_may_be_skipped_in_the_other_order_too(self):
        text = "The IEEE (Institute of Electrical and Electronics Engineers) sets standards."
        self.assertEqual(self.found(text, "--lang", "en"), [])
        text = "Das BSI (Bundesamt für Sicherheit in der Informationstechnik) prüft."
        self.assertEqual(self.found(text, "--lang", "de"), [])

    def test_hyphenated_words_count_as_two(self):
        self.assertEqual(self.found("Cross-Origin Resource Sharing (CORS) is on. CORS matters."), [])

    def test_words_whose_initials_do_not_spell_the_token_are_no_expansion(self):
        hits = self.hits("The Apple Banana (ZQX) is short.", "unexpanded-abbreviation")
        self.assertEqual([h["quote"] for h in hits], ["ZQX"])
        hits = self.hits("The ZQX (Apple Banana Cherry) is short.", "unexpanded-abbreviation")
        self.assertEqual([h["quote"] for h in hits], ["ZQX"])

    def test_the_allowed_list_needs_no_expansion(self):
        text = ("API URL HTTP HTTPS JSON CLI ID OK CSV SQL TLS SSH CPU RAM are known.\n\n"
                "PR UI UTF YAML XML HTML CSS TTL UUID PDF are known too.")
        self.assertEqual(self.found(text), [])

    def test_two_to_six_capital_letters_and_nothing_else(self):
        for token, expected in (("AB", 1), ("ABCDEF", 1), ("ABCDEFG", 0), ("A", 0), ("Ab", 0), ("MD5", 0), ("aB", 0)):
            with self.subTest(token=token):
                self.assertEqual(len(self.hits(f"The {token} is odd.", "unexpanded-abbreviation")), expected)

    def test_code_is_not_prose(self):
        self.assertEqual(self.found("Run `ZQX` now.\n\n```\nZQX WVU\n```\n"), [])

    def test_tl_dr_is_one_token_and_ignored(self):
        self.assertEqual(self.found("TL;DR: it works.\n\ntl;dr: it works."), [])

    def test_a_ticket_key_is_not_an_abbreviation(self):
        findings = self.found("Fixed in ABC-123 today.")
        self.assertEqual([f["rule"] for f in findings], ["unlinked-ticket"])

    def test_german_text(self):
        hits = self.hits("Wir nutzen den ZQX-Dienst und das ist auch gut.", "unexpanded-abbreviation")
        self.assertEqual([h["quote"] for h in hits], ["ZQX"])
        self.assertEqual(self.found("Wir nutzen den Zentralen Quittungs-Dienst (ZQD) und der ZQD ist gut."), [])


class MissingPath(Case):
    def test_a_path_that_does_not_exist_is_reported_with_high_severity(self):
        hits = self.hits("See `docs/nope.md` for details.", "missing-path")
        self.assertEqual([(h["line"], h["quote"], h["severity"]) for h in hits], [(1, "docs/nope.md", "high")])
        self.assertIn("docs/nope.md", hits[0]["message"])

    def test_a_path_that_exists_stays_quiet(self):
        self.write("docs/real.md", "")
        text = "See `docs/real.md`, `docs/` and `./docs/real.md`."
        self.assertEqual(self.found(text, "--root", self.dir), [])

    def test_the_default_root_is_the_current_directory(self):
        self.write("docs/real.md", "")
        path = self.write("work/doc.md", "See `docs/real.md`.")
        self.assertEqual(self.lines(self.run_script(path, cwd=self.dir)), [])
        found = self.lines(self.run_script(path, cwd=self.dir / "work"))
        self.assertEqual([f["rule"] for f in found], ["missing-path"])

    def test_root_moves_the_check(self):
        self.write("repo/docs/real.md", "")
        self.assertEqual(self.found("See `docs/real.md`.", "--root", self.dir / "repo"), [])
        self.assertEqual(len(self.hits("See `docs/real.md`.", "missing-path", "--root", self.dir)), 1)

    def test_what_is_no_repository_path_stays_quiet(self):
        for code in (
            "https://example.com/a/b", "/etc/hosts", "~/notes/a.md", "src/*.py", "src/{a,b}.py", "docs/<name>.md",
            "git add a/b", "application/json", "text/plain", "github.com/example/project", "README.md",
            "$HOME/x/y", "a/b?c", "[id]/page.tsx",
        ):
            with self.subTest(code=code):
                self.assertEqual(self.found(f"See `{code}` here."), [])

    def test_a_line_or_anchor_suffix_is_cut_off_first(self):
        self.write("src/app.py", "")
        self.assertEqual(self.found("See `src/app.py:12`, `src/app.py:12:3` and `src/app.py#L10-L20`."), [])
        hits = self.hits("See `src/gone.py:12`.", "missing-path")
        self.assertEqual([h["quote"] for h in hits], ["src/gone.py:12"])
        self.assertIn("src/gone.py", hits[0]["message"])
        self.assertNotIn(":12", hits[0]["message"])
        # The anchor is cut off before the lookup, so a missing file is still found.
        hits = self.hits("See `src/gone.py#L10` and `docs/gone.md#setup`.", "missing-path")
        self.assertEqual([h["quote"] for h in hits], ["src/gone.py#L10", "docs/gone.md#setup"])

    def test_fenced_code_headings_and_tables_are_skipped(self):
        text = "```\n`docs/nope.md`\n```\n\n# See `docs/nope.md`\n\n| `docs/nope.md` |\n|---|\n| x |\n"
        self.assertEqual(self.found(text), [])

    def test_a_list_item_and_the_line_number_in_a_longer_text(self):
        hits = self.hits("First paragraph.\n\n- Edit `docs/nope.md` first.\n", "missing-path")
        self.assertEqual([h["line"] for h in hits], [3])

    def test_every_occurrence_is_reported(self):
        hits = self.hits("See `docs/nope.md`.\n\nAgain `docs/nope.md`.", "missing-path")
        self.assertEqual([h["line"] for h in hits], [1, 3])


class UnlinkedTicket(Case):
    def test_every_pattern_fires_once(self):
        for text, quote in (
            ("Fixed in ABC-123.", "ABC-123"),
            ("See #123 for details.", "#123"),
            ("Merged in PR 123.", "PR 123"),
            ("Merged in PR #123.", "PR #123"),
        ):
            with self.subTest(text=text):
                hits = self.hits(text, "unlinked-ticket")
                self.assertEqual([(h["quote"], h["severity"]) for h in hits], [(quote, "low")])

    def test_a_link_on_the_same_line_silences_it(self):
        for text in (
            "Fixed in ABC-123 (https://tracker.example.com/browse/ABC-123).",
            "Fixed in [ABC-123](https://tracker.example.com/browse/ABC-123).",
            "Fixed in [ABC-123][tracker].\n\n[tracker]: https://tracker.example.com/browse/ABC-123",
            "Fixed in [ABC-123].\n\n[ABC-123]: https://tracker.example.com/browse/ABC-123",
            "See [PR 123](https://git.example.com/pull/123) and #123 there.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.found(text), [])

    def test_a_link_on_another_line_does_not_help(self):
        hits = self.hits("Fixed in ABC-123.\nSee https://example.com/x.", "unlinked-ticket")
        self.assertEqual([h["line"] for h in hits], [1])

    def test_the_line_of_the_reference_is_reported(self):
        hits = self.hits("Intro line.\nFixed in ABC-123.", "unlinked-ticket")
        self.assertEqual([h["line"] for h in hits], [2])

    def test_things_that_only_look_like_tickets(self):
        for text in ("It uses UTF-8, SHA-256 and ISO-8601.", "The entity &#123; is escaped.", "See page#12 of it.",
                     "Use `ABC-123` as the example key."):
            with self.subTest(text=text):
                self.assertEqual(self.found(text), [])

    def test_german_text(self):
        hits = self.hits("Behoben in ABC-123 gestern.", "unlinked-ticket", "--lang", "de")
        self.assertEqual([h["quote"] for h in hits], ["ABC-123"])


class LongSentence(Case):
    def test_the_limit_in_a_paragraph_is_25_words(self):
        self.assertEqual(self.found(sentence(25)), [])
        hits = self.hits(sentence(26), "long-sentence")
        self.assertEqual([(h["line"], h["severity"]) for h in hits], [(1, "low")])
        self.assertIn("26 words", hits[0]["message"])

    def test_the_limit_in_a_bullet_is_25_words(self):
        self.assertEqual(self.found("- " + sentence(25)), [])
        self.assertEqual(len(self.hits("- " + sentence(26), "long-sentence")), 1)

    def test_the_limit_in_a_numbered_item_is_20_words(self):
        self.assertEqual(self.found("1. " + sentence(20)), [])
        hits = self.hits("1. " + sentence(21), "long-sentence")
        self.assertEqual(len(hits), 1)
        self.assertIn("numbered", hits[0]["message"])
        self.assertEqual(len(self.hits("1. " + sentence(25), "long-sentence")), 1)
        self.assertEqual(self.found("- " + sentence(25)), [])

    def test_the_count_is_per_sentence(self):
        self.assertEqual(self.found(sentence(15) + " " + sentence(15)), [])

    def test_the_line_is_where_the_sentence_starts(self):
        hits = self.hits("Short one.\n" + sentence(26), "long-sentence")
        self.assertEqual([h["line"] for h in hits], [2])
        wrapped = " ".join(["Word"] + ["word"] * 25) + "."
        wrapped = wrapped.replace(" word" * 8, " word" * 8 + "\n", 1)
        self.assertEqual([h["line"] for h in self.hits("Short one.\n\n" + wrapped, "long-sentence")], [3])

    def test_inline_code_and_link_targets_are_not_counted(self):
        text = ("Word " + "word " * 22 + "`one two three four five six` [label](https://example.com/a/very/long/"
                "target/that/has/many/parts) word.")
        self.assertEqual(self.found(text), [])

    def test_abbreviations_do_not_end_a_sentence(self):
        self.assertEqual(len(self.hits("Word " * 10 + "e.g. Git " + "word " * 14 + "end.", "long-sentence")), 1)
        text = "Wort " * 10 + "z. B. Git " + "wort " * 14 + "ende."
        self.assertEqual(len(self.hits(text, "long-sentence", "--lang", "de")), 1)

    def test_a_full_stop_before_a_lowercase_word_ends_no_sentence(self):
        self.assertEqual(len(self.hits("Word " * 12 + "done. and " + "word " * 12 + "end.", "long-sentence")), 1)

    def test_a_listed_abbreviation_before_a_number_or_a_name_ends_no_sentence(self):
        self.assertEqual(len(self.hits("Word " * 12 + "approx. 5 " + "word " * 12 + "end.", "long-sentence", "--lang", "en")), 1)
        self.assertEqual(len(self.hits("Wort " * 12 + "bzw. Git " + "wort " * 12 + "ende.", "long-sentence", "--lang", "de")), 1)

    def test_a_real_sentence_end_before_a_capital_or_a_number_splits(self):
        self.assertEqual(self.found("Word " * 13 + "done. Next " + "word " * 12 + "end."), [])
        self.assertEqual(self.found("Word " * 13 + "done. 5 " + "word " * 12 + "end."), [])

    def test_the_title_of_a_link_is_not_counted(self):
        text = "Word " + "word " * 21 + '[label](https://example.com/a "a title with many more words") word.'
        self.assertEqual(self.found(text), [])

    def test_german_text(self):
        text = " ".join(["Das"] + ["wort"] * 25) + "."
        self.assertEqual(len(self.hits(text, "long-sentence", "--lang", "de")), 1)

    def test_a_long_sentence_is_quoted_up_to_100_characters(self):
        quote = self.hits(sentence(60), "long-sentence")[0]["quote"]
        self.assertLessEqual(len(quote), 100)
        self.assertTrue(quote.startswith("Word word") and quote.endswith("…"))

    def test_headings_and_tables_are_not_sentences(self):
        self.assertEqual(self.found("# " + sentence(40)), [])
        self.assertEqual(self.found("| " + sentence(40) + " |\n|---|\n"), [])


class Skipped(Case):
    def assert_only_the_last_line(self, text, name="doc.md"):
        findings = self.found(text, "--lang", "en", name=name)
        self.assertEqual([(f["rule"], f["line"]) for f in findings], [("relative-time", len(text.splitlines()))], text)

    def test_fenced_code_is_skipped_with_backticks_tildes_and_longer_fences(self):
        for fence in ("```", "~~~", "````", "```text"):
            with self.subTest(fence=fence):
                closer = fence.rstrip("text")
                self.assertEqual(self.found(f"{fence}\n{BAD}\n{closer}\n"), [])

    def test_a_shorter_fence_inside_does_not_close_a_longer_one(self):
        self.assertEqual(self.found(f"````\n```\n{BAD}\n```\n````\n"), [])

    def test_an_unclosed_fence_runs_to_the_end(self):
        self.assertEqual(self.found(f"```\n{BAD}\n"), [])

    def test_a_fence_inside_a_list_item(self):
        self.assertEqual(self.found(f"- item\n\n  ```\n  {BAD}\n  ```\n"), [])

    def test_text_after_the_fence_is_read_again(self):
        self.assert_only_the_last_line(f"```\n{BAD}\n```\n\n{BAD}")

    def test_inline_code_is_skipped(self):
        self.assertEqual(self.found("Run `currently` and ``currently ` x`` here."), [])

    def test_three_backticks_with_text_after_them_on_one_line_are_inline_code_not_a_fence(self):
        self.assert_only_the_last_line("```inline``` is currently wrong.")

    def test_headings_are_skipped(self):
        self.assertEqual(self.found("# Plan for currently\n\n## Next week as of now\n"), [])

    def test_tables_are_skipped(self):
        self.assertEqual(self.found("| a | currently |\n|---|---|\n| b | as discussed |\n"), [])

    def test_html_comments_are_skipped(self):
        self.assertEqual(self.found("<!-- currently -->\n"), [])
        self.assertEqual(self.found("<!-- first\ncurrently\nsoon -->\n"), [])

    def test_text_next_to_a_comment_on_the_same_line_is_read(self):
        self.assert_only_the_last_line("<!-- x --> currently here")
        self.assert_only_the_last_line("This is currently wrong <!-- soon -->.".replace("<!-- soon -->", "<!-- x -->"))

    def test_a_comment_opener_inside_inline_code_hides_nothing(self):
        self.assert_only_the_last_line(f"Write `<!--` to open one.\n\n{BAD}")

    def test_a_block_quote_is_read(self):
        self.assert_only_the_last_line("> This is currently wrong.")
        self.assertEqual(self.found(f"> ```\n> {BAD}\n> ```\n"), [])
        # The quote marker is not part of the text: a heading or a numbered item inside a quote is one.
        self.assertEqual(self.found("> # Plan for currently\n"), [])
        self.assertEqual(len(self.hits("> 1. " + sentence(21), "long-sentence")), 1)

    def test_front_matter_is_read_line_by_line(self):
        findings = self.found("---\nname: demo\ndescription: This is currently wrong\n---\n")
        self.assertEqual([(f["rule"], f["line"]) for f in findings], [("relative-time", 3)])
        text = "---\nname: " + "word " * 15 + "\ndescription: " + "word " * 15 + "\n---\n"
        self.assertEqual(self.found(text), [])

    def test_asciidoc_blocks_comments_and_headings_are_skipped(self):
        text = ("= Title currently\n\n----\ncurrently\n----\n\n// currently\n\n....\ncurrently\n....\n\n"
                "////\ncurrently\n////\n\nThis is currently wrong.\n")
        self.assertEqual([(f["rule"], f["line"]) for f in self.found(text, "--lang", "en", name="doc.adoc")],
                         [("relative-time", 17)])


class Language(Case):
    def test_auto_picks_german_for_german_text(self):
        hits = self.hits("Der Build ist aktuell rot und das ist nicht gut.", "relative-time")
        self.assertEqual([h["quote"] for h in hits], ["aktuell"])
        self.assertEqual(self.found("Der Build ist currently rot und das ist nicht gut."), [])

    def test_auto_picks_english_for_english_text(self):
        self.assertEqual(len(self.hits("The build is currently red and that is not good.", "relative-time")), 1)
        self.assertEqual(self.found("The build is aktuell red and that is not good."), [])

    def test_one_german_stop_word_is_not_enough(self):
        self.assertEqual(self.found("Der Build läuft aktuell."), [])

    def test_line_40_decides_and_line_41_does_not(self):
        neutral = "Green build.\n"  # no stop word of either language
        german = "Der Build ist aktuell rot und das ist nicht gut.\n"
        self.assertEqual([h["quote"] for h in self.hits(neutral * 39 + german, "relative-time")], ["aktuell"])
        self.assertEqual(self.found(neutral * 40 + german * 5), [])

    def test_german_must_outnumber_english_stop_words(self):
        text = "The build is currently red and the tests are not green. Siehe: der Build ist rot.\n"
        self.assertEqual([h["quote"] for h in self.hits(text, "relative-time")], ["currently"])

    def test_code_and_comments_do_not_decide(self):
        german = "Der Build ist rot und das ist nicht gut.\n"
        text = f"```\n{german * 3}```\n\n<!-- {german.strip()} -->\n\nThe build is currently red and that is not good."
        self.assertEqual([h["quote"] for h in self.hits(text, "relative-time")], ["currently"])

    def test_the_switch_overrides_detection(self):
        hits = self.hits("The build is aktuell red.", "relative-time", "--lang", "de")
        self.assertEqual([h["quote"] for h in hits], ["aktuell"])
        text = "Der Build ist currently rot und das ist nicht gut."
        self.assertEqual([h["quote"] for h in self.hits(text, "relative-time", "--lang", "en")], ["currently"])
        self.assertEqual(self.found("Der Build ist aktuell rot und das ist nicht gut.", "--lang", "en"), [])


class Compare(Case):
    def diff(self, old, new, *args, code=None):
        self.write("old.md", old)
        self.write("new.md", new)
        result = self.run_script(*args, "--compare", "old.md", "new.md")
        items = self.lines(result)
        self.assertEqual(result.returncode, 1 if items else 0, result.stdout)
        if code is not None:
            self.assertEqual(result.returncode, code)
        return items

    def brief(self, items):
        return [(i["kind"], i["item"], i["old_count"], i["new_count"]) for i in items]

    def test_a_dropped_hedge_word_is_found(self):
        items = self.diff("The call takes about 12 ms.", "The call takes 12 ms.")
        self.assertEqual(items, [{"kind": "hedge", "status": "missing", "item": "about", "old_count": 1, "new_count": 0}])

    def test_a_changed_number_is_found_and_the_new_one_is_not_reported(self):
        items = self.diff("The call takes 12 ms.", "The call takes 13 ms.")
        self.assertEqual(self.brief(items), [("number", "12ms", 1, 0)])

    def test_a_unit_with_or_without_a_blank_is_one_item(self):
        self.assertEqual(self.diff("It takes 12 ms and 5 MB.", "It takes 12ms and 5MB."), [])
        self.assertEqual(self.brief(self.diff("It holds 5 MB.", "It holds 5 GB.")), [("number", "5MB", 1, 0)])

    def test_a_number_without_a_known_unit_is_the_number_alone(self):
        self.assertEqual(self.diff("It has 3 tests.", "It has 3 test cases."), [])

    def test_a_single_letter_unit_after_a_blank_counts_only_for_seconds_and_hours(self):
        self.assertEqual(self.brief(self.diff("It takes 5 s.", "It takes 5.")), [("number", "5s", 1, 0)])
        self.assertEqual(self.brief(self.diff("It takes 5 h.", "It takes 5.")), [("number", "5h", 1, 0)])
        self.assertEqual(self.diff("It takes 5 m.", "It takes 5."), [])  # "5 m" with a blank is "5" and a word
        self.assertEqual(self.brief(self.diff("It takes 5m.", "It takes 5.")), [("number", "5m", 1, 0)])

    def test_a_reduced_count_is_found(self):
        items = self.diff("It may fail and may hang.", "It may fail and hangs.")
        self.assertEqual(self.brief(items), [("hedge", "may", 2, 1)])

    def test_something_new_is_not_a_loss(self):
        self.assertEqual(self.diff("It fails.", "It may fail with 3 retries and \"timeout\" and `x`."), [])

    def test_identical_files_exit_0_with_empty_output(self):
        result = self.run_script("--compare", self.write("a.md", "About 5 files, \"x\".\n"), self.write("b.md", "About 5 files, \"x\".\n"))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_quoted_strings_and_inline_code_are_quotes(self):
        for old, new, item in (
            ('The error is "timeout" here.', "The error is a timeout here.", "timeout"),
            ("Der Fehler lautet „Zeit abgelaufen“ hier.", "Der Fehler ist Zeit abgelaufen.", "Zeit abgelaufen"),
            ("The error is “timed out” here.", "The error is timed out.", "timed out"),
            ("Use `retry=3` here.", "Use the retry option here.", "retry=3"),
        ):
            with self.subTest(item=item):
                self.assertEqual(self.brief(self.diff(old, new, "--lang", "en")), [("quote", item, 1, 0)])

    def test_a_quote_that_changed_is_a_loss(self):
        items = self.diff('The error is "timeout".', 'The error is "time out".')
        self.assertEqual(self.brief(items), [("quote", "timeout", 1, 0)])

    def test_numbers_in_code_and_comments_are_ignored_but_tables_count(self):
        self.assertEqual(self.diff("Text.\n\n```\nlimit = 999\n```\n\n<!-- 77 -->\n", "Text.\n"), [])
        items = self.diff("| a | 5 MB |\n|---|---|\n", "| a | |\n|---|---|\n")
        self.assertEqual(self.brief(items), [("number", "5MB", 1, 0)])

    def test_list_and_heading_numbers_are_structure_not_facts(self):
        self.assertEqual(self.diff("## 3.1 Setup\n\n1. A\n2. B\n", "## Setup\n\n- A\n- B\n"), [])

    def test_link_targets_and_urls_hold_no_numbers(self):
        self.assertEqual(self.diff("See [x](https://example.com/v2/10) and https://example.com/a/3.",
                                   "See [x](https://example.com/v3/11) and https://example.com/a/4."), [])

    def test_decimal_signs_and_dates_are_kept_as_written(self):
        self.assertEqual(self.brief(self.diff("It takes 1.5 s.", "It takes 1,5 s.")), [("number", "1.5s", 1, 0)])
        self.assertEqual(self.brief(self.diff("On 2026-11-29 it ran.", "On 2026-11-30 it ran.")), [("number", "29", 1, 0)])

    def test_german_hedge_words(self):
        items = self.diff("Das dauert etwa 5 s und kann scheitern.", "Das dauert 5 s und scheitert.")
        self.assertEqual(self.brief(items), [("hedge", "etwa", 1, 0), ("hedge", "kann", 1, 0)])

    def test_each_language_uses_only_its_own_hedge_list(self):
        self.assertEqual(self.diff("It takes about 5 s.", "It takes 5 s.", "--lang", "de"), [])
        self.assertEqual(self.diff("Das dauert etwa 5 s.", "Das dauert 5 s.", "--lang", "en"), [])

    def test_hedge_words_match_whole_words_without_regard_to_case(self):
        self.assertEqual(self.diff("About 5 files, but a bout of 5 files.", "about 5 files, but a bout of 5 files."), [])

    def test_output_order_is_numbers_then_hedges_then_quotes(self):
        items = self.diff('It may take 5 s and "x" here.', "Nothing.")
        self.assertEqual([i["kind"] for i in items], ["number", "hedge", "quote"])

    def test_item_types(self):
        item = self.diff("It may fail.", "It fails.")[0]
        self.assertEqual(list(item), ["kind", "status", "item", "old_count", "new_count"])
        self.assertIsInstance(item["old_count"], int)
        self.assertIsInstance(item["new_count"], int)


class Header(unittest.TestCase):
    """The agreed header: shebang, PEP 723 block, no dependencies, standard library only."""

    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")

    def test_shebang_is_the_uv_frozen_one(self):
        self.assertEqual(self.source.splitlines()[0], "#!/usr/bin/env -S uv --quiet run --frozen --script")

    def test_pep_723_block(self):
        block = re.search(r"^# /// script\n((?:#.*\n)+?)# ///$", self.source, re.MULTILINE)
        self.assertIsNotNone(block)
        body = block.group(1)
        self.assertIn('requires-python = ">=3.10"', body)
        self.assertIn("dependencies = []", body)
        self.assertIn("[tool.uv]", body)
        self.assertIn('exclude-newer = "30 days"', body)

    def test_only_the_standard_library_is_imported(self):
        modules = set()
        for node in ast.walk(ast.parse(self.source)):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module.split(".")[0])
        self.assertTrue(modules)
        self.assertEqual(modules - set(sys.stdlib_module_names), set())

    def test_the_docstring_names_the_limits(self):
        doc = ast.get_docstring(ast.parse(self.source))
        self.assertIn("What it cannot find", doc)
        self.assertIn("LanguageTool", doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
