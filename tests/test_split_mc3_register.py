import importlib.util
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "split_mc3_register.py"
SPEC = importlib.util.spec_from_file_location("split_mc3_register", MODULE_PATH)
SPLITTER = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(SPLITTER)


class SplitRegistrationTests(unittest.TestCase):
    def test_splits_function_and_interior_label_registrations_without_loss(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "mc3_funcs.h").write_text(
                "void psp_func_08000000(void);\n"
                "void psp_at_08000004(void);\n",
                encoding="utf-8",
            )
            source = root / "mc3_register_full.c"
            source.write_text(
                '#include "mc3_funcs.h"\n'
                "void psp_func_08000000(void);\n"
                "void psp_at_08000004(void);\n"
                "void psp_recomp_register(void) {\n"
                "    psp_register(0x08000000u, psp_func_08000000);\n"
                "    psp_register_label(0x08000004u, psp_at_08000004);\n"
                "    psp_register(0x08000008u, psp_func_08000000);\n"
                "}\n",
                encoding="utf-8",
            )

            SPLITTER.split(source, chunk_size=2)
            SPLITTER.split(source, chunk_size=2)

            shard_files = sorted(root.glob("mc3_register_[0-9][0-9].c"))
            registrations = [
                line for shard in shard_files
                for line in shard.read_text(encoding="utf-8").splitlines()
                if "psp_register(" in line or "psp_register_label(" in line
            ]
            self.assertEqual(len(shard_files), 2)
            self.assertEqual(len(registrations), 3)
            self.assertEqual(sum("psp_register_label(" in line for line in registrations), 1)
            self.assertIn("psp_recomp_register", (root / "mc3_register.c").read_text(encoding="utf-8"))

    def test_rejects_registration_without_declaration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "mc3_funcs.h").write_text("", encoding="utf-8")
            source = root / "mc3_register_full.c"
            source.write_text(
                "void psp_recomp_register(void) {\n"
                "    psp_register(0x08000000u, psp_func_08000000);\n"
                "}\n",
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                SPLITTER.split(source)


if __name__ == "__main__":
    unittest.main()
