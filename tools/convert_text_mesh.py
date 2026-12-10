#!/usr/bin/env python3
"""Convert a plain-text MC3 PSP .mesh resource to the local MC3M prototype.

This handles the observed Pos/Nrm/Cpv/Tex0/Adj/Mtl layout. It uses adjacency
records and triangle strips from the original mesh; the prototype MC3M output
preserves positions and per-material tags, while dropping normals, UVs,
vertex colors, textures, and material shader state.
"""

from __future__ import annotations

import argparse
import math
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
from convert_dave_mesh import Quad, encode_mc3m, validate_mc3m  # noqa: E402

ARRAY_RE = re.compile(r"\b([A-Za-z0-9_]+)\s+(\d+)\s*\{")
FLOAT_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def block_at(text: str, opening: int) -> tuple[str, int]:
    if opening < 0 or opening >= len(text) or text[opening] != "{":
        raise ValueError("expected an opening brace")
    depth = 1
    pos = opening + 1
    while pos < len(text) and depth:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    if depth:
        raise ValueError("unterminated block")
    return text[opening + 1:pos - 1], pos


def named_blocks(text: str, wanted: str) -> list[tuple[int, int, str, int]]:
    found = []
    for match in ARRAY_RE.finditer(text):
        if match.group(1) != wanted:
            continue
        body, end = block_at(text, text.find("{", match.start()))
        found.append((int(match.group(2)), match.start(), body, end))
    return found


def immediate_blocks(text: str) -> list[str]:
    result = []
    pos = 0
    while pos < len(text):
        opening = text.find("{", pos)
        if opening < 0:
            break
        body, pos = block_at(text, opening)
        result.append(body)
    return result


def read_float_array(text: str, name: str, width: int) -> list[tuple[float, ...]]:
    blocks = named_blocks(text, name)
    if len(blocks) != 1:
        raise ValueError(f"expected exactly one {name} array")
    declared, _start, body, _end = blocks[0]
    rows = []
    for line in body.splitlines():
        values = FLOAT_RE.findall(line)
        if not values:
            continue
        if len(values) != width:
            raise ValueError(f"{name} row has {len(values)} values, expected {width}")
        row = tuple(float(value) for value in values)
        if not all(math.isfinite(value) for value in row):
            raise ValueError(f"{name} contains a non-finite value")
        rows.append(row)
    if len(rows) != declared:
        raise ValueError(f"{name} declares {declared} rows but contains {len(rows)}")
    return rows


@dataclass(frozen=True)
class Adjunct:
    position: int
    normal: int
    color: int
    uv: int


def read_adjuncts(text: str) -> list[Adjunct]:
    blocks = named_blocks(text, "Adj")
    if len(blocks) != 1:
        raise ValueError("expected exactly one Adj array")
    declared, _start, body, _end = blocks[0]
    values = {"P": [], "N": [], "C0": [], "T0": []}
    for line in body.splitlines():
        match = re.fullmatch(r"\s*(P|N|C0|T0)\s+(\d+)\s*", line)
        if match:
            values[match.group(1)].append(int(match.group(2)))
    if any(len(column) != declared for column in values.values()):
        raise ValueError("Adj columns do not match the declared count")
    return [Adjunct(*row) for row in zip(values["P"], values["N"], values["C0"], values["T0"])]


def decode_strip(indices: list[int], kind: str) -> list[tuple[int, int, int]]:
    if kind not in ("TRISTRIP", "TRISTRIP2"):
        raise ValueError(f"unsupported primitive type {kind}")
    triangles = []
    for i in range(len(indices) - 2):
        a, b, c = indices[i:i + 3]
        if a == b or a == c or b == c:
            continue
        # The source mesh reader documents the alternating winding used by
        # these two primitive labels. Its loop counter is one-based.
        odd = (i % 2) == 0
        if (kind == "TRISTRIP") == odd:
            triangles.append((b, c, a))
        else:
            triangles.append((c, b, a))
    return triangles


def parse_mesh(raw: bytes) -> tuple[list[Quad], dict[str, int]]:
    text = raw.decode("ascii", errors="strict")
    positions = read_float_array(text, "Pos", 3)
    normals = read_float_array(text, "Nrm", 3)
    colors = read_float_array(text, "Cpv", 4)
    uvs = read_float_array(text, "Tex0", 2)
    adjuncts = read_adjuncts(text)
    for i, adj in enumerate(adjuncts):
        if (adj.position >= len(positions) or adj.normal >= len(normals) or
                adj.color >= len(colors) or adj.uv >= len(uvs)):
            raise ValueError(f"Adj row {i} references a missing attribute")

    mats = named_blocks(text, "Mtl")
    if len(mats) != 1:
        raise ValueError("expected exactly one Mtl array")
    declared_mats, _mstart, mat_body, _mend = mats[0]
    material_blocks = immediate_blocks(mat_body)
    if len(material_blocks) != declared_mats:
        raise ValueError(f"Mtl declares {declared_mats} materials but has {len(material_blocks)}")

    quads = []
    triangle_count = 0
    strip_count = 0
    for material_id, material in enumerate(material_blocks):
        prims = named_blocks(material, "Prim")
        if len(prims) != 1:
            raise ValueError(f"material {material_id} is missing its Prim block")
        declared_prims, _pstart, prim_body, _pend = prims[0]
        primitive_blocks = immediate_blocks(prim_body)
        if len(primitive_blocks) != declared_prims:
            raise ValueError(f"material {material_id} Prim count mismatch")
        for primitive in primitive_blocks:
            kind_match = re.search(r"\bType\s+(\S+)", primitive)
            index_match = re.search(r"\bIdx\s+(\d+)\s*\{([^}]*)\}", primitive, re.S)
            if not kind_match or not index_match:
                raise ValueError(f"material {material_id} has an incomplete primitive")
            declared_indices = int(index_match.group(1))
            source_indices = [int(value) for value in re.findall(r"\d+", index_match.group(2))]
            if len(source_indices) != declared_indices:
                raise ValueError("Idx count does not match the index list")
            if any(index >= len(adjuncts) for index in source_indices):
                raise ValueError("primitive references a missing Adj row")
            strip_count += 1
            triangle_list = decode_strip(source_indices, kind_match.group(1))
            triangle_count += len(triangle_list)
            for triangle in triangle_list:
                points = []
                for adjunct_index in triangle:
                    source_position = positions[adjuncts[adjunct_index].position]
                    # The runtime, San Diego graph and vehicle physics all use
                    # Y-up with driving on X/Z. Preserve the source basis here;
                    # the axis swap in a MaxScript import is for 3ds Max's basis.
                    points.append(source_position)
                # MC3M metadata's first word is currently constrained by the
                # DAVE converter validator's 80-byte raw-block convention.
                # Store zero for text meshes and keep the material tag.
                quads.append(Quad(0, material_id, (points[0], points[1], points[2], points[2])))

    return quads, {
        "positions": len(positions), "normals": len(normals),
        "colors": len(colors), "uvs": len(uvs), "adjuncts": len(adjuncts),
        "materials": len(material_blocks), "strips": strip_count,
        "triangles": triangle_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="original plain-text MC3 .mesh file")
    parser.add_argument("output", type=Path, help="new MC3M output; existing files are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    raw = args.input.read_bytes()
    quads, counts = parse_mesh(raw)
    converted = encode_mc3m(quads, len(raw))
    validate_mc3m(converted)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(converted)
    print("Parsed original mesh arrays: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    print(f"Converted {len(quads)} source triangles to {len(converted):,} MC3M bytes.")
    print("Output preserves geometry and material IDs only; UVs, colors, textures, and shader behavior are omitted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
