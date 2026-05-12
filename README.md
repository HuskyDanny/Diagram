# Diagram

> **v2 of [`yizhiyanhua-ai/fireworks-tech-graph`](https://github.com/yizhiyanhua-ai/fireworks-tech-graph).**
> v1 hand-authored every diagram coordinate-by-coordinate, which broke down
> on graphs with ≥10 nodes (lines crossed unrelated boxes, layouts had to
> be redone by hand). v2 drops a Graphviz layout engine in front of the
> hand-authored styling step, so geometry is now solved automatically and
> the styling layer focuses on visual identity. Same 7 styles, same
> output format — different and much more reliable middle.

Technical-diagram generator for Claude Code. When you describe a system, an
agent loop, a flow, or a schema, this plugin renders it as a styled SVG and
PNG using a two-phase pipeline: Graphviz `dot` decides the layout, Claude
hand-authors the visual styling across 7 distinct styles (Flat Icon, Dark
Terminal, Blueprint, Notion Clean, Glassmorphism, Claude Official, OpenAI
Official).

![How the diagram skill works](docs/how-it-works.png)

## Install

```
/plugin marketplace add HuskyDanny/Diagram
/plugin install diagram@Diagram
/reload-plugins
```

Then run preflight once per machine:

```
skills/diagram/scripts/detect.sh
```

If anything's missing, install with:

```
brew install librsvg graphviz
```

### Cache-bust on first install

If `/plugin install diagram@Diagram` reports `Plugin "diagram" not found in
marketplace "Diagram"` immediately after `/plugin marketplace add`, the
slash-command path is reading a stale parsed plugin list. Force a refresh
from a regular shell (not the Claude Code prompt):

```
claude plugin marketplace update Diagram
claude plugin install diagram@Diagram
```

Then `/reload-plugins` inside Claude Code. This trap also happens after the
marketplace gains a new plugin entry while a stale registry persists from
an earlier `add`.

## Triggers (auto)

The skill fires on phrases like "generate diagram", "draw diagram",
"visualize", "architecture diagram", "flowchart", "agent diagram",
"sequence diagram", or any prompt describing a system, flow, or schema.

## How it works

The skill is a chain of small, single-purpose stages. Each stage takes a
specific input and produces a specific output; the next stage reads only
that output. Three concerns are kept independent on purpose: **topology**
(what connects to what — you describe it), **geometry** (where things sit
on the canvas — `dot` decides), and **visual identity** (palette, shapes,
arrows — the style file decides). Because the three are decoupled,
"regenerate in OpenAI style" only touches the last one, and "now add a
caching layer" only touches the first.

### Stage 1 — Claude classifies and extracts

**In:** your sentence (`"draw how YouTube serves a million viewers"`).
**Out:** an in-memory list of nodes and edges, each tagged with a
**category** that determines its visual treatment downstream.

Claude reads the prompt, picks a diagram type from the 14 supported types
(architecture, flowchart, sequence, agent, memory, class, state, ER,
network, comparison, timeline, mind-map, use-case, data-flow), and extracts
the entities and connections. Each gets a category tag — `user`, `agent`,
`api_gateway`, `service`, `memory_long`, `vector_store`, `queue`, `tool`,
`external`, etc. for nodes; `primary`, `control`, `memory_read`,
`memory_write`, `async`, `loop` for edges.

The category is the bridge between meaning and visuals — it carries
forward all the way to the final SVG.

### Stage 2 — Write a `.dot` spec

**In:** the categorized node/edge list.
**Out:** a plain-text `.dot` file at `/tmp/diagram-spec.dot` (no
coordinates).

Claude writes a Graphviz spec like this:

```dot
digraph demo {
  rankdir=TB;
  user [label="User", category="user"];
  api  [label="API",  category="api_gateway"];
  db   [label="DB",   category="memory_long"];
  user -> api [category="primary"];
  api  -> db  [category="memory_read"];
}
```

That's it — structure plus categories, no positions yet. `rankdir=TB`
means top-to-bottom (or `LR` for left-to-right pipelines). The
category vocabulary is documented in `skills/diagram/references/graphviz-spec.md`.

### Stage 3 — Layout engine: `dot -Tjson0`

**In:** the `.dot` file.
**Out:** a JSON file at `/tmp/diagram-layout.json` with `viewBox`, every
node's `(x, y, w, h)`, and each edge as a ready-to-paste SVG path string.

`scripts/layout.py` shells out to the Graphviz `dot` binary in JSON mode.
Inside `dot`, the **Sugiyama hierarchical layout algorithm** runs:

1. **Rank assignment** — every node gets an integer rank (a row in
   `rankdir=TB`). Network-simplex picks ranks to minimize total edge
   length, with the constraint that each edge goes one rank forward.
2. **Within-rank ordering** — barycenter heuristic permutes nodes inside
   each rank to minimize edge crossings between adjacent ranks.
3. **Coordinate assignment** — a second network-simplex pass picks `x`
   coords that respect `nodesep` / `ranksep` and minimize "ugly bends."
4. **Spline edge routing** — for each edge, `dot` builds a polygonal
   channel between rank boundaries that excludes every node's bounding
   box, finds the shortest path inside that channel, and fits a cubic
   Bézier through it. This is the property that prevents arrows from
   running through unrelated nodes.

For our 3-node example the JSON looks roughly like:

```json
{
  "viewBox": [0.0, 0.0, 75.5, 240.0],
  "nodes": [
    {"id": "user", "x": 0.0,  "y": 0.0,   "w": 75.5, "h": 48.0, "category": "user"},
    {"id": "api",  "x": 1.76, "y": 96.0,  "w": 72.0, "h": 48.0, "category": "api_gateway"},
    {"id": "db",   "x": 1.76, "y": 192.0, "w": 72.0, "h": 48.0, "category": "memory_long"}
  ],
  "edges": [
    {"source": "user", "target": "api",
     "spline": "M37.76,48.4 C37.76,58.1 37.76,69.7 37.76,80.6 L37.76,95.9",
     "category": "primary"},
    {"source": "api",  "target": "db",
     "spline": "M37.76,144.4 C37.76,154.1 37.76,165.7 37.76,176.6 L37.76,191.9",
     "category": "memory_read"}
  ],
  "clusters": []
}
```

Notice: the `spline` field is **already a valid SVG `d=` attribute** — it
gets pasted into a `<path>` verbatim. The skill never computes path
geometry itself.

### Stage 4 — Pick a style and load its tokens

**In:** the chosen style number (1–7).
**Out:** an in-memory palette + typography + shape recipe.

The skill loads exactly one file from `skills/diagram/references/`:

| # | File | Look |
|---|---|---|
| 1 | `style-1-flat-icon.md` | white canvas, soft pastel fills, blue/green/orange/purple semantic arrows (default) |
| 2 | `style-2-dark-terminal.md` | dark navy `#0f0f1a`, neon strokes |
| 3 | `style-3-blueprint.md` | deep blueprint blue `#0a1628`, cyan grid |
| 4 | `style-4-notion-clean.md` | minimal white, very thin grays |
| 5 | `style-5-glassmorphism.md` | dark gradient, frosted-glass fills |
| 6 | `style-6-claude-official.md` | warm cream `#f8f6f3`, Anthropic's house style |
| 7 | `style-7-openai.md` | pure white, thin gray borders, brand-green accent |

Each file is a flat list of design tokens — colors, fonts, node-box
patterns, arrow-marker definitions, legend layout. **Style is orthogonal
to layout** — same JSON in, different visual identity out.

### Stage 5 — Map categories to shapes and arrow styles

**In:** node `category` (from the JSON) + style tokens.
**Out:** SVG shape choices and arrow stroke colors.

Two lookup tables drive this — both inlined in `SKILL.md`:

**Shape Vocabulary** (`category` → shape kind):

| category | shape |
|---|---|
| `user` | circle head + body curve (avatar) |
| `agent` | rounded rect with double border |
| `llm` | rounded rect with brand accent |
| `api_gateway` | hexagon |
| `service` | rounded rect |
| `memory_long` | cylinder |
| `vector_store` | cylinder with grid lines |
| `memory_short` | rounded rect, dashed border |
| `queue` | horizontal pipe |
| `tool` | gear-rect |
| `external` | dashed rect with cloud icon |
| `decision` | diamond |
| `data` | parallelogram |

**Arrow Semantics** (edge `category` → stroke):

| category | color | stroke | dash |
|---|---|---|---|
| `primary` | blue `#2563eb` | 2px solid | none |
| `control` | orange `#ea580c` | 1.5px solid | none |
| `memory_read` | green `#059669` | 1.5px solid | none |
| `memory_write` | green `#059669` | 1.5px | `5,3` |
| `async` | gray `#6b7280` | 1.5px | `4,2` |
| `loop` | purple `#7c3aed` | 1.5px | curved |

### Stage 6 — Emit the SVG

**In:** layout JSON + style tokens + shape/arrow lookups.
**Out:** `./<derived-name>.svg` on disk.

Claude writes the SVG using the **Python list method** — append every
line to a list, join, write once. That avoids the multi-line-string
truncation bugs that plagued earlier hand-authored attempts. The output
order matters because SVG paints in document order:

```
<defs>           markers, gradients, filters
<rect>           canvas background
<rect>           one per cluster (dashed group container)
<g>              one per node — shape + label, picked by category
<path d="...">   one per edge — d= is the spline string from JSON
<g>              legend (last so it renders on top)
```

For each node: look up the shape recipe by `category`, position it at
`(x, y)` from the JSON, paint with the style's fill/stroke. For each
edge: paste the `spline` string into `<path d="...">`, color by
`category`, attach the matching `<marker>` arrowhead.

### Stage 7 — Validate

**In:** the SVG file.
**Out:** exit 0 (proceed) or exit 1 (fix and retry).

`scripts/validate-svg.sh` runs seven mechanical checks:

1. **XML well-formedness** (`xmllint`)
2. **Tag balance** (every open has a close)
3. **Attribute quoting** (no `fill=#fff` or unquoted values)
4. **Unescaped entities** (`&` / `<` / `>` outside attributes need
   `&amp;` / `&lt;` / `&gt;`)
5. **Marker references resolve** (every `marker-end="url(#…)"` points to
   a defined `<marker>`)
6. **Arrow-component collisions** — parses every `<path marker-end>` and
   tests each segment against every node's bounding box. **This is the
   safety net for the bug class where an arrow runs through an
   unrelated node.** When `dot`'s spline routing produced the geometry,
   this check is structurally redundant; when coordinates were
   hand-laid, it's the only thing protecting against that bug.
7. **`rsvg-convert` parse** — final check that the SVG can actually be
   rasterized.

If any check fails, the skill goes back to Stage 6, fixes, and re-runs.
The validator is the gate — nothing ships on a failing SVG.

### Stage 8 — Rasterize

**In:** the validated SVG.
**Out:** `./<derived-name>.png` on disk, 1920px wide (2× retina).

```
rsvg-convert -w 1920 file.svg -o file.png
```

Pure rendering — no decisions left at this point. The SVG is the source
of truth; the PNG is a derivative.

### Stage 9 — Visual self-review (multimodal only)

**In:** the rendered PNG.
**Out:** maybe an updated SVG (geometry untouched, only composition
nudges).

Claude reads the PNG back through its multimodal vision and looks for
**composition** issues that geometry can't catch — label-on-label
overlap, legend covering content, missing arrow-label background rects,
typography hierarchy unclear. If anything's off, it loops back to
Stage 6 with a targeted fix.

This step is **the only step that requires a multimodal Claude model**
(Opus 4.x, Sonnet 4.x). On non-multimodal models it silently skips —
geometry stays correct (Phase 2 layout guarantees that) but you lose the
polish pass.

### What gets shipped

Final outputs in your working directory:

```
./<derived-name>.svg     ← source of truth, hand-editable
./<derived-name>.png     ← 1920px rasterization for embedding
```

Both files; nothing else. The skill never edits in place, never pushes
images, never modifies anything outside the working directory you
invoked it from.

## What it does NOT do

- Does not edit the diagram in place — every regeneration writes a fresh file.
- Does not push images anywhere — outputs are local files.
- Does not run on non-multimodal Claude models without losing the
  visual-review polish step (the layout-engine guarantees still hold).

## Attribution

This is **v2** of [`yizhiyanhua-ai/fireworks-tech-graph`](https://github.com/yizhiyanhua-ai/fireworks-tech-graph)
(MIT-licensed; license header preserved in `LICENSE`).

**What v1 did:** hand-authored entire diagrams end-to-end, including the
node coordinates and edge routing. The 7-style visual-identity catalog,
the custom shape vocabulary, the icon set — all of that originated in v1
and is preserved here.

**What v2 changes:** drops Graphviz's `dot` between the prompt and the
SVG-authoring step. The node positions and edge splines now come from a
deterministic layout solver (Sugiyama hierarchical layout + spline
routing around node bounding boxes), so diagrams with 10+ nodes don't
lose readability to crossings or arrows piercing unrelated boxes.
Hand-authored coordinates remain available for non-graph layouts
(sequence, timeline, comparison, mind-map, use-case) where a graph
layout solver doesn't apply.

The validator script (`scripts/validate-svg.sh`) is also new in v2 — it
geometrically rejects any SVG where an arrow path crosses a node's
interior, catching the bug class that motivated the v1 → v2 rewrite.
