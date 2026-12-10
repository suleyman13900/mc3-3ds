#!/usr/bin/env python3
"""Inspect pointer-like tables in local San Diego city PSPPCK files.

This reports bounded structure only. In-file pointer candidates and repeated
markers are not assigned mesh, material, or draw semantics.
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

MIN_ADDRESS = 0x08000000
MAX_ADDRESS = 0x10000000
ROOT_COUNT_OFFSET = 0x88
ROOT_TABLE_OFFSET = 0x8C
MAX_SLOTS = 4096


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def inspect(path: Path) -> list[dict[str, object]]:
    data = path.read_bytes()
    if len(data) < 0x80:
        raise ValueError(f"{path}: shorter than the package prefix")
    root_address = u32(data, 0)
    if not MIN_ADDRESS <= root_address < MAX_ADDRESS:
        raise ValueError(f"{path}: root pointer outside the observed PSP address range")
    bias = root_address - 0x80
    table_count = u32(data, ROOT_COUNT_OFFSET)
    table_offset = u32(data, ROOT_TABLE_OFFSET) - bias
    if not 0 <= table_offset <= len(data) - table_count * 16:
        raise ValueError(f"{path}: root table does not fit in the file")
    results = []
    for index in range(table_count):
        row_offset = table_offset + index * 16
        row = struct.unpack_from("<4I", data, row_offset)
        start = row[1] - bias
        if not 0 <= start < len(data):
            raise ValueError(f"{path}: row {index} target outside the file")
        slots = 0
        nonzero_targets = 0
        while slots < MAX_SLOTS and start + (slots + 1) * 4 <= len(data):
            value = u32(data, start + slots * 4)
            if value != 0 and not bias <= value < bias + len(data):
                break
            nonzero_targets += value != 0
            slots += 1
        boundary = start + slots * 4
        if boundary + 12 > len(data):
            raise ValueError(f"{path}: row {index} has no bounded table terminator")
        marker, marker_size, object_address = struct.unpack_from("<III", data, boundary)
        object_offset = object_address - bias
        results.append({
            "index": index, "table_offset": start, "slot_count": slots,
            "nonzero_pointer_candidates": nonzero_targets,
            "terminator_offset": boundary, "marker": marker,
            "marker_size_word": marker_size, "object_offset": object_offset,
            "object_after_marker_delta": object_offset - boundary,
        })
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="local city PSPPCK files")
    args = parser.parse_args()
    for path in args.files:
        rows = inspect(path)
        counts = sorted({int(row["slot_count"]) for row in rows})
        markers = sorted({(int(row["marker"]), int(row["marker_size_word"])) for row in rows})
        deltas = sorted({int(row["object_after_marker_delta"]) for row in rows})
        print(f"{path}: root tables={len(rows)}, slot counts={counts}, "
              f"markers={[(hex(a), hex(b)) for a, b in markers]}, "
              f"object pointer deltas={deltas}")
        for row in rows:
            print(f"  table {row['index']:02}: file+0x{row['table_offset']:x}, "
                  f"slots={row['slot_count']}, nonzero candidates={row['nonzero_pointer_candidates']}, "
                  f"object target=file+0x{row['object_offset']:x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
