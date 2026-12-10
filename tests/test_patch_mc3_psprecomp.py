import importlib.util
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "patch_mc3_psprecomp.py"
SPEC = importlib.util.spec_from_file_location("patch_mc3_psprecomp", MODULE_PATH)
PATCHER = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(PATCHER)


class PatchTextTests(unittest.TestCase):
    def test_patch_and_reapply_are_idempotent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "fixture.c"
            target.write_text("before\n", encoding="utf-8")
            replacements = [("before\n", "after\n")]

            PATCHER.patch_text(target, replacements)
            PATCHER.patch_text(target, replacements)

            self.assertEqual(target.read_text(encoding="utf-8"), "after\n")

    def test_unexpected_anchor_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / "fixture.c"
            target.write_text("different\n", encoding="utf-8")

            with self.assertRaises(RuntimeError):
                PATCHER.patch_text(target, [("before", "after")])


if __name__ == "__main__":
    unittest.main()
