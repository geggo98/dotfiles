# Tests: den Skill `testing` laden

Wer Tests schreibt, ändert oder reviewt, lädt zuerst den Skill `testing`. Er beschreibt, wie
Mutationen die Tests prüfen, welche Abdeckung zählt, woher Testdaten kommen, wie
eigenschaftsbasierte Tests und Fuzzing gelenkt werden und wie Tests deterministisch bleiben.
Wer Fehler finden soll, beginnt, nachdem er den Skill `testing` geladen hat, mit einem
agentischen Code-Review und danach einem informellen Korrektheitsbeweis. Erst dann folgen Fuzzing und eigenschaftsbasierte Tests
(Entscheidung des Users vom 04.12.2026; `testing`, `references/finding-bugs.md`).

Für Abdeckung, Abdeckungslücken, Fuzzing, formale Verifikation und testbare Architektur
verweist `testing` auf eigene Skills: `coverage`, `coverage-closure`, `guided-fuzzing`,
`formal-verification` und `testable-architecture`. Kein Test übernimmt seinen Sollwert aus der
Ausgabe des getesteten Codes, außer einem Charakterisierungstest mit der Kennzeichnung
„characterised, not derived“ (Skill `testable-architecture`, `references/legacy-seams.md`) und
einem Snapshot, den ein Mensch als Spezifikation geprüft hat (Skill `testing`,
`references/flaky-and-snapshot-tests.md`); beide zählen nie als geschlossene Lücke. Jeder andere
Test leitet ihn aus einer der Quellen ab, die der Skill
`coverage-closure` im Abschnitt „Two Notes on Every Test“ aufzählt (etwa einer Anforderung,
einem Entwurf oder einem API-Vertrag). Jeder Test, der eine Abdeckungslücke schließt, und jeder
Regressionstest, der einen Fehler oder Fuzz-Fund auf einem schon abgedeckten Zweig festhält,
nennt außerdem diese Quelle und in einem Kommentar seinen Beitrag zur Abdeckung.

- **Herkunft:** vom User am 27.11.2026 festgelegt; die Regel selbst steht im Skill
  `coverage-closure`, Abschnitt „Two Notes on Every Test“. Der Satz zum Finden von Fehlern:
  Entscheidung des Users vom 04.12.2026; Begründung und Grenzen stehen im
  Skill `testing`, `references/finding-bugs.md`, Abschnitt „Origin, Rationale, Limits“.
- **Begründung:** Ohne Beitragsnotiz weiß niemand, welcher Test welche Lücke schließt und
  welcher entbehrlich ist. Ein aus dem Code abgelesener Sollwert bestätigt nur den Code: Die
  Abdeckung steigt, geprüft wird nichts.
- **Grenzen:** Beitragsnotiz und genannte Quelle gelten nur für Lückentests und solche
  Regressionstests, nicht für jeden Test. Gibt es keine Quelle für den Sollwert, ist das ein
  Befund: undokumentiertes Verhalten, toter Code oder defensiver Code. Der Agent meldet ihn
  und fragt den User, welcher Fall vorliegt. Ein Charakterisierungstest hält bloß das heutige
  Verhalten fest und sichert nur eine Refaktorierung ab; danach ersetzt ihn ein Test mit
  abgeleitetem Sollwert, oder er wird gelöscht (Skill `testable-architecture`,
  `references/legacy-seams.md`). Einzelheiten stehen im Skill `coverage-closure`, Abschnitt „Two Notes on Every Test“.

Die Quellen der Skills liegen im nix-darwin-Repository unter
`modules/ai/_files/skills/<name>/`, neben dieser Regel (`modules/ai/_files/rules/`).
