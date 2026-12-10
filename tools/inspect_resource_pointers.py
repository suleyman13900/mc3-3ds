#!/usr/bin/env python3
"""List aligned words that resolve into a selected range under a candidate bias.

This is a read-only structural probe. A hit is only a pointer hypothesis; the
tool does not assign meaning to the target or validate a resource schema.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource", type=Path, help="opaque resource file to inspect")
    parser.add_argument("--bias", type=lambda value: int(value, 0), required=True,
                        help="candidate virtual-address bias to subtract")
    parser.add_argument("--start", type=lambda value: int(value, 0), default=0,
                        help="first target file offset to report (default: 0)")
    parser.add_argument("--end", type=lambda value: int(value, 0),
                        help="exclusive target file offset (default: resource size)")
    parser.add_argument("--alignment", type=int, default=4,
                        help="word scan alignment (default: 4)")
    args = parser.parse_args()
    if args.bias < 0 or args.start < 0 or args.alignment < 1:
        parser.error("bias/start must be non-negative and alignment must be positive")

    data = args.resource.read_bytes()
    end = len(data) if args.end is None else args.end
    if end < args.start or end > len(data):
        parser.error("target range must fit within the resource")

    matches = []
    scan_end = len(data) - 3
    for location in range(0, scan_end, args.alignment):
        value = struct.unpack_from("<I", data, location)[0]
        target = value - args.bias
        if args.start <= target < end:
            matches.append((location, value, target))

    print(f"Resource bytes: {len(data):,}; candidate bias: 0x{args.bias:X}")
    print(f"Target file range: 0x{args.start:X}..0x{end:X}; aligned hits: {len(matches)}")
    for location, value, target in matches:
        print(f"source=0x{location:X} value=0x{value:08X} target=0x{target:X}")
    print("Hits are candidate pointers only; target semantics are not inferred.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
