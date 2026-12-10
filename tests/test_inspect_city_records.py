from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from tools.inspect_city_records import candidate_indexed_payload_size, inspect, trace_targets


BASE = 0x08000000
TABLE_OFFSET = 0x100
ARRAY_OFFSET = 0x200
ARRAY_SLOTS = 1515
DESCRIPTOR_OFFSET = 0x2000
OBJECT_OFFSET = 0x2010
NESTED_OFFSET = 0x2100
BLOCK_OFFSET = 0x2200
FILE_SIZE = 0x2300


def make_city_package() -> bytes:
    data = bytearray(FILE_SIZE)
    struct.pack_into("<I", data, 0, BASE + 0x80)
    struct.pack_into("<I", data, 0x88, 1)
    struct.pack_into("<I", data, 0x8C, BASE + TABLE_OFFSET)
    struct.pack_into("<4I", data, TABLE_OFFSET, 0, BASE + ARRAY_OFFSET, 0, 0)
    struct.pack_into("<I", data, ARRAY_OFFSET, BASE + DESCRIPTOR_OFFSET)

    boundary = ARRAY_OFFSET + ARRAY_SLOTS * 4
    struct.pack_into(
        "<3I", data, boundary, 0x09175C74, 0x80000054, BASE + boundary + 0x14
    )
    struct.pack_into(
        "<3I", data, DESCRIPTOR_OFFSET, 0x09175C74, 0x80000054, BASE + OBJECT_OFFSET
    )
    struct.pack_into("<4I", data, OBJECT_OFFSET, 0x09169DC4, 0, 0, BASE + NESTED_OFFSET)
    struct.pack_into("<4I", data, NESTED_OFFSET, 0x09169F6C, 0, 0, BASE + BLOCK_OFFSET)
    struct.pack_into(
        "<4I", data, BLOCK_OFFSET, 0, 0x091D7008, BASE + NESTED_OFFSET + 12, 0x40
    )
    data[BLOCK_OFFSET + 0x20:BLOCK_OFFSET + 0x30] = bytes(range(16))
    return bytes(data)


class CityRecordInspectionTests(unittest.TestCase):
    def write_package(self, data: bytes, directory: str) -> Path:
        path = Path(directory) / "synthetic.psppck"
        path.write_bytes(data)
        return path

    def test_traces_bounded_object_and_block_chain(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_package(make_city_package(), directory)
            total, patterns = inspect(path)
            self.assertEqual(total, 1)
            self.assertEqual(sum(patterns.values()), 1)

            (headers, nested, sizes, nested_count, block_count, owner_count,
             boundary_count, pixel_counts, other_sizes, samples) = trace_targets(path)
            self.assertEqual(headers[0x09169DC4], 1)
            self.assertEqual(nested[0x09169F6C], 1)
            self.assertEqual(sizes[0x40], 1)
            self.assertEqual((nested_count, block_count, owner_count, boundary_count), (1, 1, 1, 0))
            self.assertEqual(samples[0]["chain"], [OBJECT_OFFSET, NESTED_OFFSET, BLOCK_OFFSET])
            self.assertEqual(samples[0]["payload_prefix"], bytes(range(16)).hex())
            self.assertEqual(sum(pixel_counts.values()), 0)
            self.assertEqual(other_sizes[0x40], 1)

    def test_recognizes_only_power_of_two_four_bit_payload_sizes(self) -> None:
        data = bytearray(0x200)
        struct.pack_into("<I", data, 0x64, 0x50)
        self.assertEqual(candidate_indexed_payload_size(data, 0, 0x170), 0x100)
        self.assertIsNone(candidate_indexed_payload_size(data, 0, 0x16F))
        struct.pack_into("<I", data, 0x64, 0x40)
        self.assertIsNone(candidate_indexed_payload_size(data, 0, 0x170))

    def test_rejects_nonreciprocal_block_backpointer(self) -> None:
        data = bytearray(make_city_package())
        struct.pack_into("<I", data, BLOCK_OFFSET + 8, BASE + NESTED_OFFSET + 8)
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_package(bytes(data), directory)
            with self.assertRaisesRegex(ValueError, "does not match its back-pointer cell"):
                trace_targets(path)


if __name__ == "__main__":
    unittest.main()
