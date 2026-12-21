---
name: drawing-diagrams
description: Use when drawing or updating any diagram of a system — architecture, dependencies, components, classes, code flow, sequence, state machines, events, end-to-end user journeys, database schema, or cloud deployment — or when a diagram already in the docs may have drifted from the code it describes.
---

# Drawing Diagrams

## Overview

A diagram is a claim about the system, and it is the one claim most repos never test. It is drawn once, believed for years, and nothing turns red when the code moves away from it.

**Three rules, in order:** one question per diagram · every edge says where it came from · the diagram says what would falsify it.

## Output: `.drawio` stand-alone, Mermaid inside `.md`

A **stand-alone** diagram is a **draw.io file (`.drawio`, uncompressed XML)** — one file per question, named after the question: `crate-dependencies.drawio`, `db-schema.drawio`, `approval-path.drawio`. Style is UML by default; use the sketch style for overview diagrams (see Keep it simple). A diagram that lives **inside a `.md`** is **Mermaid**, under the same principles: one question, named relations, measured edges kept apart from claimed ones.

A `.drawio` file is XML: every edge is an `mxCell edge="1"` with a `source` and a `target`. That can be **parsed**, so a test can read it and compare its edges against the manifest, the DDL, or the import graph. That is the difference between a diagram that is checkable and one that is decorative.

*Measured:* asked for "a diagram" with no format named, agents returned ASCII art, HTML-decorated Mermaid, and inline fences — three formats for one request. Name the default and the drift stops.

## 1. One question per diagram

Write the question in one sentence before you draw. If you cannot, you are about to draw an "everything" diagram — the failure UML's own history is littered with. Two questions mean two files (or two pages, `<diagram>` elements, in one file — one question each).

Ceiling: about 15 nodes. Bigger is two diagrams, split at the seam that already exists in the system.

## 2. Every edge has a provenance

| Kind | Source | Draw as |
|---|---|---|
| **Measured** | machine-readable: a manifest, an `import`, a `CREATE TABLE`, a registered command, a grepped call site | solid edge |
| **Asserted** | you read the code and concluded it — runtime flow, a process boundary, a protocol direction | `dashed=1` in the edge style |

In a class diagram, where UML already spends the dashed line on dependency and realization, mark an asserted edge with the label suffix `(asserted)` instead.

Put the question, the legend and the falsifier in **one plain text cell** (`style="text;html=0;align=left;verticalAlign=top;whiteSpace=wrap;"`), top-left, connected to nothing. Never build a legend out of sample nodes and sample edges — a test that counts edges would count them.

**File traps:**
- Write **uncompressed** XML: `<mxfile><diagram name="…"><mxGraphModel><root>…`. draw.io desktop saves compressed by default; a compressed `<diagram>` is base64, not something a test or a reviewer can read.
- Every edge carries **both** `source` and `target` ids of existing vertices. An edge that only touches a node visually is a line, not an edge — the parser cannot see it.
- Cells `0` and `1` (root and default layer) come first; every other cell has `parent="1"`.

If you cannot say which kind an edge is, you have not finished reading the code.

*Measured:* across three clean runs in two families, no agent produced this distinction unprompted. Every relationship arrived as the same arrow.

## 3. End with the falsifier

The text cell ends with what makes the diagram wrong:

```
Yanlislastirici: kenarlar crates/*/Cargo.toml'dan olculdu (2026-09-05).
Bir kardes path bagimliligi eklendiginde ya da kaldirildiginda bu sema yanlisa doner.
```

Then, where the source is machine-readable, **propose the test** that asserts the drawn edges equal the real ones — recipes in `measuring.md`.

Some diagrams cannot be tested: a runtime sequence is a narrative, not a static graph. Say so on the diagram rather than letting it borrow the authority of the measured ones.

*Measured:* no clean run proposed anything that would notice its diagram going stale. Correctness was not the problem — unfalsifiability was.

## Keep it simple

- One node shape, one solid edge style, one dashed edge style. **No fill colours, no gradients, no shadows.**
- **`html=0` on every label** — no HTML markup in `value`; these files are read as text by agents. A line break is `&#10;`.
- One level of grouping (container or swimlane) at most.
- **Sketch style** — add `sketch=1;curveFitting=1;jiggle=2;` to every cell's style — only for overview diagrams that explain a concept or flow (e.g. `docs/workflow.drawio`). It signals "explanatory, not exact". Structure, dependency, class, state, sequence and schema diagrams stay plain UML.

## Verify it

Parse it (`python -c "import xml.etree.ElementTree as E; E.parse('x.drawio')"`), check every edge's `source`/`target` resolves to a vertex, then render it with the draw.io desktop CLI when installed: `draw.io -x -f png -o x.png x.drawio`. Look at the PNG before calling it done.

## Where to look next

- **Which family, which shape, and how to name a relationship** → `uml-families.md`
- **How to measure each source, and the test that pins it** → `measuring.md`

## Common mistakes

| Mistake | Fix |
|---|---|
| Copying the diagram already in the docs | That is the claim you were asked to check |
| One arrow style for every relationship | Split measured from asserted |
| Provenance explained only in the prose | Put it in the diagram's text cell; prose is not read with the picture |
| "Looks right" as the acceptance test | Name the falsifier, or the diagram cannot be wrong — which means it cannot be right either |
| Runtime flow drawn as if it were structure | Label it a narrative |
| Compressed `<diagram>` content | Save uncompressed; a base64 blob cannot be reviewed or tested |
| Shipping a `.drawio` nobody rendered | Parse it and export a PNG; a dangling edge or overlap only shows up there |
