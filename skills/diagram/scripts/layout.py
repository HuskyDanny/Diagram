#!/usr/bin/env python3
"""Wrap `dot -Tjson` and emit clean coordinate JSON for the diagram skill.

Reads a Graphviz DOT spec from stdin (or argv[1] if given). Runs `dot -Tjson0`
to get geometry, then emits a simplified JSON with viewBox, nodes (id/label/
x/y/w/h/category), edges (source/target/spline/category), and clusters
(id/label/x/y/w/h).

Coordinate convention: SVG-style top-left origin, y grows downward. Graphviz
emits bottom-left origin internally; we flip y here.
"""
from __future__ import annotations

import json
import subprocess
import sys
from typing import Any


# Graphviz reports points in 72-dpi units. We want 96-dpi-ish SVG units.
DPI_FACTOR = 96.0 / 72.0


def run_dot(dot_text: str) -> dict[str, Any]:
    proc = subprocess.run(
        ["dot", "-Tjson0"],
        input=dot_text,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def to_units(pts: float) -> float:
    return round(pts * DPI_FACTOR, 2)


def parse_bb(bb: str) -> tuple[float, float, float, float]:
    """Parse a Graphviz bounding-box string 'x0,y0,x1,y1' into floats."""
    x0, y0, x1, y1 = (float(v) for v in bb.split(","))
    return x0, y0, x1, y1


def flip_y(y: float, height: float) -> float:
    """Flip y from Graphviz bottom-left to SVG top-left."""
    return height - y


def extract_viewbox(graph: dict[str, Any]) -> tuple[list[float], float]:
    """Return (viewBox, raw graph height for y-flipping)."""
    bb = graph.get("bb", "0,0,960,600")
    x0, y0, x1, y1 = parse_bb(bb)
    width = x1 - x0
    height = y1 - y0
    return [0.0, 0.0, to_units(width), to_units(height)], height


def is_cluster(obj: dict[str, Any]) -> bool:
    return obj.get("name", "").startswith("cluster_")


def extract_nodes(graph: dict[str, Any], graph_height: float) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for obj in graph.get("objects", []):
        if is_cluster(obj):
            continue
        if "pos" not in obj:
            continue
        cx_pts, cy_pts = (float(v) for v in obj["pos"].split(","))
        # Graphviz width/height are in inches; convert to points (×72).
        w_pts = float(obj.get("width", 1.0)) * 72.0
        h_pts = float(obj.get("height", 0.5)) * 72.0
        cy_flipped = flip_y(cy_pts, graph_height)
        x_top_left = to_units(cx_pts - w_pts / 2)
        y_top_left = to_units(cy_flipped - h_pts / 2)
        nodes.append({
            "id": obj["name"],
            "label": obj.get("label", obj["name"]),
            "x": x_top_left,
            "y": y_top_left,
            "w": to_units(w_pts),
            "h": to_units(h_pts),
            "category": obj.get("category", ""),
        })
    return nodes


def extract_clusters(graph: dict[str, Any], graph_height: float) -> list[dict[str, Any]]:
    clusters: list[dict[str, Any]] = []
    for obj in graph.get("objects", []):
        if not is_cluster(obj):
            continue
        if "bb" not in obj:
            continue
        x0, y0, x1, y1 = parse_bb(obj["bb"])
        # Flip y for SVG: top in SVG is the larger graphviz-y.
        top = flip_y(y1, graph_height)
        bottom = flip_y(y0, graph_height)
        clusters.append({
            "id": obj["name"],
            "label": obj.get("label", obj["name"].removeprefix("cluster_")),
            "x": to_units(x0),
            "y": to_units(top),
            "w": to_units(x1 - x0),
            "h": to_units(bottom - top),
        })
    return clusters


def extract_edges(graph: dict[str, Any], graph_height: float) -> list[dict[str, Any]]:
    """Build node-id index from graph objects (by _gvid), then walk edges."""
    name_by_gvid: dict[int, str] = {}
    for obj in graph.get("objects", []):
        gvid = obj.get("_gvid")
        if gvid is None:
            continue
        name_by_gvid[gvid] = obj.get("name", str(gvid))

    edges: list[dict[str, Any]] = []
    for edge in graph.get("edges", []):
        tail = name_by_gvid.get(edge.get("tail"), "")
        head = name_by_gvid.get(edge.get("head"), "")
        spline = convert_spline(edge.get("pos", ""), graph_height)
        edges.append({
            "source": tail,
            "target": head,
            "spline": spline,
            "category": edge.get("category", ""),
        })
    return edges


def convert_spline(pos: str, graph_height: float) -> str:
    """Convert a Graphviz edge `pos` string into an SVG path 'd' attribute.

    Graphviz pos format: optional 'e,x,y ' end marker, optional 's,x,y ' start
    marker, then a sequence of x,y control points. We emit a cubic Bezier
    chain: M start, C cp1 cp2 end, C cp3 cp4 end, ...
    """
    if not pos:
        return ""
    tokens = pos.split()
    end_pt: tuple[float, float] | None = None
    points: list[tuple[float, float]] = []
    for tok in tokens:
        if tok.startswith("e,"):
            x, y = (float(v) for v in tok[2:].split(","))
            end_pt = (to_units(x), to_units(flip_y(y, graph_height)))
        elif tok.startswith("s,"):
            continue  # ignore start marker
        else:
            x, y = (float(v) for v in tok.split(","))
            points.append((to_units(x), to_units(flip_y(y, graph_height))))

    if not points:
        return ""
    parts = [f"M{points[0][0]},{points[0][1]}"]
    i = 1
    while i + 2 < len(points):
        cp1, cp2, p = points[i], points[i + 1], points[i + 2]
        parts.append(f"C{cp1[0]},{cp1[1]} {cp2[0]},{cp2[1]} {p[0]},{p[1]}")
        i += 3
    if end_pt is not None:
        parts.append(f"L{end_pt[0]},{end_pt[1]}")
    return " ".join(parts)


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] not in {"-", ""}:
        with open(sys.argv[1]) as fh:
            dot_text = fh.read()
    else:
        dot_text = sys.stdin.read()
    raw = run_dot(dot_text)
    viewbox, height = extract_viewbox(raw)
    out = {
        "viewBox": viewbox,
        "nodes": extract_nodes(raw, height),
        "edges": extract_edges(raw, height),
        "clusters": extract_clusters(raw, height),
    }
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
