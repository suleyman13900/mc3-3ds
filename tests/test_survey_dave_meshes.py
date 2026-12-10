from __future__ import annotations

import unittest

from tools.survey_dave_meshes import inspect_graph_payload, inspect_mesh_payload


TEXT_MESH = b"""Pos 3 {
0 0 0
1 0 0
0 1 0
}
Nrm 1 {
0 0 1
}
Cpv 1 {
1 1 1 1
}
Tex0 1 {
0 0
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
T0 0
T0 0
}
Mtl 1 {
{
Prim 1 {
{
Type TRISTRIP
Idx 3 {0 1 2}
}
}
}
}
"""


class DaveMeshSurveyTests(unittest.TestCase):
    def test_recognizes_supported_text_mesh(self) -> None:
        status, _reason, counts = inspect_mesh_payload(TEXT_MESH)
        self.assertEqual(status, "readable-text-mesh")
        self.assertIsNotNone(counts)
        self.assertEqual(counts["triangles"], 1)

    def test_reports_ascii_mesh_with_unsupported_schema(self) -> None:
        status, reason, counts = inspect_mesh_payload(b"not a mesh")
        self.assertEqual(status, "ascii-unparsed")
        self.assertIn("Pos", reason)
        self.assertIsNone(counts)

    def test_distinguishes_binary_mesh_payload(self) -> None:
        status, reason, counts = inspect_mesh_payload(b"\x00\xff")
        self.assertEqual(status, "binary")
        self.assertIn("non-ASCII", reason)
        self.assertIsNone(counts)

    def test_recognizes_city_graph_text_headers(self) -> None:
        status, _reason = inspect_graph_payload(
            b"MinExtents\nMaxExtents\nGraphs\nVertexArray"
        )
        self.assertEqual(status, "readable-graph-text")


if __name__ == "__main__":
    unittest.main()
