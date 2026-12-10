#!/usr/bin/env python3
"""Inspect pointer-like words in local Midnight Club PSPPCK resources.

This is a structural probe only. It does not decode vertex formats or assign
semantics to header words. Candidate bases use observed root-pointer slots for
known signatures; mapped words are range candidates, not proven pointers.
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

MIN_ADDRESS = 0x08000000
MAX_ADDRESS = 0x10000000
PREFIX_START = 0x80
PREFIX_END = 0x100


def inspect(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    if len(data) < PREFIX_END:
        raise ValueError(f"file is shorter than 0x{PREFIX_END:x} bytes")
    magic, word4, word8, payload_size = struct.unpack_from("<4I", data)
    if payload_size != len(data) - PREFIX_START:
        payload_size_matches = False
    else:
        payload_size_matches = True

    # Observed root-pointer slots in the currently examined package families.
    # This is deliberately tied to signatures and reported as a hypothesis.
    root_pointer_offsets = {
        0x0A030680: 0x84,  # vehicle component .mesh.psppck
        0x0A0D1F80: 0x8C,  # full vehicle model .psppck
    }
    if magic in root_pointer_offsets:
        # Known vehicle packages store their root pointer in a family-specific slot.
        base_source = root_pointer_offsets[magic]
        inference = "known vehicle signature slot"
    elif (MIN_ADDRESS <= magic < MAX_ADDRESS
          and word8 == 1 and payload_size_matches):
        # City packages use the first word as an address to their root at +0x80.
        # This is inferred from the repeated header pattern, not a complete schema.
        base_source = 0
        inference = "header root pointer candidate"
    else:
        base_source = PREFIX_START
        inference = "fallback +0x80 pointer candidate"

    root_pointer = struct.unpack_from("<I", data, base_source)[0]
    base = root_pointer - PREFIX_START if MIN_ADDRESS <= root_pointer < MAX_ADDRESS else None
    root_target = root_pointer - base if base is not None else None
    score = 0
    if base is not None:
        score = sum(1 for offset in range(0, len(data) - 3, 4)
                    if base <= struct.unpack_from("<I", data, offset)[0] < base + len(data))

    mapped = []
    if base is not None:
        for offset in range(PREFIX_START, len(data) - 3, 4):
            value = struct.unpack_from("<I", data, offset)[0]
            target = value - base
            if 0 <= target < len(data):
                mapped.append({"word_offset": offset, "value": value, "target_offset": target})

    return {
        "path": str(path),
        "size": len(data),
        "magic": magic,
        "word_4": word4,
        "word_8": word8,
        "payload_size": payload_size,
        "payload_size_matches_file_minus_0x80": payload_size_matches,
        "candidate_base": base,
        "base_inferred_from_word_offset": base_source,
        "base_inference": inference,
        "root_pointer_target": root_target,
        "candidate_base_hit_count": score,
        "mapped_pointer_word_count": len(mapped),
        "mapped_pointers": mapped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="local PSPPCK file(s)")
    parser.add_argument("--json", action="store_true", help="emit complete JSON")
    args = parser.parse_args()
    results = [inspect(path) for path in args.files]
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for result in results:
            print(f"{result['path']}: size={result['size']} magic=0x{result['magic']:08x} "
                  f"word4=0x{result['word_4']:08x} word8=0x{result['word_8']:08x} "
                  f"payload={result['payload_size']} matches={result['payload_size_matches_file_minus_0x80']} "
                  f"base={result['candidate_base']!r} from=+0x{result['base_inferred_from_word_offset']:x} "
                  f"({result['base_inference']}) root={result['root_pointer_target']!r} "
                  f"pointers={result['mapped_pointer_word_count']}")
            for item in result["mapped_pointers"]:
                if item["word_offset"] < 0x400:
                    print(f"  +0x{item['word_offset']:04x} -> file+0x{item['target_offset']:08x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



