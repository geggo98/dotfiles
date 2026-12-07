---
name: diagram-renderer
description: "Render PlantUML (@startuml…@enduml) and Mermaid fenced blocks to a self-contained HTML preview; if rendering fails, the error text must be embedded in the output image. Use when the user asks to render, preview, or export diagrams."
argument-hint: "[paths...] [--stdin] [--select plantuml|mermaid|both] [--blocks startuml|fenced|all] [--only 1,3-5] [--out-dir DIR] [--format png|svg] [--json] [--html PATH] [--dpi N] [--min-width PX] [--fit-width PX] [--timeout DURATION]"
allowed-tools: Bash(./scripts/render_diagram.sh *) Bash(zsh *)
dependencies: "uv, plantuml, mmdc (Mermaid CLI), gtimeout"
---

# Diagram renderer (PlantUML + Mermaid)

## Usage

Run the script:

```bash
zsh ${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh $ARGUMENTS
```

This skill renders embedded PlantUML and Mermaid snippets to images and produces a self-contained HTML preview. It is safe-by-default: it does **not** write image files unless the user explicitly requests an output directory.

## What counts as a “diagram block”

Extract diagrams from the provided inputs:

- **PlantUML blocks**: `@startuml ... @enduml`
- **Markdown fenced blocks**:
    - ` ```plantuml ` / ` ```puml ` / ` ```uml `
    - ` ```mermaid `

## How to run (always use the helper script)

The helper script lives at `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh`.

> **Important:** Run the script directly (`${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh`). Do **not** prefix with `bash` — the script requires zsh and will fail under bash.

### If the user passes file/dir paths

Run:

- `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh $ARGUMENTS`

### If the user pasted diagram text instead of giving a path

Pipe the text to stdin and add `--stdin` (do not create a persistent file unless the user asks):

- `cat <<'EOF' | ${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh --stdin <other flags>`
- *(paste the user’s text, containing @startuml..@enduml and/or fenced blocks)*
- `EOF`

## Timeout

The wrapper script enforces a global timeout via `gtimeout`. Pass `--timeout DURATION` to override it (default: `5m`). The duration format follows GNU coreutils (e.g. `30s`, `5m`, `1h`).

```bash
${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh docs/architecture.md --timeout 10m
```

## Output rules

1. **Default**: Produce an HTML preview with embedded images (**no image files** on disk).
2. If the user wants images written, require an explicit `--out-dir <dir>` and write there.
3. Always report the generated HTML path to the user (the script prints it to stdout).
4. If any diagram fails, the preview must still include an image for it where the **error text is rendered into the image**.
5. You can get structured JSON output with `--json` (default: minimal, omitting source/bytes). Use `--detail full` for full output. `--json` writes no HTML preview unless you also pass `--html PATH`; the script then does not print that path, so report the path you passed.

## Resolution

PNGs are rendered at `--dpi 192` (2x; 96 = 1x) and, if still narrower than `--min-width 1200` px, re-rendered once at a higher density (at most 8x; Mermaid only takes whole-number scales). The HTML preview shows them at their 1x size, so they stay sharp instead of huge. `--min-width 0` turns the re-render off. `--format svg` is resolution-independent and ignores both.

**Call `mmdc` and `plantuml` through this script, not directly.** Only the script picks the browser, the density and the error image consistently.

`--dpi` and `--min-width` set the pixel count, not the size of the text. A ticket, a ticket comment or a wiki page shows an image at the width of its text column. So the text size there depends on the diagram's **natural width** (the width its layout needs, in CSS pixels before the density factor) compared with the width of that column. More pixels only raster the same layout more finely.

### Width warning

The script renders Mermaid at natural size (`useMaxWidth: false`), so a wide diagram comes out wide instead of squeezed into the 800 px layout width of `mmdc`. Each result carries `natural_width`. `--fit-width PX` names the width of the place where the image will be shown (default 800; `0` turns the check off). If `natural_width` is larger, the script prints a warning on standard error and puts it into the JSON output (`results[].warnings`, beside `results[].natural_width`) and into the HTML preview. Example:

    natural width 1512 px is wider than 800 px: in a column that wide the text is shown at about 53 %, however many pixels the image has. More pixels do not help; draw it top to bottom (`flowchart TB`), or split it into two diagrams.

The remedy at the end of the warning, after "More pixels do not help; ", depends on the kind of diagram. For Mermaid, the script reads the kind from the diagram keyword (`flowchart`, `sequenceDiagram`, …); front matter, `%%` lines and a title do not count. For PlantUML, it does not detect the kind, so one text covers every PlantUML diagram.

| Kind of diagram | Remedy in the warning |
|---|---|
| Mermaid `flowchart` or `graph` | "draw it top to bottom (`flowchart TB`), or split it into two diagrams" |
| Mermaid `classDiagram`, `stateDiagram` or `erDiagram` | "set `direction TB` in the diagram, or split it into two diagrams" |
| Any other Mermaid kind (sequence, Gantt, journey, …) | "split it into two diagrams, or use fewer participants or shorter labels" |
| PlantUML, any kind | "add `top to bottom direction`, or split it into two diagrams (a sequence diagram has no direction: split it or use fewer participants)" |

If the user names the width of the place where the image will be shown, pass it as `--fit-width`.

If the width warning appears and you do not know where the diagram will be shown, report the warning to the user and ask.

If the width warning appears for a diagram with any other known destination, for example a Markdown file in a repository, report the warning and `natural_width` to the user. Redraw it only if the user asks.

If the width warning appears for a diagram that goes into a ticket, a ticket comment or a wiki page:

1. Do not raise `--dpi` or `--min-width`.
2. Change the diagram as the remedy in its warning says. Change the user's file only if the user asked for that; otherwise render a changed copy, and tell the user which file you rendered and what you changed.
3. Render it again with `--json` (and `--html PATH` if the user also wants the preview), and tell the user the new `results[].natural_width`.
4. If the warning still appears after this one redraw, tell the user the warning and the measured `natural_width`, and stop. Do not redraw again in a loop; the user decides.
5. If you changed the user's file, tell the user which file you changed.

**Origin:** a user report of 2026-12-07. Every diagram rendered for a Jira ticket was exactly 1568 px wide, and the text in the ticket was tiny, most of all in a wide `flowchart LR`. The user suspected the resolution. Measured the same day with `mmdc` 12.0.0: it has no `-w` or `-H` option (`mmdc --help`) and lays out in a page 800 px wide. A flowchart with a chain of 8 nodes has a natural width of 1512 px. Mermaid's default `useMaxWidth: true` squeezed it into 784 px, so its text shrank to about half; at `mmdc --scale 2` that gave 1568 x 64 px. So 1568 is 2 x 784, not a limit of the script, and `--min-width 1200` never applied. With `useMaxWidth: false` the same diagram is 3024 x 122 px at `--scale 2`; drawn as `flowchart TB`, its natural width is 168 px and no warning appears. Also measured that day: a sequence diagram with five participants had a natural width of 1298 px, and a PlantUML chain of 6 nodes drawn left to right 1699 px; both got the warning with the remedy of their kind. After the script was changed to read the Mermaid keyword, a flowchart with front matter and a title (1512 px) got the flowchart remedy, and a sequence diagram with `%%{init}%%` and a title (1622 px) got the remedy for other Mermaid kinds. The stop after one redraw (step 4), the rule for other known destinations and the rule to render a changed copy (step 2) are the owner's decisions of the same day.
**Rationale:** the column fixes the width at which the image is shown, so only a narrower layout makes the text larger. A finer raster of the same layout leaves the text as small as before. The stop after one redraw, and the changed copy instead of an edit, keep an agent from changing a user's diagram without asking.
**Limits:** the squeeze by `useMaxWidth` was measured with `mmdc` 12.0.0 and Mermaid flowcharts only. Whether a split, fewer participants or shorter labels bring a sequence diagram under the limit is not measured, nor whether `direction TB` narrows a class, state or entity-relationship diagram. The width of a Jira comment and of a full wiki page is not measured. The default of 800 px is the layout width of `mmdc` (the measured diagram came out 784 px wide inside it), an assumption about the target, not a measurement of it. The redraw rule covers diagrams that go into a ticket, a ticket comment or a wiki page. It does not cover a diagram that the user only views in the HTML preview.

## Selecting which diagrams to render

- To list extracted blocks and their IDs:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh <paths...> --list`
- To render a subset by ID:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh <paths...> --only 2,5-7`

## Examples

- Render everything found in a Markdown doc:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh docs/architecture.md`
- Only Mermaid blocks from multiple files:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh docs/*.md --select mermaid`
- Only PlantUML `@startuml ... @enduml` blocks:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh src/diagrams --blocks startuml`
- Persist images for CI artifacts:
    - `${CLAUDE_SKILL_DIR}/scripts/render_diagram.sh docs/architecture.md --out-dir out/diagrams`

## Tooling expectations

The helper script will try, in order:

- PlantUML: `plantuml` executable; otherwise `java -jar <plantuml.jar>` if available (via `PLANTUML_JAR`).
- Mermaid: `mmdc`; otherwise `npx -y @mermaid-js/mermaid-cli` if `npx` exists.

Mermaid needs a local Google Chrome (Homebrew cask). The Nix `mmdc` wrapper (`modules/packages.nix`) sets `PUPPETEER_EXECUTABLE_PATH` to it by default; the script also searches Chromium and Canary.

If a tool is missing, still generate an error image explaining what is missing and how to fix it.