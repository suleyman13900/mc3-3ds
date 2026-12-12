import struct
import unittest
import zlib

from tools.decode_city_texture_blocks import (
    candidate_payload,
    decode_linear_4bpp,
    guess_dims,
    make_png,
    unswizzle_4bpp,
)


class CityTextureBlockDecodeTests(unittest.TestCase):
    def test_guess_dims_prefers_square_power_of_two(self):
        self.assertEqual(guess_dims(4096), (64, 64))
        self.assertEqual(guess_dims(1024), (32, 32))
        self.assertEqual(guess_dims(2048), (64, 32))

    def test_candidate_payload_accepts_observed_layouts(self):
        # Build a minimal fake block with data_offset at 0x64.
        data = bytearray(0x20 + 0x60 + 2048)
        struct.pack_into('<I', data, 0x64, 0x60)
        self.assertEqual(candidate_payload(bytes(data), 0, len(data)), (0x60, 2048))
        data = bytearray(0x20 + 0x50 + 2048)
        struct.pack_into('<I', data, 0x64, 0x50)
        self.assertEqual(candidate_payload(bytes(data), 0, len(data)), (0x50, 2048))

    def test_candidate_payload_rejects_unknown_offset_or_non_power_of_two(self):
        data = bytearray(0x20 + 0x60 + 100)
        struct.pack_into('<I', data, 0x64, 0x60)
        self.assertIsNone(candidate_payload(bytes(data), 0, len(data)))
        data = bytearray(0x20 + 0x60 + 2048)
        struct.pack_into('<I', data, 0x64, 0x40)
        self.assertIsNone(candidate_payload(bytes(data), 0, len(data)))

    def test_decode_linear_4bpp_low_nibble_first(self):
        palette = [(i, i + 10, i + 20, 255) for i in range(16)]
        # two pixels per byte: low nibble = pixel 0, high nibble = pixel 1
        pix = bytes([0x21, 0x43])  # pixels: 1,2,3,4
        rgba = decode_linear_4bpp(pix, palette, 2, 2, low_first=True)
        self.assertEqual(rgba[0:4], bytes(palette[1]))
        self.assertEqual(rgba[4:8], bytes(palette[2]))
        self.assertEqual(rgba[8:12], bytes(palette[3]))
        self.assertEqual(rgba[12:16], bytes(palette[4]))

    def test_unswizzle_4bpp_roundtrip_shape(self):
        # For a 32x8 image (16 bytes per row), one block maps identically.
        width, height = 32, 8
        src = bytes(range(width * height // 2))
        out = unswizzle_4bpp(src, width, height)
        self.assertEqual(len(out), len(src))
        self.assertEqual(out, src)

    def test_make_png_has_valid_header_and_chunks(self):
        rgba = b'\xff\x00\x00\xff' * 4
        png = make_png(2, 2, rgba)
        self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
        # IHDR chunk type at offset 12
        self.assertEqual(png[12:16], b'IHDR')
        self.assertEqual(struct.unpack('>II', png[16:24]), (2, 2))
        self.assertTrue(png.endswith(b'IEND\xaeB`\x82'))


if __name__ == '__main__':
    unittest.main()
