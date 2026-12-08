---
name: diagram-renderer
description: "Render PlantUML (@startuml…@enduml) and Mermaid fenced blocks to a self-contained HTML preview, and to image files only when the user asks for an output directory or the destination is a ticket, a ticket comment or a wiki page; if rendering fails, the error text must be embedded in the output image. Use when the user asks to render, preview, or export diagrams."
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

This skill renders embedded PlantUML and Mermaid snippets to images and produces a self-contained HTML preview. It is safe-by-default: it does **not** write image files unless the user explicitly requests an output directory or the destination is a ticket, a ticket comment or a wiki page (Output rules, rule 2).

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
2. If the user wants images written, require an explicit `--out-dir <dir>` and write there. Exception: when a diagram goes into a ticket, a ticket comment or a wiki page, the destination counts as a request for image files, also when no width warning appears. If the user named no directory, create one with `mktemp -d`, pass it as `--out-dir`, and give the user its path.
3. Always report the generated HTML path to the user (the script prints it to stdout).
4. If any diagram fails, the preview must still include an image for it where the **error text is rendered into the image**.
5. You can get structured JSON output with `--json` (default: minimal, omitting source/bytes). Use `--detail full` for full output. `--json` writes no HTML preview unless you also pass `--html PATH`; the script then does not print that path, so report the path you passed.

## Resolution

PNGs are rendered at `--dpi 192` (2x; 96 = 1x) and, if still narrower than `--min-width 1200` px, re-rendered once at a higher density (at most 8x; Mermaid only takes whole-number scales). The HTML preview shows them at their 1x size, so they stay sharp instead of huge. `--min-width 0` turns the re-render off. `--format svg` is resolution-independent and ignores both.

**Call `mmdc` and `plantuml` through this script, not directly.** Only the script picks the browser, the density and the error image consistently.

`--dpi` and `--min-width` set the pixel count, not the size of the text. A ticket, a ticket comment or a wiki page is assumed to show an image at the width of its text column (an assumption from the user report in "Origin" below, not measured). So the text size there depends on the diagram's **natural width** (the width its layout needs, in CSS pixels before the density factor) compared with the width of that column. More pixels only raster the same layout more finely.

### Width warning

**If the width warning (described under "What the script reports" below) appears for a diagram that goes into a ticket, a ticket comment or a wiki page, do these steps. Do not ask first:** the copy lives in a temporary directory and takes nothing away from the user.

1. Do not raise `--dpi` or `--min-width`. More pixels do not make the text larger.
2. Pick the blocks for the copy: only warned blocks whose kind has a direction setting and that do not already run top to bottom. These are:
   - Mermaid `flowchart` or `graph` not yet `TB` or `TD`: change it to `flowchart TB`.
   - Mermaid `classDiagram`, `stateDiagram` or `erDiagram` without `direction TB`: add the line `direction TB` in the diagram.
   - PlantUML component, class or use-case diagrams without `top to bottom direction`: add that line directly after `@startuml`.

   Every other warned block (other Mermaid kinds such as `sequenceDiagram`; PlantUML sequence diagrams and PlantUML kinds that ignore `top to bottom direction`, such as activity, Gantt and mindmap diagrams) stays out of the copy: report its warning and `natural_width` to the user and offer the remedy from the warning, without applying it. If no warned block qualifies, make no copy and skip the remaining steps.
3. Create a new temporary directory (`mktemp -d`). In it, write one copy per source file, named `<base name without extension>-tb.<extension>`, for example `flow-tb.md` for `flow.md`; for pasted text, pick a short base name. The copy holds only the blocks picked in step 2, changed as listed there, in the same form as in the original (a fenced block, or `@startuml … @enduml`). Never change the user's source file unless the user asked for that.
4. Render the copy with `--json` and `--no-html`, so that the preview of the original is never overwritten, into the same `--out-dir` as the original (Output rules, rule 2). Image names contain the base name (`<slug>-<id>-<language>`), so `flow-tb-md-1-mermaid.png` lands beside `flow-md-1-mermaid.png` and nothing is overwritten. The blocks of the copy are numbered from 1 in their order in the copy.
5. Read `natural_width` (CSS pixels), `width` and `height` (image pixels) of the copy from the `--json` output of step 4 (`results[]`; `output_path` there is relative to `--out-dir`). For the original, run the script again with `--json` and `--no-html` but **without** `--out-dir`: its image files exist already, and this run writes no file.
6. Check the copy's warnings, block by block. If a block of the copy still gets the warning, recommend neither image for that block: tell the user the warning and the copy's `natural_width`, and stop for that block. Do not redraw again in a loop; the user decides.
7. In your answer, for each block without a remaining warning, give the user the path of both images (original and copy), the `natural_width` and the pixel size of each, and recommend the copy, because its text is shown larger. Say when the copy is narrow and tall (for example 1344 x 5248 px).

The suffix `-tb` is only for a change of direction.

For any other destination, do not redraw unless the user asks:

- Destination unknown: report the warning to the user and ask where the diagram will be shown.
- Another known destination, for example a Markdown file in a repository: report the warning and `natural_width` to the user. Redraw only if the user asks.

If the user names the width of the place where the image will be shown, pass it as `--fit-width`.

#### What the script reports

The script renders Mermaid at natural size (`useMaxWidth: false`), so a wide diagram comes out wide instead of squeezed into the 800 px layout width of `mmdc`. Each result carries `natural_width`. `--fit-width PX` names the width of the place where the image will be shown (default 800; `0` turns the check off). If `natural_width` is larger, the script prints a warning on standard error and puts it into the JSON output (`results[].warnings`, beside `results[].natural_width`) and into the HTML preview. Example:

    natural width 1512 px is wider than 800 px: in a column that wide the text is shown at about 53 %, however many pixels the image has. More pixels do not help; draw it top to bottom (`flowchart TB`), or split it into two diagrams.

The remedy at the end of the warning, after "More pixels do not help; ", depends on the kind of diagram. For Mermaid, the script reads the kind from the diagram keyword (`flowchart`, `sequenceDiagram`, …); front matter, `%%` lines and a title do not count. For PlantUML, it does not detect the kind, so one text covers every PlantUML diagram.

| Kind of diagram | Remedy in the warning |
|---|---|
| Mermaid `flowchart` or `graph` | "draw it top to bottom (`flowchart TB`), or split it into two diagrams" |
| Mermaid `classDiagram`, `stateDiagram` or `erDiagram` | "set `direction TB` in the diagram, or split it into two diagrams" |
| Any other Mermaid kind (sequence, Gantt, journey, …) | "split it into two diagrams, or use fewer participants or shorter labels" |
| PlantUML, any kind | "add `top to bottom direction`, or split it into two diagrams (a sequence diagram has no direction: split it or use fewer participants)" |

**Origin:** a user report of 2026-12-07. Every diagram rendered for a Jira ticket was exactly 1568 px wide, and the text in the ticket was tiny, most of all in a wide `flowchart LR`. The user suspected the resolution. Measured the same day with `mmdc` 12.0.0: it has no `-w` or `-H` option (`mmdc --help`) and lays out in a page 800 px wide. A flowchart with a chain of 8 nodes has a natural width of 1512 px. Mermaid's default `useMaxWidth: true` squeezed it into 784 px, so its text shrank to about half; at `mmdc --scale 2` that gave 1568 x 64 px. So 1568 is 2 x 784, not a limit of the script, and `--min-width 1200` never applied. With `useMaxWidth: false` the same diagram is 3024 x 122 px at `--scale 2`; drawn as `flowchart TB`, its natural width is 168 px and no warning appears. Also measured that day: a sequence diagram with five participants had a natural width of 1298 px, and a PlantUML chain of 6 nodes drawn left to right 1699 px; both got the warning with the remedy of their kind. After the script was changed to read the Mermaid keyword, a flowchart with front matter and a title (1512 px) got the flowchart remedy, and a sequence diagram with `%%{init}%%` and a title (1622 px) got the remedy for other Mermaid kinds. The stop after one redraw (step 6) and the rule for other known destinations are the user's decisions of the same day. Three test runs that day used an earlier version of this section, with the prompt to deliver images of a wide flowchart for a ticket comment. All three agents reported the warning (1512 px), but two asked whether to render a top-to-bottom version instead of rendering it, and the third rendered it without naming its width. The user then decided, the same day: render the copy without asking, deliver both images, name both widths, and recommend one. Also on 2026-12-07 the user decided where the copy goes: a temporary directory with only the warned blocks, the same or a temporary `--out-dir`, no preview of the copy, and no change of content without asking; later that day also: image files for every ticket, ticket comment or wiki page (Output rules, rule 2), only blocks with a direction setting in the copy, and the check of the copy's warnings before the answer. A review that day had found that a copy of pasted text overwrote the original images (the base name is always `stdin`), and that a re-rendered TB copy came out 1344 x 5248 px.
**Rationale:** the column fixes the width at which the image is shown, so only a narrower layout makes the text larger. A finer raster of the same layout leaves the text as small as before. The copy is an extra file in a temporary directory, so rendering it without asking does no harm; changing the user's source file, or the content of a diagram, stays the user's decision. The stop after one redraw keeps an agent from redrawing again and again.
**Limits:** the squeeze by `useMaxWidth` was measured with `mmdc` 12.0.0 and Mermaid flowcharts only. Whether a split, fewer participants or shorter labels bring a sequence diagram under the limit is not measured, nor whether `direction TB` narrows a class, state or entity-relationship diagram. Which PlantUML kinds honour `top to bottom direction` (step 2) comes from a comment in `render_diagram.py` and the user's decision of 2026-12-07, not from a measurement. The width of a Jira comment and of a full wiki page is not measured. The default of 800 px is the layout width of `mmdc` (the measured diagram came out 784 px wide inside it), an assumption about the target, not a measurement of it. The redraw rule covers diagrams that go into a ticket, a ticket comment or a wiki page. It does not cover a diagram that the user only views in the HTML preview. Whether agents follow the steps in this order is not yet measured.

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