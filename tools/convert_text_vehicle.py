#!/usr/bin/env python3
"""Assemble the high LOD parts of a text-defined MC3 traffic vehicle."""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

import sys
TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
from convert_text_mesh import parse_mesh  # noqa: E402
from convert_dave_mesh import Quad, encode_mc3m, validate_mc3m  # noqa: E402


def bone_offsets(path: Path) -> dict[int, tuple[float, float, float]]:
    text = path.read_text(encoding="ascii")
    result = {}
    pattern = re.compile(
        r"\bbone(\d+)\s+([^\s{]+)\s*\{\s*offset\s+"
        r"([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)", re.S
    )
    for match in pattern.finditer(text):
        index = int(match.group(1))
        values = tuple(float(match.group(i)) for i in (3, 4, 5))
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"bone {index} has a non-finite offset")
        result[index] = values
    if not result:
        raise ValueError("skeleton has no readable bone offsets")
    return result


def high_lod_parts(path: Path) -> list[tuple[str, int]]:
    text = path.read_text(encoding="ascii")
    match = re.search(r"^\s*high\s+(\d+)\s+(.+)$", text, re.M | re.I)
    if not match:
        raise ValueError("vehicle type has no high LOD list")
    count = int(match.group(1))
    tokens = match.group(2).split()
    if len(tokens) < count * 2:
        raise ValueError("high LOD list is shorter than its part count")
    return [(tokens[i * 2], int(tokens[i * 2 + 1])) for i in range(count)]


def convert(vehicle_dir: Path) -> tuple[bytes, dict[str, int]]:
    type_files = list(vehicle_dir.glob("*.type"))
    skeleton_files = list(vehicle_dir.glob("*.skel"))
    if len(type_files) != 1 or len(skeleton_files) != 1:
        raise ValueError("vehicle directory must contain one .type and one .skel")
    offsets = bone_offsets(skeleton_files[0])
    mesh_by_name = {path.name.casefold(): path for path in vehicle_dir.glob("*.mesh")}
    all_quads = []
    source_bytes = len(type_files[0].read_bytes()) + len(skeleton_files[0].read_bytes())
    part_count = 0
    for part_index, (name, bone) in enumerate(high_lod_parts(type_files[0])):
        if name.casefold() == "shadow.mesh":
            continue
        mesh_path = mesh_by_name.get(name.casefold())
        if mesh_path is None:
            raise ValueError(f"high LOD mesh is missing: {name}")
        if bone not in offsets:
            raise ValueError(f"high LOD references missing skeleton bone {bone}")
        raw = mesh_path.read_bytes()
        source_bytes += len(raw)
        dx, dy, dz = offsets[bone]
        quads, _counts = parse_mesh(raw)
        for quad in quads:
            translated = tuple((x + dx, y + dy, z + dz) for x, y, z in quad.vertices)
            all_quads.append(Quad(0, (part_index << 16) | quad.attribute_tag, translated))
        part_count += 1
    encoded = encode_mc3m(all_quads, source_bytes)
    validate_mc3m(encoded)
    return encoded, {"parts": part_count, "triangles": len(all_quads), "source_bytes": source_bytes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vehicle_dir", type=Path, help="directory containing original .type/.skel/.mesh files")
    parser.add_argument("output", type=Path, help="new MC3M output; existing files are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    encoded, counts = convert(args.vehicle_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(encoded)
    print(f"Assembled high LOD: {counts['parts']} meshes, {counts['triangles']} triangles, {len(encoded):,} MC3M bytes.")
    print("Position geometry and part/material tags only; textures, UVs, colors, normals, animation, and shadow behavior are omitted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
