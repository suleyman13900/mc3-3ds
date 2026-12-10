import io
import unittest

from tools.decode_dave_archive import CHARS, _decode_compressed_name


def pack_symbols(*symbols):
    packed = sum(symbol << (6 * index) for index, symbol in enumerate(symbols))
    return packed.to_bytes(3, "little")


class DaveArchiveNameTests(unittest.TestCase):
    def test_decodes_xbox_dave_shared_prefix_encoding(self):
        names = pack_symbols(CHARS.index("a"), CHARS.index("b"), CHARS.index("c"), 0)
        names += pack_symbols(0x3B, 0x20, CHARS.index("d"), 0)
        source = io.BytesIO(names)

        self.assertEqual(_decode_compressed_name(source, 0, len(names), 0, ""), "abc")
        self.assertEqual(_decode_compressed_name(source, 0, len(names), 3, "abc"), "abcd")

    def test_rejects_symbols_outside_the_48_entry_alphabet(self):
        self.assertEqual(len(CHARS), 48)
        with self.assertRaisesRegex(ValueError, "invalid compressed filename character"):
            _decode_compressed_name(io.BytesIO(pack_symbols(48, 0, 0, 0)), 0, 3, 0, "")


if __name__ == "__main__":
    unittest.main()
