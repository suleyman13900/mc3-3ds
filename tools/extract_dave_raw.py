#!/usr/bin/env python3
"""Extract only bounds-checked, equal-size records from a Dave subcontainer."""

from __future__ import annotations

import argparse
import csv
import struct
from pathlib import Path

HEADER_SIZE = 16
RECORD_SIZE = 16
MAX_RECORDS = 1_000_000


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="user-owned pspasset.dat")
    parser.add_argument("--base-offset", type=lambda x: int(x, 0), required=True)
    parser.add_argument("--container-size", type=lambda x: int(x, 0), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    file_size = args.archive.stat().st_size
    if (
        args.base_offset < 0
        or args.container_size < HEADER_SIZE
        or args.base_offset + args.container_size > file_size
    ):
        parser.error("container bounds exceed the input file")
    if args.output_dir.exists():
        parser.error("output directory already exists; refusing to overwrite it")

    with args.archive.open("rb") as source:
        source.seek(args.base_offset)
        header = source.read(HEADER_SIZE)
        if len(header) != HEADER_SIZE or header[:4] != b"Dave":
            raise ValueError("the supplied offset does not contain a Dave header")
        count, table_offset, data_offset = struct.unpack_from("<III", header, 4)
        if count > MAX_RECORDS:
            raise ValueError(f"unreasonable record count: {count}")
        table_end = table_offset + count * RECORD_SIZE
        if table_offset < HEADER_SIZE or table_end > args.container_size:
            raise ValueError("candidate record table is outside the supplied container")
        if data_offset > args.container_size:
            raise ValueError("candidate payload base is outside the supplied container")
        if table_end > data_offset:
            raise ValueError("candidate record table overlaps the payload region")

        source.seek(args.base_offset + table_offset)
        records = []
        for index in range(count):
            raw = source.read(RECORD_SIZE)
            if len(raw) != RECORD_SIZE:
                raise ValueError(f"short record table at index {index}")
            fields = struct.unpack("<IIII", raw)
            name_or_id, data_rel, stored_size, decoded_size = fields
            if stored_size and data_rel < data_offset:
                raise ValueError(f"record {index} points before the candidate payload region")
            if data_rel > args.container_size or stored_size > args.container_size - data_rel:
                raise ValueError(f"record {index} payload exceeds supplied container bounds")
            records.append((index, name_or_id, data_rel, stored_size, decoded_size))

        # All table entries are validated before creating output files.
        args.output_dir.mkdir(parents=True, exist_ok=False)
        manifest_path = args.output_dir / "manifest.csv"
        with manifest_path.open("w", newline="", encoding="utf-8") as manifest_file:
            writer = csv.writer(manifest_file)
            writer.writerow(
                ["index", "field0", "relative_offset", "stored_size", "decoded_size", "status", "file"]
            )
            for index, field0, rel, stored_size, decoded_size in records:
                if stored_size != decoded_size:
                    writer.writerow(
                        [index, f"0x{field0:08X}", f"0x{rel:08X}", stored_size,
                         decoded_size, "skipped-size-mismatch", ""]
                    )
                    continue
                source.seek(args.base_offset + rel)
                payload = source.read(stored_size)
                if len(payload) != stored_size:
                    raise ValueError(f"short payload read at record {index}")
                name = f"record_{index:05}.bin"
                (args.output_dir / name).write_bytes(payload)
                writer.writerow(
                    [index, f"0x{field0:08X}", f"0x{rel:08X}", stored_size,
                     decoded_size, "copied-raw", name]
                )

    copied = sum(1 for record in records if record[3] == record[4])
    print(
        f"Container records: {count}; copied raw equal-size records: {copied}; "
        f"skipped size-mismatches: {count - copied}."
    )
    print(f"Output: {args.output_dir}")
    print("No decompression, name resolution, or source modification was performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
