# IntelliJ: zwei Zeilen in `gradle.properties` sind keine eigene Arbeit

IntelliJ IDEA trägt von sich aus diese zwei Zeilen in die `gradle.properties` eines
Gradle-Projekts ein. Sie erscheinen in `git status` und `git diff`, stammen aber
weder vom User noch vom Agenten:

```properties
# Enabled parallel sync for Gradle 9.4+
org.gradle.tooling.parallel=true
```

Die Änderung ist gefahrlos: ignorieren oder mit `git restore -- gradle.properties`
zurücksetzen. Beim nächsten Gradle-Sync schreibt IntelliJ sie wieder hinein, das
Zurücksetzen ist also nur kosmetisch. Nie committen. Das gilt nur, wenn

1. der Diff ausschließlich aus diesen zwei Zeilen besteht. Prüfen mit
   `git diff --no-ext-diff -- gradle.properties`; ohne `--no-ext-diff` liefert git
   unter Umständen kein Unified-Diff, weil difftastic als `diff.external` eingetragen
   ist (konfiguriert in `modules/git.nix` des nix-darwin-Repositorys). Messung dazu:
   Regel `filter-validation.md` im selben Verzeichnis. Und
2. das Projekt IntelliJ-Spuren hat. Prüfen mit
   `ls -d .idea .junie .aiassistant *.iml *.ipr *.iws 2>/dev/null`; `ls` nennt nur
   Treffer, eine leere Ausgabe heißt: keine Spur.

Sonst ist die Änderung womöglich gewollt: nicht anfassen, den User fragen. Nie die
ganze Datei zurücksetzen, wenn darin andere Änderungen stehen.

Spuren laut gitignore-Vorlagen `Global/JetBrains.gitignore` (github/gitignore),
`intellij` und `jetbrains+iml` (gitignore.io); `.junie/` (Coding-Agent Junie) und
`.aiassistant/` (JetBrains AI Assistant) aus eigener Kenntnis. `out/` aus den
Vorlagen fehlt bewusst: auch andere Werkzeuge nutzen es, es belegt kein IntelliJ.

**Herkunft:** Wunsch des Users vom 30.11.2026. **Begründung:** Ohne die Regel halten
Agenten die Zeilen für eigene Arbeit, committen sie mit oder fragen nach.
**Ablauf:** Die Regel entfällt, wenn IntelliJ den Eintrag nicht mehr schreibt oder
Gradle das Property zum Standard macht.
