import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from convert_text_mesh import parse_mesh_with_attributes
from convert_text_vehicle import MC3M_HEADER, MC3M_VERTEX, convert, validate_textured_mc3m


MESH = b"""Pos 3 {
0 0 0
1 0 0
0 1 0
}
Nrm 1 {
0 0 1
}
Cpv 1 {
1 0.5 0.25 1
}
Tex0 3 {
0 0
1 0
0 1
}
Adj 3 {
P 0
P 1
P 2
N 0
N 0
N 0
C0 0
C0 0
C0 0
T0 0
T0 1
T0 2
}
Mtl 1 {
{
Name "#0"
Prim 1 {
{
Type TRISTRIP
Idx 3 { 0 1 2 }
}
}
}
}
"""


class ConvertTextVehicleTests(unittest.TestCase):
    def test_text_mesh_exposes_uv_color_and_material(self):
        triangles, counts = parse_mesh_with_attributes(MESH)
        self.assertEqual(counts["triangles"], 1)
        self.assertEqual(len(triangles), 1)
        triangle = triangles[0]
        self.assertEqual(triangle.material_name, "#0")
        self.assertEqual(triangle.uvs, ((1.0, 0.0), (0.0, 1.0), (0.0, 0.0)))
        self.assertEqual(triangle.colors, ((1.0, 0.5, 0.25, 1.0),) * 3)

    def test_vehicle_conversion_writes_v2_uv_texture_batches_and_bones(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "taxi.type").write_text(
                'Shaders 1 {\n body.shadert 1 va_taxi_s.tex\n}\n'
                'mesh {\n high 1 body.mesh 0\n}\n',
                encoding="ascii",
            )
            (root / "taxi.skel").write_text(
                "bone0 root { offset 2 3 4\n}\n", encoding="ascii"
            )
            (root / "body.mesh").write_bytes(MESH)
            encoded, counts = convert(root)

        self.assertEqual(counts["triangles"], 1)
        self.assertEqual(counts["batches"], 1)
        self.assertEqual(validate_textured_mc3m(encoded)["textures"], 3)
        fields = MC3M_HEADER.unpack_from(encoded)
        self.assertEqual(fields[1:3], (2, MC3M_HEADER.size))
        vertices_offset = MC3M_HEADER.size
        first_vertex = MC3M_VERTEX.unpack_from(encoded, vertices_offset)
        self.assertEqual(first_vertex[:3], (3.0, 3.0, 4.0))
        self.assertEqual(first_vertex[3:5], (1.0, 0.0))
        self.assertEqual(first_vertex[5:], (1.0, 0.5, 0.25, 1.0))

    def test_rejects_batch_gaps_and_nonfinite_attributes(self):
        encoded, _counts = convert_with_one_triangle()
        corrupted = bytearray(encoded)
        batch_offset = (
            MC3M_HEADER.size + 3 * MC3M_VERTEX.size + 3 * 2
        )
        struct.pack_into("<I", corrupted, batch_offset + 4, 1)
        with self.assertRaisesRegex(ValueError, "batch"):
            validate_textured_mc3m(bytes(corrupted))

        corrupted = bytearray(encoded)
        struct.pack_into("<f", corrupted, MC3M_HEADER.size + 12, float("nan"))
        with self.assertRaisesRegex(ValueError, "non-finite"):
            validate_textured_mc3m(bytes(corrupted))


def convert_with_one_triangle():
    from convert_text_vehicle import encode_textured_mc3m

    return encode_textured_mc3m(
        [(
            0,
            ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)),
            ((1.0, 1.0, 1.0, 1.0),) * 3,
        )],
        123,
    ), {}


if __name__ == "__main__":
    unittest.main()
