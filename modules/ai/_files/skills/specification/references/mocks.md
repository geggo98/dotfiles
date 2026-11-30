# Low-Fidelity Click Mocks

This file answers one question: when do you make a click mock for a specification, and how? A click mock is
one HTML file next to the spec. It looks hand-drawn, is black and white, marks itself as a draft, and the reader clicks through the screens of one flow.

## When a Mock Beats Words

Make a mock when the reader must see something to judge the spec:

- **Screens:** what the user sees at one step of a flow, and which choices the screen offers.
- **Navigation:** how the user gets from one screen to the next, and back.
- **Step by step:** what changes on the screen after each step of the main success scenario.

Do not make a mock in these cases. Words, tables or a flow do the job better:

- a business rule or a calculation (use a table of examples, see [examples](examples.md));
- behaviour without a screen: a background job, a scheduled run, an email that the system sends;
- a quality requirement (see [quality](quality.md));
- a product without a graphical interface, such as a command-line tool or an import file;
- a change to a rule behind a screen that already exists and stays the same.

A mock does not replace the flow. The flow in [flows](flows.md) stays the authority;
the mock shows its main success scenario and the extensions that change a screen.

## Why Low Fidelity

The rough look is a design rationale, not a proven effect. The evidence is mixed:

- That a rough prototype invites comments on structure, not polish, goes back to Wong (1992), known here only from secondary sources.
- Buxton lists attributes of a sketch, among them quick, inexpensive, disposable and minimal detail (secondary sources; book not checked).
- Virzi, Sokolov and Karis (1996) and Walker, Takayama and Landay (2002) compared low- and high-fidelity
  prototypes in usability tests and found no difference in the number of problems found. Low fidelity costs less and looks unfinished.

What this skill takes from it: a mock that looks finished invites talk about colours and fonts, which the spec
does not fix; a sketch keeps the talk on screens and steps. That is a design choice, and it can be wrong for a given reader.

## The Technique

[The mock template](../assets/mock-template.html) implements all of the points below. Start from it.
Its comments mark each part with KEEP (keep unchanged) or REPLACE (replace with your own):

- **Keep unchanged:** the `<head>` with the meta tags and the `<style>` block, the `<svg>` filters,
  the banner, the watermark, and the wrapper `<div class="page"><main>` with its closing tags.
- **Replace:** the text of the `<title>` after `DRAFT / ENTWURF`, every `<section class="screen">`
  with the comment above it, and the shop name in the headers.
- **One language:** the template shows every text in English and in German. Keep the language of the spec
  (`lang` in its front matter) and set `<html lang>` to it. For an English spec, delete every element with
  `class="de"` and the German half of each "English / German" pair. For a German spec, delete the English text
  outside the `class="de"` spans and the English half of each pair, then remove `class="de"` from the remaining
  spans, because that class sets 14px and `#444`. Exception: the banner (with its `class="de"` span), the watermark
  and `DRAFT / ENTWURF` in the `<title>` stay bilingual in both cases.

Changing the CSS, the filters, the set of components or the spacing is a design step, not a copy.

- **Wobbly lines, crisp text.** An inline Scalable Vector Graphics (SVG) filter (`feTurbulence` and `feDisplacementMap`,
  with `color-interpolation-filters="sRGB"`) bends the lines. It applies only to the `::before` and `::after`
  layers that draw borders and marks, never to the text, so the text stays readable.
- **Handwriting font stack** in the `body` rule: `"Bradley Hand", "Noteworthy", "Chalkboard SE", "Marker Felt",
  "Segoe Print", "Comic Sans MS"`, then the system fonts (`system-ui` to `sans-serif`). Apple support (article
  120414) confirms the macOS fonts. The Windows fonts were not verified; without them the text uses a system font.
- **Black on white.** No colour. Grey (`#444`, `#595959`) marks only secondary or disabled text, and a disabled
  control also has a dashed border and hatching, so grey never carries meaning alone.
- **Marked as a draft:** `DRAFT / ENTWURF` as a watermark, at the start of the `<title>`,
  and in a banner at the top. The watermark has `pointer-events: none` and `aria-hidden="true"`.
- **Real controls:** `<button>` and `<a>` elements, so that keyboard and screen reader work.
- **Screens switched by `:target`.** Each screen has an `id`; a link to `#id` shows it. No JavaScript library is needed.
- **No network.** No font, image, style or script from outside the file. Everything is inline.
- **One file.** One self-contained HTML file next to the Markdown files of the spec, for example `mock-checkout.html`.

## How to Make One

1. Pick one flow and read its main success scenario in the manual chapter and its extensions in the flow catalogue.
2. Copy [the mock template](../assets/mock-template.html) into the spec directory and give it a name after the flow.
   Keep and replace the parts listed in "The Technique".
3. Make one `<section class="screen">` per step that the user sees. Set `data-step="F-03/2"` on it (flow id with
   two digits, as in the catalogue) and name the same token in the HTML comment above it.
   A screen that covers several steps names the first step it covers in `data-step`
   and all of them in the comment. The visible text may say "Step 2 of 3" but not the flow id. It counts
   the screens of the main success scenario in the mock, not the steps of the flow. An extension
   screen keeps the number of the screen it branches from.
4. Make a screen for an extension only where the extension changes what the user sees. Its `data-step` is the
   step it branches from, for example F-03/4, and its comment names the extension token, for example F-03/4a.
5. Link the screens with `<a href="#id">` in the order of the steps, and from each branching step to its extension screen.
6. Before you show the mock, run the checker and fix every finding:
   `uv run --frozen <skill dir>/scripts/spec-check.py [--strict] DIR`, where `<skill dir>` is the directory of
   `SKILL.md` and `DIR` the spec directory. Exit 0 means no finding, 1 findings, 2 a wrong call or a scan that saw nothing it expected.

In a mock, the checker reports only `MOCK-NET`, `MOCK-DRAFT` and `LEAK`. It does not resolve the step tokens in
`data-step` or in comments: compare each token with the flow by hand; it must name a step or extension that exists. Steps that the user does not see, such as a check in the background, get no screen.

## Rules for the Content

- **Each screen maps to a step of the flow.** The step is in the main success scenario or is an extension of
  the same flow. Its token, such as F-03/2, stands in `data-step` and in the comment. A screen without a step shows
  behaviour that the spec does not state. Add the step or the extension to the flow, or delete the screen.
- **Only user-visible terms.** The mock carries only terms that the user sees. A term whose Visibility column
  says `user` stands as written in the glossary. For an internal concept, the mock uses the term's user wording,
  the only rows where the User wording column holds a value. A term tagged `internal` in the visible text is a
  `LEAK` finding ([glossary](glossary.md) explains the tags).
  `placeholder`, `aria-label`, `alt` and `title` are text that users see or hear, but the checker strips all
  tags with their attributes and does not scan them: check those four attributes by hand.
  Internal terms may stand only in attributes that users neither see nor hear (`id`, `class`, `data-step`)
  and in comments.
  It matches the exact term: a verb or noun form of a term needs a glossary row of its own or an "Avoid: …"
  entry. "Next" or "Back" need none.
- **Structure and flow only.** The mock fixes which information and which choices a screen
  holds, and where each choice leads. It does not fix colours, fonts, spacing, sizes or the exact
  position of elements. The banner of the template says so; keep it unchanged.
- **Invented data.** Names, addresses and order numbers are invented or reserved values,
  as for every example in the spec ([examples](examples.md)).
- **Self-contained and marked.** A link or source with `http://`, `https://` or `//`, an
  `@import` or a `<script src>` is a `MOCK-NET` finding. A file without `DRAFT` or `ENTWURF` in its
  title or visible text is a `MOCK-DRAFT` finding.

## Accessibility Basics

The mock must work for the people who review the spec, with the keyboard and with a screen reader:

- every screen can be reached with the keyboard, through real links and buttons;
- focus is visible (`:focus-visible` draws a clear outline);
- the watermark is hidden from screen readers and does not catch clicks;
- text is near-black (`#111`) on white; the lightest text grey, `#595959`, still has a contrast of about 7:1.

## Where Visual Design Starts

This skill stops at the sketch. The skill `frontend-design:frontend-design` is for the real interface,
after the user has accepted the spec; never use it for the look of the sketch, because a polished mock
defeats its purpose. What the hand-off to it passes on (the accepted flows, the `user` terms as written, the user wording of each internal term):
[SKILL.md](../SKILL.md), section "Demarcation". Which model codes the mock HTML, which model writes its visible
texts, and when a mock needs a design step at all: [SKILL.md](../SKILL.md), section "Which Model Writes".

## Origin, Rationale and Limits

**Origin:** low-fidelity, hand-drawn HTML click mocks next to the spec are the owner's request of
2026-11-30. The evidence in "Why Low Fidelity" is cited as stated there. Everything else in this file
is this skill's own convention (derived in the session of 2026-11-30). This covers black and white, the draft
markers, the technique, the parts to keep and replace, the mapping to flow steps, the accessibility basics
and the hand-off to `frontend-design`. It follows from the stance of this skill ([stance](stance.md)).

**Rationale:** the sketch look and the draft marker keep the review on screens and steps,
so nobody reads the mock as a visual design. One self-contained file without network access
opens anywhere, leaks nothing and still works years later. The mapping to flow steps and the
glossary check keep the mock in line with the spec. `spec-check.py` verifies the glossary check (`LEAK`)
on the visible text; the mapping to flow steps and the four attributes are checked by hand.

**Limits:** the rules apply to mocks inside a specification. They do not apply to the design
of the real interface (`frontend-design`) or to product screens after the spec is accepted.
The studies cited above do not show that low fidelity finds more problems.
If a reader cannot judge a flow from a sketch, a mock of higher fidelity may serve better.
That is visual design, and it leaves this skill.
