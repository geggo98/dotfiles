# 0001: Werkzeug für den Build der Spiel-Engine

Status: angenommen, 2026-03-02

## Kontext

Die Engine für das Brettspiel baut heute mit handgeschriebenen Make-Dateien. Jede neue
Zielplattform kostet zwei bis drei Tage Anpassung, und niemand im Team kennt die Dateien noch
vollständig. Ab Juni sollen Builds für drei Plattformen in der CI laufen.

## Entscheidung

> Im Kontext des Builds der Spiel-Engine,
> angesichts der drei Zielplattformen und eines Teams ohne Make-Fachwissen,
>
> haben wir uns für CMake mit Presets entschieden
> und gegen handgeschriebene Make-Dateien und gegen Meson,
>
> um eine neue Plattform in unter einem Tag einzurichten,
> und nehmen in Kauf, dass alle drei Entwickler CMake-Presets lernen müssen.

## Betrachtete Optionen

- **Make-Dateien beibehalten:** abgelehnt, weil jede Plattform eigene Dateien braucht und die
  Pflege heute zwei bis drei Tage je Plattform kostet.
- **Meson:** abgelehnt, weil zwei der Abhängigkeiten nur CMake-Pakete liefern.
