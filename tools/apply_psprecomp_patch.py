#!/usr/bin/env python3
"""Materialise the pinned psprecomp checkout with the MC3 patch applied.

The MC3 bring-up changes to the vendored recompiler runtime live in
``recomp/patches/psprecomp-mc3.patch`` as an ordinary git diff against the
upstream commit the project pins. This tool is the only supported way to
prepare the patched checkout:

* clone ``sp00nznet/psprecomp`` at the pinned commit when the destination is
  absent,
* apply the patch with ``git apply`` (never anchors, never a text search),
* refuse to continue when the patch does not apply exactly, when the checkout
  is at another commit, or when the resulting file set is not the expected one,
* be idempotent: a checkout that already carries the patch is left alone.

It never touches game data.
"""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

PINNED_COMMIT = "14749c1f9a94cecf55070d676ce80bc61cf49a5f"
UPSTREAM = "https://github.com/sp00nznet/psprecomp"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATCH = PROJECT_ROOT / "recomp" / "patches" / "psprecomp-mc3.patch"
DEFAULT_DEST = PROJECT_ROOT / "recomp-local" / "toolkit" / "psprecomp-patched"

# Every file the patch is allowed to touch. A patch that grows or shrinks this
# list has to be reviewed, so the check is deliberately explicit.
EXPECTED_FILES = frozenset({
    "include/psprecomp/cpu.h",
    "include/psprecomp/dispatch.h",
    "include/psprecomp/hle.h",
    "include/psprecomp/mem.h",
    "src/cpu.c",
    "src/dispatch.c",
    "src/hle/display.c",
    "src/hle/ge.c",
    "src/hle/hle.c",
    "src/hle/host_thread.h",
    "src/hle/iofilemgr.c",
    "src/hle/misc.c",
    "src/hle/sysmem.c",
    "src/hle/threadman.c",
    "src/mem.c",
    "src/module.c",
    "tests/CMakeLists.txt",
    "tests/test_hle.c",
    "tests/test_io_open.c",
    "tests/test_io_stat.c",
    "tests/test_module.c",
    "tests/test_scheduler.c",
    "tests/test_dispatch_table.c",
})

# Symbols the rest of the project depends on; checked after applying so a
# silently truncated patch cannot pass as applied.
REQUIRED_SYMBOLS = {
    "include/psprecomp/cpu.h": "PSPRECOMP_THREAD_LOCAL",
    "include/psprecomp/hle.h": "psp_io_set_umd_image",
    "src/hle/iofilemgr.c": "psp_io_set_umd_image",
    "src/hle/threadman.c": "psp_threadman_hle_enter",
}


class PatchError(RuntimeError):
    """The checkout cannot be brought to the expected state."""


def git(dest: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    command = ["git", "-c", f"safe.directory={dest.as_posix()}",
               "-C", str(dest), *args]
    return subprocess.run(command, capture_output=True, text=True, check=check)


def patch_files(patch: Path) -> list[str]:
    """Return the repository-relative paths named by a git patch."""
    files: list[str] = []
    for line in patch.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) != 4 or not parts[3].startswith("b/"):
                raise PatchError(f"unexpected diff header: {line}")
            files.append(parts[3][2:])
    if not files:
        raise PatchError(f"no diff headers in {patch}")
    return files


def patch_applies(dest: Path, patch: Path) -> bool:
    return git(dest, "apply", "--check", str(patch), check=False).returncode == 0


def patch_applied(dest: Path, patch: Path) -> bool:
    return git(dest, "apply", "--reverse", "--check", str(patch),
               check=False).returncode == 0


def head_commit(dest: Path) -> str:
    return git(dest, "rev-parse", "HEAD").stdout.strip()


def changed_files(dest: Path) -> set[str]:
    result = git(dest, "status", "--porcelain")
    changed = set()
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:]
        if " -> " in path:                      # rename
            path = path.split(" -> ", 1)[1]
        changed.add(path.strip())
    return changed


def clone(repo: str, dest: Path, commit: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["git", "clone", "--quiet", "--no-checkout", repo, str(dest)],
        capture_output=True, text=True)
    if result.returncode != 0:
        raise PatchError(f"git clone {repo} failed:\n{result.stderr.strip()}")
    result = git(dest, "checkout", "--quiet", "--detach", commit, check=False)
    if result.returncode != 0:
        raise PatchError(
            f"pinned commit {commit} is not in {repo}:\n{result.stderr.strip()}")


def verify_symbols(dest: Path) -> None:
    for rel, symbol in REQUIRED_SYMBOLS.items():
        path = dest / rel
        if not path.exists():
            raise PatchError(f"missing after patch: {rel}")
        if symbol not in path.read_text(encoding="utf-8", errors="replace"):
            raise PatchError(f"{rel} does not contain {symbol} after the patch")


def remove_tree(path: Path) -> None:
    """Delete a checkout, including read-only files git leaves behind."""
    def make_writable(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    shutil.rmtree(path, onerror=make_writable)


def prepare(dest: Path, patch: Path, repo: str = UPSTREAM,
            commit: str = PINNED_COMMIT, refresh: bool = False) -> str:
    """Bring ``dest`` to 'pinned checkout + patch'. Returns a status word."""
    if not patch.exists():
        raise PatchError(f"patch not found: {patch}")

    files = set(patch_files(patch))
    unexpected = files - EXPECTED_FILES
    if unexpected:
        raise PatchError("patch touches unexpected files: "
                         + ", ".join(sorted(unexpected)))

    if refresh and dest.exists():
        remove_tree(dest)

    status = "already applied"
    if not (dest / ".git").exists():
        if dest.exists():
            raise PatchError(f"{dest} exists and is not a git checkout; "
                             "remove it or pass --refresh")
        clone(repo, dest, commit)
        status = "cloned"
    elif head_commit(dest) != commit:
        raise PatchError(
            f"{dest} is at {head_commit(dest)[:12]}, expected {commit[:12]}; "
            "pass --refresh to replace it")

    if not patch_applied(dest, patch):
        if not patch_applies(dest, patch):
            check = git(dest, "apply", "--check", str(patch), check=False)
            raise PatchError(
                "the patch does not apply to this checkout:\n"
                + check.stderr.strip())
        result = git(dest, "apply", str(patch), check=False)
        if result.returncode != 0:
            raise PatchError(f"git apply failed:\n{result.stderr.strip()}")
        status = ("patched (fresh clone)" if status == "cloned"
                  else "patched (reused checkout)")

    applied = changed_files(dest)
    if applied != files:
        missing = sorted(files - applied)
        extra = sorted(applied - files)
        raise PatchError(f"file set mismatch after patching; "
                         f"missing={missing} unexpected={extra}")
    verify_symbols(dest)
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--patch", type=Path, default=DEFAULT_PATCH)
    parser.add_argument("--repo", default=UPSTREAM)
    parser.add_argument("--commit", default=PINNED_COMMIT)
    parser.add_argument("--refresh", action="store_true",
                        help="delete the destination and clone it again")
    parser.add_argument("--check-only", action="store_true",
                        help="verify an existing checkout without cloning")
    args = parser.parse_args(argv)

    try:
        if args.check_only:
            if not (args.dest / ".git").exists():
                raise PatchError(f"not a checkout: {args.dest}")
            if not patch_applied(args.dest, args.patch):
                raise PatchError(f"patch not applied in {args.dest}")
            expected = set(patch_files(args.patch))
            if changed_files(args.dest) != expected:
                raise PatchError("checkout file set is not the patched set")
            verify_symbols(args.dest)
            print(f"ok: {args.dest} carries {args.patch.name} "
                  f"({len(expected)} files)")
            return 0
        status = prepare(args.dest, args.patch, args.repo, args.commit,
                         args.refresh)
    except PatchError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{status}: {args.dest} ({len(patch_files(args.patch))} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
