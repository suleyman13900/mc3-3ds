# Next task

## Current checkpoint (2026-12-12)

- Runtime changes are now a git patch, not anchor scripts. `recomp/patches/psprecomp-mc3.patch`
  is a 23-file diff against `sp00nznet/psprecomp@14749c1`; `tools/apply_psprecomp_patch.py`
  clones that commit into `recomp-local/toolkit/psprecomp-patched`, applies the patch,
  and fails closed on a wrong commit, a failed hunk, an unexpected file, or a missing
  symbol. `recomp/pc/build.sh` and `tools/build_mc3_arm32.sh` use it and then run
  `--check-only`.
- The dispatch table is now two sorted parallel arrays instead of a hash table: 121,013
  entries cost 968,104 bytes (0.92 MiB) on 32-bit instead of 3.0 MiB, with the same
  duplicate-resolution rules. `tests/test_dispatch_table.c` covers the semantics and the
  compact layout; the PC host reports the exact table size.
- `psp_mem_map_module()` aliases the PSP RAM buffer when the module range is inside it,
  removing the extra 24 MiB image allocation. `psp_mem_configure()` plus
  `PSPRECOMP_RAM_MIB`/`PSPRECOMP_VRAM_MIB` allow a measured region-size experiment.
- The patched fresh-clone PC host reproduces the recorded title frame byte-for-byte:
  27 GE lists, 103,027 commands, 7,865,808 pixels, 8,486,912 I/O bytes, and the same
  480x272 PPM with 90,329 non-zero bytes. `tools/check_title_frame.py` passes on it.
- A measured 24 MiB guest RAM run fails immediately: the window would end at
  `0x09800000`, where the guest heap starts, and the TCB (`0x09F00000`) and
  `module_start` stack (`0x09FF0000`) are above it. First bad writes are `0x09F00004`
  and `0x09FEFFF0`. The 24 MiB module span plus the 8 MiB heap/stack needs the full
  32 MiB window; 32 MiB stays until the module itself is smaller.
- Title captures only work when the UMD image path is ASCII and relative (hard link or
  junction); a path under a non-ASCII user name fails silently and shows `I/O bytes read: 0`.
  A zero read count means the environment is wrong, not the runtime.
- Not verified: menu interaction, gameplay, sector 565207, emulator, Old 3DS.

### Next

1. Shrink the relocated module span below 16 MiB (reachable-code link or overlays) before
   another 24 MiB attempt; do not lower the reservation first.
2. Trace the untranslated VFPU operations (`0x08047AA4`, `floor.w.s`, `ceil.w.s`)
   against documented PSPSDK semantics before changing anything.
3. Keep assets local; no playability, parity, or Old 3DS performance claims.

## mc3port study and current priority (2026-12-10)

- The separate `SickSartori/mc3port` clone and its `xport` submodule were
  reviewed at pinned commits. mc3port is native Xbox Remix x86-on-Windows, not
  PSP recompilation; its Xbox CPU, kernel, NV2A, XACT and vehicle resources
  are not substitutes for PSP MIPS/GE/SAS/assets.
- The DAVE container/name-codec layer is genuinely shared: the independent
  xport-style decoder exactly matched all 13,697 names in our local PSP
  archive. `tools/decode_dave_archive.py` now uses the matching 48-symbol
  table, with a regression test. Xbox asset payload compatibility is not
  established.
- Research reports: `MC3PORT_RESEARCH.md`, `COMPATIBILITY_MATRIX.md`, and
  `REUSABLE_COMPONENTS.md`.
- The prior scheduler work gives `psp_cpu` true host TLS, full guest-state
  snapshots and priority/ready-sequence scheduling. The targeted 11 HLE,
  scheduler and lifecycle tests passed; the full toolkit CTest run still has
  unrelated `io_open` and `io_stat` fixture failures. These tests do not prove
  translated-game startup is fixed.

### Next

1. PPSSPP confirms UMD `st_private[0]` is the starting LBN and block-device
   seeks/reads use 2048-byte sectors. The local raw-image HLE parses ISO9660
   extents for stat and supports both 32-bit and 64-bit seek entry points.
2. The synthetic sector test covers `SEEK_SET`, `SEEK_CUR`, and `SEEK_END` for
   both seek widths and verifies a 2048-byte guest transfer. Targeted `io_open`
   CTest passes; full toolkit CTest passes 26/27, with the independent VFPU
   suite still failing. The repository Python suite passes 18/18.
3. The local registry emitter produces 28,516 function registrations plus
   92,497 interior-label registrations. The splitter preserves all 121,013 in
   31 compiler-sized units. The host build succeeded; a second no-change build
   invoked GCC zero times and changed no build outputs.
4. A 45-second ISO-backed run reports `pspasset.dat` LBN 25728; the raw buffer
   begins `44617665...` (`Dave`). A verbose read run logged 583 calls through
   sector 262403, but not expected last-file sector 565207. The later low-noise
   run completed, loaded title-menu resources, and executed 27 GE lists with
   103,027 commands and 7,865,808 pixels written. The old immediate startup
   loop no longer blocks this run: execution proceeds through menu resources to
   the title image. `sceDisplaySetFrameBuf` accepted `0x04000000` and rejected
   three `0xCDCDCDCD` addresses with PSP invalid-pointer error `0x80000103`.
   The captured 480×272 PPM visibly contains the original Midnight Club 3 DUB
   Edition logo and Rockstar copyright. The capture used a relative output path;
   an earlier attempt with an unresolved absolute short path failed to create
   the file.
5. Current gate: original title/logo rendering on PC is verified, but menu
   interaction, full gameplay, sector 565207, and Old 3DS execution/performance
   are not. Next investigate the untranslated VFPU operations and confirm
   expected PSPSDK semantics before implementing them; then test title/menu
   progression. Keep assets local and do not claim playability or hardware
   performance.

## Recompilation project checkpoint (2026-12-10)

- Phase 1 research is documented in `notes/RECOMP_PLAN.md`.
- The local toolkit checkout and generated `BOOT.BIN` C corpus are persisted
  under Git-ignored `recomp-local/`. Toolkit commit:
  `14749c1f9a94cecf55070d676ce80bc61cf49a5f`.
- devkitARM sample sizing is recorded in `notes/RECOMP_MEMORY.md`: estimated
  native text is 20.60 MiB plus 2.48 MiB runtime BSS. A rough 57.1 MiB baseline
  leaves too little room for a full game in the default 64 MiB Old 3DS
  application region; extended-memory fit is unverified. Apply the documented
  reachability, lazy registration, sparse memory and streaming reductions.
- PC translation now relocates `BOOT.BIN` at `0x08000000` and a host build
  runs its `module_start`. The trace confirms `sceKernelCreateThread` receives
  name `0x0838D528`, entry `0x080000BC`, priority `0x20`, and stack size
  `0x20000`, returning UID `0x00040000`; `sceKernelStartThread` receives that
  UID and returns success. The worker and additional game threads execute.
  Startup initializes `$k0` to `0x09F00000`, and the first write-to-`0x4`
  fault is gone. Fixing `jr $ra` at a guest thread root also removes a false
  dispatch to address zero. The host now reaches more startup code and starts a
  streamer thread, but still sees a thread with entry zero, invalid guest
  memory accesses, and null dispatches (one traced at `0x08001180`). No GE
  command or framebuffer was observed. Trace the zero-entry thread and this
  dispatch before pursuing the first GE draw. Do not start 3DS
  recompilation until translated code draws the game's own loading screen.
- A follow-up instrumented run captured the second `sceKernelCreateThread`
  boundary: `psp_hle_call` logs the expected guest registers (`a0=0x083A5230`,
  `a1=0x082B5AB8`, priority `0x15`, stack `0x400`), but `hle_CreateThread`
  immediately snapshots all zeros. This points to a shared `psp_cpu`/host
  thread scheduling race across HLE dispatch. The first worker and `gpo1`
  still start, but the second entry is recorded as zero; no GE draw is reached.
  Next serialize or otherwise preserve CPU state across HLE entry and handler,
  then rerun before interpreting the null dispatch at `0x08001180`.
- Added an experimental toolkit patch to hold the scheduler baton during HLE
  dispatch. In the relinked run it fixes the observed zero-argument snapshot
  for `gpo1`, but execution then faults reading `0x74` in the same import
  trampoline (`sceKernelStartThread`) before reaching the next CreateThread.
  The lock experiment therefore exposes a deeper shared-context handoff bug;
  it does not yet fix startup. GE counters remain zero.
- The PC scheduler handoff is now **BLOCKED** after three distinct attempts:
  the initial real-thread run (corrupt entry/register state), inline scheduling
  (hang in child execution), and serialized HLE dispatch (entry arguments fixed
  for gpo1, then a 0x74 read fault at StartThread). Next required work is a
  deterministic capture/restore or cooperative guest CPU scheduler with host
  lifecycle tests. The loading-screen goal remains unmet and phase 3 must wait.
- The phase gate and test evidence are strict: compiled is not run; a black
  screen or native substitute is not the game's loading screen. The PC
  recompiled code has run through worker startup but has not reached GE output.
  No emulator or console run has been made.

## Current checkpoint

- The first bounded geometry candidate is decoded and wired through an experimental runtime path. The same record count/layout was cross-checked in a second vehicle resource (`vp_z28_69`), but neither is yet a semantically validated mesh or playable scene.
- `tools/convert_dave_mesh.py` finds aligned `0x40/-5/CD` records with four finite position triples and emits position-only `MC3M` quads. It found 30 candidate quads in the 197,680-byte `vp_z28_81` resource.
- `source/model_asset.c` now accepts checked MC3M v1/v2 files. The taxi v2 carries UVs, colors, and three material texture batches; the PICA shader and Citro3D path bind local T3X textures.
- The old `vp_z28_81` candidate remains position-only and unassigned to visible parts. The current local 3DSX instead packages an 808-triangle taxi candidate with UV/color/material data and three local taxi textures, plus graph-derived polygons.
- The candidate address bias (`0x0A0D1FB0`) was checked across both extracted vehicles: in each, the same 21 of 30 `0x40/-5/CD` records are referenced by aligned words resolving to their headers, plus one reference to an `0x80/-5` payload. Seven referenced groups share the same ordered count/ID sequence (`4/0x14`, `3/0x13`, `3/0x15`, `3/0x10`, `3/0x11`, `5/0x0E`, `5/0x0F`) and target block indices (`2,6,8,11,14,18,23`). Their semantics and `.mesh` assignments remain unknown; nine blocks are unreferenced under this scan, and `0x80`/`0xA0` records still need decoding.
- `tools/decode_dave_archive.py` now decodes all 13,697 compressed root filenames and selectively extracts entries with raw-DEFLATE decoding and path/bounds checks. This revealed original city assets: `city/sd/sd.graph` and 127 `resources/city/*.psppck` packages, including `sd_dawn_clear.psppck`. The graph and one city package are extracted under the local analysis workspace; no copyrighted asset has been added to version control.
- The extracted `sd.graph` is a readable 551,783-byte text graph. `tools/inspect_city_graph.py` parses all 2,293 vertices, 35 normals and 2,166 connections with no dangling vertex or graph-node references; it confirms navigation data but not rendered road surfaces. The expanded San Diego dawn/clear PCK is 7,965,616 bytes and its +4 header word is `0x43` (67), with field semantics not yet decoded. Neither has been rendered or loaded by the 3DS runtime.
- A SELECT-accessible stress mode is built into the 3DSX: 2,000–30,000 textured synthetic triangles, physics input, frame-time reporting, and free application memory. No emulator or Old 3DS run is available here. Do not call this a playable game or claim target performance.
- `source/vehicle_collision.c` adds gravity/ground contact and four bounded synthetic box walls. Host tests verify settling, wall stopping/sliding, and invalid input handling; runtime collision uses a test arena around the taxi's spawn. This is not original city collision and has not been run on hardware.

## City PCK investigation

Decode the San Diego `.psppck` root tables and trace their referenced blocks toward drawable world meshes, textures, and transforms. Across all nine full-size time/weather packages, header word 0 maps to file `+0x80`; header `+4` is `67` (meaning unassigned), `+8` is `1`, and `+0x0C` matches file size minus `0x80`. The root at file `+0x80` has count `15` at `+0x08` and a pointer at `+0x0C` to 15 16-byte rows at file `+0x3C10`; the second word of each row points into the file. The `67` value is not yet a decoded 67-record table. The root also has a raw count `6` at file `+0x94` followed by a pointer at `+0x98`; the pointed structure shifts by package variant. At file `+0x36C`, a three-word descriptor resolves to the zlib source, repeated destination address, and expanded length; all nine streams match the advertised 2,091,742-byte output. `tools/inspect_city_stream.py` validates this from local package paths. Each of the 15 root-row targets starts a 1,515-slot zero-or-in-file-pointer-like array; all 135 arrays across the nine variants end with the same `0x09175C74`, `0x80000054`, and object pointer 20 bytes after the boundary. `tools/inspect_city_tables.py` validates this pattern. Each package has 4,020 nonzero entries across 11 repeated first-word/second-word pairs; the leading pairs are `09175C74/80000054` (1,763 per package) and `09175FE4/8000004C` (1,322 per package). Most third words resolve inside the package. `tools/inspect_city_records.py` reproduces these counts; its optional `--trace` mode follows the table pointer through the 12-byte descriptor to the in-file target. In `sd_dawn_clear.psppck`, the target first words cluster at `0x09169DC4` and `0x09169F6C`, with an in-file pointer candidate at `+0x0C`; these remain structural observations, not identified object classes or draw references. Use the bounded trace to investigate those relationships and establish whether any fields lead to geometry/index/material data; do not infer mesh semantics from arbitrary in-file addresses. Connect validated `sd.graph` navigation data to world geometry only after object and draw relationships are established. A `vp_z28_81` child `vroot_hood_mhd1...geo.mesh.psppck` (4,528 bytes) was extracted with its 197,680-byte parent model. The child header has a repeated `0x16` word at +4 (meaning unknown) and a 0x1130-byte payload matching file size minus 0x80. Its pointer-like words map coherently into the file under a candidate relocation base. Three differently named mesh children share the wrapper signature/version/payload-size convention but vary in pointer layout. `tools/inspect_psppck.py` reports bounded pointer mappings without assigning field semantics. A section at offset 0x180 in the hood child contains binary data and earlier regions contain 16-bit values, but neither encoding nor draw semantics are confirmed. Four sampled standalone mesh children contain no matching `0x40/-5/CD` quad records, so the 30 candidate quads in the full vehicle model remain unassigned. Compare this child against the parent and additional parts to decode the vertex/index/material records and map hierarchy labels. Integrate the original car and a piece of the original city into one Citro3D runtime scene, add collision and a playable race loop, and verify on the modded standard 3DS XL before making any parity, performance, or release claim. Do not package a release CIA until original content is loaded and runtime-tested.

The bounded trace now shows that `0x09169DC4` targets point through `0x09169F6C` records to `0x091D7008` blocks. Across all nine full-size variants it validates 768 unique blocks with reciprocal owner pointers and bounded sizes; 701 block ends coincide with descriptor starts. Of those, 677 per package have a 64-byte region after `+0x20`, a `+0x64` data-offset value of `0x50` or `0x60`, and a remaining payload whose byte length implies a power-of-two pixel count at 4 bits per pixel. The same count distribution repeats in all nine variants. This supports a palette/index texture hypothesis, but palette channels, nibble order, dimensions, swizzling, and actual image semantics are not yet confirmed; 91 blocks per package do not match this pattern. `tools/inspect_city_records.py --trace` reports the bounded counts and pixel-count distribution without decoding pixels.

## Highest-priority next action

Queue item 3 still needs PPSSPP ground truth: capture a San Diego road GE draw call and the corresponding local texture dumps, then compare their pixels/layout against the traced `0x091D7008` blocks. Exact Windows PPSSPP steps are in `notes/FOR_ME.md`; keep all dumps outside Git. Item 4 is implemented in the converter/runtime and packaged, but visible rendering is still unverified. A stress-test build is ready, but Old 3DS readings remain pending. Item 6 is implemented against synthetic test geometry and host-verified. Next independent code task: item 7, a simple checkpoint race loop using the test arena; item 5 remains blocked until item 3 yields confirmed road geometry.

Keep the eventual deliverables gated on the project goal: a genuinely playable, original-content vehicle-and-city scene on Old 3DS. Build both `.3dsx` and `.cia` only after that combined gameplay works and has been runtime-verified; do not claim parity or Old 3DS performance without evidence.

## Last checks

- 2026-12-10 queue baseline: `py -m unittest discover -s tests -p 'test_*.py'` passed all five Python tests; all 18 Python tool/test files compiled with `py_compile`.
- `make test` passed the host vehicle-physics assertions and both Makefile Python tests when run through MSYS2 Bash with `PYTHON` set to the installed Windows Python executable. Without that override, the target cannot find `python3` in this environment.
- A forced `make -B` build compiled, linked, and packaged the experimental 3DSX with local `va_taxi_s_assembled.mc3m` and `sd_graph.mc3m`. No emulator or Old 3DS runtime verification was performed. Exact commands and environment are recorded in `notes/DECISIONS.md`.
- The new DAVE survey parsed all 298 archived text meshes; none are city meshes. It found three readable city `.graph` files and 127 city PSPPCK packages. Four new survey tests pass; the full Python suite now has nine passing tests and 20 Python files compile.
- The textured taxi/stress-test milestone was committed and pushed to `origin/main` as `b5e0000`. The forced 3DSX build and 12 Python tests passed before starting collision work.
- Collision work added `source/vehicle_collision.[ch]`, synthetic runtime bounds, vehicle height/gravity integration, and host tests. The latest `make test` passes the collision/physics assertions and all 12 Python tests; a forced 3DSX build with the new collision module also succeeds. Runtime behavior remains unverified on emulator/Old 3DS.
- Three road-asset approaches (text mesh survey, bounded PCK object/block tracing, and packed stream structure inspection) did not identify a confirmed road geometry block. Queue item 3 is marked blocked pending a labeled road reference; development continues on taxi UV/texture rendering.
- The previous taxi/graph build used a 54,992-byte car model (808 triangles from six high-LOD parts) and 142,644-byte graph model; those historical size details predate textured MC3M v2. The latest 3DSX, rebuilt with local textures and synthetic collision, is 516,124 bytes. No emulator or hardware run was performed.
- A second vehicle resource (`vp_z28_69`) was extracted from archive root row 13695, record 0 (211,648 bytes; SHA-256 `47ff5b8c8b14156b22c9dc15a1ee213b4d03702b4633118f181d68afd30c38c3`) and converted to the same 30 candidate quads.
- `vp_z28_81.source.bin`: 197,680 bytes, SHA-256 `0f2b28967b99835907db7166fbf65f3c014c1517013155f996b6b2d1c1e0`.
- Source archive remains local; all original copyrighted assets stay local and out of version control.

## Active queue

See `notes/QUEUE.md` for current status and `notes/FOR_ME.md` for the PPSSPP
capture and Old 3DS stress run. Item 3 now needs a PPSSPP San Diego road draw
call and matching texture dump. The next code task is item 6: add collision
against synthetic ground/wall geometry with host tests; it does not depend on
road decoding. Item 5 remains blocked until an original road draw/asset is
confirmed.

## Additional original vehicle progress

The local DAVE archive contains plain-text San Diego traffic vehicle assets under `vehicle/va_taxi_s/`. The taxi `.type` references six high-LOD meshes plus a shadow mesh; `.skel` provides wheel offsets. `tools/convert_text_mesh.py` parses `Pos/Nrm/Cpv/Tex0/Adj/Mtl` and strip winding. `tools/convert_text_vehicle.py` assembles the shell, sign, and wheels as an 808-triangle MC3M v2 model with UVs, colors, and three shader-table-mapped texture batches. Full shader effects, normals, wheel animation, and visual runtime confirmation are still missing. It remains a taxi-shaped control vehicle, not a full MC3 player-car selection.

## Texture decoding progress

The taxi body, wheel-chrome, and undercar `.tex` files use the supported type-14 PA8 layout. `tools/decode_mc3_tex.py` converts them to checked PNGs; `tex3ds` packages local RGBA8 T3X files. The MC3M v2/Citro3D path now preserves UVs, colors, and texture batches and is part of the latest 3DSX. No emulator or console is available to verify the rendered result.

## Stress test build (2026-12-10)

The current 3DSX has a SELECT mode that draws synthetic textured triangles at 2,000–30,000 in 2,000 increments while applying vehicle physics. The HUD displays instantaneous/smoothed frame time and free application memory. This was built before items 5–7 as requested; hardware readings are pending in `notes/FOR_ME.md`.

## San Diego PCK structural lead (2026-12-10)

The `sd_dawn_clear.psppck` root record at file offset `0x2B0..0x2C8` repeats the exact `sd.graph` extents. Across all nine full-size time/weather packages, the root-referenced zlib descriptor at file offset `0x36C` resolves to the stream, a repeated destination address, and advertised output size 2,091,742; each stream expands to that exact length. The 2-byte `83 80` prefix followed by 209,174 ten-byte records remains semantically unknown. The standard PSP GU VTYPE interpretation is rejected because its fields do not match the stride. Continue tracing block references to source mesh/material/draw data before rendering.

## PSP executable lead (2026-12-10)

`BOOT.BIN` `.sdata` has adjacent `psppck` and `pspppf` names paired with code offsets `0x670` and `0x67C`. The `0x670` path reaches memory allocation code; a bounded PSP relocation pass and direct `J`/`JAL` scan found no resolved table references or direct callers. Its role remains unknown; prioritize city PCK root/block tracing.
