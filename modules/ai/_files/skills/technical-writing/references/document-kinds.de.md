# Textarten: eine Diátaxis-Art je Text oder Kapitel

## Contents

- [Die Regel](#die-regel)
- [Der Kompass](#der-kompass)
- [Die vier Arten](#die-vier-arten)
- [Ausnahmen und Abschweifungen](#ausnahmen-und-abschweifungen)
- [Welche Art für welches Artefakt (Schlussfolgerung)](#welche-art-für-welches-artefakt-schlussfolgerung)
- [Fragen zur Einordnung eines Kapitels](#fragen-zur-einordnung-eines-kapitels)
- [Herkunft, Begründung, Grenzen](#herkunft-begründung-grenzen)

Diese Datei fasst zwei Texte vom 2026-11-29 zusammen: den Abschnitt "One Kind of Text per Text
or Chapter", der bis dahin in `SKILL.md` stand und den diese Datei ersetzt, und den
Diátaxis-Teil aus [Klartext](plain-language.de.md#wähle-den-passenden-dokumenttyp-iso-515).
Wo beide dasselbe sagten, steht die Regel hier einmal.
Das ist eine Adaption der englischen Fassung [Document kinds](document-kinds.en.md), keine Übersetzung.

## Die Regel

Für jeden Text, den dieser Skill abdeckt, außer Commit-Nachrichten, Antworten im Gespräch und
den Texten, die `SKILL.md`, Abschnitt Scope, auf die Core Principles beschränkt
(Code-Kommentare, Docstrings, Log- und Exception-Meldungen für Entwickler), wähle die Textart, bevor du schreibst (Diátaxis-Rahmenwerk, <https://diataxis.fr/>). Wähle
eine Art für den ganzen Text oder eine Art je Kapitel. Änderst du ein Kapitel eines
bestehenden Dokuments, ordne dieses Kapitel ein und behebe die Vermischung dort.

Ein Kapitel ist der Text unter einer Überschrift beliebiger Ebene bis zur nächsten Überschrift
derselben oder einer höheren Ebene. Ein Kapitel mit Unterkapiteln braucht eine Art nur für den
Text vor seiner ersten Unterüberschrift. Innerhalb eines Kapitels wechseln die Arten nicht ab:
keine Optionstabelle zwischen zwei Tutorial-Schritten, kein Ratschlag in einem Referenzeintrag.

Ein kurzer Text ohne Kapitel (ein Review-Kommentar, ein kurzes Ticket; siehe die
Artefakttabelle) hat eine Art. In einem Review-Kommentar gehören Befund und Begründung vor dem
Vorschlag zu dieser Art, und Frage 5 zählt sie nicht. Ein kurzes Ticket, das
Reproduktionsschritte braucht, gibt ihnen eine Überschrift.
Ein kurzer Text mit Kapiteln, etwa ein Ticket mit Reproduktionsschritten oder eine
einseitige README, enthält die Arten, die er braucht, eine je Kapitel.

Lege keine Überschriften für Arten an, die der Text nicht hat: keine leere Überschrift
"Tutorial" oder "Erklärung". Die Website warnt vor "empty structures for
tutorials/howto guides/reference/explanation with nothing in them"
(<https://diataxis.fr/how-to-use-diataxis/>).

## Der Kompass

Der Kompass der Website entscheidet mit zwei Fragen, im Original: "action or cognition?
acquisition or application?" (<https://diataxis.fr/compass/>). Auf Deutsch: Handeln
oder Erkennen? Aneignen oder Anwenden? Einfacher gesagt: Sagt der Text, was der Leser
tun soll, oder was er wissen soll? Lernt der Leser gerade, oder arbeitet er? Die Website
erklärt "action" als praktische Schritte, "cognition" als theoretisches Wissen,
"acquisition" als Lernen ("study") und "application" als Arbeit ("work").

| | Aneignen (Lernen) | Anwenden (Arbeiten) |
|---|---|---|
| Handeln | Tutorial | Anleitung (How-to) |
| Erkennen (Wissen) | Erklärung | Referenz |

## Die vier Arten

- Tutorial: eine Lektion. Der Leser geht einen konkreten Weg zu einem sinnvollen
  Ergebnis, vom Autor geführt, und sieht nach jedem Schritt ein Ergebnis. Zeige die
  erwartete Ausgabe. Lass Erklärung, Optionen und Alternativen weg
  (<https://diataxis.fr/tutorials/>).
- Anleitung: Handlungen zu einem echten Ziel eines Lesers, der sein Handwerk schon
  kann. Benenne sie nach der Aufgabe ("Signaturschlüssel rotieren"). Erlaube
  Verzweigungen ("Falls du X nutzt, mach Y") und warne vor dem Unerwarteten. Lass
  Lehre, Erklärung und vollständige Referenz weg und verlinke sie. Ein Ziel je
  Anleitung: "Eine Webanwendung bauen" ist zu breit. Eine Aufgabe, die Urteil
  verlangt, passt nicht immer in eine nummerierte Liste
  (<https://diataxis.fr/how-to-guides/>).
- Referenz: neutrale Beschreibung, nachgeschlagen bei der Arbeit. Spiegele die
  Struktur des Beschriebenen. Nenne Optionen, Grenzen und Fehler ohne Abschwächung;
  Warnungen wie "Verwende immer a. … Nie d." gehören hierher. Lass Anweisung,
  Erklärung und Meinung weg (<https://diataxis.fr/reference/>).
- Erklärung: warum es so gebaut ist, gelesen abseits der Arbeit. Ein abgegrenztes
  Thema mit Kontext, Entwurfsentscheidungen, Geschichte, Randbedingungen und
  Alternativen. Nur diese Art wägt Alternativen ab und vertritt eine Meinung. Sie
  neigt laut Website dazu, anderes aufzusaugen ("tends to absorb other things"); nimm
  Schrittfolgen und Optionstabellen heraus (<https://diataxis.fr/explanation/>).

## Ausnahmen und Abschweifungen

Vier Teile eines Textes sind ausgenommen und brauchen keine Textart: Überblick, TL;DR,
Metadaten (Status, Verantwortliche, Datum) und eine Aufgabenliste (offene Arbeitspunkte zum
Abhaken, etwa Einträge `- [ ]`; eine nummerierte Anleitung ist keine Aufgabenliste). Halte sie
kurz und verlinke von dort auf die Kapitel mit einer Art. Diese Ausnahme ist eine
Schlussfolgerung; die Website behandelt solche Passagen nicht.

Braucht ein Kapitel ein Stück einer anderen Art, gib einen Satz Begründung und
verlinke den Rest. Das Beispiel der Website: "It's quite enough to say something like:
We're using HTTPS because it's more secure." (<https://diataxis.fr/tutorials/>).
Reicht ein Satz nicht, gehört der Stoff in ein eigenes Kapitel oder Dokument seiner
Art. Ein benannter Teil Herkunft/Begründung/Grenzen, den [Writing Rules](writing-rules.md)
verlangt, ist kein Einschub einer anderen Art. Er ist Pflicht für jede dauerhafte Regel (eine
Anweisung, die über die Aufgabe hinaus gilt) in jedem technischen Dokument, in einer README,
einem ADR oder einem Runbook ebenso wie in einer Regeldatei oder einem Skill. Ein Schritt einer
Prozedur oder Anleitung ist keine Regel; er nennt höchstens einen Satz Begründung, wo der Leser
ihn braucht, um einen neuen Fall zu entscheiden, und keinen, falls die Überschrift seiner
Prozedur den Zweck nennt ([Aussagen](statements.de.md), Abschnitt 8).

Schlecht (Anleitungsschritt mit eingebauter Erklärung):
> TLS am Broker einschalten: `tls.enabled: true` setzen. Wir haben uns 2025 nach dem
> Audit für TLS entschieden. Mutual TLS stand auch zur Wahl, aber die Client-Bibliotheken
> konnten es nicht, und ein VPN wäre im Betrieb teurer gewesen.

Besser:
> TLS am Broker einschalten: `tls.enabled: true` setzen. Ohne TLS kann jeder Rechner
> im Netz die Nachrichten mitlesen. Hintergrund:
> [Warum der Broker TLS verwendet](<Link zum Erklärkapitel>).

## Welche Art für welches Artefakt (Schlussfolgerung)

Artefakte und ihre vorherrschende Art (Schlussfolgerung: die Website behandelt keines
davon):

| Artefakt | Vorherrschende Art | Kapitel anderer Art |
|---|---|---|
| README | keine: sie ist eine Einstiegsseite | Kurzer Überblick (ausgenommen); Installation oder Schnellstart ist eine Anleitung; Konfigurationstabelle ist Referenz; alles Lange wird verlinkt |
| ADR | Erklärung | Status und Metadaten sind ausgenommen (Ausnahmen und Abschweifungen); die Entscheidung ist eine einzelne Aussage im Stil der Referenz |
| Runbook | Anleitung | Verzweigung je Symptom; Schwellwerte und Dashboards in einem Referenzanhang |
| Pull-Request-Text | Erklärung (warum, und worauf zu achten ist; der Diff zeigt, was sich geändert hat) | "Wie prüfen" ist Anleitung |
| Ticket | Bug: Referenz; Feature: Erklärung | Reproduktionsschritte sind Anleitung; Akzeptanzkriterien sind Referenz |
| Review-Kommentar | Anleitung (der Vorschlag) | Befund und Begründung, die [ticket-pr-review](ticket-pr-review.md) verlangt, stehen vorn; längerer Hintergrund wird verlinkt |
| Skill oder Regeldatei | Skill: `SKILL.md` ist Anleitung (eine Verteilertabelle ist Referenz); eine Referenzdatei eines Skills und eine Regeldatei: Referenz, eine Art je Kapitel | Herkunft, Begründung und Grenzen (einmal je Abschnitt mit Anweisungen, [Writing Rules](writing-rules.md)) sind Erklärung, in einem eigenen, benannten Teil; dasselbe gilt für die dauerhaften Regeln jedes anderen Artefakts dieser Tabelle |
| Entwurfsdokument | Erklärung | Schnittstellen, Verträge und Schemata sind Referenz |
| Störungsbericht | Erklärung (Rückblick nach dem Ereignis) | Zeitablauf und Zahlen zur Auswirkung sind Referenz; Behebungsschritte gehören ins Runbook und werden verlinkt |

## Fragen zur Einordnung eines Kapitels

In der englischen Fassung heißt dieser Abschnitt "Questions to classify a chapter".

Beantworte zuerst Frage 8; lautet die Antwort ja, höre auf. Die Fragen 1 bis 3 ergeben die
Art; danach läuft Frage 4 für jedes Kapitel, und die Fragen 5, 6 und 7 laufen jeweils nur für
Kapitel der Art, die sie nennen.

1. Führt es den Leser durch Handlungen zu einem Ergebnis? Ja: Tutorial oder Anleitung.
   Nein: Referenz oder Erklärung. Eine dauerhafte Pflicht oder ein Verbot ohne Schritte ist
   Referenz.
2. Falls ja: Lernt der Leser in einer vorbereiteten, sicheren Umgebung, und der Autor
   verantwortet den Erfolg? Ja: Tutorial. Nein: Anleitung.
3. Falls nein: Schlägt der Leser es während der Arbeit nach? Ja: Referenz. Nein
   (gelesen abseits der Arbeit): Erklärung.
4. Beantwortet es genau eine Frage der Form "Kannst du mir beibringen …?", "Wie
   mache ich …?", "Was ist …?" oder "Warum …?"? Nein: teilen.
5. Nur für ein Handlungskapitel (ein Tutorial- oder Anleitungskapitel oder den
   Handlungsteil eines kurzen Textes): Gibt einer seiner Schritte, oder einer seiner Absätze,
   falls es keine nummerierten Schritte hat, mehr als einen Satz Begründung, oder gibt das
   Kapitel eine vollständige Optionsliste? Ja: es mischt. Erklär- und Referenzkapitel
   überspringen diese Frage. Auf einen Satz und einen Link kürzen. Ein benannter Teil
   Herkunft/Begründung/Grenzen, den [Writing Rules](writing-rules.md) verlangt, zählt nicht
   mit. Befund und Begründung eines Review-Kommentars zählen nicht mit.
6. Enthält ein Referenzkapitel Rat, Meinung, Geschichte oder Schritte? Ja: es
   mischt. Eine Warnung, die eine Pflicht oder ein Verbot ausspricht, ist erlaubt, wie die
   Referenzseite der Website sagt (<https://diataxis.fr/reference/>). Eine dauerhafte
   Anweisung, die in jedem Fall gilt (muss, nie, bevorzuge, verwende), ist eine Pflicht; ein
   Rat ist ein Vorschlag für eine Situation, den der Leser übergehen darf. Ein benannter
   Teil Herkunft/Begründung/Grenzen, den [Writing Rules](writing-rules.md) verlangt,
   zählt nicht mit.
7. Enthält ein Erklärkapitel Schrittfolgen oder vollständige Optionstabellen? Ja: es
   mischt.
8. Ist es ein Überblick, TL;DR, Metadaten oder eine Aufgabenliste? Ja: ausnehmen,
   kurz halten, verlinken.

## Herkunft, Begründung, Grenzen

Herkunft: Auftrag des Eigentümers vom 2026-11-29 (eine Art je Text oder je Kapitel)
und die in dieser Datei zitierten Seiten von <https://diataxis.fr/>, gelesen am
2026-11-29 (die Website hat keine Versionsnummer). Die Fragen folgen diesen Seiten, der
Wortlaut ist unser eigener. Die deutschen Kompassfragen sind eine Übertragung, keine
Fassung der Website.

Begründung: "Crossing or blurring the boundaries described in the map is at the heart
of a vast number of problems in documentation." (<https://diataxis.fr/start-here/>).
Erklärung in einer Referenz "is bad for the reference, interrupted and obscured by
digressions" (<https://diataxis.fr/reference-explanation/>). Der Kompass gilt laut
Website vom Satz bis zum ganzen Dokument ("at the level of sentences and words, or from
a wider perspective, considering an entire document", <https://diataxis.fr/compass/>),
passt also auf ein Kapitel ebenso wie auf ein Dokument. Eine Regel "eine Art je
Seite" stellt Diátaxis nicht auf; "je Text oder je Kapitel" ist die Regel des
Eigentümers.

Grenzen: Der ursprüngliche Rahmen der Website "was limited to software product
documentation" (<https://diataxis.fr/colophon/>), die Artefakttabelle oben ist also
Schlussfolgerung. "Diátaxis cannot address functional quality in documentation"
(<https://diataxis.fr/quality/>): Ein Kapitel einer sauberen Art kann trotzdem falsch
sein. Die Website warnt, dass die Intuition manchmal sofort eine falsche Antwort gibt
(<https://diataxis.fr/compass/>); am häufigsten verwechselt werden Referenz und
Erklärung (<https://diataxis.fr/reference-explanation/>). Beantworte die Fragen,
statt zu raten.
