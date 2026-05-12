# Diagram

Technical-diagram generator for Claude Code. When you describe a system, an
agent loop, a flow, or a schema, this plugin renders it as a styled SVG and
PNG using a two-phase pipeline: Graphviz `dot` decides the layout, Claude
hand-authors the visual styling across 7 distinct styles (Flat Icon, Dark
Terminal, Blueprint, Notion Clean, Glassmorphism, Claude Official, OpenAI
Official).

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

## What it does

1. Classifies the diagram type (architecture, flowchart, sequence, agent,
   class, ER, etc. — 14 supported types).
2. For graph-shaped types: writes a Graphviz `dot` spec, runs `layout.py`
   to compute crossing-free node positions and edge splines.
3. Hand-authors the styled SVG using the chosen style's color tokens, the
   Shape Vocabulary, and the Arrow Semantics legend.
4. Validates the SVG via `validate-svg.sh` — XML well-formedness, tag
   balance, attribute-quote correctness, unescaped entities, marker
   references (well-formed and resolved), arrow-component collisions,
   closing tag, and a final `rsvg-convert` parse. Refuses to ship on any
   failure.
5. Rasterizes to PNG via `rsvg-convert -w 1920`.
6. (On multimodal Claude models) loads the PNG back to polish typography
   and label placement before returning.

## What it does NOT do

- Does not edit the diagram in place — every regeneration writes a fresh file.
- Does not push images anywhere — outputs are local files.
- Does not run on non-multimodal Claude models without losing the
  visual-review polish step (the layout-engine guarantees still hold).

## Multimodal caveat

Step 6 above (visual self-review) only works when Claude can read images.
That's true for Opus 4.x and Sonnet 4.x. On non-multimodal models the step
silently skips — geometry stays correct (Phase 2 layout) but you lose the
polish pass.

## Attribution

Hard fork of [`yizhiyanhua-ai/fireworks-tech-graph`](https://github.com/yizhiyanhua-ai/fireworks-tech-graph)
(MIT). The MIT license header is preserved in `LICENSE`.

The original skill hand-authored entire diagrams end-to-end. This fork keeps
the visual-identity authoring (7 styles, custom shapes, icons) and adds
Graphviz-based layout for graph-shaped diagrams to fix crossing/overlap
issues that hand-authoring couldn't reliably solve on diagrams with ≥10
nodes.
