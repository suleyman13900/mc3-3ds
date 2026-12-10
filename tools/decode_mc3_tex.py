#!/usr/bin/env python3
"""Decode the observed Midnight Club 3 PA8 (.tex type 14) texture variant to PNG.

This deliberately supports only the local PA8 layout verified in taxi assets:
14-byte header, 256 BGRA palette entries, then one 8-bit index per pixel.
"""
from __future__ import annotations
import argparse
import struct
import zlib
from pathlib import Path

HEADER_SIZE = 14
PA8_TYPE = 14
PALETTE_SIZE = 256 * 4
MAX_DIMENSION = 4096

def chunk(kind: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + kind + payload +
            struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF))

def decode(raw: bytes) -> bytes:
    if len(raw) < HEADER_SIZE:
        raise ValueError("texture is shorter than its 14-byte header")
    width, height, tex_type, mip_count, _unknown, f1, f2, f3, f4 = struct.unpack_from("<HHhhH4B", raw)
    if not width or not height or width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ValueError("texture dimensions are invalid or exceed the safety limit")
    if tex_type != PA8_TYPE:
        raise ValueError(f"unsupported texture type {tex_type}; only PA8 (14) is handled")
    if mip_count != 1:
        raise ValueError(f"unsupported mip count {mip_count}; only one level is handled")
    expected = HEADER_SIZE + PALETTE_SIZE + width * height
    if len(raw) != expected:
        raise ValueError(f"PA8 payload length mismatch: expected {expected}, found {len(raw)}")
    palette = raw[HEADER_SIZE:HEADER_SIZE + PALETTE_SIZE]
    indices = raw[HEADER_SIZE + PALETTE_SIZE:]
    rgba = bytearray(width * height * 4)
    for i, index in enumerate(indices):
        blue, green, red, alpha = palette[index * 4:index * 4 + 4]
        rgba[i * 4:i * 4 + 4] = bytes((red, green, blue, alpha))
    rows = b"".join(b"\0" + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; refusing to overwrite")
    png = decode(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(png)
    print(f"Decoded verified PA8 texture to {args.output} ({len(png):,} PNG bytes)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
