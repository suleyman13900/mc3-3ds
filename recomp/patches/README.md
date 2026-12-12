# psprecomp patches

Both files are ordinary `git diff` output against
`sp00nznet/psprecomp@14749c1f9a94cecf55070d676ce80bc61cf49a5f`. Apply them with
`git apply`; never with text-anchor scripts.

## `psprecomp-mc3.patch` — canonical

* 19 files: the runtime changes the PC host and the recompiled game need.
* Applies cleanly to a fresh clone of the pinned commit (`git apply --check` and
  `git apply` both exit 0) and builds the host that reproduces the recorded
  title frame (27 GE lists, 103,027 commands, 7,865,808 pixels, 8,486,912 bytes
  read).
* Used by `recomp/pc/build.sh` through `tools/apply_psprecomp_patch.py`, which
  also enforces the expected file list and a symbol spot check.
* Covers the UMD block-device I/O (`src/hle/iofilemgr.c`, `include/psprecomp/hle.h`),
  display framebuffer validation, GE fixes, sysmem, dispatch, module mapping,
  thread-local CPU state and the scheduler, plus the toolkit test updates.

## `psprecomp-mc3-snapshot.patch` — kept for comparison only

* Reconstructed from `recomp-local/tmp/toolkit-full-patched-snapshot`, the
  flattened copy of the surviving hand-edited toolkit.
* 15 files. It is the same file set as the canonical patch minus the four
  toolkit test files (`tests/test_hle.c`, `tests/test_io_open.c`,
  `tests/test_io_stat.c`, `tests/test_scheduler.c`).
* Different content in several of the common files. Its `src/hle/threadman.c`
  uses the priority/ready-sequence baton but calls `cpu_wanted_locked()`,
  `handover_wait_locked()` and `HANDOVER_CAP_US`, which no header in that tree
  defines, and its `src/hle/iofilemgr.c` has no UMD block-device support. It does
  not compile, and it cannot drive the current `recomp/pc/main.c`, which calls
  `psp_io_set_umd_root()` / `psp_io_set_umd_image()`.
* Not applied by any build. Kept so the two states can be compared without
  re-deriving them from the ignored local checkouts.

## Regenerating

```
python tools/apply_psprecomp_patch.py --refresh      # clone + apply
python tools/apply_psprecomp_patch.py --check-only   # verify an applied tree
```
