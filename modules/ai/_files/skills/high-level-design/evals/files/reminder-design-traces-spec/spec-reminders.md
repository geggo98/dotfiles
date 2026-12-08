---
audience: internal
kind: reference
lang: de
---

# Spezifikation: Terminerinnerungen

TL;DR: Patientinnen und Patienten der Zahnarztpraxis-App bekommen vor einem gebuchten Termin
eine Erinnerung per E-Mail. Diese Spezifikation legt fest, was sie beobachten, nicht wie die App
das umsetzt. Alle Werte sind erfunden.

## Ziele und Nicht-Ziele

**Ziele**

- **G-01** Eine Patientin bekommt 24 Stunden vor ihrem Termin eine Erinnerung.
- **G-02** Für einen abgesagten Termin geht nie eine Erinnerung hinaus.

**Nicht-Ziele**

- Keine Erinnerung an Termine, die weniger als 24 Stunden im Voraus gebucht werden
  (zurückgestellt).

## Begriffe

| Begriff | Bedeutung |
|---|---|
| Termin | Ein gebuchter Behandlungszeitpunkt einer Patientin in der Praxis |
| Erinnerung | Eine E-Mail an die Patientin mit Datum, Uhrzeit und Adresse der Praxis |
| Geplante Zeit | Beginn des Termins minus 24 Stunden |
| Absage | Die Patientin oder die Praxis storniert den Termin in der App |

## Geschäftsregeln

- **BR-01** Ist ein Termin zur geplanten Zeit abgesagt, geht keine Erinnerung hinaus. Das gilt
  auch, wenn die Absage weniger als eine Minute vor der geplanten Zeit eingeht.
- **BR-02** Wird ein Termin verschoben, gilt die geplante Zeit des neuen Termins.

### Beispiele

| Regel | Termin | Absage | Erinnerung |
|---|---|---|---|
| BR-01 | 12.03., 10:00 | keine | 11.03., 10:00 |
| BR-01 | 12.03., 10:00 | 11.03., 09:59:30 | keine |
| BR-02 | 12.03., 10:00, verschoben auf 14.03., 08:00 | keine | 13.03., 08:00 |

## Qualität

## Q-01 Die Erinnerung kommt pünktlich

| Teil | Wert |
|---|---|
| Quelle | Die Patientin |
| Stimulus | Die geplante Zeit eines Termins ist erreicht |
| Umgebung | Normalbetrieb, bis zu 3.000 Termine pro Tag |
| Artefakt | Die Erinnerung |
| Reaktion | Die Erinnerung wird verschickt |
| Messgröße | Höchstens 5 Minuten nach der geplanten Zeit, gemessen am Versandzeitpunkt im Mailprotokoll |

## Q-02 Keine doppelte Erinnerung

| Teil | Wert |
|---|---|
| Quelle | Die Patientin |
| Stimulus | Die geplante Zeit eines Termins ist erreicht |
| Umgebung | Normalbetrieb, auch nach einem Neustart oder einer Störung der App |
| Artefakt | Die Erinnerung |
| Reaktion | Genau eine Erinnerung je Termin und geplanter Zeit |
| Messgröße | 0 doppelte Erinnerungen pro Monat, gezählt im Mailprotokoll |
