# Messungen: vorberechnete Endspieltabelle

Stand: 2026-11-20, Referenzrechner des Teams (8 Kerne, SSD).

## Heute

Die Engine berechnet die Endspieltabelle bei jedem Programmstart neu. Das dauert 8,4 s.
Anlass der Messungen: Nutzer beschweren sich über den langsamen Start der Kommandozeilen-Version.
Idee: die Tabelle fertig berechnet mit dem Programm ausliefern.

Vorgabe der Paketverwaltung, über die wir verteilen: ein Paket darf höchstens 5 MB groß sein.
Das Programm selbst ist heute 1,9 MB groß.

## Varianten

| Variante | Größe | Ladezeit beim Start |
|---|---|---|
| roh | 41,2 MB | 0,3 s |
| gzip -9 | 12,8 MB | 1,1 s |
| zstd -19 | 9,1 MB | 0,6 s |
| Delta-Kodierung + zstd -19 | 6,4 MB | 2,9 s |

Keine Variante passt zusammen mit dem Programm unter die Grenze von 5 MB.

## Offen

Gelernte Näherung statt Tabelle: Idee aus der Teamrunde vom 2026-11-21, nicht gemessen, kein
Prototyp.
