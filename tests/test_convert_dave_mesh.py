import struct
import unittest

from tools.convert_dave_mesh import (
    BLOCK_HEADER,
    MC3M_HEADER,
    decode_quads,
    encode_mc3m,
    validate_mc3m,
)


def make_block(vertices, tag=0x12345678):
    return BLOCK_HEADER + b"".join(struct.pack("<3fI", *v, tag) for v in vertices)


class DaveMeshConversionTests(unittest.TestCase):
    def test_decodes_and_roundtrips_quad(self):
        quad = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (0.0, 0.0, 1.0),
        ]
        raw = b"prefix" + make_block(quad)
        # The format stores 16-byte aligned records.
        raw = raw[:6] + b"\x00" * 10 + raw[6:]
        decoded = decode_quads(raw)
        self.assertEqual(len(decoded), 1)
        self.assertEqual(decoded[0].source_offset, 16)
        packed = encode_mc3m(decoded, len(raw))
        validate_mc3m(packed)
        self.assertEqual(MC3M_HEADER.unpack_from(packed)[3:6], (4, 6, 1))

    def test_rejects_bad_tag_and_degenerate_quad(self):
        quad = [(0.0, 0.0, 0.0)] * 4
        self.assertEqual(decode_quads(make_block(quad)), [])
        valid = [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.0),
            (1.0, 0.0, 1.0),
            (0.0, 0.0, 1.0),
        ]
        raw = bytearray(make_block(valid))
        struct.pack_into("<I", raw, 16 + 3 * 16 + 12, 0x87654321)
        self.assertEqual(decode_quads(bytes(raw)), [])


if __name__ == "__main__":
    unittest.main()
