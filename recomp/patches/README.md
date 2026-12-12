# psprecomp patches

Both files are ordinary `git diff` output against
`sp00nznet/psprecomp@14749c1f9a94cecf55070d676ce80bc61cf49a5f`. Apply them with
`git apply`; never with text-anchor scripts.

## `psprecomp-mc3.patch` — canonical

* 23 files: the runtime changes the PC host and the recompiled game need.
* Applies cleanly to a fresh clone of the pinned commit (`git apply --check` and
  `git apply` both exit 0) and builds the host that reproduces the recorded
  title frame (27 GE lists, 103,027 commands, 7,865,808 pixels, 8,486,912 bytes
  read, byte-identical PPM).
* Used by `recomp/pc/build.sh` and `tools/build_mc3_arm32.sh` through
  `tools/apply_psprecomp_patch.py`, which also enforces the expected file list
  and a symbol spot check.
* Covers the UMD block-device I/O (`src/hle/iofilemgr.c`, `include/psprecomp/hle.h`),
  display framebuffer validation, GE fixes, sysmem, dispatch, module mapping,
  thread-local CPU state and the scheduler, plus the toolkit test updates.

### Dispatch table: sorted array instead of a hash table

The open-addressed table stored `addr + fn + used` slots and needed 262,144 of
them for the 121,013 MC3 registrations, i.e. 3,145,728 bytes on a 32-bit
target. It is now two parallel arrays sorted by address (one `uint32_t` plus one
function pointer per entry), compacted to the live count on first lookup:
121,013 entries, exactly 968,104 bytes (0.92 MiB) on 32-bit, 1,452,156 bytes on
the 64-bit PC host. Registration order is arbitrary, so entries are appended
and merged lazily; duplicate addresses resolve exactly as before (a function
entry beats an interior label, the last function registration wins, the first
label registration wins). `psp_dispatch_bytes()` exposes the table size for the
memory budget. `tests/test_dispatch_table.c` pins the ordering, duplicate and
layout rules.

### Module image aliases guest RAM

`psp_mem_map_module()` used to allocate a second 24 MiB buffer for the MC3
image even though its guest range (`0x08000000` + `0x01800000`) lies inside the
PSP RAM window. It now aliases `psp_mem.ram` for that case, saving the duplicate
allocation on the 3DS; a module linked outside the RAM window still gets its
own allocation. `psp_mem_configure()` lets a measured experiment lower the
region sizes before `psp_mem_init()` (`PSPRECOMP_RAM_MIB` /
`PSPRECOMP_VRAM_MIB` on the PC host).

### 24 MiB guest RAM does not fit this layout

Lowering RAM to 24 MiB moves the window end to `0x09800000`, which is where the
guest heap starts (`DEFAULT_HEAP_LO`) and below the loader TCB at `0x09F00000`
and `module_start`'s stack at `0x09FF0000`. A measured PC run with
`PSPRECOMP_RAM_MIB=24` fails at once: first bad access is `write32` at
`0x09F00004` (the TCB), then the stack at `0x09FEFFF0`. The 24 MiB module span
plus the 8 MiB user heap/stack needs the full 32 MiB window. 32 MiB stays the
layout; shrinking the module below 16 MiB would be the way to reach 24 MiB
total, and that is a separate task.

## Source comparison (2026-12-12)

The two local source trees named in the handoff were diffed against `14749c1`:

- `recomp-local/toolkit/psprecomp` (hand-edited checkout, dirty): 6 files,
  73 insertions / 52 deletions. Saved as `psprecomp-mc3-from-toolkit.patch`.
  It contains only small CPU/thread-local/threadman/mem/module-test edits and
  does **not** include UMD I/O, display/GE fixes, dispatch, module mapping, or
  the full HLE changes.
- `recomp-local/tmp/toolkit-full-patched-snapshot` (flattened snapshot): after
  overlaying its 15 files onto a clean `14749c1` clone, the resulting diff is
  the same 6-file set (`psprecomp-mc3-from-snapshot-dir.patch`; content differs
  from the toolkit patch in patch formatting/context, but same file set/scope).
  The other 9 snapshot files are identical to `14749c1`.

Both apply cleanly to a fresh `14749c1` clone (`git apply --check`/`apply`
exit 0), but neither compiles against the current PC host because they lack
`psp_io_set_umd_image` / UMD block-device I/O and the rest of the runtime fixes
the host depends on. Neither can render the title. The rendering source of
truth is `recomp-local/toolkit/psprecomp-patched`, which produced
`psprecomp-mc3.patch` (verified: 27 GE lists, 103,027 commands, 7,865,808
pixels, 8,486,912 bytes read, byte-identical title PPM).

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
