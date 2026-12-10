#!/usr/bin/env python3
"""Convert recognized Dave 0x40/-5 four-vertex blocks to compact MC3M geometry.

This decoder is format-driven, not tied to a particular vehicle identifier.
It only accepts aligned 64-byte vertex payloads following the observed
0x40/-5/CD header and rejects malformed/non-finite/out-of-range coordinates.
The output contains position-only quads; materials, UVs and hierarchy are
preserved for later decoder stages, not fabricated here.
"""

from __future__ import annotations

import argparse
import math
import struct
from dataclasses import dataclass
from pathlib import Path

BLOCK_HEADER = struct.pack("<II8s", 0x40, 0xFFFFFFFB, b"\xCD" * 8)
MC3M_HEADER = struct.Struct("<4sHHIIII6f")
VERTEX = struct.Struct("<3f")
INDEX = struct.Struct("<6H")
QUAD_META = struct.Struct("<II")
MAX_COORDINATE = 10_000.0
MAX_VERTICES = 1_000_000


@dataclass(frozen=True)
class Quad:
    source_offset: int
    attribute_tag: int
    vertices: tuple[tuple[float, float, float], ...]


def decode_quads(data: bytes) -> list[Quad]:
    """Find complete, self-consistent vertex blocks without guessing past bounds."""
    quads: list[Quad] = []
    search_from = 0
    while True:
        offset = data.find(BLOCK_HEADER, search_from)
        if offset < 0:
            break
        search_from = offset + 16
        if offset & 0xF:
            continue
        end = offset + 16 + 4 * 16
        if end > len(data):
            continue

        vertices = []
        tags = []
        valid = True
        for i in range(4):
            pos = offset + 16 + i * 16
            x, y, z = struct.unpack_from("<3f", data, pos)
            tag = struct.unpack_from("<I", data, pos + 12)[0]
            if not all(math.isfinite(v) and abs(v) <= MAX_COORDINATE for v in (x, y, z)):
                valid = False
                break
            vertices.append((x, y, z))
            tags.append(tag)
        if not valid or len(set(tags)) != 1:
            continue

        # Reject degenerate quads so arbitrary binary blocks aren't emitted as geometry.
        a, b, c, d = vertices
        ab = tuple(b[i] - a[i] for i in range(3))
        ac = tuple(c[i] - a[i] for i in range(3))
        ad = tuple(d[i] - a[i] for i in range(3))
        cross1 = (
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        )
        cross2 = (
            ac[1] * ad[2] - ac[2] * ad[1],
            ac[2] * ad[0] - ac[0] * ad[2],
            ac[0] * ad[1] - ac[1] * ad[0],
        )
        area2 = sum(v * v for v in cross1) + sum(v * v for v in cross2)
        if area2 < 1e-12:
            continue
        quads.append(Quad(offset, tags[0], tuple(vertices)))
    return quads


def encode_mc3m(quads: list[Quad], source_size: int) -> bytes:
    if not quads:
        raise ValueError("no valid vertex blocks found")
    vertex_count = len(quads) * 4
    if vertex_count > MAX_VERTICES or vertex_count > 0xFFFF:
        raise ValueError("output exceeds the current 16-bit index format limit")
    points = [v for quad in quads for v in quad.vertices]
    mins = tuple(min(v[i] for v in points) for i in range(3))
    maxs = tuple(max(v[i] for v in points) for i in range(3))
    header = MC3M_HEADER.pack(
        b"MC3M", 1, MC3M_HEADER.size, vertex_count, len(quads) * 6,
        len(quads), source_size, *(mins + maxs)
    )
    vertices = b"".join(VERTEX.pack(*v) for v in points)
    indices = bytearray()
    metadata = bytearray()
    for q, quad in enumerate(quads):
        base = q * 4
        indices += INDEX.pack(base, base + 1, base + 2, base, base + 2, base + 3)
        metadata += QUAD_META.pack(quad.source_offset, quad.attribute_tag)
    return header + vertices + indices + metadata


def validate_mc3m(data: bytes) -> None:
    if len(data) < MC3M_HEADER.size:
        raise ValueError("MC3M file is shorter than its header")
    magic, version, header_size, vertices, indices, quads, source_size, *_ = (
        MC3M_HEADER.unpack_from(data)
    )
    if magic != b"MC3M" or version != 1 or header_size != MC3M_HEADER.size:
        raise ValueError("unsupported MC3M header")
    if vertices != quads * 4 or indices != quads * 6 or vertices > 0xFFFF:
        raise ValueError("inconsistent MC3M geometry counts")
    expected = header_size + vertices * VERTEX.size + indices * 2 + quads * QUAD_META.size
    if expected != len(data):
        raise ValueError(f"MC3M length mismatch: expected {expected}, got {len(data)}")
    if source_size <= 0:
        raise ValueError("invalid source size metadata")
    for i in range(vertices):
        values = VERTEX.unpack_from(data, header_size + i * VERTEX.size)
        if not all(math.isfinite(v) and abs(v) <= MAX_COORDINATE for v in values):
            raise ValueError(f"invalid vertex {i}")
    index_start = header_size + vertices * VERTEX.size
    for i in range(indices):
        index = struct.unpack_from("<H", data, index_start + i * 2)[0]
        if index >= vertices:
            raise ValueError(f"index {i} is out of range")
    meta_start = index_start + indices * 2
    for i in range(quads):
        offset, _tag = QUAD_META.unpack_from(data, meta_start + i * QUAD_META.size)
        if offset + 80 > source_size:
            raise ValueError(f"source quad offset {i} exceeds source resource")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="opaque Dave mesh/model resource")
    parser.add_argument("output", type=Path, help="new .mc3m output file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    raw = args.input.read_bytes()
    quads = decode_quads(raw)
    converted = encode_mc3m(quads, len(raw))
    validate_mc3m(converted)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as f:
        f.write(converted)
    print(
        f"Converted {len(quads)} quads / {len(quads) * 2} triangles "
        f"from {len(raw):,} source bytes into {len(converted):,} MC3M bytes."
    )
    print("Geometry only: source transforms, UVs, textures, materials and hierarchy are not included.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
