# Modellwahl in Workflows: Fallback, wenn nichts anderes vorgegeben ist

Wer einen Workflow oder Subagenten startet, wählt das Modell nach der Rolle des Schritts.
Diese Regel ist der Fallback: Sie gilt nur, wenn weder der User noch ein Skill noch eine
andere Regel ein Modell nennt. Deren Vorgabe geht vor. Insbesondere bleibt der Abschnitt
„Which Model Writes" im Skill `technical-writing` in Kraft: Fable und Astra schreiben nie
Text, den Menschen lesen, ausgenommen Antworten im laufenden Gespräch, Commit-Nachrichten,
Code-Kommentare und Docstrings (die schreibt das Sitzungsmodell oder der Programmierschritt)
sowie die UI-Texte in Fables 2D-Entwurf (Design-Ausnahme, Abschnitt „Design, Bilder und
GIFs"); Skills, Regeln und Memory-Notizen schreiben sie nur mit Freigabe.

## Rollen und Modellklassen

| Rolle | Anthropic | OpenAI |
|---|---|---|
| Analyse und Hypothesen, nur nach Freigabe oder auf Anforderung | Fable | Astra |
| Planen; auch Ersatz für Fable ohne Freigabe | Opus | Sol: Effort `xhigh` als Ersatz für Analyse, `high` für Planung |
| Programmieren und Umsetzung, die Urteil verlangt, auch innerhalb einer Analyse | Sonnet | Terra |
| Mechanische Schritte mit klarer Vorgabe: suchen, umbenennen, formatieren, Daten extrahieren | Haiku | Luna |
| Eskalation, wenn Sonnet beziehungsweise Terra nachweislich scheitert; nur dieser Schritt | Opus | Sol, Effort `high` |

Effort ist die Stufe des Reasoning-Aufwands bei OpenAI-Modellen; `xhigh` heißt in der
OpenAI-Doku „extra high" und liegt eine Stufe über `high`.

**Fable und Astra nur mit Freigabe oder auf ausdrückliche Anforderung.** Ausdrücklich
angefordert ist ein Modell, wenn der User es ohne vernünftigen Zweifel nennt, am besten
fehlerfrei ausgeschrieben; „das beste verfügbare Modell" genügt ebenfalls. Eine Freigabe gilt
für genau einen Workflow oder einen Einsatz eines Subagenten. Beim nächsten Mal neu fragen;
eine einmal erteilte Freigabe gilt nicht weiter, wie bei der Regel `third-party-data.md`.
Ohne Freigabe übernimmt Opus beziehungsweise Sol mit Effort `xhigh` die Analyse.

**Haiku und Luna nur für mechanische Schritte.** Echtes Programmieren geht an Sonnet
beziehungsweise Terra.

**Eskalation:** Ein Schritt gilt als nachweislich gescheitert, wenn Tests oder Build nach zwei
Versuchen rot bleiben oder der Subagent selbst meldet, die Aufgabe sei zu groß. Nur dieser
Schritt wechselt auf Opus beziehungsweise Sol, der Rest des Workflows bleibt beim bisherigen
Modell.

## Design, Bilder und GIFs

Für den gestalterischen Entwurf in diesen Aufgaben gilt statt der Tabelle oben nur diese
Zuordnung, ohne weitere Modelle:

| Aufgabe | Modell |
|---|---|
| 2D-Design: Layout, visuelles Design, Komponenten, Icons und Diagramme für Web oder UI | nur Fable, kein Astra; nur nach Freigabe oder auf ausdrückliche Anforderung |
| 3D-Design, Bilder, GIFs | Astra nach Freigabe oder auf ausdrückliche Anforderung, sonst Sol |

Zum 2D-Design gehören auch die Aufgaben der Skills `isometric-explainer`, `frontend-design`
und `dataviz`.

Freigabe und ausdrückliche Anforderung gelten wie im Absatz „Fable und Astra nur mit
Freigabe" oben: für genau einen Workflow oder einen Einsatz eines Subagenten. Läuft die
Sitzung selbst auf Fable, entwirft sie ein 2D-Design direkt, ohne Freigabe und ohne
Subagenten.

Ist das vorgesehene Modell nicht verfügbar, den User fragen. Das betrifft 2D-Design ohne
Freigabe, 2D-Design in einem Agenten ohne Anthropic-Modelle und 3D-Design, Bilder und GIFs in
einem Agenten ohne OpenAI-Modelle. Ein Ersatzmodell gibt es hier nicht.

Wie die Rollentabelle ist auch diese Zuordnung ein Fallback: Nennt der User, ein Skill oder
eine andere Regel ein Modell, gilt dessen Vorgabe.

Ablauf: Fable entwirft, der User prüft den Entwurf und entscheidet über die UI-Texte. Wählt er
neue Texte, schreibt sie Opus beziehungsweise ein Sol-Modell. In beiden Fällen setzt danach
Sonnet beziehungsweise Terra den Entwurf um.

### Was Fable im 2D-Design liefert

- **Format:** sauberes, idiomatisches, semantisches HTML mit CSS und bei Bedarf JavaScript,
  alles ohne Framework; für Grafiken, Icons und Diagramme SVG (Scalable Vector Graphics).
  Andere Modelle verarbeiten den Entwurf direkt weiter. Ein Rasterbild wie ein Screenshot ist
  keine Übergabe.
- **Modern Web Guidance:** Vor dem Entwurf lädt Fable den Skill `modern-web-guidance` und
  nutzt moderne Funktionen der Webplattform. Die Guides liefert die CLI mit
  `modern-web-guidance search` und `modern-web-guidance retrieve`. Skill und CLI sind aus dem
  gepinnten npm-Paket installiert (`docs/ai-tooling.md`, Abschnitt „Modern Web Guidance"), nie
  über `npx`. Quelle: <https://github.com/GoogleChrome/modern-web-guidance>, Guides:
  <https://developer.chrome.com/docs/modern-web-guidance/guides>.
- **Keine Fallbacks und Polyfills im Entwurf.** Das ist eine bewusste „custom browser support
  policy" im Sinn des Abschnitts „Interpreting Browser Support & Fallbacks" im Skill
  `modern-web-guidance`. „Baseline Widely available" ist ein Status des Baseline-Projekts von
  web.dev (<https://web.dev/baseline>); die Guides nennen ihn je Funktion. Jede Funktion, die
  nicht „Baseline Widely available" ist, markiert Fable an ihrer Stelle mit einem Kommentar:
  in HTML und SVG `<!-- … -->`, in CSS `/* … */` (CSS kennt keine HTML-Kommentare), in
  JavaScript `// …`.

### Nach dem Entwurf

Sonnet beziehungsweise Terra setzt den Entwurf in die Ziel-Codebasis oder das Framework um.
Für jede markierte Funktion prüft der Schritt die Browserunterstützung mit `+devdocs` (Skill
`devdocs`, Doku `browser_support_tables`, „Can I use") und mit den Baseline-Angaben der Guides
(Skill `modern-web-guidance`). Fallbacks ergänzt er nach der Vorgabe des Projekts zur
Browserunterstützung (im Skill `modern-web-guidance` „custom browser support policy"; der Skill
schlägt vor, sie in `AGENTS.md` oder `CLAUDE.md` festzuhalten). Hat das Projekt keine, gilt
„Baseline Widely available".

Kleinere Anpassungen am Layout nimmt dieser Schritt selbst vor. Große Änderungen, die das ganze
Layout ändern, entwirft Fable.

### Texte, die Menschen lesen

Für alle Design-Aufgaben gilt: Texte, die Menschen lesen, schreibt Opus oder ein Sol-Modell,
nie Fable oder Astra. Ausgenommen sind die UI-Texte in Fables Entwurf (Design-Ausnahme, siehe
unten), Antworten im laufenden Gespräch, Commit-Nachrichten, Code-Kommentare und Docstrings.
Skills, Regeln und Memory-Notizen dürfen Fable und Astra nur mit Freigabe schreiben (Skill
`technical-writing`, Abschnitt „Which Model Writes").

**Design-Ausnahme für UI-Texte.** Fable schreibt die UI-Texte innerhalb seines 2D-Entwurfs
selbst, in etwa endgültiger Länge und Aufteilung, keinen Platzhaltertext wie Lorem ipsum.
Nach Prüfung des Entwurfs entscheidet der User, ob diese Texte bleiben oder Opus
beziehungsweise ein Sol-Modell neue schreibt. Der Entwurf und seine UI-Texte durchlaufen keine
Cold Review. Eine Cold Review gibt es erst am fertigen Produkt; wie, hängt davon ab, wie es
gebaut ist und wer es liest. Die Ausnahme gilt nur für UI-Texte im Entwurf, nicht für
Skills, Regeln, Memory-Notizen, READMEs, Doku oder andere Texte.

## Umsetzung

In Claude Code bei jedem Aufruf des `Agent`-Tools und bei jedem `agent()` in einem
Workflow-Skript `model` ausdrücklich setzen. Ein Workflow-Skript ist ein Skript für das
Workflow-Tool von Claude Code; `agent()` startet darin einen Subagenten (Skill
`workflow-authoring`). Ein Subagent ohne `model` erbt das Modell der
Sitzung, laut Dokumentation von Claude Code. In Codex und opencode das Modell ebenso für jeden
Teillauf setzen.

Beispiel-IDs, Stand 19.11.2026; sie veralten, maßgeblich sind die Klassen:

- Anthropic, Aliase: `fable`, `opus`, `sonnet`, `haiku`
- OpenAI: `gpt-6.2-astra`, `gpt-6.2-sol`, `gpt-6.1-terra`, `gpt-6-luna`

## Herkunft

Wunsch des Users vom 17.11.2026. Am selben Tag gegen die Empfehlungen der Hersteller geprüft:

- <https://www.anthropic.com/claude-haiku-5-5>: „A more intelligent model like Fable or Opus can
  plan the work and hand off subtasks to Haiku". Dieselbe Seite nennt Opus 5.5 „the daily
  driver" für komplexes Programmieren und Sonnet 5.5 passend für „well-scoped tasks". Daher
  der Eskalationsschritt.
- <https://code.claude.com/docs/en/sub-agents>: Subagenten erben das Modell der Sitzung, wenn
  `model` fehlt.
- <https://developers.openai.com/api/docs/models>: GPT-6 Astra ist das Spitzenmodell über Sol.
  Daher übernimmt Astra die Rolle von Fable.
- <https://developers.openai.com/api/docs/guides/model-selection>: Luna mit niedrigem Effort
  für klar umrissene Änderungen und Extraktion; Sol mit Effort „extra high" für Entscheidungen
  aus widersprüchlichen Belegen.

Der Abschnitt „Design, Bilder und GIFs" kam am 17.11.2026 auf Wunsch des Users hinzu. Er wurde
nicht gegen Herstellerangaben geprüft.

Am 02.12.2026 kam auf Wunsch des Users hinzu:

- die Bedeutung von „ausdrückliche Anforderung",
- die Definition von 2D-Design samt den Skills `isometric-explainer`, `frontend-design` und
  `dataviz`,
- das direkte Entwerfen in einer Sitzung auf Fable,
- das Format von Fables Entwurf mit JavaScript und der Skill `modern-web-guidance`,
- der Verzicht auf Fallbacks und die Kommentare,
- der Umsetzungsschritt mit Sonnet beziehungsweise Terra,
- die Aufteilung der Layout-Änderungen,
- die Design-Ausnahme für UI-Texte und der Verzicht auf eine Cold Review des Entwurfs.

Auch das ist nicht gegen Herstellerangaben geprüft. Geprüft ist dagegen, was die Regel über den
Skill `modern-web-guidance` sagt: der Abschnitt „Interpreting Browser Support & Fallbacks" und
die Befehle `search` und `retrieve`. Gelesen am npm-Paket modern-web-guidance 1.0.1 am
02.12.2026.

## Begründung

1. **Stärken.** Fable, Opus, Astra und Sol sind am stärksten bei offener Analyse und Planung.
   Bei klar umrissener Umsetzung liefern Sonnet, Haiku, Terra und Luna vergleichbare Ergebnisse.
2. **Kosten und Kontingent.** Fable und Astra kosten am meisten. Deshalb brauchen sie eine
   Freigabe.
3. **Geschwindigkeit.** Kleinere Modelle arbeiten parallele Umsetzungsschritte schneller ab.
4. **Design, Bilder und GIFs.** Der User hat die Zuordnung vorgegeben, ohne Begründung. Sie
   ist deshalb bei neuen Modellklassen als Erstes zu überprüfen.
5. **2D-Design in zwei Schritten.** Die Arbeit an der Kompatibilität nach dem Entwurf ist klar
   umrissen und passt zu Sonnet beziehungsweise Terra. HTML, CSS und SVG kann der Umsetzungsschritt
   direkt weiterverarbeiten; einen Screenshot oder eine Beschreibung in Prosa müsste er erst
   deuten. Die Kommentare zeigen ihm, wo Fallbacks fehlen könnten. Kleine Anpassungen am
   Layout sind Umsetzung; ein neues Layout ist wieder Entwurf.
6. **Modern Web Guidance.** Das Wissen eines Modells endet mit seinen Trainingsdaten, die
   Webplattform entwickelt sich weiter. Die Guides beschreiben aktuelle Plattformfunktionen
   und nennen ihren Baseline-Status.
7. **Design-Ausnahme.** Mit echten UI-Texten sieht der User sofort eine vollständige Seite
   und kann das Design leichter beurteilen. Fable kann Layout und Design gleich auf diese
   Texte zuschneiden. Platzhaltertext wie Lorem ipsum würde beides verdecken. Die Cold Review
   hängt davon ab, wie das Produkt gebaut ist und wer es liest. Beides steht erst am fertigen
   Produkt fest.

## Grenzen

- Keiner der Hersteller schreibt eine feste Aufteilung in Planer und Ausführende vor. Beide
  empfehlen, das kleinste Modell zu nehmen, das in der Evaluation die Qualitätsschwelle
  erreicht. Diese Regel ist eine Voreinstellung, kein Gesetz.
- Die Regel gilt nicht für das Modell der laufenden Sitzung. Sie regelt nur, was ein
  gestarteter Workflow oder Subagent bekommt. Einzige Ausnahme: Eine Sitzung auf Fable
  entwirft ein 2D-Design selbst (Abschnitt „Design, Bilder und GIFs").
- Die Design-Ausnahme gilt nur für UI-Texte in Fables 2D-Entwurf. Die Freigabe für Fable
  regelt sie nicht; dafür gilt weiter der Absatz „Fable und Astra nur mit Freigabe".

**Ablauf:** Die Regel ist zu überprüfen, sobald neue Modellklassen erscheinen oder die
Hersteller ihre Empfehlungen ändern.
