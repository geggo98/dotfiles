# Modellwahl in Workflows: Fallback, wenn nichts anderes vorgegeben ist

Wer einen Workflow oder Subagenten startet, wählt das Modell nach der Rolle des Schritts.
Das ist der Fallback: Nennen User, Skill oder eine andere Regel ein Modell, gilt deren Vorgabe.
Der Abschnitt „Which Model Writes" im Skill `technical-writing` bleibt in Kraft.

| Rolle | Anthropic | OpenAI |
|---|---|---|
| Analyse und Hypothesen, nur nach Freigabe oder auf Anforderung | Fable | Astra |
| Planen; auch Ersatz für Fable ohne Freigabe | Opus | Sol: Effort `xhigh` als Ersatz für Analyse, `high` für Planung |
| Programmieren und Umsetzung, die Urteil verlangt, auch innerhalb einer Analyse | Sonnet | Terra |
| Mechanische Schritte mit klarer Vorgabe: suchen, umbenennen, formatieren, Daten extrahieren | Haiku | Luna |
| Eskalation, wenn Sonnet beziehungsweise Terra nachweislich scheitert; nur dieser Schritt | Opus | Sol, Effort `high` |

Effort ist die Stufe des Reasoning-Aufwands bei OpenAI-Modellen; `xhigh` („extra high") liegt
eine Stufe über `high`.

**Fable und Astra nur mit Freigabe oder auf ausdrückliche Anforderung** (der User nennt das
Modell ohne vernünftigen Zweifel oder verlangt „das beste verfügbare Modell"). Eine Freigabe
gilt für genau einen Workflow oder einen Einsatz eines Subagenten; beim nächsten Mal neu
fragen. Ohne Freigabe analysiert Opus beziehungsweise Sol mit Effort `xhigh`.

**Haiku und Luna nur für mechanische Schritte.** Echtes Programmieren geht an Sonnet
beziehungsweise Terra.

**Eskalation:** Ein Schritt ist nachweislich gescheitert, wenn Tests oder Build nach zwei
Versuchen rot bleiben oder der Subagent meldet, die Aufgabe sei zu groß. Nur dieser Schritt
wechselt auf Opus beziehungsweise Sol.

**`model` immer ausdrücklich setzen**, bei jedem Aufruf des `Agent`-Tools und bei jedem
`agent()` in einem Workflow-Skript: Ein Subagent ohne `model` erbt das Modell der Sitzung. In
Codex und opencode das Modell ebenso für jeden Teillauf setzen.

**Design:** 2D-Design (Layout, Komponenten, Icons, Diagramme für Web oder UI; auch die Skills
`isometric-explainer`, `frontend-design`, `dataviz`): nur Fable, kein Astra; nur nach
Freigabe oder auf ausdrückliche Anforderung. 3D-Design, Bilder, GIFs: Astra nach Freigabe oder
auf ausdrückliche Anforderung, sonst Sol. Den User fragen bei 2D-Design ohne Freigabe, bei
2D-Design in einem Agenten ohne Anthropic-Modelle und bei 3D-Design, Bildern oder GIFs in einem
Agenten ohne OpenAI-Modelle. Ein Ersatzmodell gibt es hier nicht, auch nicht Opus.

**Skill `model-selection` laden** vor dem Verteilen, Entwerfen oder Umsetzen einer Design-,
Bild- oder GIF-Aufgabe, vor jeder Änderung dieser Regel und für Beispiel-IDs, Quellen,
Begründung oder Grenzen. Quelle: `modules/ai/_files/skills/model-selection/` im
nix-darwin-Repository, neben dieser Regel (`modules/ai/_files/rules/`).

**Herkunft:** Wunsch des Users vom 17.11.2026, ergänzt am 02.12.2026; Kürzung auf diese
Fassung am 07.12.2026. **Begründung:** Die stärksten Modelle sind bei offener Analyse am
besten und am teuersten; kleinere liefern bei klar umrissener Umsetzung Vergleichbares und
schneller. **Grenzen:** eine Voreinstellung, kein Gesetz; sie gilt nicht für das Modell der
laufenden Sitzung (Ausnahme: Eine Sitzung auf Fable entwirft 2D-Design selbst). Einzelheiten:
`modules/ai/_files/skills/model-selection/references/origin.md`.
