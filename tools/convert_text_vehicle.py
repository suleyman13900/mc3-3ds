#!/usr/bin/env python3
"""Assemble a textured MC3M v2 taxi from its text meshes and type file."""

from __future__ import annotations

import argparse
import math
import re
import struct
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
from convert_text_mesh import block_at, parse_mesh_with_attributes  # noqa: E402

MC3M_HEADER = struct.Struct("<4sHHIIII6fIII")
MC3M_VERTEX = struct.Struct("<3f2f4f")
MC3M_BATCH = struct.Struct("<3I")
TEXTURE_NAMES = (
    "va_taxi_s.tex",
    "va_whl_truck_chrm.tex",
    "va_undercar_1.tex",
)
TEXTURE_IDS = {name.casefold(): index for index, name in enumerate(TEXTURE_NAMES)}
MAX_VERTICES = 65532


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


def shader_textures(path: Path) -> list[str]:
    text = path.read_text(encoding="ascii")
    match = re.search(r"\bShaders\s+(\d+)\s*\{", text)
    if not match:
        raise ValueError("vehicle type has no shader table")
    expected = int(match.group(1))
    body, _end = block_at(text, text.find("{", match.start()))
    result = []
    for line in body.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[0].endswith(".shadert"):
            result.append(fields[2])
    if len(result) != expected:
        raise ValueError(f"shader table declares {expected} entries but has {len(result)}")
    return result


def texture_id_for_material(name: str, shaders: list[str]) -> int:
    match = re.fullmatch(r"#(\d+)", name)
    if not match:
        raise ValueError(f"unrecognized taxi mesh material name {name!r}")
    shader_id = int(match.group(1))
    if shader_id >= len(shaders):
        raise ValueError(f"taxi mesh references missing shader {name}")
    texture_name = Path(shaders[shader_id]).name.casefold()
    if texture_name not in TEXTURE_IDS:
        raise ValueError(f"unsupported taxi mesh shader texture: {texture_name}")
    return TEXTURE_IDS[texture_name]


def encode_textured_mc3m(
    triangles: list[tuple[int, tuple, tuple, tuple]],
    source_size: int,
) -> bytes:
    if source_size <= 0 or source_size > 0xFFFFFFFF:
        raise ValueError("invalid original source size")
    grouped = {texture_id: [] for texture_id in range(len(TEXTURE_NAMES))}
    for triangle in triangles:
        texture_id = triangle[0]
        if texture_id not in grouped:
            raise ValueError(f"invalid texture id {texture_id}")
        grouped[texture_id].append(triangle)

    vertices = []
    batches = []
    bounds = [[math.inf, math.inf, math.inf], [-math.inf, -math.inf, -math.inf]]
    for texture_id, group in grouped.items():
        if not group:
            continue
        first_index = len(vertices)
        for _texture_id, positions, uvs, colors in group:
            for position, uv, color in zip(positions, uvs, colors):
                if len(position) != 3 or len(uv) != 2 or len(color) != 4:
                    raise ValueError("invalid source vertex attribute width")
                values = (*position, *uv, *color)
                if not all(math.isfinite(value) for value in values):
                    raise ValueError("source mesh contains non-finite vertex data")
                vertices.append(values)
                for axis in range(3):
                    bounds[0][axis] = min(bounds[0][axis], position[axis])
                    bounds[1][axis] = max(bounds[1][axis], position[axis])
        batches.append((texture_id, first_index, len(vertices) - first_index))

    if not vertices or len(vertices) > MAX_VERTICES or len(vertices) % 3:
        raise ValueError("taxi vertex count is invalid or exceeds MC3M limits")
    if not all(math.isfinite(value) for bound in bounds for value in bound):
        raise ValueError("taxi bounds are invalid")

    header = MC3M_HEADER.pack(
        b"MC3M", 2, MC3M_HEADER.size,
        len(vertices), len(vertices), len(vertices) // 3, source_size,
        *bounds[0], *bounds[1],
        len(TEXTURE_NAMES), len(batches), 0,
    )
    vertex_data = b"".join(MC3M_VERTEX.pack(*vertex) for vertex in vertices)
    index_data = b"".join(struct.pack("<H", index) for index in range(len(vertices)))
    batch_data = b"".join(MC3M_BATCH.pack(*batch) for batch in batches)
    encoded = header + vertex_data + index_data + batch_data
    validate_textured_mc3m(encoded)
    return encoded


def validate_textured_mc3m(data: bytes) -> dict[str, int]:
    if len(data) < MC3M_HEADER.size:
        raise ValueError("MC3M v2 is shorter than its header")
    fields = MC3M_HEADER.unpack_from(data)
    magic, version, header_size = fields[:3]
    vertex_count, index_count, triangle_count, source_size = fields[3:7]
    bounds = fields[7:13]
    texture_count, batch_count, flags = fields[13:16]
    if magic != b"MC3M" or version != 2 or header_size != MC3M_HEADER.size:
        raise ValueError("unsupported MC3M v2 header")
    if (not source_size or flags != 0 or texture_count != len(TEXTURE_NAMES) or
            not batch_count or batch_count > texture_count or
            not vertex_count or vertex_count > MAX_VERTICES or
            vertex_count != index_count or index_count != triangle_count * 3):
        raise ValueError("invalid MC3M v2 geometry counts")
    if not all(math.isfinite(value) for value in bounds):
        raise ValueError("MC3M v2 bounds are non-finite")
    if any(bounds[i] > bounds[i + 3] for i in range(3)):
        raise ValueError("MC3M v2 bounds are reversed")
    vertex_offset = MC3M_HEADER.size
    index_offset = vertex_offset + vertex_count * MC3M_VERTEX.size
    batch_offset = index_offset + index_count * 2
    expected_size = batch_offset + batch_count * MC3M_BATCH.size
    if expected_size != len(data):
        raise ValueError("MC3M v2 section lengths do not match file")

    for index in range(vertex_count):
        values = MC3M_VERTEX.unpack_from(data, vertex_offset + index * MC3M_VERTEX.size)
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"MC3M v2 vertex {index} is non-finite")
    for index in range(index_count):
        vertex_index = struct.unpack_from("<H", data, index_offset + index * 2)[0]
        if vertex_index >= vertex_count:
            raise ValueError(f"MC3M v2 index {index} exceeds the vertex buffer")

    expected_first = 0
    seen_texture_ids = set()
    for index in range(batch_count):
        texture_id, first_index, count = MC3M_BATCH.unpack_from(
            data, batch_offset + index * MC3M_BATCH.size
        )
        if (texture_id >= texture_count or texture_id in seen_texture_ids or
                first_index != expected_first or not count or count % 3 or
                count > index_count - first_index):
            raise ValueError(f"MC3M v2 batch {index} is invalid")
        seen_texture_ids.add(texture_id)
        expected_first += count
    if expected_first != index_count:
        raise ValueError("MC3M v2 batches do not cover the index buffer")
    return {
        "vertices": vertex_count, "triangles": triangle_count,
        "textures": texture_count, "batches": batch_count,
    }


def convert(vehicle_dir: Path) -> tuple[bytes, dict[str, int]]:
    type_files = list(vehicle_dir.glob("*.type"))
    skeleton_files = list(vehicle_dir.glob("*.skel"))
    if len(type_files) != 1 or len(skeleton_files) != 1:
        raise ValueError("vehicle directory must contain one .type and one .skel")
    shaders = shader_textures(type_files[0])
    offsets = bone_offsets(skeleton_files[0])
    mesh_by_name = {path.name.casefold(): path for path in vehicle_dir.glob("*.mesh")}
    triangles = []
    source_bytes = len(type_files[0].read_bytes()) + len(skeleton_files[0].read_bytes())
    part_count = 0
    for name, bone in high_lod_parts(type_files[0]):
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
        mesh_triangles, _counts = parse_mesh_with_attributes(raw)
        for triangle in mesh_triangles:
            texture_id = texture_id_for_material(triangle.material_name, shaders)
            translated = tuple(
                (x + dx, y + dy, z + dz)
                for x, y, z in triangle.positions
            )
            triangles.append((
                texture_id, translated, triangle.uvs, triangle.colors,
            ))
        part_count += 1
    encoded = encode_textured_mc3m(triangles, source_bytes)
    counts = validate_textured_mc3m(encoded)
    return encoded, {
        "parts": part_count, "triangles": counts["triangles"],
        "vertices": counts["vertices"], "batches": counts["batches"],
        "source_bytes": source_bytes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vehicle_dir", type=Path, help="directory containing original .type/.skel/.mesh files")
    parser.add_argument("output", type=Path, help="new textured MC3M v2 output; existing files are refused")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    encoded, counts = convert(args.vehicle_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(encoded)
    print(
        f"Assembled textured high LOD: {counts['parts']} meshes, "
        f"{counts['triangles']} triangles, {counts['batches']} material batches, "
        f"{len(encoded):,} MC3M v2 bytes."
    )
    print("Preserves positions, UVs and vertex colors; maps the .type shader table to three local PA8 textures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
