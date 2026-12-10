#!/usr/bin/env python3
"""Read and validate the plain-text arrays in a Midnight Club city .graph file."""
from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

ARRAY_RE = re.compile(r"^\s*(\w+Array)\s+(\d+)\s*$", re.M)
CONNECTION_RE = re.compile(
    r"Connection\s+(\d+)\s*\{\s*Vertex1\s+(\d+)\s+Vertex2\s+(\d+)\s+GraphNode\s+(\d+)\s*\}",
    re.S,
)
FLOAT3_RE = re.compile(
    r"^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
    r"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
    r"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$"
)
FLOAT4_RE = re.compile(
    r"^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
    r"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
    r"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
    r"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$"
)


def array_body(text: str, name: str) -> tuple[int, str]:
    match = re.search(rf"^\s*{re.escape(name)}\s+(\d+)\s*\{{", text, re.M)
    if not match:
        raise ValueError(f"missing {name}")
    declared = int(match.group(1))
    open_brace = text.find("{", match.start())
    depth = 0
    for pos in range(open_brace, len(text)):
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
            if depth == 0:
                return declared, text[open_brace + 1:pos]
    raise ValueError(f"unclosed {name} block")


def inspect(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="ascii", errors="strict")
    declared_vertices, vertex_body = array_body(text, "VertexArray")
    vertices = []
    for line in vertex_body.splitlines():
        match = FLOAT3_RE.match(line)
        if match:
            vertices.append(tuple(float(v) for v in match.groups()))
    declared_connections, connection_body = array_body(text, "ConnectionArray")
    connections = [tuple(map(int, match.groups())) for match in CONNECTION_RE.finditer(connection_body)]
    declared_nodes, _ = array_body(text, "GraphNodeArray")
    declared_normals, normal_body = array_body(text, "NormalArray")
    normals = [tuple(float(v) for v in match.groups())
               for line in normal_body.splitlines()
               if (match := FLOAT4_RE.match(line))]
    declared_userdata, _ = array_body(text, "NodeUserDataArray")

    dangling_vertices = [(cid, a, b) for cid, a, b, _ in connections
                         if a >= len(vertices) or b >= len(vertices)]
    bad_nodes = [(cid, node) for cid, _, _, node in connections if node >= declared_nodes]
    if not vertices:
        raise ValueError("no vertex triples parsed")
    mins = [min(v[axis] for v in vertices) for axis in range(3)]
    maxs = [max(v[axis] for v in vertices) for axis in range(3)]
    return {
        "path": str(path),
        "vertices_declared": declared_vertices,
        "vertices_parsed": len(vertices),
        "connections_declared": declared_connections,
        "connections_parsed": len(connections),
        "graph_nodes_declared": declared_nodes,
        "normals_declared": declared_normals,
        "normals_parsed": len(normals),
        "node_userdata_declared": declared_userdata,
        "dangling_vertex_references": dangling_vertices[:20],
        "bad_graphnode_references": bad_nodes[:20],
        "connection_graphnode_max": max((item[3] for item in connections), default=-1),
        "vertex_bounds": {"min": mins, "max": maxs},
        "distinct_connection_edges": len({(min(a, b), max(a, b)) for _, a, b, _ in connections}),
        "distinct_graph_nodes_referenced": len({node for _, _, _, node in connections}),
        "finite_vertices": all(math.isfinite(value) for vertex in vertices for value in vertex),
        "finite_normals": all(math.isfinite(value) for normal in normals for value in normal),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path, help="local city .graph file")
    args = parser.parse_args()
    result = inspect(args.graph)
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
