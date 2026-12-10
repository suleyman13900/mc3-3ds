#!/usr/bin/env python3
"""Convert Midnight Club 3 city graph polygons into the native MC3M scene format.

This exports polygon positions and a coarse node-type tag only. It does not
supply city textures, building meshes, traffic, collisions, or race logic.
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from convert_dave_mesh import Quad, encode_mc3m, validate_mc3m  # noqa: E402

TYPE_TAG = {"sidewalk": 1, "corner": 2, "alcove": 3, "wall": 4}
FLOAT_LINE = re.compile(rb"^\s*(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
                        rb"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s+"
                        rb"(-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$")


def block_at(data: bytes, brace: int) -> tuple[bytes, int]:
    depth = 0
    for pos in range(brace, len(data)):
        if data[pos] == 123:
            depth += 1
        elif data[pos] == 125:
            depth -= 1
            if depth == 0:
                return data[brace + 1:pos], pos + 1
    raise ValueError("unclosed block")


def find_array(data: bytes, name: bytes) -> tuple[int, bytes, int]:
    pattern = re.compile(rb"^\s*" + re.escape(name) + rb"\s+(\d+)\s*\{", re.M)
    match = pattern.search(data)
    if not match:
        raise ValueError(f"missing {name.decode('ascii')}")
    declared = int(match.group(1))
    brace = data.find(b"{", match.start())
    body, _ = block_at(data, brace)
    return declared, body, brace + 1


def read_vertices(data: bytes) -> list[tuple[float, float, float]]:
    declared, body, _ = find_array(data, b"VertexArray")
    vertices = []
    for line in body.splitlines():
        match = FLOAT_LINE.match(line)
        if match:
            values = tuple(float(part) for part in match.groups())
            if not all(abs(v) <= 100_000 for v in values):
                raise ValueError("vertex coordinate exceeds sanity bound")
            vertices.append(values)
    if len(vertices) != declared:
        raise ValueError(f"VertexArray declares {declared}, parsed {len(vertices)}")
    return vertices


def parse_nodes(data: bytes, vertices: list[tuple[float, float, float]]) -> tuple[list[Quad], Counter[str], int]:
    declared, body, body_start = find_array(data, b"GraphNodeArray")
    node_re = re.compile(rb"GraphNode\s+(\d+)\s*\{")
    type_counts: Counter[str] = Counter()
    quads: list[Quad] = []
    seen_nodes = 0
    search = 0
    while True:
        match = node_re.search(body, search)
        if not match:
            break
        node_id = int(match.group(1))
        brace = body.find(b"{", match.start())
        node, search = block_at(body, brace)
        seen_nodes += 1

        vm = re.search(rb"Vertices\s+(\d+)\s*\{([^}]*)\}", node, re.S)
        nm = re.search(rb"Normal\s+(\d+)", node)
        tm = re.search(rb"Type\s+(\S+)", node)
        if not vm or not nm or not tm:
            raise ValueError(f"GraphNode {node_id} is missing required fields")
        count = int(vm.group(1))
        ids = [int(value) for value in re.findall(rb"\d+", vm.group(2))]
        if len(ids) != count or not 3 <= count <= 5:
            raise ValueError(f"GraphNode {node_id} has unsupported vertex list")
        if any(index >= len(vertices) for index in ids):
            raise ValueError(f"GraphNode {node_id} references a missing vertex")
        kind = tm.group(1).decode("ascii")
        type_counts[kind] += 1
        if kind not in TYPE_TAG:
            raise ValueError(f"unknown graph node type: {kind}")

        # Locate the node's source byte offset for traceable MC3M metadata.
        node_offset = body_start + match.start()
        if data[node_offset:node_offset + len(match.group())].startswith(b"GraphNode") is False:
            raise ValueError(f"could not locate source offset for GraphNode {node_id}")
        points = [vertices[index] for index in ids]
        for tri in range(1, count - 1):
            a, b, c = points[0], points[tri], points[tri + 1]
            # MC3M stores two triangles per quad; duplicate the last point so
            # the unused second triangle is degenerate for triangular pieces.
            quads.append(Quad(node_offset, TYPE_TAG[kind], (a, b, c, c)))
    if seen_nodes != declared:
        raise ValueError(f"GraphNodeArray declares {declared}, parsed {seen_nodes}")
    return quads, type_counts, seen_nodes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path, help="local original city .graph file")
    parser.add_argument("output", type=Path, help="new MC3M output; existing files are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    raw = args.graph.read_bytes()
    vertices = read_vertices(raw)
    quads, type_counts, node_count = parse_nodes(raw, vertices)
    encoded = encode_mc3m(quads, len(raw))
    validate_mc3m(encoded)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(encoded)
    print(f"Parsed {len(vertices)} vertices and {node_count} graph nodes: {dict(type_counts)}")
    print(f"Exported {len(quads)} source triangles as {len(quads)} degenerate MC3M quad records ({len(encoded):,} bytes).")
    print("Position geometry only; node types are preserved in metadata tags. Textures, buildings, collision and traffic are not included.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
