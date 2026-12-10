#!/usr/bin/env python3
"""Summarize repeated records referenced by city PSPPCK sparse tables.

The report is structural only: field pairs and in-file pointer candidates do
not identify classes, meshes, materials, or draw commands.
"""
from __future__ import annotations

import argparse
import collections
import struct
from pathlib import Path

MIN_ADDRESS = 0x08000000
MAX_ADDRESS = 0x10000000
ROOT_COUNT_OFFSET = 0x88
ROOT_TABLE_OFFSET = 0x8C
EXPECTED_SLOTS = 1515
MAX_SLOTS = 4096


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def inspect(path: Path) -> tuple[int, collections.Counter[tuple[int, int, str]]]:
    data = path.read_bytes()
    root = u32(data, 0)
    if not MIN_ADDRESS <= root < MAX_ADDRESS:
        raise ValueError(f"{path}: no observed root pointer in file header")
    bias = root - 0x80
    count = u32(data, ROOT_COUNT_OFFSET)
    table = u32(data, ROOT_TABLE_OFFSET) - bias
    if count > 256 or not 0 <= table <= len(data) - count * 16:
        raise ValueError(f"{path}: root table is out of bounds")
    patterns: collections.Counter[tuple[int, int, str]] = collections.Counter()
    total = 0
    for row_index in range(count):
        start = u32(data, table + row_index * 16 + 4) - bias
        if not 0 <= start < len(data):
            raise ValueError(f"{path}: table row {row_index} points outside the file")
        slots = 0
        while slots < MAX_SLOTS and start + 4 * (slots + 1) <= len(data):
            value = u32(data, start + slots * 4)
            if value != 0 and not bias <= value < bias + len(data):
                break
            if value:
                target = value - bias
                if target + 12 > len(data):
                    raise ValueError(f"{path}: candidate record at {target:#x} is truncated")
                first, second, third = struct.unpack_from("<III", data, target)
                if bias <= third < bias + len(data):
                    target_kind = "in-file"
                elif third == 0:
                    target_kind = "zero"
                else:
                    target_kind = "other"
                patterns[(first, second, target_kind)] += 1
                total += 1
            slots += 1
        if slots != EXPECTED_SLOTS:
            raise ValueError(f"{path}: table {row_index} has {slots} pointer-like slots")
        boundary = start + slots * 4
        marker, size_word, object_address = struct.unpack_from("<III", data, boundary)
        if marker != 0x09175C74 or size_word != 0x80000054:
            raise ValueError(f"{path}: table {row_index} terminator differs from observed marker")
        object_offset = object_address - bias
        if object_offset != boundary + 0x14 or object_offset >= len(data):
            raise ValueError(f"{path}: table {row_index} object offset is inconsistent")
    return total, patterns


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="local city PSPPCK files")
    args = parser.parse_args()
    for path in args.files:
        total, patterns = inspect(path)
        print(f"{path}: nonzero table entries={total}, descriptor-like patterns={len(patterns)}")
        for (first, second, target_kind), occurrences in patterns.most_common():
            print(f"  {first:08x} {second:08x} third={target_kind}: {occurrences}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
