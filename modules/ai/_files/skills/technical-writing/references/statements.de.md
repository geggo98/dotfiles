# Aussagen: Akteur, Auslöser, Zweck (deutsche IT-Texte)

## Contents

- [1. Die Schablone](#1-die-schablone)
- [2. Die Bedingungswörter](#2-die-bedingungswörter)
- [3. Wann das Passiv bleibt](#3-wann-das-passiv-bleibt)
- [4. Fakten in Referenztabellen](#4-fakten-in-referenztabellen)
- [5. Förmliche Anforderungen](#5-förmliche-anforderungen)
- [6. Beispiele](#6-beispiele)
- [7. Prüfung Akteur, Auslöser, Zweck](#7-prüfung-akteur-auslöser-zweck)
- [8. Text für Agenten](#8-text-für-agenten)
- [Herkunft, Begründung, Grenzen](#herkunft-begründung-grenzen)
- [Quellen](#quellen)

Eine Aussage über Verhalten sagt, wer handelt, was die Handlung auslöst und wozu. Fehlt eines
davon, muss der Leser raten, wen er fragen soll, wann das Verhalten eintritt und ob es noch
gebraucht wird.

Ein Schritt im Imperativ, der sich an den Leser richtet ("Führe `make check` aus"), hat den
Leser als Akteur; prüfe ihn nur auf Auslöser und Zweck. In einer nummerierten Anleitung ist der
vorige Schritt der Auslöser; ein Schritt nennt seinen eigenen Auslöser nur, falls er an eine
Bedingung geknüpft ist oder auf ein Ereignis wartet.

Das ist eine Adaption der englischen Fassung `statements.en.md`, keine Übersetzung. Das
Deutsche hat zwei eigene Fallen: den Nominalstil ("erfolgt die Sperrung") und das Passiv ohne
Täter ("wird gesperrt"). Beide verstecken den Akteur.

## 1. Die Schablone

    Wenn <Auslöser>, <Verb> <Akteur> <Objekt>, damit <Ziel>.

Das Verb steht nach dem Nebensatz an erster Stelle, der Akteur folgt ihm: "Wenn der Dienst
startet, prüft er die Konfiguration."

- **Akteur:** Die handelnde Komponente, Rolle oder Person ist das Subjekt.
- **Auslöser:** Das Ereignis oder der Zustand steht vorn.
- **Zweck:** Das Ziel schließt den Satz mit "damit".

Die Schablone gilt für Beschreibungen von Verhalten. Ein Schritt einer Anleitung nennt den
Zweck zuerst ("Um ein neues Dokument anzulegen, klicke …";
[Redaktionelle Mechanik](editorial-mechanics.de.md), Abschnitt 8, "Nenne den Zweck vor der
Handlung").

Akteur und Auslöser sind zwei getrennte Prüfungen. "Wenn der Nutzer auf OK klickt, wird die
Transaktion festgeschrieben." nennt den Auslöser und verschweigt, wer festschreibt. Besser:
"Wenn der Nutzer auf OK klickt, schreibt der Bestelldienst die Transaktion fest." Das Paar
zeigt nur den Akteur und lässt den Zweck bewusst weg; Abschnitt 6 zeigt Aussagen mit allen
drei Teilen.

## 2. Die Bedingungswörter

Die Bedingungswörter stammen aus EARS (Easy Approach to Requirements Syntax, Mavin u. a.).
EARS hat keine offiziellen deutschen Schlüsselwörter. Die Zuordnung unten ist ein Vorschlag; "Wenn"
und "Falls" stützen sich auf tekom S 201 und auf Rupp ("wenn zeitlich, falls logisch").

| Wort | Art | Englisch (EARS) | Beispiel |
|---|---|---|---|
| ohne | gilt immer | ubiquitous | "Der Dienst schreibt jede Anfrage ins Zugriffsprotokoll." |
| "Wenn" | Zeitpunkt, Ereignis, erwünscht oder nicht | When | "Wenn der Upload endet, ..." |
| "Solange" | Zustand, der andauert | While | "Solange die Wartung läuft, ..." |
| "Falls ..., dann" | logische Bedingung, die beim Prüfen zutrifft oder nicht, auch ein Fehlerzustand | If/Then | "Falls die Prüfsumme nicht passt, dann ..." |
| "Sofern" | Variante mit diesem Merkmal | Where | "Sofern das Modul Export installiert ist, ..." |

Den Zweck mit "damit" kennt EARS nicht; er folgt der User-Story-Schablone ("so that", Mike
Cohn, siehe Quellen).

"Wenn" ist im Deutschen mehrdeutig: zeitlich und logisch. Deshalb gilt eine Regel für die
Schlüsselwörter: "Wenn" für ein Ereignis, erwünscht oder nicht; "Solange" für einen Zustand;
"Falls … dann" für eine Bedingung, die beim Prüfen zutrifft oder nicht, auch für einen
Fehlerzustand (EARS "unwanted behaviour"). Eine Platte, die voll wird, ist ein Ereignis ("Wenn
ein Knoten eine volle Platte meldet"); eine Platte, die voll ist, wenn der Scheduler sie
prüft, ist eine Bedingung ("Falls die Platte voll ist, dann").

Treffen Zustand und Ereignis zusammen, steht der Zustand zuerst, dann das Ereignis, dann die
Reaktion. EARS ordnet die Teile "following temporal logic". Eine Aussage hat beliebig viele
Zustände, höchstens einen Auslöser, einen Akteur und mindestens eine Reaktion.

    Solange der Cluster im Wartungsmodus ist: Wenn ein Knoten eine volle Platte meldet,
    verteilt der Scheduler neue Jobs auf die anderen Knoten, damit kein Job auf dem vollen
    Knoten startet.

Mehr als drei Zustände machen den Satz schwer lesbar. Teile die Aussage oder nimm eine
Entscheidungstabelle.

## 3. Wann das Passiv bleibt

- **Der Akteur ist unbekannt.** "Zwischen 14:02 und 14:05 wurde die Zeile gelöscht. Das
  Audit-Log zeigt keinen Schreiber."
- **Der Akteur ist für den Leser unwichtig**, und dazu zählt ein Akteur, den der Leser aus
  dem Satz erschließen kann. Die Uni Mannheim lässt das Passiv zu, "wenn nur das Verfahren
  oder das Ergebnis interessiert", und schränkt ein: "Falls der Agent der Handlung allerdings
  bekannt ist, so formulieren Sie im Aktiv." Diese Datei weicht davon ab: Auch ein bekannter
  Akteur bleibt ungenannt, solange dieser Leser ihn nicht braucht.
- **Eine Fehlermeldung würde sonst dem Nutzer die Schuld geben.** Der Microsoft-Styleguide
  erlaubt das Passiv in diesem Fall ausdrücklich (englische Quelle; für das Deutsche
  übertragen).

Sonst nenne den Akteur. In einem Störungsbericht oder einem Review ist der Akteur meist genau
die Information, die der Leser sucht. In einer Anleitung entschuldigen diese Fälle keinen
Schritt, der verschweigt, wer handelt (Abschnitt 7). Das gilt auch für den Nominalstil: "Die Sperrung des Kontos erfolgt
durch den Identitätsdienst" wird "Der Identitätsdienst sperrt das Konto" (tekom S 501, S 502,
S 505). Das Paar zeigt nur die Umformung; Auslöser und Zweck ergänzt Abschnitt 6 am selben
Beispiel.

## 4. Fakten in Referenztabellen

Eine Zeile einer Referenztabelle nennt eine Tatsache, kein Ereignis. Eine Zeile, die sagt, was
etwas tut, nennt den Akteur als Subjekt; ihr Verhalten gilt, solange die Komponente läuft
(ubiquitous), sie braucht also keinen Auslöser, es sei denn, ihr Verhalten beginnt mit einem
Ereignis oder nach einem Zeitplan, den der Leser kennen muss; dann nennt die Zeile ihn ("Jede
Nacht löscht der Pruner …"). Eine Zeile, die nur einen Wert nennt (einen
Port, einen Standardwert), braucht keinen Akteur. Keine Zeile braucht einen Zweck: Die
Überschrift der Tabelle sagt, worum es geht, und die Begründung gehört in einen erklärenden
Abschnitt.

## 5. Förmliche Anforderungen

Eine förmliche Anforderung (eine nummerierte "muss"- oder "shall"-Aussage in einer
Spezifikation) hält den Zweck aus dem Satz heraus. INCOSE-Regel R20 lautet "Avoid phrases of
purpose or reason"; der Grund steht im Attribut A1 "Rationale", einem eigenen Feld der
Anforderung (INCOSE Guide to Writing Requirements, Version 3.1).

    Anforderung: Wenn eine Sitzung 30 Minuten lang inaktiv war, muss das API-Gateway das
                 Sitzungstoken widerrufen.
    Begründung:  Ein gestohlener Laptop darf eine offene Sitzung nicht weiter nutzen können.

Eine Anforderung ohne Begründungsfeld fällt durch dieselbe Prüfung wie ein Satz ohne Zweck.

## 6. Beispiele

Die Systeme in diesen Beispielen sind erfunden. Ihre Nachher-Fassungen fügen Fakten hinzu (30
Minuten, 02:00, der Identitätsdienst), die ein echter Text dem System entnimmt: Akteur,
Auslöser und Zweck kommen aus dem Code, vom Autor oder aus einer Quelle; ist keines davon
bekannt, frage nach oder schreibe, dass es unbekannt ist, erfinde es nie.

    Vorher:  Beim Start erfolgt eine Validierung der Konfiguration.
    Nachher: Wenn der Dienst startet, prüft er die Konfigurationsdatei auf unbekannte
             Schlüssel und falsche Werttypen, damit ein Tippfehler den Start abbricht und
             nicht erst die erste Anfrage scheitern lässt, die den Wert liest.

    Vorher:  Das Konto wird nach 90 Tagen gesperrt.
    Nachher: Wenn sich jemand mit einem Passwort anmeldet, das älter als 90 Tage ist, sperrt
             der Identitätsdienst das Konto, damit ein gestohlenes Passwort nicht unbegrenzt
             gilt.

    Vorher:  Abgelaufene Sitzungen werden bereinigt.
    Nachher: Wenn eine Sitzung 30 Minuten lang inaktiv war, widerruft das API-Gateway ihr
             Token, damit ein gestohlener Laptop die Sitzung nicht weiter nutzen kann.

    Vorher:  Backups werden regelmäßig geprüft.
    Nachher: Jede Nacht um 02:00 spielt der Backup-Job den neuesten Snapshot in eine
             Testdatenbank ein, damit ein kaputtes Backup auffällt, bevor es jemand braucht.

Referenztabelle. Die Zeile "vorher" versteckt den Akteur, die Zeile "nachher" nennt ihn und
braucht keinen Auslöser:

    Vorher:  | `retention_days` | Alte Snapshots werden nach so vielen Tagen entfernt. |
    Nachher: | `retention_days` | Der Pruner löscht Snapshots, die älter sind als so viele Tage. Standard: 30. |

Fehlermeldung. Der Text "vorher" gibt dem Nutzer die Schuld; das Passiv im Text "nachher" ist
begründet, und die Meldung sagt, was zu tun ist:

    Vorher:  Sie haben ein ungültiges Datum eingegeben.
    Nachher: Das Datum konnte nicht gelesen werden. Geben Sie es als JJJJ-MM-TT ein, zum
             Beispiel 2026-03-01.

## 7. Prüfung Akteur, Auslöser, Zweck

Diese Überschrift entspricht "Actor, trigger, purpose check" in der englischen Fassung. Die
Prüferin stellt jeder Aussage über Verhalten vier Fragen. Jedes "nein" ist ein Befund.

1. **Wer handelt?** Ist die handelnde Komponente, Rolle oder Person das Subjekt, oder ist das
   Passiv begründet (Frage 4)?
2. **Was löst es aus?** Nennt die Aussage Ereignis oder Zustand, oder gilt das Verhalten immer?
   (Ausgenommen: Fakten in Referenztabellen, Abschnitt 4.) In einer nummerierten Anleitung ist
   der vorige Schritt der Auslöser; ein Schritt nennt seinen eigenen Auslöser nur, falls er an
   eine Bedingung geknüpft ist oder auf ein Ereignis wartet.
3. **Wozu?** Nennt die Aussage, oder das Begründungsfeld einer förmlichen Anforderung, den
   Zweck? Ein Zweck ist nötig, falls ein Leser, der auf einen neuen Fall trifft, ihn zum
   Entscheiden braucht; eine Tatsache in einer Referenztabelle und ein Schritt, dessen Zweck
   die Überschrift seiner Anleitung nennt, brauchen keinen. Eine förmliche Anforderung hat
   immer ein Begründungsfeld.
4. **Ist das Passiv begründet?** Ist der Akteur unbekannt, für diesen Leser unwichtig (dazu
   zählt ein Akteur, den der Leser aus dem Satz erschließen kann), oder bleibt er weg, damit
   eine Fehlermeldung dem Nutzer nicht die Schuld gibt?

In einer Anleitung ist jeder Schritt, der verschweigt, wer handelt, `passive-no-actor`,
`high`: Der Leser kann nicht erkennen, ob er handeln oder auf jemand anderen warten soll. Die
Passiv-Fälle aus Abschnitt 3 entschuldigen das nicht, denn in einer Anleitung muss der Leser
wissen, wer handelt. Am deutlichsten fällt ein verschwiegener Akteur auf, falls die anderen
Schritte ihre Akteure nennen. Erfundenes Beispiel (ein Ledger-Dienst):

    Vorher:  So tauschst du den Signaturschlüssel:
             1. Schalte das Ledger in den Nur-Lese-Modus: `ledgerctl mode read-only`.
             2. Der Signaturschlüssel wird ersetzt, und der alte Schlüssel wird archiviert.
             3. Schalte das Ledger zurück: `ledgerctl mode normal`.
    Nachher: So tauschst du den Signaturschlüssel:
             1. Schalte das Ledger in den Nur-Lese-Modus: `ledgerctl mode read-only`.
             2. Ersetze den Signaturschlüssel: `ledgerctl key rotate`. Der Befehl archiviert
                den alten Schlüssel.
             3. Schalte das Ledger zurück: `ledgerctl mode normal`.

Die Schritte 1 und 3 sprechen den Leser an; Schritt 2 der Vorher-Fassung lässt offen, ob der
Leser den Schlüssel ersetzt oder ein Job das tut. Der Auslöser jedes Schritts ist der Schritt
davor, und die Überschrift nennt den Zweck; die Fragen 2 und 3 sind also erfüllt. Wer handelt,
ist eine Tatsache: Entnimm sie
dem Autor oder dem System, rate sie nie.

## 8. Text für Agenten

Text, den ein Agent ausführt, etwa eine Regel, ein Skill, ein Runbook-Schritt oder eine
`AGENTS.md`, folgt dem Muster von agents.md, "a README for agents". Eine Anweisung, die einen
Agenten etwas ausführen lässt, nennt vier Dinge:

- **Befehl, Pfad oder Exit-Code wörtlich, in Code-Schreibweise.** `make check`, nicht "die
  Prüfungen laufen lassen"; `config/app.toml`, nicht "die Konfigurationsdatei".
- **Die Voraussetzung:** Arbeitsverzeichnis, Umgebung (Shell, Variable, Werkzeugversion) und
  die nötige Berechtigung.
- **Das Ergebnis, das der Agent prüfen kann:** ein Exit-Code, eine Datei, die danach existiert,
  eine Zeile auf stdout.
- **Den Grund**, damit der Agent erkennt, wann die Anweisung nicht passt.

Eine Regel ohne Befehl ("Schreibe im Aktiv") hat keinen Befehl, keine Voraussetzung und kein
Ergebnis zu nennen; sie nennt ihren Grund und dazu Herkunft, Begründung und Grenzen, wie
[Regeln schreiben](writing-rules.md) es beschreibt.

    Vorher:  Vor dem Commit die Tests laufen lassen. Sie sollten grün sein.
    Nachher: Führe im Wurzelverzeichnis des Repositorys mit aktiviertem `.venv` den Befehl
             `make check` aus. Er braucht kein Netz. Exit 0 heißt, alle Tests sind grün;
             Exit 1 heißt, mindestens ein Test ist gescheitert, und seine Namen stehen auf
             stderr. Eine besondere Berechtigung ist nicht nötig. Führe ihn vor jedem
             Commit aus, weil der CI-Server einen Commit mit roten Tests ablehnt.

Eine dauerhafte Regel (Regeldatei, Skill, `AGENTS.md`) trägt Herkunft, Begründung und Grenzen
einmal je Abschnitt, der Anweisungen gibt, in einem benannten Teil
([Regeln schreiben](writing-rules.md)); ein
Runbook-Schritt nennt seinen Grund in einem Satz, außer die Überschrift seiner Anleitung nennt
ihn schon (Abschnitt 7, Frage 3). Ein Agent liest wörtlich und kann nicht nachfragen, was eine
Umschreibung meinte; ein Mensch, der dieselbe Datei liest, braucht den Grund ebenso.

## Herkunft, Begründung, Grenzen

- **Herkunft:** Auftrag des Eigentümers des Skills vom 2026-11-29 (Akteur, Auslöser und Zweck
  nennen; ein Abschnitt zu Text für Agenten) und die Quellen unten, gelesen für eine
  Literaturrecherche vom 2026-11-29 (nicht gespeichert; ihre Quellen stehen unten). Die Regel
  zum verschwiegenen Akteur in einem Schritt einer Anleitung stammt aus einem Test vom
  2026-11-29, in dem Prüfer einen solchen Schritt übersahen, während die anderen Schritte
  ihre Akteure nannten.
- **Begründung:** Ohne Akteur weiß der Leser nicht, wen er fragt und welche Komponente er
  ändert. Ohne Auslöser weiß er nicht, wann das Verhalten eintritt, und kann es nicht testen.
  Ohne Zweck weiß er nicht, ob es noch gebraucht wird. Die Bedingung steht vor der Handlung,
  damit der Leser den Geltungsbereich kennt, bevor er die Regel liest.
- **Grenzen:** Verhalten, das immer gilt, braucht keinen Auslöser. Ein Zweck ist nötig, falls
  ein Leser, der auf einen neuen Fall trifft, ihn zum Entscheiden braucht; eine Tatsache in
  einer Referenztabelle und ein Schritt, dessen Zweck die Überschrift seiner Anleitung nennt,
  brauchen keinen. Eine förmliche Anforderung hat immer ein Begründungsfeld. Mike Cohn sagt
  über den "so that"-Teil: "I don't consider it mandatory because sometimes it just doesn't
  add any value." Das Passiv steht nicht im
  Katalog der Requirements Smells von Femmer u. a., und eine Nachanalyse von 2024 fand seine
  gemessene Wirkung "much less significant than previously assumed". Die Regel stützt sich
  also auf die fehlende Information, nicht auf eine gemessene Wirkung auf die Lesbarkeit
  (Schlussfolgerung). Die Begründung für Agententext (ein Agent liest wörtlich) ist ebenfalls
  Schlussfolgerung. Die deutschen Bedingungswörter sind ein Vorschlag, keine Norm. Von
  den tekom-Regeln war nur das Inhaltsverzeichnis zugänglich, ihre Ausnahmen sind ungeprüft.

## Quellen

- EARS, Alistair Mavin: <https://alistairmavin.com/ears/>.
- INCOSE Guide to Writing Requirements, Version 3.1, Regeln R2, R3, R20, R27, R28 und
  Attribut A1, nach einer Folienreihe der INCOSE-Arbeitsgruppe von 2022:
  <https://www.incose-cc.org/s/2022-06-15-Requirements-Working-Group-RWG-Status-Update-Wheatcraft.pdf>.
  Die Nummern in Version 4 können abweichen; ihr Text war nicht abrufbar.
- tekom, "Deutsch für die Technische Kommunikation", 2. Auflage 2013, Inhaltsverzeichnis der
  Leseprobe (S 201, S 501, S 502, S 505):
  <https://www.tekom.de/fileadmin/tekom.de/Die_tekom/Publikationen/Leseproben/2013_RBS_Deutsch_fuer_die_TK_Leseprobe.pdf>.
- Formulierungsregeln nach der Satzschablone von Chris Rupp, LMU München, 2009:
  <https://www.pst.ifi.lmu.de/Lehre/fruhere-semester/sose-2009/seprakt/Formulierungsregel_DE_Rupp_Schablone.pdf>.
- Universität Mannheim, Leitfaden "Präzise formulieren":
  <https://www.vwl.uni-mannheim.de/media/Fakultaeten/vwl/Dokumente/Leitfaden_Praezise_formulieren.pdf>.
- Microsoft Writing Style Guide, Verben:
  <https://learn.microsoft.com/en-us/style-guide/grammar/verbs>.
- Femmer u. a., Requirements Smells, 2016: <https://arxiv.org/abs/1611.08847>; Nachanalyse:
  <https://arxiv.org/abs/2402.10800v1>.
- Mike Cohn zum "so that":
  <https://www.mountaingoatsoftware.com/blog/advantages-of-the-as-a-user-i-want-user-story-template>.
- agents.md: <https://agents.md/>.
