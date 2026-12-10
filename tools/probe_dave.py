#!/usr/bin/env python3
"""Read-only probe for the unknown Dave asset archive; extracts nothing."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="user-owned pspasset.dat")
    parser.add_argument(
        "--base-offset", type=lambda x: int(x, 0), default=0,
        help="physical file offset of a nested Dave container",
    )
    parser.add_argument(
        "--archive-size", type=lambda x: int(x, 0),
        help="nested container size (defaults to all bytes from base offset to EOF)",
    )
    parser.add_argument(
        "--record-offset", type=lambda x: int(x, 0), default=0x800,
        help="candidate record-table offset (default: 0x800)",
    )
    parser.add_argument(
        "--record-size", type=lambda x: int(x, 0), default=16,
        help="candidate record size (default: 16)",
    )
    parser.add_argument("--count", type=int, default=16, help="records to display")
    parser.add_argument(
        "--scan-count", type=int, default=0,
        help="scan this many candidate records for bounds only; prints aggregate results",
    )
    args = parser.parse_args()
    if (
        args.base_offset < 0 or args.record_offset < 0 or args.record_size < 16
        or args.count < 1 or args.scan_count < 0
    ):
        parser.error("invalid record offset/size/count")

    file_size = args.archive.stat().st_size
    archive_size = args.archive_size or file_size - args.base_offset
    if (
        archive_size <= 0 or args.base_offset + archive_size > file_size
        or args.base_offset + 16 > file_size
    ):
        parser.error("container base/size is outside the input file")
    with args.archive.open("rb") as f:
        f.seek(args.base_offset)
        header = f.read(min(0x1000, archive_size))
        if len(header) < 16:
            raise ValueError("archive is shorter than its observed header")
        print(f"Input bytes: {file_size:,}; container base=0x{args.base_offset:X}; size={archive_size:,}")
        print(f"Header bytes: {header[:16].hex(' ')}")
        if header[:4] != b"Dave":
            raise ValueError("expected observed Dave signature")
        fields = struct.unpack_from("<III", header, 4)
        print(
            "Uninterpreted little-endian header fields: "
            + ", ".join(f"0x{x:08X} ({x:,})" for x in fields)
        )
        first_nonzero = next((i for i, b in enumerate(header[16:], 16) if b), None)
        print(
            "First nonzero byte after the 16-byte header: "
            + (f"0x{first_nonzero:X}" if first_nonzero is not None else "not in first 0x1000 bytes")
        )
        if args.record_offset + args.record_size > archive_size:
            raise ValueError("candidate record location is outside the archive")
        f.seek(args.base_offset + args.record_offset)
        print(
            f"\nCandidate records at 0x{args.record_offset:X} "
            f"(record layout is an unverified hypothesis):"
        )
        valid_second = 0
        valid_second_size = 0
        for i in range(args.count):
            relative_pos = args.record_offset + i * args.record_size
            pos = args.base_offset + relative_pos
            if relative_pos + args.record_size > archive_size:
                print("Reached end of archive.")
                break
            raw = f.read(args.record_size)
            if len(raw) != args.record_size:
                print("Short read; stopping.")
                break
            words = struct.unpack_from("<IIII", raw)
            field2_in_bounds = words[1] < archive_size
            field2_size_in_bounds = field2_in_bounds and words[2] <= archive_size - words[1]
            valid_second += field2_in_bounds
            valid_second_size += field2_size_in_bounds
            print(
                f"  [{i:04}] at relative 0x{relative_pos:X}: "
                + " ".join(f"{word:08X}" for word in words)
                + f"  field2_in_file={field2_in_bounds} "
                + f"field2+field3_in_file={field2_size_in_bounds}"
            )
            if field2_in_bounds:
                current = f.tell()
                f.seek(args.base_offset + words[1])
                sample = f.read(16)
                f.seek(current)
                print(f"         bytes@field2: {sample.hex(' ')}")
        print(
            f"\nBounds only for this sample: field2 in file {valid_second}/{args.count}; "
            f"field2+field3 in file {valid_second_size}/{args.count}."
        )
        if args.scan_count:
            if args.record_offset + args.scan_count * args.record_size > archive_size:
                raise ValueError("requested candidate table scan exceeds archive bounds")
            f.seek(args.base_offset + args.record_offset)
            scanned = 0
            offset_in_file = 0
            range_in_file = 0
            invalid_ranges = []
            for i in range(args.scan_count):
                raw = f.read(args.record_size)
                if len(raw) != args.record_size:
                    break
                first, offset, length, _fourth = struct.unpack_from("<IIII", raw)
                scanned += 1
                offset_in_file += offset < archive_size
                range_in_file += offset < archive_size and length <= archive_size - offset
                if offset >= archive_size or length > archive_size - offset:
                    invalid_ranges.append((i, first, offset, length, _fourth))
            print(
                f"Candidate table scan: {scanned} records; field2 in file "
                f"{offset_in_file}/{scanned}; field2+field3 in file "
                f"{range_in_file}/{scanned}; table range "
                f"relative 0x{args.record_offset:X}.."
                f"0x{args.record_offset + scanned * args.record_size:X}."
            )
            for i, first, offset, length, fourth in invalid_ranges[:20]:
                print(
                    f"  bounds exception [{i}]: "
                    f"{first:08X} {offset:08X} {length:08X} {fourth:08X}"
                )
        print("These checks do not prove field meanings, record count, compression, or validity.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
