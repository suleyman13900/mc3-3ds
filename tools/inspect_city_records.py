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
        if not 0 <= start <= len(data) - EXPECTED_SLOTS * 4:
            raise ValueError(f"{path}: table row {row_index} has an out-of-bounds pointer array")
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


def trace_targets(
    path: Path, samples_per_pair: int = 2,
) -> tuple[collections.Counter[int], list[dict[str, int]]]:
    data = path.read_bytes()
    root = u32(data, 0)
    if not MIN_ADDRESS <= root < MAX_ADDRESS:
        raise ValueError(f"{path}: no observed root pointer in file header")
    bias = root - 0x80
    count = u32(data, ROOT_COUNT_OFFSET)
    table = u32(data, ROOT_TABLE_OFFSET) - bias
    if count > 256 or not 0 <= table <= len(data) - count * 16:
        raise ValueError(f"{path}: root table is out of bounds")

    headers: collections.Counter[int] = collections.Counter()
    samples: list[dict[str, int]] = []
    sampled_pairs: collections.Counter[tuple[int, int]] = collections.Counter()
    for row_index in range(count):
        start = u32(data, table + row_index * 16 + 4) - bias
        if not 0 <= start <= len(data) - EXPECTED_SLOTS * 4:
            raise ValueError(f"{path}: table row {row_index} has an out-of-bounds pointer array")
        for slot in range(EXPECTED_SLOTS):
            pointer = u32(data, start + slot * 4)
            if pointer == 0:
                continue
            if not bias <= pointer < bias + len(data):
                raise ValueError(f"{path}: table row {row_index} slot {slot} has an invalid pointer")
            descriptor_offset = pointer - bias
            if descriptor_offset + 12 > len(data):
                raise ValueError(f"{path}: descriptor at {descriptor_offset:#x} is truncated")
            word0, word1, target_pointer = struct.unpack_from("<III", data, descriptor_offset)
            if not bias <= target_pointer < bias + len(data):
                continue
            target_offset = target_pointer - bias
            if target_offset + 16 > len(data):
                raise ValueError(f"{path}: target at {target_offset:#x} is truncated")
            header = u32(data, target_offset)
            headers[header] += 1
            pair = (word0, word1)
            if sampled_pairs[pair] >= samples_per_pair:
                continue
            sampled_pairs[pair] += 1
            pointer_at_0c = u32(data, target_offset + 12)
            samples.append({
                "word0": word0, "word1": word1, "descriptor": descriptor_offset,
                "target": target_offset, "header": header,
                "pointer_at_0c": (
                    pointer_at_0c - bias if bias <= pointer_at_0c < bias + len(data) else -1
                ),
            })
    return headers, samples


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="local city PSPPCK files")
    parser.add_argument("--trace", action="store_true",
                        help="show bounded samples of descriptor-to-target references")
    args = parser.parse_args()
    for path in args.files:
        total, patterns = inspect(path)
        print(f"{path}: nonzero table entries={total}, descriptor-like patterns={len(patterns)}")
        for (first, second, target_kind), occurrences in patterns.most_common():
            print(f"  {first:08x} {second:08x} third={target_kind}: {occurrences}")
        if args.trace:
            headers, samples = trace_targets(path)
            print("  target first-word counts:",
                  ", ".join(f"{word:08x}={count}" for word, count in headers.most_common()))
            for sample in samples:
                pointer_at_0c = (f"file+0x{sample['pointer_at_0c']:x}"
                                 if sample["pointer_at_0c"] >= 0 else "not in file")
                print(f"  {sample['word0']:08x}/{sample['word1']:08x} "
                      f"descriptor=file+0x{sample['descriptor']:x} "
                      f"target=file+0x{sample['target']:x} "
                      f"header={sample['header']:08x} +0x0c={pointer_at_0c}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
