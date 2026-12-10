#!/usr/bin/env python3
"""Summarize records and bounded object-to-block chains in city PSPPCK files.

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


def candidate_indexed_payload_size(
    data: bytes, block_offset: int, block_size: int,
) -> int | None:
    """Return a payload byte count matching the observed 16-entry/4-bit layout."""
    if block_size < 0x70 or block_offset < 0 or block_offset + block_size > len(data):
        return None
    data_offset = u32(data, block_offset + 0x64)
    if data_offset not in (0x50, 0x60):
        return None
    payload_size = block_size - 0x20 - data_offset
    pixel_count = payload_size * 2
    if payload_size <= 0 or pixel_count & (pixel_count - 1):
        return None
    return payload_size


def trace_targets(
    path: Path, samples_per_pair: int = 2,
) -> tuple[
    collections.Counter[int], collections.Counter[int], collections.Counter[int],
    int, int, int, int, collections.Counter[int], collections.Counter[int],
    list[dict[str, object]],
]:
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
    nested_headers: collections.Counter[int] = collections.Counter()
    nested_targets: set[int] = set()
    data_blocks: dict[int, int] = {}
    block_owners: set[int] = set()
    descriptor_offsets: set[int] = set()
    samples: list[dict[str, object]] = []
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
            descriptor_offsets.add(descriptor_offset)
            word0, word1, target_pointer = struct.unpack_from("<III", data, descriptor_offset)
            if not bias <= target_pointer < bias + len(data):
                continue
            target_offset = target_pointer - bias
            if target_offset + 16 > len(data):
                raise ValueError(f"{path}: target at {target_offset:#x} is truncated")
            header = u32(data, target_offset)
            headers[header] += 1
            chain = [target_offset]
            sample_block_size = -1
            sample_payload_prefix = ""
            sample_at_0x80 = ""
            nested_pointer = u32(data, target_offset + 12)
            if bias <= nested_pointer < bias + len(data):
                nested_offset = nested_pointer - bias
                if nested_offset + 16 > len(data):
                    raise ValueError(f"{path}: nested target at {nested_offset:#x} is truncated")
                nested_targets.add(nested_offset)
                nested_header = u32(data, nested_offset)
                nested_headers[nested_header] += 1
                chain.append(nested_offset)
                block_offset = nested_offset
                if not (u32(data, block_offset) == 0
                        and u32(data, block_offset + 4) == 0x091D7008):
                    block_pointer = u32(data, nested_offset + 12)
                    if bias <= block_pointer < bias + len(data):
                        block_offset = block_pointer - bias
                        if block_offset + 16 > len(data):
                            raise ValueError(
                                f"{path}: nested block at {block_offset:#x} is truncated"
                            )
                        chain.append(block_offset)
                    else:
                        block_offset = -1
                if (block_offset >= 0 and u32(data, block_offset) == 0
                        and u32(data, block_offset + 4) == 0x091D7008):
                    sample_block_size = u32(data, block_offset + 12)
                    if (sample_block_size < 0x20
                            or block_offset + sample_block_size > len(data)):
                        raise ValueError(
                            f"{path}: observed 0x091d7008 block at {block_offset:#x} "
                            "has an invalid size"
                        )
                    back_pointer = u32(data, block_offset + 8)
                    if not bias <= back_pointer <= bias + len(data) - 4:
                        raise ValueError(
                            f"{path}: 0x091d7008 block at {block_offset:#x} "
                            "has an out-of-bounds back-pointer"
                        )
                    pointer_cell = back_pointer - bias
                    if u32(data, pointer_cell) != bias + block_offset:
                        raise ValueError(
                            f"{path}: 0x091d7008 block at {block_offset:#x} "
                            "does not match its back-pointer cell"
                        )
                    owner_offset = pointer_cell - 12
                    if (owner_offset < 0 or owner_offset + 16 > len(data)
                            or u32(data, owner_offset) != 0x09169F6C
                            or u32(data, owner_offset + 12) != bias + block_offset):
                        raise ValueError(
                            f"{path}: 0x091d7008 block at {block_offset:#x} "
                            "does not resolve to an observed owner record"
                        )
                    prior_size = data_blocks.setdefault(block_offset, sample_block_size)
                    if prior_size != sample_block_size:
                        raise ValueError(
                            f"{path}: block at {block_offset:#x} has inconsistent size words"
                        )
                    block_owners.add(owner_offset)
                    sample_payload_prefix = data[
                        block_offset + 0x20:block_offset + 0x30
                    ].hex()
                    if sample_block_size >= 0x90:
                        sample_at_0x80 = data[
                            block_offset + 0x80:block_offset + 0x90
                        ].hex()
            pair = (word0, word1)
            if sampled_pairs[pair] >= samples_per_pair:
                continue
            sampled_pairs[pair] += 1
            samples.append({
                "word0": word0, "word1": word1, "descriptor": descriptor_offset,
                "target": target_offset, "chain": chain,
                "headers": [u32(data, offset) for offset in chain],
                "block_size": sample_block_size,
                "payload_prefix": sample_payload_prefix,
                "at_0x80": sample_at_0x80,
            })
    block_sizes = collections.Counter(data_blocks.values())
    block_boundary_count = sum(
        1 for offset, size in data_blocks.items() if offset + size in descriptor_offsets
    )
    indexed_payload_pixels: collections.Counter[int] = collections.Counter()
    other_block_sizes: collections.Counter[int] = collections.Counter()
    for offset, size in data_blocks.items():
        payload_size = candidate_indexed_payload_size(data, offset, size)
        if payload_size is not None:
            indexed_payload_pixels[payload_size * 2] += 1
        else:
            other_block_sizes[size] += 1
    return (
        headers, nested_headers, block_sizes, len(nested_targets), len(data_blocks),
        len(block_owners), block_boundary_count, indexed_payload_pixels,
        other_block_sizes, samples,
    )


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
            (headers, nested_headers, block_sizes, nested_count, block_count,
             owner_count, block_boundary_count, indexed_payload_pixels,
             other_block_sizes, samples) = trace_targets(path)
            print("  target first-word counts:",
                  ", ".join(f"{word:08x}={count}" for word, count in headers.most_common()))
            print("  nested first-word counts:",
                  ", ".join(f"{word:08x}={count}" for word, count in nested_headers.most_common()))
            print(f"  unique nested targets={nested_count}, unique 0x091d7008 blocks={block_count}, "
                  f"reciprocal owners={owner_count}, block ends at descriptor={block_boundary_count}; "
                  "block-size words=" +
                  ", ".join(f"{size:#x}={count}" for size, count in block_sizes.most_common()))
            indexed_count = sum(indexed_payload_pixels.values())
            print(f"  16-entry/4-bit-sized payload candidates={indexed_count}; "
                  f"remaining blocks={block_count - indexed_count}; "
                  "candidate pixel counts=" +
                  ", ".join(
                      f"{pixels}={count}"
                      for pixels, count in indexed_payload_pixels.most_common()
                  ))
            print("  unclassified block-size words=" +
                  ", ".join(
                      f"{size:#x}={count}"
                      for size, count in other_block_sizes.most_common()
                  ))
            for sample in samples:
                chain = " -> ".join(
                    f"{header:08x}@{offset:#x}"
                    for header, offset in zip(sample["headers"], sample["chain"])
                )
                block_size = (f" size={sample['block_size']:#x}"
                              if sample["block_size"] >= 0 else "")
                payload = (f" data+0x20={sample['payload_prefix']}"
                           if sample["payload_prefix"] else "")
                at_0x80 = (f" data+0x80={sample['at_0x80']}"
                           if sample["at_0x80"] else "")
                print(f"  {sample['word0']:08x}/{sample['word1']:08x} "
                      f"descriptor=file+0x{sample['descriptor']:x} chain={chain}"
                      f"{block_size}{payload}{at_0x80}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
