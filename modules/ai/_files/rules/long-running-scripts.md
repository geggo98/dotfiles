# Lang laufende Skripte: wiederaufsetzbar, abbrechbar, beobachtbar

Jedes Skript, das länger als etwa eine Minute laufen kann (Batch über eine Liste, Download,
Migration, Konvertierung), erfüllt **immer** diese fünf Punkte. **Vorher den Skill
`long-running-scripts` laden:** Begründungen, Messungen, getestete Gerüste in perl und Python.
Quelle: `modules/ai/_files/skills/long-running-scripts/` im nix-darwin-Repository.

1. **Wiederaufsetzbar:** jedes Element endet als SUCCESS, SKIP oder ERROR, je ein Zähler.
   Zustand aus den Arbeitsprodukten ableiten und prüfen, dass die Ausgabe stimmt (Prüfsumme
   oder erwartete Größe), nicht nur, dass sie existiert. Atomar veröffentlichen (Temp-Name im
   selben Verzeichnis, dann `rename`). Reste früherer Läufe erst nach dem Lock (Punkt 4)
   löschen und als CLEANUP zählen. Am Ende alle vier Zähler und was ein weiterer Lauf täte.
2. **Abbrechbar:** `SIGINT` und `SIGTERM` setzen nur ein Flag. Das Skript setzt es auch, wenn
   ein Kindprozess daran starb oder mit 130 oder 143 endete. Das Flag vor jedem Element und
   nach der Arbeit prüfen. Ist es gesetzt: das laufende Element verwerfen (Temp-Datei
   löschen, nicht als erledigt zählen), dann aufhören. Nur vollständige, geprüfte Elemente
   veröffentlichen.
3. **Fortschritt:** Nummer und Gesamtzahl, Rate, ETA (Restzeit), verstrichene Zeit;
   gedrosselt, zeilenweise auf stderr, kein `\r`, nicht durch `ts` (moreutils, puffert
   blockweise). Die Rate nur aus echter Arbeit, ohne SKIPs.
4. **Läuft es noch?** `flock` auf eine offen gehaltene Lock-Datei, in perl oder Python
   (`flock(1)` fehlt auf macOS). Lock-Probe: den Lock nicht blockierend versuchen; gehalten
   heißt, ein Lauf ist aktiv. Eine Statusdatei mit PID (Prozess-ID) und Startzeit dient nur
   der Anzeige.
5. **Seit wann?** `--status`: Lock-Probe, dann Statusdatei, dann `ps -o etime= -p <pid>`.

| Exit | Bedeutung |
|---|---|
| 0 | fertig oder nichts zu tun; `--status`: läuft nicht |
| 1 | mindestens ein ERROR |
| 2 | falscher Aufruf |
| 75 | läuft bereits, auch bei `--status` |
| 130, 143 | abgebrochen (SIGINT, SIGTERM); geht vor 1 |

**Für Agenten:** Läufe über etwa 10 Minuten vom Harness abkoppeln (`os.fork()`,
`os.setsid()`, Log- und Exit-Code-Datei; Code und Grund im Skill). Bei Skripten nach dieser
Regel den Status mit `--status` abfragen, nicht am Log raten, und nach einem Abbruch einfach
neu starten; bei anderen erst den Zustand prüfen. Lauten Läufen `+errlog --` voranstellen
(`errlog.md`).

**Herkunft:** eingeführt am 01.10.2026, Anlass nicht überliefert; Messungen im Skill. Am
08.12.2026 auf Wunsch des Users korrigiert (Punkt 2, Gerüste, Abkoppeln), Gründe im Skill.
**Begründung:** jederzeit abbrechen, neu starten und sehen, ob und seit wann es läuft, ohne
Raten. **Grenzen:** Skripte, die kürzer als etwa eine Minute laufen.
