# Kaltes Gegenlesen: frische Leser prüfen einen Entwurf, bevor er die Sitzung verlässt

## Contents

- [1. Geltung und Umfang](#1-geltung-und-umfang)
- [2. Vorprüfung ohne Modell](#2-vorprüfung-ohne-modell)
- [3. Rollen und Briefs](#3-rollen-und-briefs)
- [4. Kategorien](#4-kategorien)
- [5. Schwere](#5-schwere)
- [6. Der Ablauf einer Runde](#6-der-ablauf-einer-runde)
- [7. Abbruchregeln und die Frage an den User](#7-abbruchregeln-und-die-frage-an-den-user)
- [8. Herkunft, Begründung, Grenzen](#8-herkunft-begründung-grenzen)
- [Quellen](#quellen)

Ein Text, der die Sitzung verlässt, muss ohne sie verständlich sein. Der Schreiber kann das
nicht beurteilen, denn er weiß, was im Text fehlt. Deshalb lesen Agenten, die die Sitzung nie
gesehen haben, den ganzen Entwurf und melden nur Funde, und der Autor behebt, was sie melden.
Diese Datei ist die deutsche Fassung von `cold-review.en.md` und vollständig; ein Agent, der
einen deutschen Text prüft, braucht nur sie. Sie ergänzt deutsche Formen (Abschnitt 2). Fällt
ihm ein Widerspruch zur englischen Datei auf, folgt er der englischen und meldet den
Widerspruch im Ergebnis; beide Dateien pflegt der Eigentümer des Skills. `SKILL.md` sagt nur, wann das Gegenlesen gilt.

Das ist eine Adaption der englischen Fassung `cold-review.en.md`, keine Übersetzung. Die
Kennungen der Kategorien und Schweregrade bleiben englisch, weil Skripte sie zählen. Die
zitierten Studien messen englische Texte und englischsprachige Modelle; für deutsche Texte ist
ihre Wirkung übertragen, nicht gemessen.

Fünf Begriffe in dieser Datei:

- **Schreiber:** das Modell, das den Text entworfen hat.
- **Autor:** der Agent, dem der Entwurf gehört. Er hat die Fakten, steuert die Prüfung und
  entscheidet über jeden Fund. Oft ist der Autor zugleich der Schreiber.
- **Prüfer:** ein frischer Agent, der den Entwurf liest und Funde meldet. Er schreibt den Text
  nicht um.
- **Aufrufer:** der Agent oder User, der den Lauf des Autors gestartet hat. Er startet die
  Prüfer, falls der Autor es nicht kann (Abschnitt 3).
- **Ergebnis:** der Bericht oder die Übergabenachricht des Autors an den Aufrufer, nie der
  veröffentlichte Text. Offene Funde und die Markierung `unreviewed` stehen hier.

## 1. Geltung und Umfang

Das Gegenlesen gilt für die Zeilen "For people" und "Durable for agents" der Tabelle in
`SKILL.md`, Abschnitt "Which Model Writes": Tickets, Pull-Request-Texte, ADRs,
Entwurfsdokumente, READMEs, Runbooks, Berichte, Skills, Regeln, Memory-Notizen. Ein Text, der
in keine Zeile dieser Tabelle passt, gilt als "For people" und wird gegengelesen.

Nicht gegengelesen werden:

- Antworten im laufenden Gespräch, denn dort kennt der Leser den Zusammenhang;
- vorübergehender Text für Agenten (Briefs, Zwischenergebnisse, JSON) und
  Commit-Nachrichten, denn niemand verlässt sich ungeprüft darauf (Schlussfolgerung);
- Code-Kommentare, Docstrings sowie Log- und Exception-Meldungen für Entwickler, denn der Code
  daneben liefert den Zusammenhang (`SKILL.md`, Abschnitt "Which Model Writes").

**Wie viele Prüfer ein Text bekommt:** drei Agenten, einer je Rolle, für ein ADR, eine README,
ein Runbook, einen Skill oder eine Regel und für jeden Text, der länger als etwa eine Seite
ist; jeder andere Text bekommt einen Agenten mit den Prüflisten aller drei Rollen.

Die Grenze von etwa einer Seite ist die Entscheidung des Eigentümers des Skills vom
2026-11-29; keine Messung setzt sie. Dass ein Agent bis etwa eine Seite alle Prüflisten
zugleich im Blick hält, ist eine Schlussfolgerung.

Bei einer Gruppe von Dateien, etwa einem Skill mit Referenzen, ist der Text jede geänderte
Datei als Ganzes; die übrigen Dateien der Gruppe sind mitgespeicherte Dokumente für den Brief.

## 2. Vorprüfung ohne Modell

Diese Schritte führt der Autor aus; Prüfer melden nur Funde.

Vor der ersten Runde läuft die mechanische Vorprüfung. Sie kostet kein Modell und räumt die Funde
ab, an die ein Prüfer sonst seine Aufmerksamkeit verlöre.

    uv run --frozen <Skill-Verzeichnis>/scripts/prose-precheck.py --lang auto --root <Repo> DATEI...

`<Skill-Verzeichnis>`: das Verzeichnis von `SKILL.md`. `<Repo>`: die Wurzel des Repositorys,
dessen Pfade der Text nennt; für einen Text, der keine Pfade eines Repositorys nennt, ein
beliebiges Verzeichnis, und Funde `missing-path` entfallen dann.

Das Skript liest nur Dateien. Text, der noch keine Datei ist, etwa ein Ticket-Text oder ein
Review-Kommentar, der in ein Werkzeug getippt wird, kommt zuerst in eine Scratch-Datei; die
Vorprüfung läuft über diese Datei.

- Ausgabe: ein JSON-Objekt je Zeile auf der Standardausgabe, mit `file`, `line`, `rule`,
  `severity` (`high` oder `low`), `message`, `quote`.
- Regeln: `relative-time`, `back-reference`, `unexpanded-abbreviation`, `missing-path`,
  `unlinked-ticket`, `long-sentence`. `--root` nennt das Verzeichnis, gegen das `missing-path`
  Pfade auflöst.
- Exit-Code 0: keine Funde. 1: Funde. 2: falscher Aufruf oder unlesbare Datei; die
  Standardausgabe bleibt dann leer, der Grund steht auf der Standardfehlerausgabe.

Den Exit-Code prüfen, nicht nur die Ausgabe. Auch Exit 2 gibt nichts aus, und eine leere Ausgabe
heißt dann "nichts geprüft", nicht "sauber" (globale Regel `filter-validation.md`). Exit 2
wegen eines falschen Aufrufs oder einer unlesbaren Datei: den Aufruf korrigieren und die
Vorprüfung erneut laufen lassen. Falls die Vorprüfung gar nicht laufen kann (kein `uv`), dann
die Runden trotzdem durchführen und `precheck not run: <Grund>` an den Anfang des Ergebnisses
schreiben.

Jeden Fund `high` beheben oder begründen, warum er nicht zutrifft. Jeden Fund `low` abwägen.
Falls dein Modell den Text nicht schreiben darf, dann schicke die Funde an den Schreiber wie in
Abschnitt 6, Schritt 4. Jeden Grund, warum ein Fund nicht zutrifft, ins Ergebnis schreiben.
Funde der Vorprüfung zählen nicht als Prüfrunde.

Das Skript arbeitet mechanisch. Es erkennt keine Bedeutung, keine fehlenden Schritte und nicht,
ob der Leser einen Begriff kennt. Das deutsche Passiv bleibt LanguageTool überlassen, und das ist
optional:

    languagetool-commandline -l de-DE -e PASSIVE_SENTENCE_DE,FILLER_WORDS_DE DATEI

Bereitstellen über den Skill `nix-shell`. Offline gemessen am 2026-11-29: LanguageTool 6.6 fand
4 von 9 Passivsätzen (ca. 44 %), ein naiver regulärer Ausdruck 2 von 9 (ca. 22 %). Der Ausdruck
meldete außerdem jeden Futursatz ("wird morgen gehen") als Passiv. Übersehen haben
beide unter anderem "ist zu prüfen", "lässt sich" und "bekommt … zugeschickt"; diese Formen
bleiben Sache der Prüfer (Rolle Konsistenz, Prüfung von Akteur, Auslöser und Zweck).

## 3. Rollen und Briefs

Jede Rolle ist ein frischer Agent ohne Zugriff auf die Sitzung: in Claude Code das `Agent`-Tool
mit `subagent_type: "general-purpose"`, nie ein Fork (ein Subagent, der den Verlauf der
Sitzung erbt); in einem Workflow-Skript ein einfacher Aufruf von
`agent()`.

| Rolle | Aufgabe | Prüfliste |
|---|---|---|
| Abschluss | Jeder Begriff ist für den Leser Allgemeinwissen oder im Text definiert; nichts zeigt auf die Sitzung | die Kategorien in Abschnitt 4, Gruppe A |
| Leser-Test | (a) Nachformulieren: je Abschnitt in eigenen Worten sagen, was dort behauptet und verlangt wird, dazu die offenen Fragen und jede Stelle, an der geraten werden musste. (b) Ablauftest: jede Anleitung nur mit dem Dokument durchgehen und jeden Schritt melden, für den eine Annahme nötig war. (c) Textart: Jedes Kapitel, oder ein kurzer Text als Ganzes, bleibt bei einer Diátaxis-Art (`mixed-diataxis`) | document-kinds.de.md, "Fragen zur Einordnung eines Kapitels" |
| Konsistenz | Zeit, Logik, Akteure, Auslöser, Zwecke | consistency.de.md, "Checkliste für Prüfer"; statements.de.md, "7. Prüfung Akteur, Auslöser, Zweck" |

Ein Skill kann eine vierte Rolle mit eigener Prüfliste und eigener Kategorie hinzufügen; der Autor startet sie als frischen Agenten mit demselben Brief wie die anderen Rollen, und ihre Funde folgen Abschnitt 4 und den Abbruchregeln aus Abschnitt 7 (Freigabe des Eigentümers des Skills vom 2026-11-30).

Der Ablauftest führt Schritte nur aus, wo das gefahrlos geht: in einem Scratch-Verzeichnis oder
einer Sandbox, nie gegen gemeinsam genutzte Systeme. Sonst liest er die Schritte und meldet, was
er annehmen müsste (Schlussfolgerung).

Keine Rolle spielt eine Anfängerin. Mit einer Persona-Anweisung liefern Modelle fast fehlerfreie
Leistung statt der einer Anfängerin; die fehlende Vorkenntnis lässt sich so nicht nachstellen.

Prüfer laufen auf Opus; ohne Anthropic-Modell (Codex, opencode) auf einem Modell der
Sol-Klasse (globale Regel `model-selection.md`). `model` steht in jedem Aufruf ausdrücklich, denn
ohne diese Angabe erbt der Agent das Modell der Sitzung. In Codex startet jeder Prüfer als
frischer Teillauf, wie in [delegation](delegation.md), Abschnitt 7:

    codex exec -m <Modell der Sol-Klasse> -o REPORT - < BRIEF

Falls du keinen frischen Agenten mit einem Modell für Prüfer starten kannst, dann gib den
Entwurf an den Aufrufer (den Agenten oder User, der deinen Lauf gestartet hat), mit
`unreviewed` als erster Zeile deines Ergebnisses (deines Berichts oder deiner
Übergabenachricht, nie des Textes selbst), und veröffentliche nichts. Ein Aufrufer, der die
Runden durchführt, entfernt die Markierung; ein User als Aufrufer kann auch einen Lauf ohne
Terminal wählen ([delegation](delegation.md), Abschnitt 4).

**Der Brief an die Prüfer enthält:** der Pfad der aktuellen Fassung; der vorgesehene Leser, und zwar der
Leser mit dem geringsten Vorwissen, der nach dem Text handeln muss; wo die mitgespeicherten
Dokumente liegen (Repository-Pfad, Wiki-Bereich, Ticket-Projekt) oder "keine", dann muss jeder
Begriff im Text definiert sein; die Rolle und ihre Prüfliste; das Ausgabeformat (Zitat,
Kategorie, Schwere, Korrektur, beim Leser-Test dazu die Nachformulierung).

**Der Brief an die Prüfer darf nicht enthalten:** eine Zusammenfassung der Sitzung; Hinweise auf Schwachstellen;
eine Liste der Begriffe, die der Autor für bekannt hält; frühere Funde; der Diff oder eine Liste
der Änderungen; die Fakten des Autors. Alles im Brief ist Wissen, das der echte Leser nicht hat.

Ein Verweis auf ein Glossar oder ein anderes Dokument zählt nur dann als Definition, falls das
Dokument zusammen mit diesem gespeichert ist (gleiches Repository, gleiches Ticketsystem, gleiches
Wiki) und der Text sagt, wo es liegt.

## 4. Kategorien

Jeder Fund trägt genau eine Kategorie. Die Kennungen stehen fest, weil das Workflow-Skript
([delegation](delegation.md), Abschnitt 8) sie zählt.

**A. Abschluss** (Prüfer: Abschluss)

- `undefined-term`: ein Begriff, eine Abkürzung, eine Option oder ein Komponentenname von
  außerhalb des Teams, der für den Leser weder Allgemeinwissen noch im Text definiert ist.
- `internal-jargon`: ein Name, den es im Repository oder im Team gibt (Modul, Spitzname eines
  Hosts, Teamkürzel) und der ohne Definition oder mitgespeicherten Verweis steht.
- `session-coinage`: ein Name, der in der Sitzung entstanden ist und nirgends gespeichert ist:
  ein Spitzname für einen Ansatz, eine Variable, ein Branch, ein "Plan B", "die erste Option".
- `dangling-reference`: ein Rückverweis ohne Ziel im Dokument: "wie besprochen", "oben", "der
  frühere Befund", "diese Änderung", falls der Text nie sagt, welche.
- `locator-missing`: eine Kennung ohne Fundort: ein Ticketschlüssel, eine PR-Nummer oder ein
  Dateipfad, den der Leser allein mit dem Text nicht öffnen kann.

**B. Leser** (Prüfer: Leser-Test, sofern nicht anders vermerkt)

- `unanswered-question`: eine Frage, die der Leser stellen muss, um zu verstehen oder zu handeln,
  und die der Text nicht beantwortet.
- `writer-only-knowledge`: vergibt der Autor, kein Prüfer. Die Nachformulierung weicht von den
  Fakten des Autors ab; der Text stützt sich also auf Wissen, das nur der Schreiber hatte.
- `mixed-diataxis`: ein Kapitel vermischt Textarten über das hinaus, was
  [Textarten](document-kinds.de.md), Fragen 5 bis 7, erlauben (etwa ein Handlungsschritt in
  einer Referenztabelle, Frage 6).

**C. Aussagen und Konsistenz** (Prüfer: Konsistenz)

- `non-causal-condition`: eine Bedingung, die sich nur mit Wissen über die Zukunft entscheiden
  lässt ("wenn der Anrufer die letzte Ziffer eingegeben hat").
- `passive-no-actor`: ein Passivsatz, dessen Akteur der Leser braucht und nicht erschließen kann.
  In einer Anleitung ist jeder Schritt, dessen Akteur der Leser nicht aus dem Schritt selbst
  erkennen kann, `passive-no-actor`, `high` (statements.de.md, Abschnitt 7 "Prüfung Akteur, Auslöser, Zweck").
- `missing-trigger`: eine Handlung ohne das Ereignis oder den Zustand, der sie auslöst.
- `missing-purpose`: eine Regel oder ein Schritt ohne den Grund, den der Leser braucht, um sie
  auf einen neuen Fall anzuwenden.
- `missing-bound`: ein Warten, eine Wiederholung oder ein Versprechen ohne Grenze
  ("irgendwann", "bis es klappt", "nie") oder ein Timeout, der nicht sagt, was nach seinem
  Ablauf geschieht (der begrenzte Fall aus Abschnitt 5, `low`).
- `unsourced-fact`: eine Tatsache, die sich ändern kann, ohne absolutes Datum, Quelle oder
  Gewissheitsgrad (consistency.de.md, "Datum, Quelle, Gewissheit").
- `inconsistency`: ein Konzept unter zwei Begriffen, zwei Einheiten, Zahlen oder Zählungen, die
  nicht zusammenpassen, Schritte, die ein Ergebnis nutzen, bevor es entsteht, zwei Regeln mit
  überlappendem Geltungsbereich und verschiedenem Ergebnis, oder eine Aussage, die den Fakten
  oder einem mitgespeicherten Dokument widerspricht.
- `lost-qualifier`: vergibt der Autor, kein Prüfer, denn Prüfer sehen die alte Fassung nie.
  Eine Zahl, ein Zitat oder eine Einschränkung ("etwa", "kann", "gemessen am"), die eine
  Änderung gestrichen oder gewisser formuliert hat. Quellen: `prose-precheck.py --compare` und
  die eigene Prüfung des Autors (Abschnitt 6).

## 5. Schwere

Die Schwere richtet sich nach der Wirkung auf den Leser, nicht nach der Kategorie. Eine
Schwere, die dieser Skill für einen Fall nennt, ist das Minimum; die Definitionen unten heben
sie auf `blocking`, falls der Leser falsch handeln würde.

- **blockierend** (`blocking`): Der Leser handelt falsch oder kann nicht handeln; eine Tatsache
  ist falsch; zwei Regeln liefern für denselben Fall verschiedene Ergebnisse. Beispiel: Ein
  Runbook-Schritt nutzt ein Token, das erst ein späterer Schritt erzeugt.
- **hoch** (`high`): Der Leser muss raten oder nachfragen, und ein späterer Leser liest die Stelle
  wahrscheinlich falsch. Beispiel: "Den Worker neu starten" in einem System mit drei Arten von
  Workern.
- **niedrig** (`low`): Das Lesen dauert länger, aber der Leser kommt allein mit dem Text weiter.
  Beispiel: Eine Abkürzung wird erst beim zweiten Vorkommen ausgeschrieben.

Zwei Fälle von Warten und Wiederholen sehen ähnlich aus und bekommen verschiedene Schweren:

- **Begrenzt, letztes Scheitern nicht beschrieben:** eine Wiederholung oder ein Timeout mit
  Obergrenze, dessen letztes Scheitern der Text nicht beschreibt. Beispiel: "Der Client
  versucht es nach 5 s noch einmal." Das ist ein fehlendes Detail: `low`, außer der fehlende
  Fehlerweg lässt den Leser falsch handeln; dann `blocking`.
- **Unbegrenzt:** ein Warten oder Versprechen ganz ohne Grenze ("irgendwann", "bis es
  klappt", "nie"). Beispiel: "Der Client wiederholt die Anfrage, bis der Server antwortet."
  Ohne Grenze lässt sich nichts entscheiden und nichts testen; das ist `missing-bound`,
  `high`; `blocking`, falls der Leser danach falsch handeln würde.

Im Schema des Workflow-Skripts ([delegation](delegation.md), Abschnitt 8) stehen die Werte `blocking`, `high`, `low`.

**Kein Mangel.** Diese Muster sehen aus wie Funde und sind keine. Meldet ein Prüfer trotzdem
eines, dann höchstens mit der Schwere `low`. Die Beispiele sind erfunden.

- Ein Auslöser, der ein jetzt bestehender und jetzt entscheidbarer Zustand ist: "Solange die
  Import-Warteschlange leer ist, pausiert der Scheduler den Import." Das ist weder ein
  fehlender Auslöser noch eine nicht-kausale Bedingung.
- Eine Pflicht mit Frist, die im Nachhinein geprüft wird: "Der nächtliche Export muss
  innerhalb von zwei Stunden fertig sein."
- Ein Passiv, dessen Akteur für den Leser unwichtig oder offensichtlich ist: "Die Lock-Datei
  wird in `/tmp` angelegt." Das gilt nicht in einer Anleitung, denn dort muss der Leser
  wissen, wer handelt: In einer Anleitung ist jeder Schritt, dessen Akteur der Leser nicht aus
  dem Schritt selbst erkennen kann, `passive-no-actor`, `high`.
- Eine Aussage, die zurückblickt: "Die Anzeige zeigt die zuletzt eingegebene Ziffer."
- Eine Zählung, die zu ihrer Liste passt, und ein definierter Begriff, der durchgehend gleich
  verwendet wird: "Die Prüfung hat drei Schritte:", gefolgt von drei Schritten.

## 6. Der Ablauf einer Runde

Eine **Runde** heißt: Jeder Prüfer liest die **gesamte** aktuelle Fassung, frisch gestartet und
ohne Hinweise. Eine Runde prüft nie nur die geänderten Zeilen, denn eine Korrektur kann Text
beschädigen, den sie nicht berührt.

Diese Schritte führt der Autor aus; Prüfer melden nur Funde.

1. Die Funde aller Prüfer sammeln. Jede Nachformulierung aus dem Leser-Test mit den eigenen Fakten
   vergleichen. Jeder Unterschied ist ein Fund `writer-only-knowledge`: Er wird in Schritt 4
   behoben, oder der Autor entscheidet, dass der Leser es nicht braucht, und sagt das im Ergebnis.
2. Über jeden Fund entscheiden: beheben oder mit Grund zurückweisen. Ein Prüfer kann irren, und
   Assistenten stimmen gern Einwänden zu, die nicht stimmen. Zurückweisen mit Beleg, nicht um
   Arbeit zu sparen.
3. Vor dem Korrigieren die geprüfte Fassung in eine Scratch-Datei kopieren (ALT); Schritt 7
   vergleicht die korrigierte Fassung (NEU) damit.
4. Die Korrekturen einarbeiten. Der Autor arbeitet Korrekturen in Text ein, den er schreiben darf
   (Abschnitt "Which Model Writes" in `SKILL.md`). Text, den das Modell des Autors nicht schreiben
   darf, geht mit den Funden und den Fakten in einem neuen Brief an den Schreiber zurück, ohne die
   Sitzungsgeschichte.
5. Jede Korrektur ersetzt Text oder nennt den Fall, den sie neu entscheidet. Eine Korrektur, die
   eine fehlende Definition, einen Pfad oder einen Grund ergänzt, ist in Ordnung; ein Hinweis,
   der angehängt wird, während der Satz, den er korrigiert, stehen bleibt, ist keine Korrektur,
   denn der alte Satz bleibt neben dem neuen stehen.

       Vorher (angehängt): Der Job versucht es dreimal. Hinweis: Nach einem Timeout
                           versucht er es fünfmal.
       Nachher:            Nach einem Timeout versucht der Job es fünfmal, nach jedem
                           anderen Fehler dreimal.

   Die Vorher-Fassung sagt weiter "dreimal" ohne Einschränkung, und das ist für Timeouts falsch.
   Die Nachher-Fassung entscheidet beide Fälle in einem Satz.
6. Vor der nächsten Runde die Änderung als neuen Text prüfen. Hat der Autor die Korrektur
   eingearbeitet, liest er jede geänderte Stelle gegen die Prüflisten, als hätte sie jemand
   anderes geschrieben; hat der Schreiber sie eingearbeitet, prüft der Autor nur die Fakten und
   schickt Zweifel aus den Prüflisten im nächsten Brief an den Schreiber zurück.
7. In beiden Fällen lässt der Autor den Vergleich laufen:

       uv run --frozen <Skill-Verzeichnis>/scripts/prose-precheck.py --compare ALT NEU

   Jede Ausgabezeile hat `kind` (`number`, `hedge`, `quote`), `status` `missing`, `item`,
   `old_count`, `new_count`. Exit-Code 0: nichts verloren. 1: Elemente verloren. 2: falscher
   Aufruf oder unlesbare Datei; die Standardausgabe bleibt dann leer, der Grund steht auf der
   Standardfehlerausgabe. Hat der Autor die Korrektur eingearbeitet, holt er jedes fehlende
   Element zurück oder hält fest, warum es bewusst wegfiel; hat der Schreiber sie eingearbeitet,
   schickt der Autor die fehlenden Elemente im nächsten Brief an den Schreiber zurück. Danach
   von Hand prüfen, was `--compare` nicht sieht: Datum, Quelle, Geltungsbereich einer Aussage,
   die übrigen Einschränkungen und jede Aussage, die gewisser formuliert wurde
   ([Konsistenz](consistency.de.md), "Einschränkungen beim Umschreiben erhalten").
8. Die Abbruchregeln aus Abschnitt 7 anwenden; greift keine, die nächste Runde mit neuen
   Prüfern starten.

Ein Unterschied in der Nachformulierung, als Beispiel. Der Entwurf sagt: "Vor dem Deployment
`sync-cache` ausführen." Die Nachformulierung sagt: "Irgendwann vor dem Deployment `sync-cache`
ausführen; auf welchem Host, steht nicht da." Die Fakten des Autors: auf dem Build-Host; der
Cache verfällt 10 Minuten nach dem Ende von `sync-cache`. Korrektur: "Auf dem Build-Host
`sync-cache` ausführen und danach innerhalb von 10 Minuten das Deployment starten. Hat das
Deployment nach 10 Minuten noch nicht begonnen, `sync-cache` erneut ausführen, denn der Cache
verfällt 10 Minuten nach dem Ende von `sync-cache`." Die Korrektur bindet das Zeitfenster an
`sync-cache`, das schon geschehen ist, und nicht an das Deployment, das noch aussteht (sonst
wäre es eine nicht-kausale Bedingung).

## 7. Abbruchregeln und die Frage an den User

- **Fertig:** Eine Runde liefert außer gescheiterten Korrekturen (nächster Punkt) keinen Fund
  `blocking` und keinen Fund `high`. Funde `low` allein lösen keine neue Runde aus. Der Autor
  darf sie nur beheben, solange im laufenden Block noch eine Runde bleibt (Runden 3, 6, … mit
  User; Runde 6 ohne User); die Korrektur startet dann eine weitere Runde. Nach der letzten
  Runde des Blocks stehen sie im Ergebnis. Solange eine
  gescheiterte Korrektur offen ist, nichts veröffentlichen: die offenen Punkte dem User zeigen
  und erst veröffentlichen, wenn er zustimmt; ohne User stehen sie am Anfang des Ergebnisses.
- **Gescheiterte Korrektur:** Meldet eine spätere Runde einen Fund `blocking` oder `high` erneut
  (gleiche Kategorie, gleiche Stelle), den der Autor zu beheben versucht hat, ist die Korrektur
  gescheitert. Für diesen Fund stoppen und den User fragen; ohne User den Fund am Anfang des
  Ergebnisses als offen aufführen. An den übrigen Funden weiterarbeiten. Ein Fund, den der
  Autor mit Grund zurückgewiesen hat und der wiederkommt, ist weder offen noch eine
  gescheiterte Korrektur; er steht mit dem Grund im Ergebnis.
- **Jede dritte Runde:** Nach Runde 3, 6, 9 und so weiter, sofern diese Runde außer
  gescheiterten Korrekturen noch Funde `blocking` oder `high` hatte, die Zahlen je Runde zeigen
  und den User fragen, welcher Block als Nächstes folgen soll. Immer diese Optionen anbieten:
  ein weiterer Block von drei Runden wie bisher; ein Abschlussblock (nächster Punkt); Stopp.
  Eine feste letzte Runde gibt es nicht; der User entscheidet. Beispiel mit erfundenen
  Zahlen:

      | Runde | blocking | high | low | neu | wiederholt |
      |---|---|---|---|---|---|
      | 1 | 2 | 5 | 4 | 11 | 0 |
      | 2 | 0 | 3 | 2 | 4 | 1 |
      | 3 | 0 | 1 | 2 | 2 | 1 |

  Ein Fund gilt als wiederholt, falls eine frühere Runde ihn schon gemeldet hat (gleiche
  Kategorie, gleiche Stelle).
- **Abschlussblock:** ein Block von höchstens drei Runden, in dem der Autor nur Funde `blocking`
  behebt. Funde `high` und `low` behebt der Autor nicht; sie stehen im Ergebnis. Der Block ist
  nach der ersten Runde ohne Fund `blocking` fertig, gescheiterte Korrekturen ausgenommen. Hat
  seine dritte Runde noch einen, den User mit denselben Optionen erneut fragen.
  In einem Abschlussblock zählen nur Funde `blocking` für "Fertig" und für "Jede dritte Runde".
  Ist der Block fertig und bleiben Funde `high`, das Ergebnis zeigen und erst veröffentlichen,
  wenn der User zustimmt; ohne User stehen sie am Anfang des Ergebnisses.
- **Kein User erreichbar** (ein Workflow-Schritt, ein Lauf ohne Terminal): bis zu sechs Runden,
  dann stoppen. Die offenen Funde stehen am Anfang des Ergebnisses. Nichts still
  veröffentlichen, committen oder übergeben: Darüber entscheidet der Aufrufer oder der User.
- Lehnt der User einen weiteren Block ab, genauso stoppen.

Ob ein Fund wiederkehrt, beurteilt der Autor. Ein Skript, das Zitate exakt vergleicht, übersieht
einen Fund, dessen Stelle die Korrektur umformuliert hat; seine Zählung ist eine Untergrenze
(Schlussfolgerung).

## 8. Herkunft, Begründung, Grenzen

**Herkunft:** der Auftrag des Eigentümers des Skills vom 2026-11-29 (Runden auf Nachfrage
statt Stopp nach drei; sechs Runden ohne User; Gegenlesen aus Sicht der späteren Leserin) und
eine Literaturrecherche desselben Tages (nicht gespeichert; ihre Quellen stehen unten, zitiert
wie dort; für diese Datei nicht erneut gelesen). Vier der fünf Kategorien der Gruppe A (alle
außer `internal-jargon`, das am 2026-11-29 neu hinzukam) und die Regeln für den Brief stammen
aus dem früheren Abschnitt von `SKILL.md` zum Gegenlesen mit frischen Augen (vor dem
2026-11-29), den diese Datei ersetzt; ihre Herkunft ist unbekannt. Die Ausnahme für einen verschwiegenen Akteur in einem Schritt einer
Anleitung (Abschnitt 5, "Kein Mangel") stammt aus einem Test vom 2026-11-29, in dem Prüfer
einen solchen Schritt übersahen.
Der Abschlussblock (Abschnitt 7) stammt aus der Entscheidung des Eigentümers vom 2026-12-05.
Ein Lauf desselben Tages zeigte den Grund: Sechs Runden mit frischen Prüfern fanden je Runde 4
bis 8 neue Funde `high`, und die Dateien wuchsen um etwa ein Viertel, sodass keine Runde je
sauber war.

**Begründung:**

- Schreiber sagen die Schwierigkeiten ihrer Leser schlecht voraus, und Warnungen beseitigen diese
  Verzerrung nicht. Die Prüfung braucht deshalb einen Leser ohne das Wissen des Schreibers.
- Ein Modell kann fehlendes Wissen nicht vortäuschen. Es kann aber wiedergeben, was ein Text sagt,
  und Schritten nur mit dem Text folgen. Nachformulieren und Ablauftest nutzen genau das.
- Korrekturen erzeugen neue Mängel, und Umschreiben formuliert Aussagen gewisser, als sie sind. Daher
  Runden über den ganzen Text, die Prüfung der eigenen Änderung als neuen Text und `--compare`.
- Selbstkorrektur ohne äußeres Signal kann den Text verschlechtern, und Assistenten stimmen
  falschen Einwänden zu. Daher die Entscheidung mit Beleg in Schritt 2.
- Regeln, die nur wachsen, werden schlechter befolgt. Daher "ersetzen oder den Fall nennen".
- Frische Prüfer finden immer wieder neue Funde `high`, und jede Korrektur fügt Text hinzu, der
  weitere Funde einlädt. Nur Funde `blocking` zu beheben gibt der Schleife einen Ausgang, der
  nicht davon abhängt, dass den Prüfern die Funde ausgehen. Daher der Abschlussblock.

**Grenzen:**

- Das Gegenlesen zeigt, dass ein Text für einen Modell-Leser abgeschlossen und widerspruchsfrei
  ist. Es beweist nicht, dass ein Mensch ihn versteht; das zeigen nur echte Leser.
- Frische Prüfer stammen aus derselben Modellfamilie wie der Schreiber, und Modelle bevorzugen
  eigene Texte. Manche Mängel überstehen jede Runde.
- Die Blockgröße drei und die Obergrenze sechs hat der Eigentümer festgelegt; sie sind kein gemessenes
  Optimum. Die kleinen Runden folgen Nielsens Rat für Nutzertests, der nicht an Prosa geprüft ist.
- Die Vorprüfung deckt nur die sechs mechanischen Regeln aus Abschnitt 2 ab.
- Der Abschlussblock lässt Funde `high` im Text; der User sieht sie im Ergebnis und entscheidet.
  Er ist eine Option, kein Standard, und ob er terminiert, ist nicht gemessen.
- Ablauf: Ersetzt ein gemessener Lesertest (Menschen oder ein kalibriertes Werkzeug) die
  Modell-Prüfer, ist diese Datei zu überprüfen.

## Quellen

Zitiert nach einer Literaturrecherche vom 2026-11-29 (nicht gespeichert; ihre Quellen stehen
unten). Gewissheitsgrad aller Zahlen unten: unbekannt (berichtet von der Literaturrecherche vom
2026-11-29; die Originale wurden für diese Datei nicht erneut gelesen). Alle Quellen sind
englischsprachig.

- de Jong, M. und Lentz, L. (1996): 15 Fachautoren "only predicted a small proportion of the
  reader feedback".
  <https://research.utwente.nl/en/publications/expert-judgements-versus-reader-feedback-a-comparison-of-text-eva/>
- Tullis und Feder (2022): "eliminating or reducing the expertise bias is difficult".
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC9794110/>
- Persona-Anweisungen: "Standard persona prompting yields near-perfect, deterministic
  performance". arXiv 2608.30033. <https://arxiv.org/abs/2608.30033>; ferner arXiv 2512.18880.
  <https://arxiv.org/abs/2512.18880>
- Selbstbevorzugung von LLM-Bewertern: Panickssery et al. (2024).
  <https://arxiv.org/abs/2404.13076>
- Drift zu gewisseren Aussagen: in einem Modell von 20 % nach einer auf 40 % nach fünf Überarbeitungen.
  arXiv 2606.07951. <https://arxiv.org/abs/2606.07951>
- Selbstkorrektur ohne Rückmeldung: Huang et al. <https://arxiv.org/abs/2310.01798>
- Sycophancy: Sharma et al. <https://arxiv.org/abs/2310.13548>
- Anzahl der Anweisungen: bei 500 Anweisungen werden etwa 68 % befolgt (IFScale).
  <https://arxiv.org/abs/2507.11538>
- Kleine Runden: Nielsen. <https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/>
- Korrekturen, die Fehler einbauen (etwa 7 % bei Software): Capers Jones, über eine
  Sekundärquelle; für Prosa gibt es keine Zahl.
  <https://www.cioreview.com/leadership-perspectives/software-quality-in-2016-the-state-of-the-art-nid-15138-cid-112.html>
