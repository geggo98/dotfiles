# Konsistenz: Zeit, Logik, Datum, Quellen und erhaltene Einschränkungen

## Contents

- [Nicht-kausale Bedingungen](#nicht-kausale-bedingungen)
- [Risikowörter](#risikowörter)
- [Ereignis, Zustand, Zeitraum und Reihenfolge](#ereignis-zustand-zeitraum-und-reihenfolge)
- [Checkliste für Prüfer](#checkliste-für-prüfer)
- [Datum, Quelle, Gewissheit](#datum-quelle-gewissheit)
- [Einschränkungen beim Umschreiben erhalten](#einschränkungen-beim-umschreiben-erhalten)
- [Quellen und Grenzen dieser Datei](#quellen-und-grenzen-dieser-datei)

Ein Text kann klar, kurz und sauber gebaut sein und trotzdem ein Verhalten beschreiben,
das kein System umsetzen kann, zwei Regeln enthalten, die sich widersprechen, oder eine
Tatsache nennen, die seit letztem Monat nicht mehr stimmt. Diese Datei behandelt solche
Mängel. Jeder Abschnitt endet mit Herkunft, Begründung und Grenzen seiner Regel.

Das ist eine Adaption der englischen Fassung `consistency.en.md`, keine Übersetzung. Die
meisten Quellen sind englisch. Die deutschen Risikowörter und die deutschen
Schlüsselwörter für Bedingungen sind Vorschläge, keine Norm.

Herkunft der ganzen Datei: der Auftrag des Eigentümers des Skills vom 2026-11-29, Texte auf zeitliche
und logische Konsistenz zu prüfen, auf datierte und belegte Aussagen und auf
Einschränkungen, die beim Umschreiben verloren gehen. Die Quellen je Abschnitt stehen
unter "Quellen und Grenzen dieser Datei".

## Nicht-kausale Bedingungen

Prüfe jeden Auslöser, jede Bedingung und jede Entscheidung: Lässt sie sich mit dem
entscheiden, was bisher geschehen ist? Falls nicht, ist sie eine **nicht-kausale
Bedingung: Sie setzt Wissen über die Zukunft voraus**. Keine Umsetzung kann auf die
Zukunft warten. Sie handelt also nie, oder sie rät.

Das Leitbeispiel stammt vom Eigentümer, vom 2026-11-29:

Schlecht: "Das Telefon wählt die vollständige Nummer, sobald der Benutzer die letzte
Ziffer eingegeben hat."

Gut: "Wenn fünf Sekunden ohne neue Ziffer vergehen, wählt das Telefon."

"Letzte Ziffer" heißt "es kommt keine Ziffer mehr". Das ist eine Aussage über die
gesamte Zukunft. Jede weitere Ziffer kann sie widerlegen, und kein Zeitpunkt bestätigt
sie. Ein Telefon, das auf Gewissheit wartet, wählt deshalb nie (Schlussfolgerung aus der
Laufzeitüberwachung: Für eine solche Eigenschaft gibt es keinen bestätigenden Anfang).
Der korrigierte Satz nennt einen Zeitraum, der in der Vergangenheit liegt und sich jetzt
messen lässt.

Es gibt drei Auswege. Wähle den, den der Handelnde wirklich liefern kann:

1. **Timeout nach Inaktivität:** "wenn 5 s lang keine Ziffer eintrifft".
2. **Endmarke, die der Handelnde sendet:** "wenn der Benutzer # drückt", "wenn die Zeile
   eintrifft, die nur einen Punkt enthält".
3. **Vorher bekannte Anzahl:** eine feste Länge ("sieben Ziffern"), ein Längenfeld, ein
   Manifest.

Der Standard für das Sammeln gewählter Ziffern in Telefon-Gateways (MGCP, RFC 3435
§2.1.5, mit den Timer-Werten aus RFC 3660 §2.2) kombiniert alle drei. HTTP/1.1 macht es
beim Ende eines Nachrichtenrumpfs genauso (RFC 9112 §6.3: Content-Length, Chunked
Coding, Verbindungsende).

Schlecht: "Der Parser verarbeitet die Nachricht, sobald sie vollständig empfangen ist."

Gut: "Der Parser verarbeitet die Nachricht, wenn die Endmarke eintrifft: eine Zeile, die
nur einen Punkt enthält. Falls 30 s nach der letzten empfangenen Zeile keine Endmarke
eintrifft, dann verwirft der Parser die Nachricht."

"Vollständig" weiß der Parser erst hinterher. Die Endmarke sagt es ihm jetzt, und die
30 s geben den Fehlerweg.

Eine Korrektur kann die nächste Frage aufwerfen. Der korrigierte Telefonsatz sagt nicht,
wann die fünf Sekunden beginnen und was geschieht, wenn der Benutzer gar keine Ziffer
eingibt. Stelle beide Fragen (Checkliste, Fragen 2 und 3).

Herkunft: Auftrag und Beispiel des Eigentümers vom 2026-11-29. Der Begriff folgt der
Kausalität aus der Signalverarbeitung und der Realisierbarkeit aus der reaktiven Synthese
(Pnueli und Rosner 1989; Bansal u. a. 2018: eine Umsetzung "would have to be
clairvoyant").
Begründung: Ein System entscheidet zur Laufzeit, und zur Laufzeit ist nur die
Vergangenheit bekannt.
Grenzen: Zwei Arten von Aussagen über die Zukunft sind in Ordnung. Die eine ist eine
Pflicht mit Frist, die hinterher geprüft wird ("der Export ist innerhalb von 2 h
fertig"). Die andere ist ein Rückblick ("die zuletzt eingegebene Ziffer war 7"). Die
Regel greift, falls jemand zur Laufzeit auf die Bedingung hin handeln muss. Eine Aussage
über die Zukunft ohne Frist ist `missing-bound` (Risikowörter, Checkliste Frage 2).

## Risikowörter

Diese Wörter verbergen oft eine nicht-kausale Bedingung oder eine fehlende Grenze. Sie
sind nicht verboten. Jedes verlangt die Prüfung aus der Spalte "Risiko".

| Deutsch | Englisch | Risiko | Sichere Umformung |
|---|---|---|---|
| letzte, endgültig, schließlich | last, final, finally, at last | Behauptet, dass nichts mehr folgt | Timeout, Endmarke oder vorher bekannte Anzahl |
| vollständig, alle, "wenn alles" | complete, all | Braucht eine geschlossene Menge; Vollständigkeit kennt man erst hinterher | Vorher angekündigte Anzahl (Manifest, Längenfeld) oder Endmarke |
| sobald, nachdem | as soon as, once | In Ordnung für ein beobachtbares Ereignis; ein Mangel, falls das Ereignis "Abschluss" heißt | Das beobachtbare Ereignis nennen: "wenn der Benutzer # drückt" |
| sofort, unmittelbar | immediately, instantaneous | Keine Grenze | "innerhalb von 200 ms" |
| irgendwann, letztlich | eventually | Zu keinem Zeitpunkt verletzt, also nie prüfbar | "innerhalb von 30 s", dazu, was nach Ablauf geschieht |
| nie, immer | never, always | "Antwortet nie" lässt sich nicht beobachten | "antwortet nicht innerhalb von 30 s" |
| danach, vorher, bevor | after, before | Bei einem Warten oder einer Frist: kein Abstand; gehört die Grenze dazu? Eine bloße Schrittfolge ist in Ordnung: "Nachdem du das Token erzeugt hast, trage es ein" | "frühestens 5 s nach X" |
| bis | until | Muss das Endereignis wirklich eintreten? | "bis R, höchstens 10 min" |
| wenn | when | Erwünschtes Ereignis, unerwünschtes Ereignis, Zustand oder Bedingung? "Wenn" kann zeitlich und logisch gemeint sein | "wenn" oder "sobald" für ein erwünschtes Ereignis; "falls … dann" für ein unerwünschtes Ereignis (EARS "unwanted behaviour") oder eine Bedingung; "solange" für einen Zustand; englisch: "When" für ein erwünschtes Ereignis, "If … then" für ein unerwünschtes Ereignis oder eine Bedingung, "While" für einen Zustand |
| "nach Abschluss der Eingabe" (ein Substantiv verdeckt den Vorgang) | "after the input is complete" | Verdeckt, wer die Eingabe beendet und wie | Handelnden und Ereignis nennen: "wenn der Benutzer die Eingabetaste drückt" |

Schlecht: "Die Sitzung endet, wenn der Benutzer die Anwendung endgültig verlassen hat."

Gut: "Wenn der Benutzer auf 'Abmelden' klickt, beendet der Server die Sitzung. Wenn 30
Minuten lang keine Anfrage des Benutzers eintrifft, beendet der Server die Sitzung."

"Endgültig" ist ein verkapptes "letzte". Die Umformung nutzt eine Endmarke (den Klick)
und einen Timeout.

Schlecht: "Der Client wiederholt die Anfrage, bis der Server irgendwann antwortet.
Antwortet der Server nie, zeigt er einen Fehler."

Gut: "Der Client sendet die Anfrage insgesamt höchstens fünfmal, das erste Senden
mitgezählt, im Abstand von 2 s. Sobald eine Antwort eintrifft, hört er auf. Falls
innerhalb von 2 s nach dem fünften Senden keine Antwort eintrifft, dann zeigt der Client die
Meldung 'Server antwortet nicht'."

"Irgendwann" und "nie" haben keine Grenze, also kann kein Test scheitern. Das "er" im
schlechten Satz kann außerdem Client oder Server meinen. Die Umformung nennt Abstand,
Obergrenze, Fehlerweg und den Handelnden.

Herkunft: Auftrag des Eigentümers vom 2026-11-29. INCOSE Guide to Writing Requirements,
Version 3.1, Regel R35 (vage Zeitwörter wie "eventually", "until", "before", "after",
"once", "at last") und R32 ("all" nur für eine geschlossene Menge); Version 2.1 nannte
auch "when" und "while". Das SOPHIST-Regelwerk nennt die deutschen Signalwörter "nie",
"immer", "kein", "jeder" und "alle" und rät: "Hinterfragen Sie Nominalisierungen"
(unbekannt: von Zusammenfassungen berichtet, siehe die Quellen).
"Wenn" ist laut Duden temporal oder konditional.
Begründung: Jedes dieser Wörter steht für eine Grenze oder eine Menge, die der Schreiber
kannte und nicht hingeschrieben hat.
Grenzen: Die Zuordnung der deutschen zu den englischen Wörtern ist eine eigene
Schlussfolgerung, keine Quelle. "Solange" und "falls" als feste Schlüsselwörter sind ein
Vorschlag; EARS hat keine offiziellen deutschen Schlüsselwörter. Ein Wort aus der
Tabelle ist in Ordnung, falls die Grenze oder die geschlossene Menge daneben steht ("alle
Dateien aus dem Manifest").

## Ereignis, Zustand, Zeitraum und Reihenfolge

Unterscheide vier Fälle, denn sie brauchen verschiedene Satzrahmen:

- **Ereignis:** ein Zeitpunkt. "Wenn der Benutzer # drückt."
- **Zustand:** gilt über eine Dauer. "Solange der Hörer abgenommen ist."
- **Zeitraum in der Vergangenheit:** lässt sich jetzt entscheiden. "Wenn 5 s lang keine
  Ziffer eintrifft."
- **Zeitraum in der Zukunft:** als Auslöser nicht-kausal, als Pflicht in Ordnung. "Die
  Tür bleibt mindestens 5 s offen."

Die Schlüsselwörter folgen EARS. Ein **erwünschtes Ereignis** (auf dem normalen Weg) bekommt
"Wenn". Ein **unerwünschtes Ereignis** (ein Fehler, ein Ausfall oder ein Missbrauch, dessen
Reaktion ein Fehlerweg ist) bekommt "Falls …, dann", ebenso eine **Bedingung**, eine Aussage,
die beim Prüfen zutrifft oder nicht ("Falls die Platte voll ist, dann"). Ein Zustand bekommt
"Solange". "Sobald" ist für ein erwünschtes Ereignis gleichwertig zu "Wenn". Ein Zeitraum in
der Vergangenheit endet mit einem Ereignis (die Frist läuft ab): Startet sein Ablauf den
normalen Weg, bekommt er "Wenn" ("Wenn fünf Sekunden ohne neue Ziffer vergehen, wählt das
Telefon"); startet sein Ablauf einen Fehlerweg, bekommt er "Falls …, dann" ("Falls innerhalb
von 2 s nach dem fünften Senden keine Antwort eintrifft, dann zeigt der Client …").

Zustand oder Bedingung: "Solange" passt, falls die Reaktion so lange dauert, wie der Zustand
besteht; "Falls …, dann" passt, falls der Text einmal geprüft wird und die Reaktion einmal
folgt ([Aussagen](statements.de.md), Abschnitt 2).

Prüfe in einer Anleitung die Reihenfolge der Schritte:

1. **Jede Eingabe entsteht in einem früheren Schritt.** Liste die Eingaben jedes
   Schritts und suche den Schritt, der sie erzeugt. Der Erzeuger steht vorn.
2. **Die Bedingung steht vor der Handlung.** Der Leser handelt nach dem, was er zuerst
   liest.
3. **Die Zeitform bleibt gleich**, außer wo der Text ein echtes vergangenes Ereignis meldet.
   Ein Wechsel der Zeitform innerhalb einer Beschreibung
   deutet darauf hin, dass sich der Bezugszeitpunkt verschoben hat.

```text
Schlecht: 1. Trage das API-Token in config.yaml ein.
          2. Starte den Dienst neu.
          3. Erzeuge das Token in der Admin-Konsole.
Gut:      1. Erzeuge das API-Token in der Admin-Konsole.
          2. Trage das Token in config.yaml ein.
          3. Starte den Dienst neu.
```

Schritt 1 der schlechten Fassung braucht ein Token, das erst Schritt 3 erzeugt.

Schlecht: "Starte den Dienst neu, falls die Konfiguration geändert wurde."

Gut: "Falls du die Konfiguration geändert hast, starte den Dienst neu."

Wer der schlechten Fassung Wort für Wort folgt, hat den Dienst schon neu gestartet, bevor
er die Bedingung liest.

Herkunft: Auftrag des Eigentümers vom 2026-11-29. EARS (Mavin) trennt "When" (Ereignis)
von "While" (Zustand). Die Reihenfolgeprüfung ist die Datenflussanomalie "undefined,
then referenced" (Fosdick und Osterweil 1976). ASD-STE100 Issue 9, Regel 5.4 (Bedingung
zuerst) und Regel 3.2 (erlaubte Zeitformen); tekom S 201 (Bedingungen als "Wenn"- oder
"Falls"-Sätze; unbekannt, berichtet von der Literaturrecherche vom 2026-11-29).
Begründung: Wer die Schritte der Reihe nach ausführt, trifft auf eine Eingabe, bevor sie
existiert, oder handelt, bevor er die Bedingung gelesen hat.
Grenzen: Die Prüfung der Zeitform ist eine Heuristik der Literaturrecherche
(Schlussfolgerung).
Ein Zeitformwechsel, der ein echtes vergangenes Ereignis meldet ("der Job ist um 02:00
gescheitert; starte ihn neu"), ist richtig.

## Checkliste für Prüfer

Jede Frage lässt sich aus dem Text und den mitgespeicherten Dokumenten beantworten. Ein "Nein"
ist ein Befund.

1. Lässt sich jeder Auslöser, jede Bedingung und jede Entscheidung mit dem entscheiden,
   was bisher geschehen ist? Markiere "letzte", "vollständig", "alle", "keine mehr" und
   "endgültig", falls sie als Auslöser dienen.
2. Haben bei einem Warten, einer Frist, einer Wiederholung oder einem Versprechen
   "irgendwann", "bis", "nie", "sofort", "vorher" und "danach" je eine Grenze und ein
   Bezugsereignis? Ein Verbot oder eine bloße Schrittfolge braucht keine. Ein "Nein" hier
   ist ein Fund `missing-bound`, mindestens `high` (Kaltes Gegenlesen, Abschnitt 5). Das
   Bezugsereignis darf der Beginn der Handlung sein, die der Satz nennt ("muss innerhalb von
   zwei Stunden fertig sein" zählt ab dem Start des Exports).
3. Sagt jeder Timeout, was nach seinem Ablauf geschieht? Ein "Nein" hier ist ein Fund
   `low`.
4. Leitet jedes "wenn" oder "sobald" ein erwünschtes Ereignis ein (auch das Ende eines
   Zeitraums in der Vergangenheit, das den normalen Weg startet)? Ein "wenn", das sich als
   Zustand, Bedingung oder unerwünschtes Ereignis liest, ist ein Befund: mit "Solange" oder
   "Falls …, dann" umschreiben. Bekommt jedes unerwünschte Ereignis, auch ein Timer, dessen
   Ablauf einen Fehlerweg startet, "Falls …, dann"?
5. Gehört ein Wert genau auf einer Grenze zu genau einem Fall?
6. Hat jedes Konzept genau einen Begriff, eine Einheit und ein Zahlenformat?
7. Ist jeder Begriff vor seinem ersten Gebrauch definiert, und ist keine Definition
   zirkulär?
8. Stimmen angekündigte Anzahlen, Summen und Bereiche mit den aufgeführten Einträgen
   überein?
9. Hat jede Kombination von Bedingungen genau ein Ergebnis?
10. In Anleitungen: Entsteht jede Eingabe in einem früheren Schritt, steht jede
    Bedingung vor ihrer Handlung, und wechselt die Zeitform nur dort, wo der Text ein
    echtes vergangenes Ereignis meldet?
11. Trägt jede Tatsache, die sich ändern kann, ein absolutes Datum, eine Quelle und einen
    Gewissheitsgrad?
12. Widerspricht eine Aussage einem mitgespeicherten Dokument, das der Brief nennt, oder
    liefert sie für denselben Fall ein anderes Ergebnis als eine Regel dort?

Kategorien ([Kaltes Gegenlesen](cold-review.de.md), Abschnitt 4): Frage 1
`non-causal-condition`; Fragen 2 und 3 `missing-bound`; Frage 11 `unsourced-fact`; Frage 12
`inconsistency`; Frage 7
`undefined-term`, außer bei einer zirkulären Definition, die `inconsistency` ist; eine
Lücke (Fragen 5 und 9) `unanswered-question`; jedes andere "Nein" `inconsistency`.

Für die Fragen 5 und 9 schreibe jede Regel als (Bedingung, Geltungsbereich, Ergebnis).
Zwei Regeln, deren Bedingungen gleichzeitig zutreffen können und die verschiedene
Ergebnisse liefern, widersprechen sich. Ein Fall, den keine Regel abdeckt, ist eine
Lücke. Eine Entscheidungstabelle zeigt beides auf einen Blick.

Schlecht: "Kunden mit mehr als 100 € Umsatz erhalten 5 % Rabatt. Stammkunden erhalten ab
100 € 10 %."

Ein Stammkunde mit 150 € erfüllt beide Regeln (Widerspruch). Ein Neukunde mit genau
100 € erfüllt keine (Lücke).

Gut, als Entscheidungstabelle:

| Stammkunde | Umsatz | Rabatt |
|---|---|---|
| ja | 100 € oder mehr | 10 % |
| nein | 100 € oder mehr | 5 % |
| egal | weniger als 100 € | 0 % |

Die Tabelle entscheidet beide Fälle: Ein Stammkunde mit 150 € erhält 10 %, nicht 5 % und
nicht 15 %; ein Neukunde mit genau 100 € erhält 5 %. Der Text sagte beides nicht. Wer für
die Rabattregel zuständig ist, bestätigt deshalb beides, bevor die Tabelle den Text ersetzt.

Herkunft: Auftrag des Eigentümers vom 2026-11-29. ISO/IEC/IEEE 29148:2018 (eine
konsistente Menge widerspricht sich nicht, überschneidet sich nicht, nutzt ein
Einheitensystem und einen Begriff je Bedeutung); INCOSE GtWR Version 3.1, Merkmal C11 und
Regel R36; die Konsistenzprüfungen der SCR-Methode (Heitmeyer u. a. 1996:
Überschneidungsfreiheit, Abdeckung, keine Zirkularität); die DMN-Trefferregel "Unique".
SOPHIST: den bestimmten Artikel nur für ein schon definiertes Substantiv.
Begründung: Ein Leser, der für einen Fall zwei Antworten oder keine findet, muss raten,
und verschiedene Leser raten verschieden.
Grenzen: Frage 8 (Anzahlen) hat keine Quelle; sie folgt aus "widerspricht sich nicht"
(Schlussfolgerung). Die Fragen finden Widersprüche im Text, nicht Fehler gegenüber dem
echten System; dafür braucht es die Fakten.

## Datum, Quelle, Gewissheit

Eine Tatsache, die sich ändern kann, trägt drei Angaben:

1. **Ein absolutes Datum:** "gemessen am 2026-11-28", nicht "aktuell", "derzeit", "neu"
   oder "kürzlich". Diese Wörter veralten, ohne dass man es ihnen ansieht.
2. **Die Quelle:** Datei und Zeile, URL mit Abschnitt oder der Befehl, der gemessen hat.
3. **Einen Gewissheitsgrad:** **gemessen** (beobachtet, mit Verfahren),
   **abgeleitet** (aus gemessenen Fakten geschlossen; nenne sie) oder **unbekannt**
   (niemand hat es geprüft).

Eine Tatsache, die aus einem zitierten Dokument gelesen ist, gilt als **gemessen**; das
Verfahren ist das Lesen: "gelesen am 2026-11-29 unter <URL>, Abschnitt …". Eine Behauptung
aus einer Zusammenfassung oder einer zweiten Quelle, deren Original nicht gelesen wurde, ist
**unbekannt**; nenne, wo sie berichtet wurde und wann: "unbekannt (berichtet von <Quelle>,
gelesen am <Datum>)".

```text
Schlecht: Der Cache ist aktuell 2 GB groß und die Hauptursache für den langsamen Start.
Gut:      Der Cache belegte am 2026-11-28 2,1 GB (gemessen mit du -sh /var/cache/orbit).
          Dass er den Start bremst, ist abgeleitet: Die Startzeit fiel am selben Tag
          von 40 s auf 9 s, nachdem der Cache geleert war. Ob die Größe oder die Zahl
          der Dateien zählt, ist unbekannt.
```

Herkunft: Auftrag des Eigentümers vom 2026-11-29 (datierte Aussagen und
Gewissheitsgrade übernehmen). Google Developer Documentation Style Guide, "Timeless
documentation" ("now", "new" und "currently" lassen Text veralten). Sherman Kents
Trennung von sicherem Wissen und begründetem Urteil ("words of estimative probability");
die drei Grade sind eine verkürzte Form davon.
Begründung: Ein späterer Leser unterscheidet eine veraltete Tatsache nicht von einer
gültigen und eine Vermutung nicht von einer Messung, falls der Text es nicht sagt.
Grenzen: Die Grade haben bewusst keine Wahrscheinlichkeitsskala. Tatsachen, die sich
nicht ändern (eine Protokollregel, ein mathematisches Ergebnis), brauchen eine Quelle,
aber kein Datum; ihr Gewissheitsgrad folgt daraus, wie sie gelesen wurden (gemessen, falls im
Original gelesen; unbekannt, falls nur berichtet). "(Schlussfolgerung)" ist in diesem Skill
die Kurzform von "abgeleitet". Antworten im laufenden Gespräch brauchen nichts davon, weil der Leser
denselben Moment teilt.

## Einschränkungen beim Umschreiben erhalten

Wer einen Text kürzt oder umformuliert, behält diese Angaben oder streicht sie bewusst:

- Zahlen und Einheiten ("40 Minuten", "2,1 GB");
- Zitate, Wort für Wort;
- Einschränkungen: "etwa", "kann", "in einem Lauf", "gemessen", "abgeleitet", "nicht
  geprüft";
- Datum, Quelle und Geltungsbereich einer Aussage ("unter macOS", "in Version 3.1").

Kopiere vor dem Umschreiben die aktuelle Fassung in eine Scratch-Datei (ALT). Führe nach dem
Umschreiben `uv run --frozen <Skill-Verzeichnis>/scripts/prose-precheck.py --compare ALT NEU`
aus und prüfe den Exit-Code ([Kaltes Gegenlesen](cold-review.de.md), Abschnitt 6, Schritt 7).
Das Skript meldet verlorene Zahlen, Zitate und Wörter seiner Liste von Einschränkungen; Datum,
Quelle, Geltungsbereich, die übrigen Einschränkungen und jede Aussage, die gewisser formuliert
wurde, prüfst du von Hand. Jeder Verlust ist `lost-qualifier`, es sei denn, du hast das
Element bewusst gestrichen und kannst den Grund nennen.

```text
Alt:              Ein gemessener Lauf des Imports am 2026-11-20 dauerte etwa 40 Minuten.
Schlecht (neu):   Der Import dauert 40 Minuten.
Gut (neu):        Ein Lauf des Imports, gemessen am 2026-11-20, dauerte etwa 40 Minuten.
```

Die schlechte Fassung hat "etwa", den einzelnen Lauf und das Datum verloren und aus einer
vergangenen Messung eine allgemeine Regel gemacht.

Herkunft: Auftrag des Eigentümers vom 2026-11-29 ("Unsicherheit bleibt beim Umschreiben
erhalten" übernehmen). Beleg für die Drift: arXiv 2606.07951 berichtet, dass eine
Verzerrung der Gewissheit ("certainty distortion") "affects up to 75% of LM outputs"; bei einem Modell stieg sie
von 20 % nach einer Umformulierung auf 40 % nach fünf. arXiv 2607.22653 berichtet, dass
wiederholtes Überarbeiten Text zum eigenen Stil des Modells zieht, mit den meisten
Änderungen in den ersten Runden.
Einschränkung: Beide Studien untersuchen Sprachmodelle und Englisch. Sie sind aus einer
Literaturrecherche vom 2026-11-29 zitiert (nicht gespeichert; ihre Quellen stehen unter
"Quellen und Grenzen dieser Datei"). Die Arbeiten wurden für diese Datei nicht erneut
gelesen, die Zahlen sind also unbekannt im Sinn von "Datum, Quelle, Gewissheit" (berichtet
von dieser Recherche, 2026-11-29); die 20 % und 40 % stammen von einem Modell.
Begründung: Jede Umformulierung ist eine Gelegenheit, eine Einschränkung zu verlieren,
und die Verluste summieren sich über die Runden.
Grenzen: Eine Einschränkung, die falsch war, darf mit Begründung weg. Die Regel schützt
die Bedeutung, nicht den Wortlaut; eine Einschränkung darf wandern oder die Form ändern
("etwa" zu "rund").

## Quellen und Grenzen dieser Datei

Die Quellen hat eine Literaturrecherche vom 2026-11-29 zusammengetragen (nicht
gespeichert). Regelnummern stammen aus den genannten Versionen. Die Liste der URLs steht in `consistency.en.md`, Abschnitt
"Sources and limits of this file".

Zusätzlich für das Deutsche:

- SOPHIST-Regelwerk (Signalwörter, Nominalisierungen, bestimmter Artikel): unbekannt
  (berichtet von Zusammenfassungen aus der Literaturrecherche vom 2026-11-29; das Regelwerk
  selbst wurde nicht gelesen).
- arXiv 2606.07951 und arXiv 2607.22653: unbekannt (berichtet von der Literaturrecherche vom
  2026-11-29; nicht erneut gelesen).
- Duden zu "wenn" (temporal und konditional):
  <https://www.duden.de/rechtschreibung/wenn>.
- tekom-Leitlinie, Regel S 201: unbekannt (berichtet von der Literaturrecherche vom
  2026-11-29; Regeltext nicht gelesen).

Nicht geprüft: Die Arbeiten von Alpern und Schneider sowie von Abadi, Lamport und Wolper
sind unbekannt (berichtet von Zusammenfassungen aus der Literaturrecherche vom 2026-11-29); die Zuordnung der deutschen zu den englischen
Risikowörtern, die Heuristik zur Zeitform und die Prüfung der Anzahlen sind eigene
Analyse der Literaturrecherche. Offizielle deutsche EARS-Schlüsselwörter gibt es nicht.
