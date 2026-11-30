"""spec-check.py: the checker contract of the specification skill.

Standard library only. The tests call the script as a subprocess with the running interpreter and
check standard output, exit code and standard error separately. Every fixture is built in a
temporary directory. Every expected value (code, path, line, exit code, count) is derived from the
conventions of the skill, never from the output of the script; the line of a finding is the line
of the fixture text that the convention names.

Each finding code gets a BAD fixture that must fire exactly that code (and nothing else) and a
DECOY that looks similar and must stay quiet. SPEC_CHECK_SCRIPT points the tests at a mutated copy
of the script, to see them red for the right reason.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(os.environ.get(
    "SPEC_CHECK_SCRIPT",
    Path(__file__).parent.parent / "_files/skills/specification/scripts/spec-check.py"))

FINDING = re.compile(r"^(?P<path>[^:\n]+):(?P<line>\d+): (?P<code>[A-Z]+(?:-[A-Z]+)?) ", re.M)
SEP5 = "|---|---|---|---|---|"
GLOSSARY_HEAD = ["| Term | Definition | Origin | Visibility | Context |", SEP5]


def fm(audience="internal", kind="other", lang="en"):
    return ["---", f"audience: {audience}", f"kind: {kind}", f"lang: {lang}", "---"]


def at(lines, needle):
    """1-based line number of the first fixture line that contains needle."""
    for i, line in enumerate(lines, 1):
        if needle in line:
            return i
    raise AssertionError(f"{needle!r} is not in the fixture")


def html(*body, title="DRAFT mock"):
    return ["<!doctype html>", f"<html><head><title>{title}</title></head>", "<body>", *body,
            "</body></html>"]


def flows_file(*ext, steps=("1. Customer adds an item.", "2. Customer pays."), fid="F-01",
               kind="flows"):
    return [*fm(kind=kind), f"## {fid} Place an order", "### Main success scenario", *steps,
            "### Extensions", *ext]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def run_spec(self, files, *args):
        for name, lines in files.items():
            path = self.dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), *args, str(self.dir)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def found(self, result):
        return sorted((m["path"], int(m["line"]), m["code"]) for m in FINDING.finditer(result.stdout))

    def assert_findings(self, files, expected, *args, exit_code):
        result = self.run_spec(files, *args)
        self.assertEqual(self.found(result), sorted(expected), result.stdout)
        self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertRegex(result.stdout, r"(?m)^scan: ")
        return result

    def assert_clean(self, files, *args):
        return self.assert_findings(files, [], *args, exit_code=0)

    def assert_exit_2(self, files, fragment, *args):
        result = self.run_spec(files, *args)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(fragment, result.stderr)
        return result


class BusinessRules(Case):
    def test_a_rule_without_example_fires_and_prose_or_other_fences_do_not_count(self):
        ref = [*fm(kind="reference"), "- **BR-1** Orders above 50.00 ship free."]
        variants = {
            "only prose": ["The rule BR-1 is explained in prose."],
            "table row inside a non-gherkin fence": ["```text", "| BR-1 | 60.00 | free |", "```"],
            "id inside a python fence": ["```python", "# BR-1", "```"],
            "table row of a longer id": ["| BR-12 | 60.00 | free |"],
            "id in a table row of a different rule": ["| BR-2 | 60.00 | free |"],
        }
        for name, other in variants.items():
            with self.subTest(name):
                self.assert_findings({"ref.md": ref, "manual.md": [*fm(), *other]},
                                     [("ref.md", at(ref, "**BR-1**"), "BR-NOEX")], exit_code=1)

    def test_a_rule_with_a_table_row_or_a_gherkin_block_is_quiet(self):
        ref = [*fm(kind="reference"), "- **BR-1** Orders above 50.00 ship free.",
               "* **BR-2** Gift cards ship free.", "**BR-3** Orders of 49.99 pay shipping.",
               "BR-30 is a prose mention of a rule that does not exist.",
               "| BR-3 | 49.99 | pays |"]
        other = [*fm(), "| Order | Rule |", "|---|---|", "| 60.00 | BR-1 |",
                 "```gherkin", "# BR-2", "Scenario: gift card", "```"]
        result = self.assert_clean({"ref.md": ref, "manual.md": other})
        self.assertIn("3 business rules", result.stdout)


class Flows(Case):
    def test_a_reference_to_a_missing_extension_or_flow_fires(self):
        flow = flows_file("- **2a** Payment declined → rejoin 2")
        for ref in ("F-01/3b", "F-01/1a", "F-09/2a"):
            with self.subTest(ref):
                manual = [*fm(), f"See {ref} for the case."]
                self.assert_findings({"flows.md": flow, "manual.md": manual},
                                     [("manual.md", at(manual, ref), "FLOW-REF")], exit_code=1)

    def test_existing_references_and_lookalikes_are_quiet(self):
        flow = flows_file("- **2a** Payment declined → rejoin 2")
        manual = [*fm(), "See F-01/2a for the declined case and F-1/2a with a short id.",
                  "A flow F-01 alone and F-01/2 without a letter are no references.",
                  "```", "F-01/2a", "```"]
        result = self.assert_clean({"flows.md": flow, "manual.md": manual})
        self.assertIn("1 flows", result.stdout)
        self.assertIn("1 extensions", result.stdout)

    def test_an_extension_without_exactly_one_ending_fires(self):
        variants = {
            "no arrow": "- **2a** Payment declined, the customer leaves",
            "arrow without ending": "- **2a** Payment declined → later",
            "two endings": "- **2a** Payment declined → success → failure",
        }
        for name, ext in variants.items():
            with self.subTest(name):
                flow = flows_file(ext)
                self.assert_findings({"flows.md": flow}, [("flows.md", at(flow, "**2a**"), "FLOW-END")],
                                     exit_code=1)

    def test_all_six_endings_in_both_languages_are_quiet(self):
        steps = tuple(f"{n}. Step {n}." for n in range(1, 7))
        flow = flows_file(
            "- **1a** Stock low: ask → rejoin 2", "- **2a** Slow: wait → weiter bei 3",
            "- **3a** Coupon applied → success", "- **4a** Gutschein eingelöst → Erfolg",
            "- **5a** Payment declined → failure", "- **6a** Kunde bricht ab → Abbruch",
            "- **1b** Stock low (see → note), customer waits → failure", steps=steps)
        result = self.assert_clean({"flows.md": flow})
        self.assertIn("7 extensions", result.stdout)

    def test_german_headings_are_read(self):
        flow = [*fm(kind="flows", lang="de"), "## F-02 Bestellung aufgeben", "### Hauptablauf",
                "1. Kunde wählt aus.", "2. Kunde zahlt.", "### Erweiterungen",
                "- **2a** Zahlung abgelehnt → weiter bei 2", "- **2b** Kein Betrag"]
        self.assert_findings({"flows.md": flow}, [("flows.md", at(flow, "**2b**"), "FLOW-END")],
                             exit_code=1)

    def test_an_extension_on_a_step_the_flow_does_not_have_fires(self):
        flow = flows_file("- **2a** Declined → rejoin 2", "- **7a** Odd → failure")
        self.assert_findings({"flows.md": flow}, [("flows.md", at(flow, "**7a**"), "FLOW-STEP")],
                             exit_code=1)

    def test_steps_and_extensions_in_different_files_are_joined(self):
        manual = [*fm(kind="manual"), "## F-01 Place an order", "### Main success scenario",
                  "1. Customer adds an item.", "2. Customer pays."]
        catalogue = [*fm(kind="flows"), "## F-01 Place an order", "### Extensions",
                     "- **2a** Payment declined → rejoin 2"]
        self.assert_clean({"manual.md": manual, "catalogue.md": catalogue})

    def test_a_flow_with_steps_and_no_extension_is_a_warning(self):
        flow = flows_file()
        files = {"flows.md": flow}
        self.assert_findings(files, [("flows.md", at(flow, "## F-01"), "FLOW-NOEXT")], exit_code=0)
        self.assert_findings(files, [("flows.md", at(flow, "## F-01"), "FLOW-NOEXT")], "--strict",
                             exit_code=1)

    def test_flow_lookalikes_do_not_open_a_flow(self):
        fenced = [*fm(), "```", "## F-05 Example", "### Main success scenario", "1. A step.", "```"]
        no_steps = [*fm(kind="flows"), "## F-06 Idea only", "Nothing decided yet."]
        result = self.assert_clean({"fenced.md": fenced, "idea.md": no_steps})
        self.assertIn("1 flows", result.stdout)  # only F-06, which has no steps and so no warning


class Glossary(Case):
    def test_invalid_tags_fire(self):
        gl = [*fm(kind="glossary"), *GLOSSARY_HEAD,
              "| Order | A purchase | borrowed | user | Shop |",
              "| Basket | Items before checkout | general | public | Shop |",
              "| Parcel | A shipped box | coined | internal | Shipping |"]
        self.assert_findings({"glossary.md": gl}, [("glossary.md", at(gl, "| Order"), "GLO-TAG"),
                                                   ("glossary.md", at(gl, "| Basket"), "GLO-TAG")],
                             exit_code=1)

    def test_valid_tags_and_german_headers_are_quiet(self):
        en = [*fm(kind="glossary"), "| Term | Definition | Origin | Visibility | Context | User wording |",
              "|---|---|---|---|---|---|", "| Order | A purchase | general | user | Shop | |",
              "| Ledger | Booking record | coined | internal | Shop | account statement |"]
        de = [*fm(kind="glossary", lang="de"),
              "| Begriff | Definition | Herkunft | Sichtbarkeit | Kontext | Anwender-Wortlaut |",
              "|---|---|---|---|---|---|", "| Bestellung | Ein Kauf | general | user | Shop | |"]
        result = self.assert_clean({"en.md": en, "de.md": de})
        self.assertIn("3 glossary terms", result.stdout)

    def test_a_term_defined_twice_fires_also_across_files_and_in_other_case(self):
        a = [*fm(kind="glossary"), *GLOSSARY_HEAD, "| Order | A purchase | general | user | Shop |",
             "| order | Same word again | general | user | Shop |"]
        b = [*fm(kind="glossary"), *GLOSSARY_HEAD, "| ORDER | Third time | general | user | Shop |"]
        self.assert_findings({"a.md": a, "b.md": b},
                             [("a.md", at(a, "| order"), "GLO-DUP"), ("b.md", at(b, "| ORDER"), "GLO-DUP")],
                             exit_code=1)

    def test_terms_that_only_share_words_are_quiet(self):
        gl = [*fm(kind="glossary"), *GLOSSARY_HEAD, "| Order | A purchase | general | user | Shop |",
              "| Order line | One item | general | user | Shop |"]
        self.assert_clean({"glossary.md": gl})


class Leaks(Case):
    GLOSSARY = [*fm("user", "glossary"), *GLOSSARY_HEAD,
                "| Ledger | The ledger keeps bookings | coined | internal | Shop |",
                "| Order | A purchase | general | user | Shop |"]

    def test_an_internal_term_in_a_user_text_or_a_visible_mock_text_fires(self):
        manual = [*fm("user", "manual"), "# Manual", "The Ledger shows your balance."]
        mock = html("<p>Our ledger shows the balance.</p>")
        self.assert_findings({"glossary.md": self.GLOSSARY, "manual.md": manual, "mock.html": mock},
                             [("manual.md", at(manual, "Ledger"), "LEAK"),
                              ("mock.html", at(mock, "<p>"), "LEAK")], exit_code=1)

    def test_lookalikes_are_quiet(self):
        user_ok = [*fm("user", "manual"), "Ledgers and subledger are different words.",
                   "The order shows your balance, a user term."]
        internal = [*fm("internal", "manual"), "The ledger is booked nightly."]
        no_front_matter = ["The ledger without front matter counts as internal."]
        mock = html('<p class="ledger" data-x="ledger">Ledgers and subledger</p>',
                    "<!-- ledger -->", "<script>var ledger = 1;</script>",
                    "<style>.ledger { color: black }</style>")
        result = self.assert_clean({"glossary.md": self.GLOSSARY, "user.md": user_ok,
                                    "internal.md": internal, "plain.md": no_front_matter,
                                    "mock.html": mock})
        self.assertIn("1 mock html files", result.stdout)


class Links(Case):
    def test_a_relative_link_to_a_missing_file_fires(self):
        for target in ("missing.md", "sub/missing.md#top", "../outside.md"):
            with self.subTest(target):
                doc = [*fm(), f"See [it]({target}) for details."]
                self.assert_findings({"doc.md": doc}, [("doc.md", at(doc, "[it]"), "LINK")], exit_code=1)

    def test_resolvable_and_foreign_links_are_quiet(self):
        doc = [*fm(), "See [a](other.md), [b](other.md#part), [c](sub/deep.md \"title\"),",
               "[d](http://example.org/x), [e](https://example.org/y), [f](mailto:a@b.example),",
               "[g](#top), and `[h](nowhere.md)` as code.", "```", "[i](nowhere.md)", "```"]
        result = self.assert_clean({"doc.md": doc, "other.md": [*fm()], "sub/deep.md": [*fm()]})
        self.assertIn("7 links", result.stdout)  # a to g; the inline code and the fence do not count


class MockHtml(Case):
    def test_each_network_reach_fires_once(self):
        variants = {
            "src https": '<img src="https://cdn.example/a.png" alt="">',
            "href protocol relative": '<link rel="stylesheet" href="//cdn.example/x.css">',
            "url() http": '<p style="background: url(http://example.org/y.png)">x</p>',
            "@import": "<style>@import 'theme.css';</style>",
            "script src": '<script src="app.js"></script>',
            "anchor https": '<a href="https://example.org">out</a>',
        }
        for name, line in variants.items():
            with self.subTest(name):
                mock = html(line)
                self.assert_findings({"doc.md": [*fm()], "mock.html": mock},
                                     [("mock.html", at(mock, line), "MOCK-NET")], exit_code=1)

    def test_self_contained_lookalikes_are_quiet(self):
        mock = html('<a href="#screen2">next</a>', '<img src="data:image/png;base64,AAAA" alt="">',
                    "<script>document.title += '';</script>", '<img src="shot.png" alt="">',
                    '<p style="background: url(shot.png)">See http://example.org in text.</p>')
        md = [*fm(), "A Markdown link [out](https://example.org) is allowed."]
        self.assert_clean({"doc.md": md, "mock.html": mock})

    def test_a_mock_without_a_draft_marker_fires(self):
        for name, mock in {
            "no marker": html("<p>Welcome</p>", title="Shop"),
            "marker in a comment": html("<!-- DRAFT -->", "<p>Welcome</p>", title="Shop"),
            "marker in an attribute": html('<p data-state="DRAFT">Welcome</p>', title="Shop"),
            "marker in a script": html("<script>var s = 'DRAFT';</script>", title="Shop"),
        }.items():
            with self.subTest(name):
                self.assert_findings({"doc.md": [*fm()], "mock.html": mock},
                                     [("mock.html", 1, "MOCK-DRAFT")], exit_code=1)

    def test_a_marker_in_the_title_or_in_the_visible_text_is_quiet(self):
        self.assert_clean({"doc.md": [*fm()], "a.html": html("<p>Welcome</p>", title="DRAFT shop"),
                           "b.html": html("<p>ENTWURF</p>", title="Shop")})


class Implementation(Case):
    def test_implementation_words_in_a_user_text_are_a_warning(self):
        doc = [*fm("user", "manual"), "Your data lives in a database.", "The REST endpoint answers."]
        expected = [("doc.md", at(doc, "database"), "IMPL"), ("doc.md", at(doc, "REST"), "IMPL"),
                    ("doc.md", at(doc, "REST"), "IMPL")]
        self.assert_findings({"doc.md": doc}, expected, exit_code=0)
        self.assert_findings({"doc.md": doc}, expected, "--strict", exit_code=1)

    def test_lookalikes_are_quiet(self):
        user = [*fm("user", "manual"), "Please rest and enjoy the classroom and databasement.",
                "```", "database REST Kafka SQL", "```"]
        internal = [*fm("internal", "manual"), "The database and the REST endpoint."]
        self.assert_clean({"user.md": user, "internal.md": internal}, "--strict")


class OpenQuestions(Case):
    DOC = [*fm(), "# Spec", "## Open questions",
           "- Does a gift voucher count as a discount? [owner: product]",
           "- Is tax shown per line?", "## Next section", "- Not a question."]

    def test_without_strict_open_questions_are_counted_not_reported(self):
        result = self.assert_clean({"spec.md": self.DOC})
        self.assertIn("2 open questions", result.stdout)

    def test_strict_reports_every_item_in_both_languages(self):
        de = [*fm(lang="de"), "# Spezifikation", "### Offene Fragen",
              "- Zählt ein Gutschein als Rabatt? [owner: Produkt]"]
        self.assert_findings({"spec.md": self.DOC, "de.md": de},
                             [("spec.md", at(self.DOC, "gift voucher"), "OPEN"),
                              ("spec.md", at(self.DOC, "tax shown"), "OPEN"),
                              ("de.md", at(de, "Gutschein"), "OPEN")], "--strict", exit_code=1)

    def test_lookalikes_are_quiet_even_in_strict_mode(self):
        doc = [*fm(), "# Spec", "Open questions are tracked in the tracker.",
               "## Open questions are tracked elsewhere", "- Not an item.",
               "```", "## Open questions", "- Fenced item", "```"]
        self.assert_clean({"spec.md": doc}, "--strict")


class ScanSawNothing(Case):
    def test_an_empty_directory_exits_2(self):
        result = self.assert_exit_2({}, "no .md files")
        self.assertIn("0 markdown files", result.stdout)

    def test_a_directory_with_only_a_mock_exits_2(self):
        self.assert_exit_2({"mock.html": html("<p>x</p>")}, "no .md files")

    def test_a_glossary_without_a_table_exits_2(self):
        self.assert_exit_2({"glossary.md": [*fm(kind="glossary"), "Terms are listed here, later."]},
                           "glossary")

    def test_a_glossary_table_with_other_columns_exits_2(self):
        self.assert_exit_2({"glossary.md": [*fm(kind="glossary"), "| Name | Notes |", "|---|---|",
                                            "| Order | A purchase |"]}, "glossary")

    def test_a_reference_without_rules_exits_2(self):
        self.assert_exit_2({"ref.md": [*fm(kind="reference"), "Rules are written elsewhere."]},
                           "reference")

    def test_a_flows_file_without_flows_exits_2(self):
        self.assert_exit_2({"flows.md": [*fm(kind="flows"), "1. A step without a flow heading."]},
                           "flows")

    def test_an_unknown_front_matter_value_exits_2(self):
        self.assert_exit_2({"ref.md": [*fm(kind="refrence"), "- **BR-1** A rule."]}, "kind")

    def test_exit_2_beats_findings(self):
        files = {"empty.md": [*fm(kind="glossary")], "bad.md": [*fm(), "[x](gone.md)"]}
        result = self.run_spec(files)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.found(result), [("bad.md", 6, "LINK")])

    def test_a_missing_directory_and_a_missing_argument_exit_2(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.dir / "nope")],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertTrue(result.stderr.strip())
        result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertTrue(result.stderr.strip())

    def test_a_populated_spec_does_not_exit_2(self):
        gl = [*fm(kind="glossary"), *GLOSSARY_HEAD, "| Order | A purchase | general | user | Shop |"]
        ref = [*fm(kind="reference"), "- **BR-1** A rule.", "| BR-1 | x |"]
        result = self.assert_clean({"gl.md": gl, "ref.md": ref, "flows.md": flows_file("- **2a** x → failure")})
        self.assertIn("result: 0 findings, 0 warnings", result.stdout)


class Contract(Case):
    def test_the_front_matter_lines_are_not_content_and_the_path_is_relative_to_the_dir(self):
        doc = [*fm(), "[x](gone.md)"]
        result = self.assert_findings({"sub/doc.md": doc}, [("sub/doc.md", 6, "LINK")], exit_code=1)
        self.assertRegex(result.stdout, r"(?m)^sub/doc\.md:6: LINK ")

    def test_findings_come_in_path_and_line_order_before_the_summary(self):
        b = [*fm(), "[x](gone.md)", "", "[y](gone.md)"]
        a = [*fm(), "", "[z](gone.md)"]
        result = self.assert_findings({"b.md": b, "a.md": a},
                                      [("a.md", 7, "LINK"), ("b.md", 6, "LINK"), ("b.md", 8, "LINK")],
                                      exit_code=1)
        lines = result.stdout.splitlines()
        self.assertEqual([l.split(" ")[0] for l in lines[:3]], ["a.md:7:", "b.md:6:", "b.md:8:"])
        self.assertTrue(lines[3].startswith("scan: ") and lines[4].startswith("result: "))

    def test_the_script_uses_only_the_standard_library(self):
        import ast
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module.split(".")[0])
        self.assertTrue(modules)
        self.assertEqual(modules - set(sys.stdlib_module_names), set())


if __name__ == "__main__":
    unittest.main(verbosity=2)
