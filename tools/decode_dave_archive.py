#!/usr/bin/env python3
"""List or selectively extract Rockstar DAVE/Dave archives.

Supports the observed 16-byte entry table, 6-bit delta-compressed Dave names,
and raw-DEFLATE file payloads. Extraction is opt-in and rejects unsafe paths,
out-of-bounds entries, decompression size mismatches, and overwrites.
"""

from __future__ import annotations

import argparse
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

HEADER_SIZE = 0x10
ENTRY_BASE = 0x800
ENTRY_SIZE = 0x10
MAX_ENTRIES = 1_000_000
CHARS = "\x00 #$()-./?0123456789_abcdefghijklmnopqrstuvwxyz~\x7f"


@dataclass(frozen=True)
class Entry:
    index: int
    name: str
    name_offset: int
    data_offset: int
    full_size: int
    stored_size: int


def _read_exact(file, offset: int, size: int, limit: int, what: str) -> bytes:
    if offset < 0 or size < 0 or offset > limit or size > limit - offset:
        raise ValueError(f"{what} range is outside the archive")
    file.seek(offset)
    data = file.read(size)
    if len(data) != size:
        raise ValueError(f"short read for {what}")
    return data


def _decode_compressed_name(file, names_base: int, names_size: int,
                            name_offset: int, previous: str) -> str:
    if name_offset >= names_size:
        raise ValueError("compressed filename offset exceeds filename block")
    pos = names_base + name_offset
    end = names_base + names_size
    bits: list[int] = []
    result = ""

    def refill() -> None:
        nonlocal pos
        if pos > end or 3 > end - pos:
            raise ValueError("compressed filename exceeds filename block")
        file.seek(pos)
        chunk = file.read(3)
        if len(chunk) != 3:
            raise ValueError("short compressed filename")
        pos += 3
        packed = int.from_bytes(chunk, "little")
        bits.extend((packed >> (6 * i)) & 0x3F for i in range(4))

    while True:
        if not bits:
            refill()
        if bits[0] >= 0x38:
            first = bits.pop(0)
            second = bits.pop(0)
            prefix_size = (second - 0x20) * 8 + first - 0x38
            if prefix_size < 0 or prefix_size > len(previous):
                raise ValueError("invalid compressed filename prefix length")
            result = previous[:prefix_size]
        while bits and bits[0] != 0:
            code = bits.pop(0)
            if code >= len(CHARS):
                raise ValueError("invalid compressed filename character")
            result += CHARS[code]
            if len(result) > 1024:
                raise ValueError("compressed filename exceeds 1024 characters")
        if bits and bits[0] == 0:
            return result


def read_entries(path: Path) -> list[Entry]:
    file_size = path.stat().st_size
    with path.open("rb") as file:
        header = _read_exact(file, 0, HEADER_SIZE, file_size, "archive header")
        magic = header[:4]
        if magic not in (b"Dave", b"DAVE"):
            raise ValueError("expected a Dave or DAVE archive")
        count, entry_block_size, names_size = struct.unpack_from("<III", header, 4)
        if count > MAX_ENTRIES:
            raise ValueError(f"unreasonable entry count: {count}")
        table_size = count * ENTRY_SIZE
        if entry_block_size < table_size:
            raise ValueError("entry table size is smaller than the advertised table")
        table_end = ENTRY_BASE + entry_block_size
        names_base = table_end
        if table_end > file_size or names_size > file_size - names_base:
            raise ValueError("entry/name blocks exceed archive bounds")

        entries: list[Entry] = []
        previous = ""
        for index in range(count):
            row = _read_exact(
                file, ENTRY_BASE + index * ENTRY_SIZE, ENTRY_SIZE,
                file_size, f"entry {index}",
            )
            name_offset, data_offset, full_size, stored_size = struct.unpack("<IIII", row)
            if magic == b"DAVE":
                raw_name = bytearray()
                pos = names_base + name_offset
                name_limit = names_base + names_size
                if name_offset >= names_size:
                    raise ValueError(f"entry {index} filename offset exceeds name block")
                while pos < name_limit:
                    byte = _read_exact(file, pos, 1, name_limit, f"entry {index} name")[0]
                    pos += 1
                    if byte == 0:
                        break
                    raw_name.append(byte)
                    if len(raw_name) > 1024:
                        raise ValueError(f"entry {index} filename is too long")
                else:
                    raise ValueError(f"entry {index} filename is unterminated")
                name = raw_name.decode("ascii")
                previous = name
            else:
                name = _decode_compressed_name(
                    file, names_base, names_size, name_offset, previous
                )
                previous = name

            if data_offset > file_size or stored_size > file_size - data_offset:
                raise ValueError(f"entry {index} data range exceeds archive bounds")
            if full_size == 0 and stored_size != 0:
                raise ValueError(f"directory entry {index} has stored payload")
            entries.append(Entry(index, name, name_offset, data_offset, full_size, stored_size))
        return entries


def extract_entry(archive: Path, entry: Entry, output_root: Path) -> Path | None:
    if entry.name.endswith("/"):
        return None
    relative = PurePosixPath(entry.name)
    if relative.is_absolute() or any(part in ("", ".", "..") for part in relative.parts):
        raise ValueError(f"unsafe archive path: {entry.name!r}")
    destination = output_root.joinpath(*relative.parts)
    root_resolved = output_root.resolve()
    dest_resolved = destination.resolve()
    if dest_resolved != root_resolved and root_resolved not in dest_resolved.parents:
        raise ValueError(f"archive path escapes output directory: {entry.name!r}")
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite {destination}")

    with archive.open("rb") as source:
        stored = _read_exact(
            source, entry.data_offset, entry.stored_size,
            archive.stat().st_size, f"entry {entry.index} payload",
        )
    if entry.full_size == entry.stored_size:
        content = stored
    else:
        content = zlib.decompress(stored, -15)
    if len(content) != entry.full_size:
        raise ValueError(
            f"entry {entry.index} size mismatch: expected {entry.full_size}, got {len(content)}"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        output.write(content)
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="local PSP DAVE/Dave archive")
    parser.add_argument("--prefix", action="append", default=[],
                        help="list/extract only this exact path or directory prefix; repeatable")
    parser.add_argument("--extract-to", type=Path,
                        help="opt in to extracting filtered entries into a new/local directory")
    args = parser.parse_args()
    entries = read_entries(args.archive)
    selected = [
        entry for entry in entries
        if not args.prefix or any(entry.name == prefix or entry.name.startswith(prefix.rstrip("/") + "/")
                                  or entry.name.startswith(prefix) for prefix in args.prefix)
    ]
    print(f"Archive entries: {len(entries)}; selected: {len(selected)}")
    if args.extract_to is not None:
        args.extract_to.mkdir(parents=True, exist_ok=True)
        extracted = 0
        for entry in selected:
            destination = extract_entry(args.archive, entry, args.extract_to)
            if destination is not None:
                print(f"extracted {entry.name} ({entry.full_size:,} bytes)")
                extracted += 1
        print(f"Extracted files: {extracted}; output: {args.extract_to}")
    else:
        for entry in selected:
            print(f"{entry.index:05d}\t{entry.full_size:>10,}\t{entry.stored_size:>10,}\t{entry.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
