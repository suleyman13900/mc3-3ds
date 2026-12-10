#!/usr/bin/env python3
"""Validate the root-referenced zlib stream in local city PSPPCK files."""
from __future__ import annotations

import argparse
import hashlib
import struct
import zlib
from pathlib import Path

MIN_ADDRESS = 0x08000000
MAX_ADDRESS = 0x10000000
ROOT_POINTER_OFFSET = 0x00
STREAM_POINTER_OFFSET = 0x36C
DESTINATION_OFFSET = 0x370
SIZE_OFFSET = 0x374


def inspect(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    if len(data) < SIZE_OFFSET + 4:
        raise ValueError(f"{path}: too short for the observed root descriptor")
    root_address = struct.unpack_from("<I", data, ROOT_POINTER_OFFSET)[0]
    if not MIN_ADDRESS <= root_address < MAX_ADDRESS:
        raise ValueError(f"{path}: root pointer is outside the observed PSP address range")
    bias = root_address - 0x80
    if root_address - bias != 0x80:
        raise ValueError(f"{path}: root pointer does not resolve to file offset 0x80")
    source_address = struct.unpack_from("<I", data, STREAM_POINTER_OFFSET)[0]
    source_offset = source_address - bias
    destination = struct.unpack_from("<I", data, DESTINATION_OFFSET)[0]
    expected_size = struct.unpack_from("<I", data, SIZE_OFFSET)[0]
    if not 0 <= source_offset < len(data):
        raise ValueError(f"{path}: stream pointer resolves outside the file")
    decoder = zlib.decompressobj()
    try:
        output = decoder.decompress(data[source_offset:])
    except zlib.error as exc:
        raise ValueError(f"{path}: invalid zlib stream at file+0x{source_offset:x}: {exc}") from exc
    if not decoder.eof:
        raise ValueError(f"{path}: zlib stream did not reach its end marker")
    if len(output) != expected_size:
        raise ValueError(f"{path}: descriptor says {expected_size} bytes, zlib produced {len(output)}")
    consumed = len(data[source_offset:]) - len(decoder.unused_data)
    return {
        "path": str(path), "root_address": root_address, "candidate_bias": bias,
        "source_offset": source_offset, "compressed_size": consumed,
        "destination_address": destination, "destination_delta": destination - bias,
        "advertised_size": expected_size, "expanded_size": len(output),
        "expanded_sha256": hashlib.sha256(output).hexdigest(),
        "expanded_prefix": output[:2].hex(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path, help="local city PSPPCK files")
    args = parser.parse_args()
    for path in args.files:
        result = inspect(path)
        print(f"{result['path']}: source=file+0x{result['source_offset']:x}, "
              f"compressed={result['compressed_size']}, destination=0x{result['destination_address']:08x}, "
              f"size={result['advertised_size']} (expanded={result['expanded_size']}), "
              f"prefix={result['expanded_prefix']}, sha256={result['expanded_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
