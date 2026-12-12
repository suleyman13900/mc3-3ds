#!/usr/bin/env python3
"""Decode candidate 4-bit indexed texture blocks from a local city PSPPCK.

This is a structural decoder for the 0x091D7008 block pattern observed in
San Diego city packages. It only exports blocks whose header matches the
observed candidate layout (data offset 0x50 or 0x60, 16 RGBA palette entries,
payload size maps to a power-of-two pixel count). Palette byte order, nibble
order, dimensions, and swizzle are not confirmed; outputs are for inspection.
"""
from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path

MIN_ADDRESS = 0x08000000
MAX_ADDRESS = 0x10000000
ROOT_COUNT_OFFSET = 0x88
ROOT_TABLE_OFFSET = 0x8C
EXPECTED_SLOTS = 1515
BLOCK_MARKER = 0x091D7008


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from('<I', data, offset)[0]


def collect_blocks(data: bytes) -> dict[int, int]:
    root = u32(data, 0)
    if not MIN_ADDRESS <= root < MAX_ADDRESS:
        raise ValueError('no observed root pointer in file header')
    bias = root - 0x80
    count = u32(data, ROOT_COUNT_OFFSET)
    table = u32(data, ROOT_TABLE_OFFSET) - bias
    if count > 256 or not 0 <= table <= len(data) - count * 16:
        raise ValueError('root table is out of bounds')
    blocks: dict[int, int] = {}
    for row_index in range(count):
        start = u32(data, table + row_index * 16 + 4) - bias
        if not 0 <= start <= len(data) - EXPECTED_SLOTS * 4:
            raise ValueError(f'table row {row_index} has an out-of-bounds pointer array')
        for slot in range(EXPECTED_SLOTS):
            pointer = u32(data, start + slot * 4)
            if pointer == 0:
                continue
            if not bias <= pointer < bias + len(data):
                raise ValueError(f'table row {row_index} slot {slot} has an invalid pointer')
            descriptor_offset = pointer - bias
            _w0, _w1, target_pointer = struct.unpack_from('<III', data, descriptor_offset)
            if not bias <= target_pointer < bias + len(data):
                continue
            target_offset = target_pointer - bias
            nested_pointer = u32(data, target_offset + 12)
            if not bias <= nested_pointer < bias + len(data):
                continue
            nested_offset = nested_pointer - bias
            block_offset = nested_offset
            if not (u32(data, block_offset) == 0 and u32(data, block_offset + 4) == BLOCK_MARKER):
                block_pointer = u32(data, nested_offset + 12)
                if not bias <= block_pointer < bias + len(data):
                    continue
                block_offset = block_pointer - bias
            if block_offset + 0x70 > len(data):
                continue
            if u32(data, block_offset) != 0 or u32(data, block_offset + 4) != BLOCK_MARKER:
                continue
            size = u32(data, block_offset + 12)
            if size < 0x70 or block_offset + size > len(data):
                continue
            blocks.setdefault(block_offset, size)
    return blocks


def candidate_payload(data: bytes, block_offset: int, size: int) -> tuple[int, int] | None:
    data_offset = u32(data, block_offset + 0x64)
    if data_offset not in (0x50, 0x60):
        return None
    payload_size = size - 0x20 - data_offset
    pixel_count = payload_size * 2
    if payload_size <= 0 or pixel_count & (pixel_count - 1):
        return None
    return data_offset, payload_size


def guess_dims(pixel_count: int) -> tuple[int, int]:
    root = 1
    while (root * root) < pixel_count:
        root <<= 1
    if root * root == pixel_count:
        return root, root
    width = min(256, root)
    while width > 1 and pixel_count % width:
        width >>= 1
    return width, pixel_count // width


def make_png(width: int, height: int, rgba: bytes) -> bytes:
    def chunk(tag: bytes, payload: bytes) -> bytes:
        c = struct.pack('>I', len(payload)) + tag + payload
        return c + struct.pack('>I', zlib.crc32(tag + payload) & 0xFFFFFFFF)

    raw = bytearray()
    row_bytes = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * row_bytes:(y + 1) * row_bytes])
    return (b'\x89PNG\r\n\x1a\n' +
            chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
            chunk(b'IEND', b''))


def decode_linear_4bpp(pix: bytes, palette: list[tuple[int, int, int, int]], width: int, height: int,
                       low_first: bool = True) -> bytes:
    out = bytearray(width * height * 4)
    for i in range(width * height):
        byte = pix[i // 2]
        if i % 2 == 0:
            nib = (byte & 0x0F) if low_first else ((byte >> 4) & 0x0F)
        else:
            nib = ((byte >> 4) & 0x0F) if low_first else (byte & 0x0F)
        out[i * 4:i * 4 + 4] = bytes(palette[nib])
    return bytes(out)


def unswizzle_4bpp(src: bytes, width: int, height: int) -> bytes:
    dst = bytearray(len(src))
    row_bytes = width // 2
    block_w = 16
    block_h = 8
    bx_count = (row_bytes + block_w - 1) // block_w
    by_count = (height + block_h - 1) // block_h
    i = 0
    for by in range(by_count):
        for bx in range(bx_count):
            for row in range(block_h):
                for col in range(block_w):
                    x = bx * block_w + col
                    y = by * block_h + row
                    if y < height and x < row_bytes and i < len(src):
                        dst[y * row_bytes + x] = src[i]
                    i += 1
    return bytes(dst)


def read_palette_rgba(data: bytes, block_offset: int) -> list[tuple[int, int, int, int]]:
    pal = data[block_offset + 0x20:block_offset + 0x60]
    colors = []
    for i in range(16):
        r, g, b, a = pal[i * 4:i * 4 + 4]
        colors.append((r, g, b, a))
    return colors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='local city PSPPCK file')
    parser.add_argument('--out', type=Path, required=True, help='output directory (local)')
    parser.add_argument('--limit', type=int, default=20, help='max textures to export')
    parser.add_argument('--unswizzle', action='store_true', help='also emit unswizzled candidate')
    args = parser.parse_args()

    data = args.file.read_bytes()
    blocks = collect_blocks(data)
    args.out.mkdir(parents=True, exist_ok=True)
    exported = 0
    for off, size in sorted(blocks.items()):
        cand = candidate_payload(data, off, size)
        if cand is None:
            continue
        data_offset, payload_size = cand
        pixel_count = payload_size * 2
        width, height = guess_dims(pixel_count)
        palette = read_palette_rgba(data, off)
        pix = data[off + 0x20 + data_offset:off + size]
        rgba = decode_linear_4bpp(pix, palette, width, height, low_first=True)
        name = f'block_{off:06x}_s{size:x}_o{data_offset:x}_{width}x{height}'
        (args.out / (name + '.png')).write_bytes(make_png(width, height, rgba))
        if args.unswizzle:
            rgba2 = decode_linear_4bpp(unswizzle_4bpp(pix, width, height), palette, width, height, low_first=True)
            (args.out / (name + '_unswizzle.png')).write_bytes(make_png(width, height, rgba2))
        exported += 1
        if exported >= args.limit:
            break
    print(f'blocks={len(blocks)} exported={exported} out={args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
