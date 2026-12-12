import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "tools" / "apply_psprecomp_patch.py"
SPEC = importlib.util.spec_from_file_location("apply_psprecomp_patch", MODULE_PATH)
assert SPEC and SPEC.loader
PATCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCHER)


def run(dest, *args):
    return subprocess.run(["git", "-C", str(dest), *args],
                          capture_output=True, text=True, check=True).stdout


def init_repo(root: Path) -> str:
    run(root, "init", "--quiet", "--initial-branch=main")
    run(root, "config", "user.name", "mc3 test")
    run(root, "config", "user.email", "mc3@example.invalid")
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src/threadman.c").write_text("upstream\n", encoding="utf-8")
    (root / "src/mem.c").write_text("upstream\n", encoding="utf-8")
    run(root, "add", "-A")
    run(root, "commit", "--quiet", "-m", "pinned")
    return run(root, "rev-parse", "HEAD").strip()


def make_patch(work: Path, commit: str) -> Path:
    """Build a real git patch: edit one file in a clone, diff it."""
    run(work, "checkout", "--quiet", commit)
    (work / "src/threadman.c").write_text(
        "upstream\npsp_threadman_hle_enter();\n", encoding="utf-8")
    patch = work / "fixture.patch"
    patch.write_text(run(work, "diff"), encoding="utf-8")
    run(work, "checkout", "--quiet", "--", ".")
    return patch


class PatchApplyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.commit = init_repo(self.source)
        self.work = self.root / "work"
        run(self.root, "clone", "--quiet", str(self.source), str(self.work))
        self.patch = make_patch(self.work, self.commit)

        self._expected = PATCHER.EXPECTED_FILES
        self._symbols = PATCHER.REQUIRED_SYMBOLS
        PATCHER.EXPECTED_FILES = frozenset({"src/threadman.c"})
        PATCHER.REQUIRED_SYMBOLS = {
            "src/threadman.c": "psp_threadman_hle_enter"}

    def tearDown(self):
        PATCHER.EXPECTED_FILES = self._expected
        PATCHER.REQUIRED_SYMBOLS = self._symbols
        self.temp.cleanup()

    def prepare(self, dest: Path, **kwargs):
        return PATCHER.prepare(dest, self.patch, repo=str(self.source),
                               commit=self.commit, **kwargs)

    def test_clones_and_applies_then_is_idempotent(self):
        dest = self.root / "patched"
        self.assertEqual(self.prepare(dest), "patched (fresh clone)")
        self.assertIn("psp_threadman_hle_enter",
                      (dest / "src/threadman.c").read_text(encoding="utf-8"))
        self.assertEqual(self.prepare(dest), "already applied")

    def test_reuses_clean_checkout_and_reports_it(self):
        dest = self.root / "reused"
        run(self.root, "clone", "--quiet", str(self.source), str(dest))
        self.assertEqual(self.prepare(dest), "patched (reused checkout)")
        self.assertEqual(self.prepare(dest), "already applied")

    def test_unexpected_file_in_patch_fails_closed(self):
        PATCHER.EXPECTED_FILES = frozenset({"src/mem.c"})
        with self.assertRaises(PATCHER.PatchError):
            self.prepare(self.root / "rejected")

    def test_wrong_commit_fails_closed(self):
        with self.assertRaises(PATCHER.PatchError) as caught:
            PATCHER.prepare(self.root / "wrong", self.patch,
                            repo=str(self.source), commit="0" * 40)
        self.assertIn("not in", str(caught.exception))

    def test_non_checkout_destination_is_not_deleted(self):
        dest = self.root / "occupied"
        dest.mkdir()
        (dest / "keep.txt").write_text("keep\n", encoding="utf-8")
        with self.assertRaises(PATCHER.PatchError):
            self.prepare(dest)
        self.assertTrue((dest / "keep.txt").exists())


class RepositoryPatchTests(unittest.TestCase):
    def test_repository_patch_matches_declared_file_set(self):
        patch = PROJECT_ROOT / "recomp/patches/psprecomp-mc3.patch"
        files = PATCHER.patch_files(patch)
        self.assertEqual(len(files), 19)
        self.assertEqual(set(files), set(PATCHER.EXPECTED_FILES))
        self.assertEqual(len(files), len(set(files)))

    def test_pinned_commit_is_a_full_object_id(self):
        self.assertRegex(PATCHER.PINNED_COMMIT, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
