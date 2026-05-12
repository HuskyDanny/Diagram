# Graphviz spec for the diagram skill

How to write a `dot` graph spec that `scripts/layout.py` can lay out for graph-shaped
diagrams (architecture, flowchart, agent, data-flow, memory, class, state, ER,
network-topology). The spec describes structure only — coordinates come from `dot`,
visual identity comes from the skill's hand-authored SVG step.

## Direction

- `rankdir=TB` — top-down (default for architecture, flowchart, agent).
- `rankdir=LR` — left-right (sequential pipelines, request flows).
- `rankdir=BT` / `RL` — rare; only when the dominant flow is reversed.

## Node attributes

Every node gets a `category` attribute. The skill maps category → Shape Vocabulary
+ Style tokens. Allowed categories:

| category | example | shape (per Style 1) |
|---|---|---|
| `llm` | foundation model (Claude, GPT, Gemini, etc.) | rounded rect with brain/spark |
| `agent` | orchestrator, planner, multi-agent supervisor | hexagon or double-bordered rect |
| `tool` | `search_web`, `run_sql`, `call_api` | gear-rect |
| `vector_store` | Pinecone, Weaviate, Qdrant | cylinder with grid lines |
| `graph_db` | Neo4j | three overlapping circles |
| `memory_short` | session context, working memory | dashed rounded rect |
| `memory_long` | episodic store, long-term memory | solid cylinder |
| `api_gateway` | `POST /chat`, `/v1/messages` | hexagon |
| `service` | application service / microservice | rounded rect |
| `queue` | SQS, Kafka, Pub/Sub | horizontal pipe |
| `external` | OpenAI API, Stripe, third-party | dashed rect with cloud icon |
| `decision` | flowchart branch | diamond |
| `process` | flowchart step | rounded rect |
| `data` | flowchart I/O | parallelogram |
| `user` | end user | stick figure |

`label` should be the human-readable name (defaults to the node id if absent).

## Edge attributes

Every edge gets a `category` attribute. The skill maps category → Arrow Semantics
table.

| category | color | stroke | meaning |
|---|---|---|---|
| `primary` | `#2563eb` blue | 2px solid | main request/response |
| `control` | `#ea580c` orange | 1.5px solid | one system triggering another |
| `memory_read` | `#059669` green | 1.5px solid | retrieval from store |
| `memory_write` | `#059669` green | 1.5px dashed | write/store |
| `async` | `#6b7280` gray | 1.5px dashed | non-blocking event |
| `transform` | `#7c3aed` purple | 1px solid | data transformation |
| `loop` | `#7c3aed` purple | 1.5px curved | iterative reasoning |

## Subgraphs / clusters

Visual grouping uses `subgraph cluster_<name> { label=...; ... }`. The skill renders
each cluster as a dashed-border container rect.

## Worked example: RAG architecture

```dot
digraph rag {
  rankdir=TB;
  user [label="User", category="user"];
  api  [label="POST /chat", category="api_gateway"];
  m1   [label="orchestrator", category="agent"];
  emb  [label="embedder", category="service"];
  vec  [label="VectorDB", category="vector_store"];
  llm  [label="LLM", category="llm"];

  subgraph cluster_data {
    label="Data layer";
    vec;
  }

  user -> api [category="primary"];
  api  -> m1  [category="primary"];
  m1   -> emb [category="transform"];
  emb  -> vec [category="memory_read"];
  vec  -> m1  [category="memory_read"];
  m1   -> llm [category="primary"];
  llm  -> m1  [category="loop"];
  m1   -> api [category="primary"];
  api  -> user [category="primary"];
}
```

## Worked example: agent reasoning loop

```dot
digraph agent_loop {
  rankdir=LR;
  in   [label="Input", category="user"];
  plan [label="Planner", category="agent"];
  llm  [label="Claude", category="llm"];
  tool [label="Tools", category="tool"];
  mem  [label="Working memory", category="memory_short"];
  out  [label="Response", category="data"];

  in -> plan [category="primary"];
  plan -> llm [category="primary"];
  llm -> tool [category="control"];
  tool -> llm [category="primary"];
  llm -> mem [category="memory_write"];
  mem -> llm [category="memory_read"];
  llm -> out [category="primary"];
  llm -> plan [category="loop"];
}
```

## Worked example: ER schema

```dot
digraph er {
  rankdir=LR;
  user [label="User\nid (PK)\nemail", category="process"];
  ord  [label="Order\nid (PK)\nuser_id (FK)", category="process"];
  prod [label="Product\nid (PK)\nsku", category="process"];

  user -> ord [category="primary", label="1..N"];
  prod -> ord [category="primary", label="1..N"];
}
```

## What the skill does with the layout JSON

Reads each node's `x,y,w,h,category` and emits the right shape from Shape Vocabulary
in the right Style N tokens. Reads each edge's `spline` (already a valid SVG path
`d` attribute) and emits a `<path>` styled per category. Reads cluster `x,y,w,h`
and emits a dashed-border container.
