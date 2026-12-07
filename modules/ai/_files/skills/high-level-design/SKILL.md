---
name: high-level-design
description: "Use when writing a high-level design (a.k.a. rough design, German 'Grobdesign'): a short architecture document that fixes functional placement (which component does what), interfaces (technical contracts, standards, non-functional requirements) and flows (data flow vs. activity flow). Markdown with Mermaid diagrams in C4 zoom levels, arc42-light structure. Triggers: 'Grobdesign', 'Grobkonzept', 'high-level design', 'rough design', 'component responsibilities', 'interface design', 'data flow vs. activity flow', 'C4 diagram'."
allowed-tools: Bash(zsh *) Read(references/*) Skill(technical-writing) Skill(diagram-renderer) Skill(adr-writing) Skill(grilling)
---

# High-level design

A high-level design answers three questions and nothing else:

1. **Functional placement:** which component is responsible for what?
2. **Interfaces:** what do the technical contracts between them look like?
3. **Flows:** where does data go, and where does the activity come from?

It sits between a requirement and the implementation.
It is short, mostly diagrams and tables, and readable in ten minutes.
Class and method design, configuration and step-by-step implementation do not belong here.

> **Write the prose with `Skill(technical-writing)`, and render every diagram
> with `Skill(diagram-renderer)` before you hand the document over.** A
> high-level design is read to decide whether the approach is sound, so it starts with
> a TL;DR. A diagram that does not render counts as not delivered.
> Match the language of the surrounding documentation (German or English).
> An Opus- or Sol-class model drafts the prose; on any other model, delegate it
> with a short brief (see "Which Model Writes" in `technical-writing`).

Start from `references/template.md`. Delete every chapter that has nothing to say.

## Structure (arc42-light)

Every chapter is optional, **except chapter 0**. A chapter without content is **removed**, not filled with "n/a".

| # | Chapter | arc42 | Content |
|---|---|---|---|
| 0 | TL;DR, goals, non-goals | §1 | 1–3 sentences: what and why. Mandatory: see *Goals and non-goals*. |
| 1 | Context and scope | §3 | C4 level 1 diagram; who and what is outside the system. |
| 2 | Functional placement | §5 | C4 level 2/3 diagrams; responsibility table. |
| 3 | Interfaces | §3, §5 | One profile per interface. |
| 4 | Flows | §6 | One diagram per relevant flow, with trigger and direction. |
| 5 | Cross-cutting and NFRs | §8, §10 | Only deviations from the norm. |
| 6 | Decisions | §9 | Links to ADRs (`Skill(adr-writing)`); no decision essays here. |
| 7 | Risks and open questions | §11 | What is unclear, who clarifies it. |

## Goals and non-goals

Chapter 0 is mandatory, and **non-goals matter more than goals**.
"Sound" only has a meaning relative to a goal, so a reader cannot judge the
design without them.

- **Goals:** 1–5 outcomes. Each one is verifiable and says *what*, not *how*
  ("orders survive a restart", not "use Kafka"). Each traces back to the requirement.
- **Non-goals:** things a reasonable reader **could expect** and will not get.
  No straw men. They fix the scope, stop scope creep and tell reviewers what not
  to ask for. Mark each one *deferred* (maybe later) or *excluded* (never, with a reason).
- Every component, interface and flow in the later chapters serves a goal.
  Work on a non-goal is a defect.
- When a specification exists (`Skill(specification)`), the design goals trace back to its goals and add only design goals, so the two goal lists do not drift (owner approval of 2026-11-30).

**Do not invent goals or non-goals.** If the request does not state them clearly,
run `Skill(grilling)` with the user **before you draw anything**. Look up facts
yourself; put only the decisions to the user. Write the result into chapter 0.

## Functional placement

"Component" depends on the level you design at.
**Name the level first**, then place responsibilities on it:

- domain / bounded context
- microservice or deployable
- module or package
- class, or type class / interface

Do not mix levels in one diagram.
A service and a class in the same box-and-arrow picture means the zoom level is wrong.

Per component, state **one** responsibility, and what it is deliberately *not* responsible for:

| Component | Level | Responsible for | Deliberately not | Status |
|---|---|---|---|---|
| Order service | microservice | order lifecycle, price snapshot | payment, stock | changed |

Status is `new`, `changed` or `unchanged`.
It shows the reader at once where work happens.
If you cannot state the responsibility in one sentence, the cut is wrong.

## Interfaces

One profile per interface, as a table.
No full schema; only what a reader needs to judge the design.

| Field | Content |
|---|---|
| Provider → consumer | who offers, who calls |
| Technology / standard | REST + OpenAPI, gRPC, AsyncAPI/Kafka, JDBC, file drop, … |
| Change | new / changed (breaking?) / unchanged |
| Versioning | how consumers migrate |
| Non-functional | latency, throughput, availability, idempotency, ordering, authN/authZ, data protection |

State what must change on **both** sides. An interface change with an unnamed consumer is a defect.
A quality target that the specification gives with a Q id goes into the Non-functional field or chapter 5 as a requirement and keeps its id, so a reader can trace it back (owner approval of 2026-11-30).

## Flows

**Data flow and activity flow are two different things. Name both.**

- *Data flow:* which way the payload moves.
- *Activity flow:* who becomes active, and what triggers it — external request, timer, event, user, polling.

Same direction means push: the sender is active and the data follows it.
Opposite directions mean pull, for example polling: the receiver is active, the data flows back to it.

Per flow, state:

1. **Trigger** — where the activity comes from (never "the system").
2. **Data direction** and **activity direction** — same or opposite.
3. **Synchronous or asynchronous**, and what happens on failure or timeout.

Notation in flowcharts: solid arrow = data, dashed arrow = "activates".
In sequence diagrams the trigger is the first participant.

## Diagrams: C4 zoom levels

Follow C4. Provide several zoom levels rather than one picture with everything on it.

| Level | Shows | Draw when |
|---|---|---|
| L1 Context | the system, its users and neighbouring systems | always, unless trivial |
| L2 Container | deployables, data stores, their protocols | several deployables involved |
| L3 Component | components inside one container | one container carries the change |
| L4 Code | classes | almost never; leave it out |

Rules:

- Draw only levels that show something the level above does not.
- Every diagram has a title, a legend and a stated scope (what is inside the frame).
- Every arrow carries a label: what flows, over which protocol.
- Mark `new` / `changed` / `external` with `classDef`.
- The higher level names the lower one, so the reader can zoom in.

**Mermaid as flowchart.**
Use `flowchart` with C4 conventions: subgraph = system boundary,
node text = `Name<br/>[technology]<br/>task`.
Mermaid's native `C4Context` / `C4Container` types are experimental and lay out poorly;
use them only when the reader explicitly wants the C4 look.
Use `sequenceDiagram` for flows.
Use PlantUML (C4-PlantUML) only if the project already does.

```mermaid
flowchart TB
  user([User])
  subgraph sys["Shop — scope: order handling"]
    web["Web frontend<br/>[SPA]<br/>ordering UI"]:::changed
    api["Order service<br/>[REST]<br/>order lifecycle"]:::new
  end
  pay["Payment provider<br/>[external]"]:::external
  user -->|"places order"| web
  web -->|"POST /orders, JSON"| api
  api -->|"charge, HTTPS"| pay
  classDef new fill:#d4f4dd,stroke:#2b8a3e
  classDef changed fill:#fff3bf,stroke:#e67700
  classDef external fill:#eee,stroke:#868e96
```

Legend: green = new, yellow = changed, grey = external.

**Direction.** Draw chains (a chain is a diagram whose nodes follow each other along one path) top to bottom (`flowchart TB`). Draw a chain left to right (`LR`) only when the destination is not a ticket, a ticket comment or a wiki page, or when `Skill(diagram-renderer)` prints no width warning for it. If the warning appears, follow that skill; do not raster the diagram more finely. The width warning is the test, not the number of nodes.
Origin: a user report of 2026-12-07: the text of a wide `flowchart LR` in a Jira ticket was tiny. Measured the same day with `diagram-renderer` at its default `--fit-width` of 800 px: a chain of eight nodes was 1512 px wide left to right and 168 px wide top to bottom (section "Width warning" of that skill). Chains of nodes named "Node n" were 744 px wide with 4 nodes, 936 px with 5 and 1128 px with 6. The example in this section, drawn left to right with its labels, was 1235 px wide with only four nodes; top to bottom it is 226 px. The wording of the rule is the owner's decision of the same day.
Rationale: a ticket shows an image at the width of its column, so a wide left-to-right chain is scaled down and its text becomes small, however many pixels the image has. The length of the labels changes the width more than the number of nodes, so only a render shows whether a diagram fits.
Limits: the column width of a ticket and the width of a full wiki page are not measured; the warning compares with 800 px unless the width of the target is passed as `--fit-width`.

## Anti-patterns

- Full API schemas or class diagrams down to method level.
- One overview diagram for every zoom level.
- Arrows without a label.
- Data direction and trigger merged into one arrow, so polling looks like push.
- A trigger called "the system" or "someone".
- "Service X handles everything about Y": a responsibility without a boundary.
- Decision reasoning inside the high-level design instead of a linked ADR.
- Missing non-goals, or straw-man non-goals that nobody would expect.
- Goals phrased as solutions.
- Goals and non-goals invented instead of clarified with the user.
- Chapters filled with "n/a" or "tbd" placeholders.

## Related skills

- **`technical-writing`**: TL;DR first, German and English. Load it before you write.
- **`diagram-renderer`**: renders the Mermaid blocks; run it on the finished file.
- **`grilling`**: clarifies unclear goals and non-goals with the user before you write.
- **`adr-writing`**: for each significant decision that the high-level design surfaces.
- **`specification`**: what the user can observe, the business rules, the glossary and the user-level quality targets. A high-level design takes them as its requirement and does not restate them.
